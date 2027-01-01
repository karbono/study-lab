"""Use the owner's local Udemy export. Never persist signed URLs or request streams."""
import http.client
import json
from pathlib import Path
import re
import shutil
from urllib.parse import urljoin, urlsplit

import pages
import material_io

_EXPORT_LIMIT = 35_000_000
_FILE_LIMIT = 4 * 1024**3
_TOTAL_LIMIT = 64 * 1024**3
_RESERVE = 256 * 1024**2
_SUFFIXES = {".mp4", ".webm", ".mov", ".mkv", ".pdf", ".epub", ".txt", ".md",
             ".srt", ".vtt", ".pptx", ".docx", ".mp3", ".m4a", ".m4b"}
_COURSE = re.compile(r"https://(?:www\.)?udemy\.com/course/([a-zA-Z0-9_-]{1,250})(?:/learn/lecture/\d+/?(?:#\w+)?|/?)")


def _courses(folder):
    if folder.is_symlink() or not folder.is_dir():
        return
    paths = (p for p in folder.glob("*.json") if not p.is_symlink() and p.is_file())
    for path in sorted(paths, key=lambda p: p.stat().st_mtime_ns, reverse=True):
        try:
            if path.stat().st_size > _EXPORT_LIMIT:
                continue
            with path.open("rb") as stream:
                raw = stream.read(_EXPORT_LIMIT + 1)
            if len(raw) > _EXPORT_LIMIT:
                continue
            data = json.loads(raw)
        except (ValueError, RecursionError, OSError):
            continue
        if not isinstance(data, dict) or not isinstance(data.get("courses"), list):
            continue
        for course in data["courses"]:
            if not isinstance(course, dict) or not isinstance(course.get("info"), dict):
                continue
            url = course["info"].get("url")
            if not isinstance(url, str) or not isinstance(course.get("items"), list):
                continue
            match = _COURSE.fullmatch("https://www.udemy.com" + url if url.startswith("/") else url)
            if match:
                yield match[1], course["items"]


def _cdn(url):
    if not isinstance(url, str) or len(url) > 16384 or re.search(r"[\\\s\x00-\x1f\x7f]", url):
        raise ValueError("Invalid asset URL")
    part = urlsplit(url)
    if (part.scheme != "https" or not part.path.startswith("/") or part.fragment
            or not re.fullmatch(r"(?:[a-zA-Z0-9-]+\.)*udemycdn\.com(?::443)?", part.netloc)):
        raise ValueError("Invalid asset host")
    return part


def _quality(entry):
    match = re.match(r"[0-9]{1,5}", str(entry.get("label")))
    return int(match[0]) if match else 0


def resources(items):
    for index, item in enumerate(items, 1):
        if not isinstance(item, dict):
            continue
        attachments = item.get("supplementary_assets")
        assets = [item.get("asset")] + (attachments if isinstance(attachments, list) else [])
        for number, asset in enumerate(assets):
            if (not isinstance(asset, dict) or asset.get("media_license_token") or asset.get("is_drm")
                    or asset.get("is_downloadable") is False or asset.get("external_url")):
                continue
            groups = asset.get("download_urls")
            if not isinstance(groups, dict):
                continue
            entries = (e for group in groups.values() if isinstance(group, list)
                       for e in group if isinstance(e, dict) and e.get("file"))
            best = max(entries, key=_quality, default=None)
            if not best:
                continue
            try:
                part = _cdn(best["file"])
            except ValueError:
                continue
            suffix = Path(str(asset.get("filename") or part.path)).suffix.lower()
            if asset.get("asset_type") == "Video" and not suffix:
                suffix = ".mp4"
            if suffix in _SUFFIXES:
                yield f"{index:04d}-{number:02d}{suffix}", best["file"]


def available(folder):
    try:
        return any(next(resources(items), None) for _, items in _courses(folder))
    except OSError:
        return False


def _fetch(url, dest, limit, active):
    for _ in range(4):
        if not active():
            raise ValueError("Cancelled")
        part = _cdn(url)
        conn = pages._Pinned(part.hostname, 443, timeout=30)
        try:
            conn.request("GET", part.path + ("?" + part.query if part.query else ""))
            response = conn.getresponse()
            if response.status in (301, 302, 303, 307, 308) and (to := response.getheader("Location")):
                url = urljoin(url, to)
                continue
            kind = (response.getheader("Content-Type") or "").lower()
            if response.status != 200 or kind.startswith(("text/html", "application/json")):
                raise ValueError("Unavailable download")
            limit = min(limit, _FILE_LIMIT, shutil.disk_usage(dest.parent).free - _RESERVE)
            length = response.getheader("Content-Length")
            if length is not None and not 0 < int(length) <= limit:
                raise ValueError("Invalid size")
            total = 0
            with dest.open("xb") as stream:
                while data := response.read(512 * 1024):
                    total += len(data)
                    if not active() or total > limit:
                        raise ValueError("Download too large")
                    material_io.write_chunk(stream,data)
            if not total or (length is not None and total != int(length)):
                raise ValueError("Incomplete download")
            return total
        finally:
            conn.close()
    raise ValueError("Too many redirects")


def valid_course(url):
    return isinstance(url,str) and _COURSE.fullmatch(url) is not None


def transfer(items, out, active=lambda: True):
    total = 0
    try:
        for index, (name, source) in enumerate(resources(items)):
            if index >= 4096 or not active():
                raise ValueError()
            total += _fetch(source, out / name, _TOTAL_LIMIT - total, active)
    except (OSError, ValueError, http.client.HTTPException):
        raise ValueError("Udemy download failed") from None
    if not total:
        raise ValueError("No downloadable resources")


def download(url, out, folder):
    if valid_course(url):
        for slug, items in _courses(folder):
            if slug == _COURSE.fullmatch(url)[1] and next(resources(items),None):
                return transfer(items,out)
    raise ValueError("No downloadable resources for this course")
