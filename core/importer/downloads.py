"""Optional download queue. Only a separate operator process can run trusted adapters."""
import argparse
from urllib.parse import urlsplit
import fcntl
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile

import library
import engine

PROVIDERS = ("udemy","oreilly","learnworlds","youtube","github")
JOB = re.compile(r"[0-9a-f]{24}")


def enabled():
    return [p for p in PROVIDERS if p in os.getenv("STUDY_DOWNLOADERS","").split(",")]


def adapters_dir():
    return Path(os.getenv("STUDY_DOWNLOADERS_DIR") or "/app/adapters")


def adapter_status(folder=None):
    base = Path(folder) if folder else adapters_dir()
    out = {}
    for name in enabled():
        binary = base / name
        out[name] = bool(not binary.is_symlink() and binary.is_file() and os.access(binary, os.X_OK))
    return out


def info(folder=None):
    """Status of all supported downloader providers without exposing internal paths or secrets."""
    base = Path(folder) if folder else adapters_dir()
    on = set(enabled())
    providers = []
    for name in PROVIDERS:
        binary = base / name
        ready = bool(not binary.is_symlink() and binary.is_file() and os.access(binary, os.X_OK))
        providers.append({"provider": name, "enabled": name in on, "ready": ready})
    return {
        "providers": providers,
        "enabled": [p for p in PROVIDERS if p in on],
        "dirConfigured": bool(os.getenv("STUDY_DOWNLOADERS_DIR")),
    }


def _job_path(root, job_id):
    if not JOB.fullmatch(str(job_id or "")):
        return None
    base = Path(root)
    if base.is_symlink() or not base.is_dir():
        return None
    target = base / (job_id + ".json")
    if target.is_symlink():
        return None
    try:
        resolved_base = base.resolve(strict=True)
        resolved_target = target.resolve(strict=False)
        if resolved_target.parent != resolved_base:
            return None
    except OSError:
        return None
    return target


def read_job(root, job_id):
    target = _job_path(root, job_id)
    if not target or not target.is_file():
        return None
    try:
        data = json.loads(target.read_text())
    except (OSError, ValueError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("status"), str):
        return None
    return data


def queue_summary(root):
    counts = {"pending": 0, "ready": 0, "failed": 0}
    base = Path(root)
    if not base.is_dir() or base.is_symlink():
        return counts
    for file in base.glob("*.json"):
        if not JOB.fullmatch(file.stem) or file.is_symlink():
            continue
        try:
            data = json.loads(file.read_text())
        except (OSError, ValueError):
            continue
        if not isinstance(data, dict):
            continue
        st = data.get("status")
        if isinstance(st, str) and st in counts:
            counts[st] += 1
    return counts


def cancel(root, job_id):
    target = _job_path(root, job_id)
    if not target or not target.is_file():
        return False
    sentinel = target.parent / (job_id + ".cancel")
    try:
        if sentinel.is_symlink():
            return False
        sentinel.touch(mode=0o600, exist_ok=True)
        target.unlink()
        return True
    except OSError:
        return False


def provider(url):
    if (not isinstance(url,str) or len(url)>2048 or not url.startswith("https://")
            or engine.SECRET.search(url) or any(ord(c)<32 for c in url)):
        raise ValueError("Invalid link")
    name = library.platform(url)
    if name not in enabled() or urlsplit(url).port not in (443,None):
        raise ValueError("No adapter")
    return name


def submit(root, url):
    name = provider(url)
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    job = secrets.token_hex(12)
    engine._write(dict(url=url,provider=name,status="pending"),root/(job+".json"))
    return {"job":job,"provider":name,"folder":name+"-"+job}


def run(root, inbox, adapters):
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    inbox.mkdir(mode=0o700,parents=True,exist_ok=True)
    with (root/".worker.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        for file in sorted(root.glob("*.json")):
            if not JOB.fullmatch(file.stem) or file.is_symlink():
                continue
            try:
                job = json.loads(file.read_text())
            except (OSError,ValueError):
                continue
            if not isinstance(job,dict) or job.get("status")!="pending" or job.get("provider") not in PROVIDERS:
                continue
            sentinel = root / (file.stem + ".cancel")
            if sentinel.exists():
                try:
                    sentinel.unlink(missing_ok=True)
                except OSError:
                    pass
                continue
            try:
                name = provider(job.get("url"))
                binary = adapters/name
                if binary.is_symlink() or not binary.is_file():
                    raise ValueError("Missing adapter")
                with tempfile.TemporaryDirectory(dir=inbox,prefix=".download-") as work:
                    out = Path(work)/"result"
                    out.mkdir()
                    subprocess.run([str(binary.resolve()),job["url"],str(out)],cwd=work,
                        timeout=7200,check=True,stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL,
                        env={k:os.environ[k] for k in ("PATH","HOME","LANG") if k in os.environ})
                    if sentinel.exists() or file.is_symlink() or not file.is_file():
                        sentinel.unlink(missing_ok=True)
                        print(file.stem,"cancelled")
                        continue
                    if out.is_symlink() or not any(p.is_file() and not p.is_symlink() for p in out.rglob("*")):
                        raise ValueError("Empty result")
                    if any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in out.rglob("*")):
                        raise ValueError("Invalid download")
                    children = list(out.iterdir())
                    result = children[0] if len(children)==1 and children[0].is_dir() else out
                    if sentinel.exists() or file.is_symlink() or not file.is_file():
                        sentinel.unlink(missing_ok=True)
                        print(file.stem,"cancelled")
                        continue
                    result.rename(inbox/(name+"-"+file.stem))
                status = "ready"
            except (OSError,ValueError,subprocess.SubprocessError):
                status = "failed"
            if sentinel.exists() or file.is_symlink() or not file.is_file():
                sentinel.unlink(missing_ok=True)
                print(file.stem,"cancelled")
                continue
            engine._write(dict(provider=job["provider"],status=status),file)
            print(file.stem,status)


def watch(root, inbox, adapters, every=15):
    """Run pending download jobs continuously inside a sidecar container."""
    import time
    while True:
        try:
            run(root, inbox, adapters)
        except BlockingIOError:
            pass
        except OSError:
            pass
        time.sleep(max(5, int(every)))


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--queue",type=Path,required=True)
    cli.add_argument("--inbox",type=Path,required=True)
    cli.add_argument("--adapters",type=Path,required=True)
    cli.add_argument("--watch",type=int,default=0,help="poll interval in seconds (0 = run once)")
    opts=cli.parse_args()
    if opts.watch>0:
        watch(opts.queue.resolve(),opts.inbox.resolve(),opts.adapters.resolve(),opts.watch)
    else:
        run(opts.queue.resolve(),opts.inbox.resolve(),opts.adapters.resolve())
