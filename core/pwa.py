"""Authenticated installation assets and read-only, per-course offline extracts."""
from pathlib import Path
import json
import os
import re
from urllib.parse import urlencode

import catalog
import covers

MANIFEST = "/portable/manifest.webmanifest"
OFFLINE = "/api/offline"
ICONS = {f"/portable/icon-{size}.png": size for size in (192,512)}
PATHS = {MANIFEST,OFFLINE,*ICONS}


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
        color = "#10151e"
    if handler.path in ICONS:
        size = ICONS[handler.path]
        # A course with its own app keeps its icon; everything else is Study Lab.
        payload = (Path(__file__).parent/"web"/("" if native else "portable")/f"icon-{size}.png").read_bytes()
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
