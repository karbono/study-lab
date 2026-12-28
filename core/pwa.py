"""Authenticated installation assets and read-only, per-course offline extracts."""
from functools import lru_cache
import json
import os
import re
import struct
import zlib
from urllib.parse import urlencode

import catalog
import covers

MANIFEST = "/portable/manifest.webmanifest"
OFFLINE = "/api/offline"
ICONS = {f"/portable/icon-{size}.png": size for size in (192,512)}
PATHS = {MANIFEST,OFFLINE,*ICONS}
# Four-by-seven glyphs for the monogram, independent of system fonts.
GLYPHS = dict(zip("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", (
    "699f999","e99e99e","7888887","e99999e","f88e88f","f88e888",
    "788b997","999f999","f66666f","3111996","99aca99","888888f",
    "9ff9999","9ddbb99","6999996","e99e888","69999b7","e99ea99",
    "788611e","f666666","9999996","9999966","9999ff9","9966699",
    "9996666","f11248f","6999996","2622227","691248f","e11611e",
    "999f111","f88e11e","688e996","f112444","6996996","6997116"
)))


@lru_cache(maxsize=32)
def icon(size, color, label):
    def block(tag,data):
        return struct.pack(">I",len(data))+tag+data+struct.pack(">I",zlib.crc32(tag+data))
    bg = bytes.fromhex(color[1:])
    ink = b"\x09\x18\x24" if sum(x*y for x,y in zip(bg,(299,587,114)))>148000 else b"\xff"*3
    scale = size//16
    pixels = bytearray((b"\x00"+bg*size)*size)
    for n,letter in enumerate(label):
        start = (size-(len(label)*5-1)*scale)//2 + n*5*scale
        for line,bits in enumerate(GLYPHS[letter]):
            for col in range(4):
                if int(bits,16) & (8 >> col):
                    for dy in range(scale):
                        row = (size-7*scale)//2 + line*scale + dy
                        offset = row*(1+3*size)+1+3*(start+col*scale)
                        pixels[offset:offset+3*scale] = ink*scale
    header = struct.pack(">IIBBBBB",size,size,8,2,0,0,0)
    return b"\x89PNG\r\n\x1a\n"+block(b"IHDR",header)+block(b"IDAT",zlib.compress(pixels))+block(b"IEND",b"")


def _offline(ident,meta):
    pack = catalog.courses[ident]
    def data(name):
        folder = catalog.ROOT/ident/"data"
        path = folder/(name+".json")
        if folder.is_symlink() or path.is_symlink() or not path.is_file():
            return None
        try:
            return json.loads(path.read_text())
        except (ValueError,OSError):
            return None
    overview = catalog.respond({ident:pack},dict(course=ident,action="overview"))
    chunks = [{k:c.get(k) for k in ("id","text","title","source","seconds","url")} for c in pack["chunks"]]
    return dict(required=["report.js","grade.js","coach.js"],meta=meta,overview=overview,chunks=chunks,scenarios=data("scenarios") or [],
                sheets=(data("cheats") or {}).get("sheets",[]))


def _shortcut(ident):
    meta = catalog.metadata[ident]
    query = "?"+urlencode({"course":ident})
    return dict(name=meta["title"],short_name=(meta.get("appearance",{}).get("short") or meta["title"])[:20],
                url=("/index.html" if meta["native"] else "/portable/index.html")+query,
                icons=[dict(src="/portable/icon-192.png"+query,sizes="192x192",type="image/png")])


def serve(handler,ident):
    if not handler.authorized():
        return handler.deny()
    if ident is not None and ident not in catalog.metadata:
        return handler.send_error(404)
    meta = catalog.metadata.get(ident,{})
    native = bool(meta.get("native"))
    if handler.path == OFFLINE:
        if not ident or native:
            return handler.send_error(404)
        return handler.send_json(_offline(ident,dict(meta,cover=covers.load(catalog.shelf,ident) if catalog.shelf else None)))
    style = meta.get("appearance") or {}
    title = meta.get("title") or os.getenv("STUDY_NAME") or "Study Lab"
    color = style.get("color","")
    if not re.fullmatch("#[0-9a-fA-F]{6}",color):
        color = "#0d0e11"
    label = re.sub("[^A-Z0-9]","",(style.get("icon") or title).upper())[:2] or "SL"
    if handler.path in ICONS:
        payload = icon(ICONS[handler.path],color,label)
        mime = "image/png"
    else:
        suffix = "?"+urlencode({"course":ident}) if ident else ""
        start = ("/index.html" if native else "/portable/index.html")+suffix
        # The academy covers every course. Its id never changes, so installed copies keep working.
        manifest = dict(id=start,name=title,short_name=(style.get("short") or title)[:20],
                        start_url=start,scope="/portable/" if ident and not native else "/",display="standalone",
                        theme_color=color,background_color=color,
                        icons=[dict(src=path+suffix,sizes=f"{size}x{size}",type="image/png",
                                    purpose="any maskable") for path,size in ICONS.items()])
        if not ident:
            manifest["shortcuts"] = [_shortcut(x) for x in handler.recent()[:4]]
        payload = json.dumps(manifest).encode()
        mime = "application/manifest+json"
    handler.send_response(200)
    handler.send_header("Content-Type",mime)
    handler.send_header("Content-Length",str(len(payload)))
    handler.send_header("Cache-Control","private, no-store")
    handler.end_headers()
    if handler.command != "HEAD":
        handler.wfile.write(payload)
