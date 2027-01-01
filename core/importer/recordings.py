"""Private, bounded video uploads. Only the server chooses paths and playback names."""
import base64
import json
import math
import os
from pathlib import Path
import re
import secrets
import shutil
import subprocess
import threading
import time

import engine

ERRORS = {"Invalid video","Video space","Video limit","Invalid upload","Duplicate video",
          "Invalid subtitles","Video offset","Incomplete video","whisper unavailable"}
VIDEO = {".mp4", ".mov", ".mkv", ".webm"}
SUBS = {".vtt", ".srt"}
BLOCK = 512 * 1024
MAX_SUBTITLE = engine.MAX_FILE
RESERVE = 256 * 1024**2
TOKEN = re.compile("[0-9a-f]{32}")
MEDIA = re.compile(r"[0-9]{3,}\.(?:webm|mp4|vtt)")
lock = threading.Lock()


def folder(root, key):
    if not isinstance(key, str) or not TOKEN.fullmatch(key):
        raise ValueError("Invalid upload")
    parent = root/".video-uploads"
    if parent.is_symlink() or (parent/key).is_symlink():
        raise ValueError("Invalid upload")
    return parent/key


def clean(root, keep):
    """Expire abandoned staging files, never recordings in published courses."""
    parent = root/".video-uploads"
    if parent.is_dir() and not parent.is_symlink():
        for path in parent.iterdir():
            if (TOKEN.fullmatch(path.name) and path.name not in keep and not path.is_symlink()
                    and path.is_dir() and path.stat().st_mtime < time.time()-86400):
                shutil.rmtree(path)


def start(root, files, keep, *, documents=False):
    if not isinstance(files,list) or not files:
        raise ValueError("Video limit")
    total, names, videos, subs = 0, [], set(), set()
    for item in files:
        if not isinstance(item,dict):
            raise ValueError("Invalid upload")
        name, size = item.get("name"), item.get("size")
        if (not isinstance(name,str) or not name.strip() or name.startswith(".") or len(name.encode())>210
                or re.search(r'[\x00-\x1f/\\]',name) or engine.SECRET.search(name)):
            raise ValueError("Invalid upload")
        ext = Path(name).suffix.lower()
        if documents:
            import library
            limit = engine.MAX_BOOK if ext in engine.BOOKS | engine.office.FILES else engine.MAX_FILE
            if not library._stored_name(name) or type(size) is not int or not 0 < size <= limit:
                raise ValueError("Invalid upload")
            total += size
            names.append(dict(name=name, size=size, document=True))
            continue
        if ext not in VIDEO | SUBS:
            raise ValueError("Invalid video")
        if type(size) is not int or size <= 0 or (ext in SUBS and size > MAX_SUBTITLE):
            raise ValueError("Video limit")
        stem = Path(name).stem.casefold()
        if ext in SUBS:
            stem = re.sub(r"\.(es|en)(?:[-_]\w+)?$","",stem)
        group = videos if ext in VIDEO else subs
        if stem in group:
            raise ValueError("Duplicate video")
        group.add(stem)
        total += size
        names.append(dict(name=name,size=size,stem=stem,ext=ext))
    if not documents and (not videos or not subs <= videos):
        raise ValueError("Video limit")
    key = secrets.token_hex(16)
    path = folder(root,key)
    with lock:
        clean(root,keep)
        path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        if shutil.disk_usage(root).free < total+RESERVE:
            raise ValueError("Video space")
        path.mkdir(mode=0o700)
        engine._write(names,path/"files.json")
    return {"batch":key,"block":BLOCK}


def read(path):
    return json.loads((path/"files.json").read_text())


def part(root, body):
    path = folder(root,body.get("batch"))
    i, offset = body.get("index"), body.get("offset")
    with lock:
        items = read(path)
        if type(i) is not int or not 0<=i<len(items) or type(offset) is not int or offset<0:
            raise ValueError("Invalid upload")
        size = items[i]["size"]
        dest = path/f"{i}.part"
        if dest.is_symlink() or offset != (dest.stat().st_size if dest.exists() else 0):
            raise ValueError("Video offset")
        raw = base64.b64decode(body["data"],validate=True)
        if not raw or len(raw)!=min(BLOCK,size-offset):
            raise ValueError("Video offset")
        if shutil.disk_usage(root).free < RESERVE+len(raw):
            raise ValueError("Video space")
        with dest.open("ab") as out:
            out.write(raw)
        path.touch()
        return {"offset":offset+len(raw)}


def documents(root, key):
    path = folder(root, key)
    with lock:
        result = []
        for i, item in enumerate(read(path)):
            src = path/f"{i}.part"
            if (not item.get("document") or src.is_symlink() or not src.is_file()
                    or src.stat().st_size != item["size"]):
                raise ValueError("Invalid upload")
            result.append((item["name"], src))
        return result


def probe(src,ext):
    # Force the container parser. A renamed playlist must never open another file or URL.
    fmt = "mov" if ext in (".mp4",".mov") else "matroska"
    args = ["-v","error","-protocol_whitelist","file","-f",fmt,"-i",str(src)]
    try:
        data = json.loads(subprocess.check_output(["ffprobe",*args,"-show_entries",
            "stream=codec_type,codec_name,width,height:stream_disposition=attached_pic:format=duration",
            "-of","json"],stderr=subprocess.DEVNULL,timeout=25))
        streams = data["streams"]
        video = next(s for s in streams if s["codec_type"]=="video" and not s.get("disposition",{}).get("attached_pic"))
        audio = next((s["codec_name"] for s in streams if s["codec_type"]=="audio"),None)
        duration = float(data["format"]["duration"])
        if not 0 < duration <= 86400 or not 0 < video["width"]*video["height"] <= 3840*2160:
            raise ValueError
        return video["codec_name"],audio,math.ceil(duration),args
    except (OSError,ValueError,KeyError,StopIteration,subprocess.SubprocessError) as exc:
        raise ValueError("Invalid video") from exc


def prepare(root,key,lang,transcribe):
    path = folder(root,key)
    files = read(path)
    if any(f.get("document") for f in files):
        raise ValueError("Invalid upload")
    captions = {}
    for i,f in enumerate(files):
        src = path/f"{i}.part"
        if src.is_symlink() or not src.is_file() or src.stat().st_size!=f["size"]:
            raise ValueError("Incomplete video")
        if f["ext"] in SUBS:
            if f["size"] > MAX_SUBTITLE:
                raise ValueError("Video limit")
            text = src.read_text(encoding="utf-8-sig").strip()
            if not engine.CUE.search(text) or engine.SECRET.search(text):
                raise ValueError("Invalid subtitles")
            if f["ext"]==".srt":
                text = re.sub(r"(\d\d:\d\d:\d\d),(\d{3})",r"\1.\2",text)
            captions[f["stem"]] = text if text.startswith("WEBVTT") else "WEBVTT\n\n"+text
    rows = []
    for i,f in enumerate(files):
        if f["ext"] not in VIDEO:
            continue
        src = path/f"{i}.part"
        codec,audio,seconds,args = probe(src,f["ext"])
        webm = f["ext"]==".webm" and codec in ("vp8","vp9","av1") and audio in (None,"opus","vorbis")
        dest = path/(f"{i:03d}"+(".webm" if webm else ".mp4"))
        if not dest.exists():
            if webm or (f["ext"]==".mp4" and codec=="h264" and audio in (None,"aac")):
                os.link(src,dest)
            else:
                tmp = path/f"{i}.tmp.mp4"
                limit = shutil.disk_usage(path).free-RESERVE
                if limit < f["size"]:
                    raise ValueError("Video space")
                try:
                    vcodec = ["-c:v","copy"] if codec=="h264" else ["-c:v","libx264","-pix_fmt","yuv420p"]
                    subprocess.run(["ffmpeg","-nostdin","-y",*args,"-map","0:V:0","-map","0:a:0?",
                        *vcodec,"-threads","2","-c:a","aac","-movflags","+faststart","-fs",str(limit),str(tmp)],
                        timeout=7200,check=True,stderr=subprocess.DEVNULL)
                    if tmp.stat().st_size>=limit or probe(tmp,".mp4")[2]<seconds-1:
                        raise ValueError("Video space")
                    tmp.rename(dest)
                except (OSError,subprocess.SubprocessError) as exc:
                    raise ValueError("Invalid video") from exc
        text = captions.get(f["stem"])
        if not text and transcribe:
            text = engine._transcribe_media(dest,lang)
        track = dest.with_suffix(".vtt")
        if text and engine.CUE.search(text):
            tmp_track = track.with_suffix(".tmp.vtt")
            tmp_track.write_text(text+"\n",encoding="utf-8")
            os.replace(tmp_track,track)
        rows.append(dict(title=Path(f["name"]).stem,file=dest.name,seconds=seconds,
                         track=track.name if track.exists() else ""))
    return rows


def attach(root, key, rows, course):
    path = folder(root,key)
    dest = course/".recordings"
    dest.mkdir(mode=0o700)
    for row in rows:
        for name in (row["file"],row["track"]):
            if name:
                if not MEDIA.fullmatch(name) or (path/name).is_symlink():
                    raise ValueError("Invalid video")
                if name.endswith(".vtt"):
                    shutil.copyfile(path/name,dest/name)
                else:
                    os.link(path/name,dest/name)
    engine._write(rows,dest/"index.json")
