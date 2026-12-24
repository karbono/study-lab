"""Private, append-only material batches. The base course and progress stay untouched."""
import base64
import fcntl
import json
import logging
from pathlib import Path
import tempfile
import time
import secrets
from urllib.parse import urlsplit

import importer
import engine

PROVIDERS = ("theory","ssh","docker","kubernetes","openshift","proxmox")
FIELDS = ("chunks","lessons","cards","objectives","exercises")
MAX_UPLOAD = 16_000_000


def platform(url):
    if not engine._safe_url(url) or any(c.isspace() or c in "\\<>" for c in url):
        raise ValueError("Invalid link")
    host = urlsplit(url).hostname.lower()
    for name, domains in {"udemy":["udemy.com"],"oreilly":["oreilly.com"],
                          "learnworlds":["learnworlds.com"],"youtube":["youtube.com","youtu.be"],
                          "github":["github.com"]}.items():
        if any(host == d or host.endswith("."+d) for d in domains):
            return name
    return "web"


def prepare(inbox, body):
    """Build a folder or an in-memory upload through the same importer."""
    args = body.copy()
    links = args.pop("links", [])
    files = args.pop("files", [])
    notes = args.pop("notes", "")
    if args.get("lab","theory") not in PROVIDERS:
        raise ValueError("Unknown provider")
    if not isinstance(links,list) or len(links)>50 or not isinstance(files,list) or len(files)>12:
        raise ValueError("Too many sources")
    if not isinstance(notes,str) or len(notes)>100000 or engine.SECRET.search(notes):
        raise ValueError("Invalid notes")
    if not (links or files or notes.strip()):
        return importer.draft(inbox,args)
    if args.get("folder"):
        raise ValueError("Choose folder or uploads")
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)/"materials"
        folder.mkdir()
        args["folder"] = folder.name
        args["title"] = args.get("title") or args["id"]
        total = 0
        for item in files:
            name = item["name"]
            if (not isinstance(name,str) or not importer.FOLDER.fullmatch(name)
                    or Path(name).suffix.lower() not in engine.TEXT | engine.MEDIA
                    or engine.SECRET.search(name)):
                raise ValueError("Invalid upload")
            raw = base64.b64decode(item["data"],validate=True)
            total += len(raw)
            if total>MAX_UPLOAD:
                raise ValueError("Too large")
            with (folder/name).open("xb") as out:
                out.write(raw)
        if notes.strip():
            (folder/"pasted notes").mkdir()
            (folder/"pasted notes"/"notes.md").write_text(notes)
        if links:
            for url in links:
                if not isinstance(url,str) or len(url)>2048 or engine.SECRET.search(url):
                    raise ValueError("Invalid URL")
                platform(url)
            (folder/"references").mkdir()
            (folder/"references"/"links.txt").write_text("\n".join(dict.fromkeys(links)))
        return importer.draft(Path(tmp),args)


def batches(folder):
    root = folder/".materials"
    if root.is_dir() and not root.is_symlink():
        for path in sorted(root.glob("batch-*.json")):
            if path.is_file() and not path.is_symlink():
                try:
                    record = json.loads(path.read_text())
                    if not isinstance(record,dict) or record.get("status") != "published" or record.get("id") != folder.name:
                        raise ValueError("Invalid batch")
                    if not all(isinstance(record.get(k),list) for k in FIELDS):
                        raise ValueError("Missing data")
                    if not all(isinstance(c,dict) and all(isinstance(c.get(k),str) for k in ("id","title","text"))
                               for c in record["chunks"]):
                        raise ValueError("Invalid chunk")
                    yield record
                except (OSError,ValueError,RecursionError):
                    logging.warning("Ignoring unreadable material batch %s in %s",path.name,folder.name)


def revisions(folder):
    """Reviewed merges, oldest first. Earlier files stay as history."""
    root = folder/".materials"
    if root.is_dir() and not root.is_symlink():
        for path in sorted(root.glob("revision-*.json")):
            if path.is_file() and not path.is_symlink():
                try:
                    record = json.loads(path.read_text())
                    if record["id"]!=folder.name or not isinstance(record["synthesis"],dict):
                        raise ValueError("Invalid revision")
                    yield record["synthesis"]
                except (OSError,ValueError,KeyError,TypeError,RecursionError):
                    logging.warning("Ignoring unreadable revision %s in %s",path.name,folder.name)


def revise(folder, state):
    if folder.is_symlink() or not folder.is_dir() or (folder/".materials").is_symlink():
        raise ValueError("Invalid target")
    if engine.SECRET.search(json.dumps(state,ensure_ascii=False)):
        raise ValueError("Check sensitive content")
    dest = folder/".materials"
    dest.mkdir(mode=0o700,exist_ok=True)
    engine._write(dict(id=folder.name,synthesis=state),dest/f"revision-{time.time_ns()}-{secrets.token_hex(6)}.json")


def merge(pack, batch):
    for field in FIELDS:
        values = pack.setdefault(field,[])
        def key(x):
            if field == "chunks":
                return x["id"]
            return json.dumps(x,sort_keys=True,ensure_ascii=False)
        seen = {key(v) for v in values}
        for item in batch.get(field,[]):
            k = key(item)
            if k not in seen:
                values.append(item)
                seen.add(k)
    return pack


def append(folder, batch, existing):
    if folder.is_symlink() or not folder.is_dir() or batch["id"] != folder.name:
        raise ValueError("Invalid target")
    dest = folder/".materials"
    if dest.is_symlink():
        raise ValueError("Invalid storage")
    dest.mkdir(mode=0o700,exist_ok=True)
    with (dest/".lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        seen = {c["id"] for c in existing["chunks"]}
        for prior in batches(folder):
            seen.update(c["id"] for c in prior["chunks"])
        clean = importer._clean_pack(batch)
        fresh = [c for c in clean["chunks"] if c["id"] not in seen]
        if not fresh:
            raise FileExistsError("Already added")
        if len(seen)+len(fresh)>engine.MAX_CHUNKS:
            raise ValueError("Course limit")
        path = dest/f"batch-{time.time_ns()}-{secrets.token_hex(6)}.json"
        engine.publish(clean,path)
        return path
