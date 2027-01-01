"""Authenticated library search. Only a trusted local index can identify files."""
import gzip
import hashlib
import json
import os
from pathlib import Path
import shutil
import tempfile
import threading
import time
import unicodedata
import zlib
from urllib.parse import urlsplit

import engine
import material_io

ROOT = Path(os.getenv("STUDY_LIBRARY", "").strip() or "/app/library")
TYPES = {"books", "cursos", "audiolibros"}
KINDS = {"libro":"books", "curso":"cursos", "audiolibro":"audiolibros",
         "book":"books", "video":"cursos", "audiobook":"audiolibros"}
FILES = engine.MEDIA | {".pdf", ".epub", ".vtt", ".srt", ".md", ".txt"}
_lock = threading.Lock()
_copy = threading.Lock()
_cache = {}


def fold(text):
    return "".join(c for c in unicodedata.normalize("NFKD", text.casefold()) if not unicodedata.combining(c))


def key(text):
    return hashlib.sha256(text.encode()).hexdigest()[:24]


def local(path):
    parts = path.split("/")
    if len(parts)<2 or parts[0] not in TYPES or any(not p or p.startswith(".") or "\\" in p for p in parts):
        raise ValueError("Invalid path")
    here = ROOT
    for part in parts:
        here = here / part
        if here.is_symlink():
            raise ValueError("Invalid link")
    return here


def rows(doc, catalog):
    for item in doc["items" if catalog else "entries"]:
        if not isinstance(item, dict):
            continue
        kind = item.get("t") if catalog else KINDS.get(str(item.get("type") or item.get("kind")))
        if not isinstance(kind, str) or kind not in TYPES:
            continue
        path = item.get("p") if catalog else ""
        if catalog and (not isinstance(path, str) or not path.startswith(kind+"/") or len(path.split("/"))<2):
            continue
        ids = item.get("ids", []) if catalog else [item.get("id","")]
        ids = [str(x)[:64] for x in ids if x] if isinstance(ids,list) else []
        title = str(item.get("alt") or item.get("title") or item.get("n") or "")[:250]
        if not title:
            continue
        authors = item.get("authors", [])
        author = str(item.get("author") or (", ".join(map(str,authors)) if isinstance(authors,list) else ""))[:180]
        category = str(item.get("category") or " / ".join(path.split("/")[1:-1]))[:180]
        lang = str(item.get("lang") or item.get("language") or "")[:32]
        ident = key(path or kind+"|"+title+"|"+" ".join(ids))
        fields = dict(id=ident, title=title, author=author, category=category, kind=kind, lang=lang, ids=ids[:5])
        yield ident, (fields, path, fold(" ".join([title,author,category,lang,str(item.get("title","")),*ids])))


def index():
    sources = (ROOT/"_catalogo/catalogo.json.gz", ROOT/"oreilly.json")
    with _lock:
        stamp = []
        for file in sources:
            try:
                st = file.stat()
                stamp.append((file,st.st_mtime_ns,st.st_size))
            except OSError:
                stamp.append(None)
        if _cache.get("stamp") != stamp:
            data, seen, dates = {}, set(), []
            for i, file in enumerate(sources):
                if not stamp[i]:
                    continue
                try:
                    with (gzip.open if i==0 else open)(file,"rb") as stream:
                        raw = stream.read(96_000_001)
                    if len(raw)>96_000_000:
                        continue
                    doc = json.loads(raw)
                    if not isinstance(doc,dict) or not isinstance(doc.get("items" if i==0 else "entries"),list):
                        continue
                    dates.append(int(doc.get("generated") or stamp[i][1]//10**9))
                    for ident, row in rows(doc, i==0):
                        pairs = {(row[0]["kind"],x) for x in row[0]["ids"]}
                        if i and pairs & seen:
                            continue
                        seen.update(pairs)
                        data[ident] = row
                except (ValueError,TypeError,OSError,EOFError,OverflowError,zlib.error,RecursionError):
                    continue
            _cache.update(stamp=stamp, data=data, dates=dates)
        return _cache["data"], _cache["dates"]


def search(query, kind, offset):
    if (not isinstance(query,str) or len(query)>300 or not isinstance(kind,str)
            or kind not in TYPES | {""} or type(offset) is not int or offset<0):
        raise ValueError()
    data, dates = index()
    terms = fold(query).split()
    found = [row for row in data.values() if (not kind or row[0]["kind"]==kind)
             and all(x in row[2] for x in terms)]
    results = []
    for fields, path, _ in found[offset:offset+20]:
        try:
            available = bool(path and local(path).exists())
        except (ValueError,OSError):
            available = False
        results.append(dict(fields, available=available))
    return dict(items=results, total=len(found), generated=min(dates,default=0))


def choose(ident, dest):
    if not isinstance(ident,str) or not (row:=index()[0].get(ident)) or not row[1]:
        raise ValueError()
    dest.mkdir(parents=True,exist_ok=True)
    with _copy:
        src = local(row[1])
        with tempfile.TemporaryDirectory(dir=dest,prefix=".library-") as tmp:
            out = Path(tmp)/"material"
            budget = min(64*1024**3,shutil.disk_usage(dest).free-256*1024**2)
            version = []
            files = []
            for file in ([src] if src.is_file() else src.rglob("*")):
                if file.suffix.lower() not in FILES or file.is_symlink() or not file.is_file():
                    continue
                rel = file.relative_to(src.parent if file==src else src)
                if any(p.startswith(".") for p in rel.parts):
                    continue
                local(file.relative_to(ROOT).as_posix())
                files.append((file,rel))
                stat = file.stat()
                version.append((str(rel),stat.st_size,stat.st_mtime_ns))
                budget -= stat.st_size
                if len(files)>5000:
                    raise ValueError()
            if not files:
                raise ValueError()
            name = "library-"+key(ident+repr(sorted(version)))
            if not (dest/name).is_dir() or (dest/name).is_symlink():
                if budget<0:
                    raise ValueError()
                for file,rel in files:
                    local(file.relative_to(ROOT).as_posix())
                    target = out/rel
                    target.parent.mkdir(parents=True,exist_ok=True)
                    with file.open("rb") as source, target.open("xb") as output:
                        while chunk := source.read(512*1024):
                            material_io.write_chunk(output,chunk)
                out.rename(dest/name)
    return name


def handle(action, body, progress):
    query, kind = body.get("query",""), body.get("kind","")
    if action=="search":
        return search(query,kind,body.get("offset",0))
    if action=="choose":
        return dict(folder=choose(body.get("id"), progress/".free"))
    folder = progress/".reading-requests"
    if action=="requests":
        return dict(items=[json.loads(p.read_text()) for p in sorted(folder.glob("*.json")) if not p.is_symlink()])
    if (action!="request" or not isinstance(query,str) or not 2<=len(query.strip())<=300
            or not isinstance(kind,str) or kind not in TYPES | {""} or engine.SECRET.search(query)
            or any(ord(c)<32 for c in query) or ("://" in query and ("?" in query or "#" in query))):
        raise ValueError()
    if "://" in query:
        url = urlsplit(query.strip())
        if url.scheme!="https" or url.netloc not in ("learning.oreilly.com","www.oreilly.com","oreilly.com") or "@" in query:
            raise ValueError()
    item = dict(title=query.strip(),kind=kind,created=int(time.time()))
    path = folder/(key(kind+"|"+fold(item["title"]))+".json")
    with _lock:
        if not path.exists():
            if sum(1 for _ in folder.glob("*.json"))>=500:
                raise ValueError()
            engine._write(item,path)
    return dict(saved=True)
