"""Private, append-only material batches. The base course and progress stay untouched."""
import base64
import fcntl
import json
import logging
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import secrets
from urllib.parse import urlsplit

import importer
import engine
import survey

PROVIDERS = ("theory","code","ssh","docker","kubernetes","openshift","proxmox")
FIELDS = ("chunks","lessons","cards","objectives","exercises")
MAX_UPLOAD = 16_000_000
MAX_COMBINE = 128_000_000
# Quotes and the other marks Windows refuses in a file name. The text is kept under a safe name.
_ILLEGAL = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*]')
_RESERVED = re.compile(r"(?i)^(con|prn|aux|nul|com[1-9]|lpt[1-9])$")
_SUFFIX = re.compile(r"\.[a-z0-9]{1,8}")
_READABLE = engine.TEXT | engine.MEDIA | {".url"} | set().union(*survey.KINDS.values())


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


def _stored_name(name):
    """One file name Linux and Windows can store. None when it is not a single safe file."""
    if not isinstance(name, str):
        return None
    name = name.strip()
    if (not name or name.startswith(".") or "/" in name or "\\" in name
            or any(part in ("", ".", "..") for part in re.split(r"[\\/]", name))
            or "\x00" in name or engine.SECRET.search(name)):
        return None
    suffix = Path(name).suffix.lower()
    if not _SUFFIX.fullmatch(suffix) or suffix not in _READABLE:
        return None
    stem = _ILLEGAL.sub(" ", Path(name).stem)
    stem = re.sub(r"\s+", " ", stem).strip(" .")
    if not stem or _RESERVED.fullmatch(stem):
        stem = "file"
    # The disk counts bytes, and one letter may take four. There is room left for « (2)».
    stem = stem[:160].encode()[:220].decode(errors="ignore").rstrip(" .") or "file"
    return stem + suffix


def prepare(inbox, body, known="", also=(), *, video_dir=None, clips=(), documents=()):
    """Build a folder or an in-memory upload through the same importer. also: more folders, as (where, name)."""
    args = body.copy()
    links = args.pop("links", [])
    files = args.pop("files", [])
    notes = args.pop("notes", "")
    # Search is a separate action and must not ride along with the material.
    args.pop("seek", None)
    if args.get("lab","theory") not in PROVIDERS:
        raise ValueError("Unknown provider")
    if not isinstance(links,list) or len(links)>50 or not isinstance(files,list) or len(files)>12:
        raise ValueError("Too many sources")
    if not isinstance(notes,str) or len(notes)>100000 or engine.SECRET.search(notes):
        raise ValueError("Invalid notes")
    if also and not args.get("folder"):
        (inbox,args["folder"]),also = also[0],also[1:]
    if not (links or files or documents or notes.strip() or also or clips):
        return importer.draft(inbox,args,known)
    src_folder = args.get("folder") or ""
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)/"materials"
        folder.mkdir()
        args["folder"] = folder.name
        total = 0
        if src_folder:
            total = _copy_folder(inbox, src_folder, folder)
        for n,(place,name) in enumerate(also):
            total += _join(place, name, Path(tmp)/f"more-{n}", folder)
            if total>MAX_COMBINE:
                raise ValueError("Too large")
        upload_total = 0
        wrote, renamed, rejected = False, [], []
        for original, src in documents:
            stored = _stored_name(original)
            if not stored:
                raise ValueError("Invalid upload")
            path = _free(folder, stored)
            size = src.stat().st_size
            total += size
            if src_folder and total>MAX_COMBINE:
                raise ValueError("Too large")
            if shutil.disk_usage(folder).free < size + 256*1024**2:
                raise ValueError("Video space")
            with src.open("rb") as source, path.open("xb") as out:
                shutil.copyfileobj(source, out)
            if path.name != original:
                renamed.append((original, path.name))
            wrote = True
        for item in files:
            if not isinstance(item, dict):
                raise ValueError("Invalid upload")
            original = item.get("name")
            if isinstance(original, str) and engine.SECRET.search(original):
                raise ValueError("Invalid upload")
            stored = _stored_name(original)
            if not stored:
                rejected.append(original if isinstance(original, str) else "")
                continue
            try:
                raw = base64.b64decode(item.get("data") or "", validate=True)
            except (ValueError, TypeError):
                raise ValueError("Invalid upload") from None
            upload_total += len(raw)
            total += len(raw)
            if upload_total>MAX_UPLOAD or (src_folder and total>MAX_COMBINE):
                raise ValueError("Too large")
            path = _free(folder, stored)
            with path.open("xb") as out:
                out.write(raw)
            wrote = True
            if path.name != original:
                renamed.append((original, path.name))
        if files and not wrote and not (isinstance(notes, str) and notes.strip()) and not links and not src_folder and not also:
            raise ValueError("Invalid upload")
        if notes.strip():
            pasted = folder/("apuntes pegados" if args.get("lang")=="es" else "pasted notes")
            pasted.mkdir(exist_ok=True)
            _free(pasted,"notes.md").write_text(notes)
        if links:
            for url in links:
                if not isinstance(url,str) or len(url)>2048 or engine.SECRET.search(url):
                    raise ValueError("Invalid URL")
                platform(url)
            (folder/"references").mkdir(exist_ok=True)
            listed = folder/"references"/"links.txt"
            before = listed.read_text(errors="replace").splitlines() if listed.is_file() else []
            listed.write_text("\n".join(dict.fromkeys([*before,*links])))
        for clip in clips:
            track = clip["track"] if args.get("videos",True) else ""
            source = _free(folder,clip["title"]+(".vtt" if track else ".txt"))
            if track:
                shutil.copyfile(video_dir/track,source)
            else:
                source.write_text("Video · "+clip["title"])
            clip["source"] = source.name
        pack = importer.draft(Path(tmp),args,known)
        for clip in clips:
            clip["refs"] = [c["id"] for c in pack["chunks"] if c["source"]==clip["source"]]
        clips_only = {c["source"] for c in clips if not c["track"] or not args.get("videos",True)}
        if clips_only:
            ids = {c["id"] for c in pack["chunks"] if c["source"] in clips_only}
            pack["cards"] = [c for c in pack["cards"] if c["source"] not in ids]
        # The temporary folder is not a name. The learner's own folder is.
        if pack["title"]==folder.name:
            pack["title"] = pack["meta"]["title"] = src_folder[:importer.MAX_TITLE] or args["id"]
        es = pack.get("lang") == "es"
        warnings = pack.setdefault("warnings", [])
        for original, stored in renamed:
            warnings.append(f"{original} · " + (f"Guardado como {stored}" if es else f"Stored as {stored}"))
        for original in rejected:
            label = original or ("un archivo" if es else "a file")
            warnings.append(label + " · " + (
                "No se ha guardado: el nombre o el formato no vale" if es
                else "Not stored: the name or the format is not usable"))
        return pack


def _free(folder,name):
    """A path nobody uses yet: what is added never replaces what was there."""
    path,n = folder/name,2
    while path.exists():
        path,n = folder/f"{Path(name).stem} ({n}){Path(name).suffix}",n+1
    return path


def _unread(problem):
    raise problem


def _copy_folder(inbox, name, target):
    """The same layout as the folder alone, so its links and credits are found."""
    base = importer._root(inbox)
    if not isinstance(name, str) or name not in importer.inbox(base):
        raise ValueError("Invalid folder")
    src = base / name
    if src.is_symlink() or src.resolve(strict=True).parent != base:
        raise ValueError("Invalid folder")
    total = 0
    for root, dirs, filenames in os.walk(src, followlinks=False, onerror=_unread):
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and not (Path(root) / d).is_symlink())
        rel = Path(root).relative_to(src)
        for fname in sorted(filenames):
            if fname.startswith("."):
                continue
            item = Path(root) / fname
            if item.is_symlink() or not item.is_file():
                continue
            total += item.stat().st_size
            if total > MAX_COMBINE:
                raise ValueError("Too large")
            out_dir = target / rel
            out_dir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(item, out_dir / fname, follow_symlinks=False)
    return total


def _join(inbox, name, spare, target):
    """Another folder among the first: its files keep their credits, and none replaces what was there."""
    spare.mkdir()
    total = _copy_folder(inbox, name, spare)
    said,mine = _manifest(spare),_manifest(target)
    (spare/"course.json").unlink(missing_ok=True)
    places = {}
    for item in sorted(spare.iterdir()):
        to = _free(target,item.name)
        places[item.name] = to.name
        shutil.move(item,to)
    rows = said.get("sources") if isinstance(said.get("sources"),dict) else {}
    kept = mine.get("sources") if isinstance(mine.get("sources"),dict) else {}
    for key,row in rows.items():
        top,slash,rest = str(key).partition("/")
        # Only what came with it: a credit of something else would take the place of the one that was there.
        if top in places:
            kept[places[top]+slash+rest] = row
    if kept or mine:
        (target/"course.json").write_text(json.dumps(dict(mine,sources=kept),ensure_ascii=False))
    return total


def _manifest(folder):
    path = folder/"course.json"
    try:
        data = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}
    except ValueError:
        raise ValueError("Invalid manifest") from None
    return data if isinstance(data,dict) else {}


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
