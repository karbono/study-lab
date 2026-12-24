"""The cover of a course: a photo of the app, one the learner uploads or a picture found in the material.

Private pictures stay next to the progress. They are never exported with the course."""
from pathlib import Path
from posixpath import dirname, join, normpath
import base64
import hashlib
import io
import json
import logging
import os
import re
import shutil
import subprocess
import tempfile
import urllib.parse
import zipfile
import zlib

MAX = 1_500_000
FOUND = 6
NAME = re.compile(r"(own|found|main)-[0-9a-f]{16}\.(jpg|png|webp)")
PHOTO = re.compile(r"[a-z]{2,20}")
FOCUS = re.compile(r"(\d{1,3})% (\d{1,3})%")
TYPES = {"jpg":"image/jpeg","png":"image/png","webp":"image/webp"}
IMAGES = {".jpg",".jpeg",".png",".webp"}
FRONT = re.compile(r"(?<![^\W_])((?:cover|portada|car[aá]tula|poster)s?|folder)\d*(?![^\W_])",re.I)


def kind(raw):
    """The type is read from the content, never from the name."""
    if raw[:3]==b"\xff\xd8\xff":
        return "jpg"
    if raw[:8]==b"\x89PNG\r\n\x1a\n":
        return "png"
    if raw[:4]==b"RIFF" and raw[8:12]==b"WEBP":
        return "webp"
    return None


def _home(root,ident):
    folder = Path(root)/ident
    return None if folder.is_symlink() or Path(root).is_symlink() else folder


def path(root,ident,name):
    """A stored picture, or None. Names are made here, so nothing else can be asked for."""
    folder = _home(root,ident)
    if not folder or not NAME.fullmatch(name):
        return None
    file = folder/name
    return file if file.is_file() and not file.is_symlink() else None


def _focus(value):
    m = FOCUS.fullmatch(value) if isinstance(value,str) else None
    if not m or max(map(int,m.groups()))>100:
        raise ValueError("focus")
    return value


def _pictures(root,ident):
    folder = _home(root,ident)
    names = sorted(f.name for f in folder.iterdir() if NAME.fullmatch(f.name)) if folder and folder.is_dir() else []
    return sorted(names,key=lambda n:("main","found","own").index(n.split("-")[0]))


def _address(ident,name):
    return f"/portable/covers/{ident}/{name}"


def load(root,ident):
    """What the page needs. A damaged choice only means the automatic cover."""
    folder = _home(root,ident)
    names = _pictures(root,ident)
    try:
        saved = json.loads((folder/"cover.json").read_text()) if folder else {}
        result = {"focus":_focus(saved["focus"])} if saved.get("focus") else {}
        if saved.get("file") in names:
            return dict(result,file=_address(ident,saved["file"]))
        if isinstance(saved.get("photo"),str) and PHOTO.fullmatch(saved["photo"]):
            return dict(result,photo=saved["photo"])
    except (OSError,ValueError,TypeError,KeyError,AttributeError):
        pass
    main = next((n for n in names if n.startswith("main-")),None)
    return {"file":_address(ident,main),"found":True} if main else None


def options(root,ident):
    return {"cover":load(root,ident),"pictures":[_address(ident,n) for n in _pictures(root,ident)]}


def _store(folder,name,raw):
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as tmp:
        tmp.write(raw)
    os.replace(tmp.name,folder/name)


def _add(folder,group,raw):
    name = f"{group}-{hashlib.sha256(raw).hexdigest()[:16]}.{kind(raw)}"
    if not (folder/name).is_file():
        _store(folder,name,raw)
    return name


def save(root,ident,body):
    """{photo}, {image} in base64, {file} already stored or {} for the automatic one. Any of them with its focus."""
    folder = _home(root,ident)
    if not folder or set(body)-{"photo","image","file","focus"} or len(set(body)-{"focus"})>1:
        raise ValueError("Invalid cover")
    focus = _focus(body["focus"]) if body.get("focus") is not None else None
    saved = {}
    if "photo" in body:
        if not isinstance(body["photo"],str) or not PHOTO.fullmatch(body["photo"]):
            raise ValueError("Invalid cover")
        saved["photo"] = body["photo"]
    elif "file" in body:
        name = str(body["file"]).rsplit("/",1)[-1]
        if not path(root,ident,name):
            raise ValueError("Invalid cover")
        saved["file"] = name
    elif "image" in body:
        try:
            raw = base64.b64decode(body["image"],validate=True)
        except (ValueError,TypeError):
            raise ValueError("Invalid image") from None
        if len(raw)>MAX or not kind(raw):
            raise ValueError("Invalid image")
        saved["file"] = _add(folder,"own",raw)
        # Only one uploaded picture is kept.
        for old in folder.glob("own-*"):
            if old.name!=saved["file"]:
                old.unlink(missing_ok=True)
    if saved and focus is not None:
        saved["focus"] = focus
    if saved:
        _store(folder,"cover.json",json.dumps(saved).encode())
    else:
        (folder/"cover.json").unlink(missing_ok=True)
    return options(root,ident)


# ---- pictures of the material ----

def _fit(raw):
    """Large pictures are reduced when Pillow is there. Otherwise they are left out."""
    if kind(raw) and len(raw)<=400_000:
        return raw
    try:
        from PIL import Image
        with Image.open(io.BytesIO(raw)) as picture:
            if picture.width*picture.height>60_000_000:
                return None
            picture = picture.convert("RGB")
            picture.thumbnail((1600,1600))
            out = io.BytesIO()
            picture.save(out,"JPEG",quality=80)
            return out.getvalue()
    except Exception:  # Pillow missing, or a picture it cannot read
        return raw if kind(raw) and len(raw)<=MAX else None


def _epub(file):
    with zipfile.ZipFile(file) as z:
        info = {x.filename:x for x in z.infolist()}
        def text(name):
            return z.read(name).decode("utf-8","replace") if name in info and info[name].file_size<2_000_000 else ""
        opf = next(iter(re.findall(r'full-path="([^"]+)"',text("META-INF/container.xml"))),"")
        items = {}
        cover = None
        for tag in re.findall(r"<(?:\w+:)?item\b[^>]*>",text(opf)):
            attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"',tag))
            items[attrs.get("id")] = attrs.get("href","")
            if "cover-image" in attrs.get("properties",""):
                cover = attrs.get("href")
        if not cover:
            for tag in re.findall(r"<(?:\w+:)?meta\b[^>]*>",text(opf)):
                attrs = dict(re.findall(r'([\w:-]+)="([^"]*)"',tag))
                if attrs.get("name")=="cover":
                    cover = items.get(attrs.get("content"))
        name = normpath(join(dirname(opf),urllib.parse.unquote(cover))) if cover else ""
        return z.read(name) if name in info and info[name].file_size<12_000_000 else None


def _run(args,out):
    done = subprocess.run(args,capture_output=True,timeout=40,stdin=subprocess.DEVNULL)
    return out.read_bytes() if done.returncode==0 and out.is_file() and out.stat().st_size<12_000_000 else None


def _page(file,tmp):
    if not shutil.which("pdftoppm"):
        return None
    return _run(["pdftoppm","-f","1","-l","1","-singlefile","-jpeg","-scale-to","1400",str(file),str(tmp/"page")],tmp/"page.jpg")


def _frame(file,tmp):
    if not shutil.which("ffmpeg"):
        return None
    out = tmp/"frame.jpg"
    return _run(["ffmpeg","-v","error","-y","-ss","20","-i",str(file),"-frames:v","1","-vf","scale='min(1600,iw)':-2",str(out)],out)


def harvest(root,ident,source):
    """Pictures to choose from. The material is only read, and a failure never stops a course."""
    folder,source = _home(root,ident),Path(source)
    if not folder or source.is_symlink() or not source.is_dir():
        return []
    files = sorted(f for f in source.rglob("*") if f.is_file() and not f.is_symlink() and not any(p.startswith(".") for p in f.relative_to(source).parts))
    def of(*kinds):
        return [f for f in files if f.suffix.lower() in kinds]
    pictures = sorted(of(*IMAGES),key=lambda f:(not FRONT.search(f.stem),-f.stat().st_size))
    jobs = [*(("main" if FRONT.search(f.stem) else "found",lambda f,_:f.read_bytes() if f.stat().st_size<25_000_000 else None,f) for f in pictures[:4]),
            *(("main",lambda f,_:_epub(f),f) for f in of(".epub")[:3]),
            *(("found",_page,f) for f in of(".pdf")[:3]),*(("found",_frame,f) for f in of(".mp4",".mkv",".webm",".mov")[:2])]
    names = []
    for group,read,file in jobs:
        if len(names)>=FOUND:
            break
        try:
            with tempfile.TemporaryDirectory() as tmp:
                raw = read(file,Path(tmp))
            raw = _fit(raw) if raw else None
            # Icons and separators are not covers.
            if raw and len(raw)>4_000:
                name = _add(folder,group,raw)
                if name not in names:
                    names.append(name)
        except (OSError,ValueError,KeyError,RuntimeError,NotImplementedError,zipfile.BadZipFile,zlib.error,subprocess.SubprocessError):
            logging.warning("No cover from one file of %s",ident)
    return names
