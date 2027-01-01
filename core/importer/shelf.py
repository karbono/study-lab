"""Syllabus of one subject from the learner's library. The library is only read, and no model is used.

The catalogue lives under the progress folder and is rebuilt in the background when it is missing or the
text files changed. Gathered material is written in the writable free folder: inbox and the library may be
read-only. The client never chooses a path."""
import json
import logging
import os
import tempfile
from pathlib import Path
import re
import shutil
import threading
import time
import unicodedata

import corpus
import importer

_lock = threading.Lock()
_scan = threading.Lock()
_gather = threading.Lock()
_phase = "absent"
_sources = 0
_checked = 0.0
_CHECK_GAP = 20
_log = logging.getLogger("library")
_KEYS = {"topic", "lang", "spine", "use"}
_FORBIDDEN = {"path", "root", "folder", "dest", "library", "file"}


def reset():
    """Test hook. A scan that is already running is left to finish."""
    global _phase, _sources, _checked
    with _lock:
        _phase, _sources, _checked = "absent", 0, 0.0


def library_root():
    """The directory from STUDY_LIBRARY, or <base>/library. None when it is not there."""
    raw = os.getenv("STUDY_LIBRARY", "").strip()
    path = Path(raw) if raw else Path(os.getenv("STUDY_BASE") or Path(__file__).resolve().parents[2]) / "library"
    try:
        if not path.is_dir():
            return None
        found = path.resolve()
    except OSError:
        return None
    return found if found.is_dir() else None


def _set(phase, sources):
    global _phase, _sources
    with _lock:
        _phase, _sources = phase, max(0, int(sources))


def _catalog_path(progress):
    return Path(progress) / ".library" / "catalog.json"


def _outside_library(path):
    root = library_root()
    if root is None:
        return True
    path = Path(path).resolve()
    return path != root and root not in path.parents


def _read(progress):
    path = _catalog_path(progress)
    try:
        if not _outside_library(path) or path.is_symlink() or not path.is_file() or path.stat().st_size > 80_000_000:
            return None
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return None
    if not isinstance(data, dict) or not isinstance(data.get("items"), list):
        return None
    # A catalogue of another library (STUDY_LIBRARY changed) is not this one's.
    if data.get("roots") != [str(Path(library_root()).resolve())]:
        return None
    return data


def _save(progress, data):
    path = _catalog_path(progress)
    if not _outside_library(path):
        raise OSError("library")
    path.parent.mkdir(parents=True, mode=0o700, exist_ok=True)
    blob = json.dumps(data, ensure_ascii=False).encode()
    handle, temporary = tempfile.mkstemp(dir=path.parent, suffix=".part")
    try:
        with os.fdopen(handle, "wb") as out:
            out.write(blob)
        os.replace(temporary, path)
    finally:
        Path(temporary).unlink(missing_ok=True)


def refresh(progress):
    """Read the library if the saved catalogue is missing or out of date."""
    progress = Path(progress)
    root = library_root()
    if root is None:
        _set("absent", 0)
        return
    old = None
    try:
        signature = corpus.library_signature(root)
        old = _read(progress)
        if old and old.get("signature") == signature:
            _set("ready", len(old["items"]))
            return
        _set("reading", len(old["items"]) if old else 0)
        found = corpus.scan([root], old["items"] if old else (), say=lambda *_: None)
        found["signature"] = signature
        _save(progress, found)
        _set("ready", len(found["items"]))
    except Exception:
        _log.exception("library catalogue")
        _set("failed", len(old["items"]) if old else 0)
    finally:
        global _checked
        _checked = time.monotonic()


def ensure(progress):
    """Start one background refresh. An empty folder is ready at once and shows nothing."""
    root = library_root()
    if root is None:
        _set("absent", 0)
        return
    try:
        if not any(root.iterdir()):
            _set("ready", 0)
            return
    except OSError:
        _set("failed", 0)
        return
    if not _scan.acquire(blocking=False):
        return
    with _lock:
        phase, sources, checked = _phase, _sources, _checked
    # A page polls while a check is running. Once it has finished, the next poll must not start another.
    if phase in ("ready", "failed") and time.monotonic() - checked < _CHECK_GAP:
        _scan.release()
        return
    if phase not in ("ready", "failed"):
        _set("reading", sources)

    def run():
        try:
            refresh(progress)
        finally:
            _scan.release()

    threading.Thread(target=run, name="library", daemon=True).start()


def status(progress, wait=False):
    """What the page can show. No paths."""
    if wait:
        refresh(progress)
    else:
        ensure(progress)
    with _lock:
        phase, sources = _phase, _sources
    present = phase in ("reading", "failed") or (phase == "ready" and sources > 0)
    return {"present": present, "phase": phase, "sources": sources, "checking": _scan.locked()}


def _line(value, limit=200):
    return " ".join(str(value or "").split())[:limit]


def _public(found):
    sources = []
    for n, source in enumerate(found.get("sources") or []):
        kind = source.get("kind")
        lang = source.get("lang")
        sources.append({
            "n": n,
            "title": _line(source.get("title")),
            "kind": kind if kind in ("course", "book") else "course",
            "lang": lang if lang in ("es", "en", "?") else "",
            "minutes": int(source.get("minutes") or 0),
            "chapters": int(source.get("chapters") or 0),
            "spine": bool(source.get("spine")),
        })
    syllabus = []
    for unit in found.get("syllabus") or []:
        syllabus.append({
            "title": _line(unit.get("title")),
            "videos": [_line(v, 160) for v in (unit.get("videos") or [])[:30]],
            "labs": [_line(v, 160) for v in (unit.get("labs") or [])[:12]],
            "support": [{
                "source": _line(row.get("source"), 80),
                "title": _line(row.get("title")),
                "lang": row.get("lang") if row.get("lang") in ("es", "en", "?") else "",
            } for row in (unit.get("support") or [])[:4]],
        })
    return {
        "query": _line(found.get("query"), 200),
        "sources": sources,
        "syllabus": syllabus,
        "beyond": [{"source": _line(row.get("source"), 80), "title": _line(row.get("title"))}
                   for row in (found.get("beyond") or [])[:40]],
        "others": int(found.get("others") or 0),
        "silent": [_line(title) for title in (found.get("silent") or [])[:30]],
    }


def _topic(body):
    if not isinstance(body, dict) or set(body) - _KEYS or _FORBIDDEN & set(body):
        raise ValueError("Invalid search")
    topic = body.get("topic")
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 200 or re.search(r"[\x00-\x1f]", topic):
        raise ValueError("Invalid search")
    if topic.startswith(("/", "\\")) or "\\" in topic or ".." in topic:
        raise ValueError("Invalid search")
    spine = body.get("spine")
    if spine is not None and (not isinstance(spine, str) or not spine.strip() or len(spine) > 200 or re.search(r"[\x00-\x1f]", spine)):
        raise ValueError("Invalid search")
    lang = body.get("lang")
    if lang is not None and lang not in ("es", "en"):
        raise ValueError("Invalid search")
    if "use" in body and not isinstance(body.get("use"), bool):
        raise ValueError("Invalid search")
    return topic.strip(), lang, spine.strip() if isinstance(spine, str) else None


def _propose(progress, topic, lang, spine):
    if library_root() is None:  # a catalogue of a library that is gone offers nothing
        return 404, {"error": "Nothing on that subject"}
    data = _read(progress)
    if data is None:
        with _lock:
            phase = _phase
        if phase == "failed":
            return 503, {"error": "Library failed"}
        with _lock:
            sources = _sources
        if phase == "absent" or phase == "ready" and not sources:
            return 404, {"error": "Nothing on that subject"}
        if phase == "ready":  # it had sources and its file is gone: read again
            _set("reading", 0)
        ensure(progress)
        return 409, {"error": "Library reading"}
    try:
        found = corpus.topic(data, topic, lang, spine)
    except ValueError as error:
        if str(error).startswith("No encuentro"):
            return 400, {"error": "Unknown spine"}
        return 400, {"error": "Invalid search"}
    return 200, _public(found), found


def _folder_name(topic, taken):
    plain = unicodedata.normalize("NFKD", topic).encode("ascii", "ignore").decode().lower()
    slug = re.sub(r"[^a-z0-9]+", "-", plain).strip("-")[:40] or "tema"
    base = f"biblioteca-{slug}"
    name, n = base, 2
    while name in taken or not importer.FOLDER.fullmatch(name):
        name = f"{base}-{n}"[:120]
        n += 1
        if n > 500 or not importer.FOLDER.fullmatch(name):
            name = f"biblioteca-tema-{n}"
            if n > 500:
                break
    return name


def _writable_free(free):
    """Create the gathered folder when its parent already exists. Never inside the library."""
    if free is None:
        return None
    place = Path(free)
    try:
        if place.is_symlink() or place.parent.is_symlink() or not place.parent.is_dir():
            return None
        if place.exists() and not place.is_dir():
            return None
        if not _outside_library(place):
            return None
        if not place.is_dir():
            place.mkdir(mode=0o700)
        if not place.is_dir() or place.is_symlink():
            return None
        return place.resolve()
    except OSError:
        return None


def _use(progress, free, topic, lang, spine, busy, reserved):
    if busy():
        return 409, {"error": "Import in progress"}
    if not _gather.acquire(blocking=False):
        return 409, {"error": "Import in progress"}
    target = None
    try:
        status, public, *extra = _propose(progress, topic, lang, spine)
        if status != 200:
            return status, public
        found = extra[0]
        if not public["sources"]:
            return 404, {"error": "Nothing on that subject"}
        free = _writable_free(free)
        if free is None:
            return 503, {"error": "Could not save"}
        try:
            taken = set(reserved) | {entry.name for entry in free.iterdir()}
        except OSError:
            return 503, {"error": "Could not save"}
        name = _folder_name(topic, taken)
        place = free / name
        if place.parent != free:
            return 503, {"error": "Could not save"}
        # Only a folder made here is ever removed: if another process took the name, this fails first.
        place.mkdir()
        target = place
        if not corpus.gather(found, target):
            shutil.rmtree(target, ignore_errors=True)
            return 404, {"error": "Nothing on that subject"}
        return 200, {
            "folder": name,
            "title": topic[:160],
            "sources": len(public["sources"]),
            "chapters": len(public["syllabus"]),
        }
    except (ValueError, OSError):
        if target is not None:
            shutil.rmtree(target, ignore_errors=True)
        return 503, {"error": "Could not save"}
    finally:
        _gather.release()


def act(progress, free, body, busy, reserved=()):
    """POST /api/import/library. One gather at a time, and never while an import is running."""
    try:
        topic, lang, spine = _topic(body)
    except ValueError:
        return 400, {"error": "Invalid search"}
    if body.get("use") is True:
        return _use(progress, free, topic, lang, spine, busy, reserved)
    status, *rest = _propose(progress, topic, lang, spine)
    return status, rest[0]
