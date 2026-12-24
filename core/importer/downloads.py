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
                    if out.is_symlink() or not any(p.is_file() and not p.is_symlink() for p in out.rglob("*")):
                        raise ValueError("Empty result")
                    if any(p.is_symlink() or not (p.is_dir() or p.is_file()) for p in out.rglob("*")):
                        raise ValueError("Invalid download")
                    children = list(out.iterdir())
                    result = children[0] if len(children)==1 and children[0].is_dir() else out
                    result.rename(inbox/(name+"-"+file.stem))
                status = "ready"
            except (OSError,ValueError,subprocess.SubprocessError):
                status = "failed"
            engine._write(dict(provider=job["provider"],status=status),file)
            print(file.stem,status)


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--queue",type=Path,required=True)
    cli.add_argument("--inbox",type=Path,required=True)
    cli.add_argument("--adapters",type=Path,required=True)
    opts=cli.parse_args()
    run(opts.queue.resolve(),opts.inbox.resolve(),opts.adapters.resolve())
