"""Multi-course discovery and isolated per-course progress storage for core/bot."""
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

COURSE_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,62}$")
LANGS = ("es", "en")


def _short_id(prefix, *parts):
    raw = json.dumps(parts, ensure_ascii=False, sort_keys=True).encode("utf-8")
    return f"{prefix}-{hashlib.sha256(raw).hexdigest()[:10]}"


def _read_json(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return None
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return None


def _normalize_pack_pills(chunks):
    pills = []
    for ch in chunks or []:
        if not isinstance(ch, dict):
            continue
        text = str(ch.get("text") or "").strip()
        title = str(ch.get("title") or "").strip()
        if not text:
            continue
        pid = _short_id("pp", ch.get("id") or title, text[:120])
        pills.append({"id": pid, "chapter": "", "title": title or "Review pill", "text": text[:400], "cmd": ""})
    return pills


def _normalize_pack_cards(cards, course_title):
    recall = []
    for card in cards or []:
        if not isinstance(card, dict):
            continue
        q = str(card.get("question") or card.get("q") or "").strip()
        a = str(card.get("answer") or card.get("a") or "").strip()
        if not q or not a:
            continue
        cid = _short_id("pk", card.get("source") or "", q[:120])
        recall.append({
            "id": cid,
            "q": q,
            "a": a,
            "topic": str(card.get("topic") or card.get("source") or course_title),
            "lesson": card.get("lesson"),
            "chapters": list(card.get("chapters") or []),
        })
    return recall


def _normalize_pack_exercises(exercises):
    items = []
    for ex in exercises or []:
        if not isinstance(ex, dict):
            continue
        title = str(ex.get("title") or "").strip()
        task = str(ex.get("task") or "").strip()
        answer = str(ex.get("answer") or "").strip()
        if not (title or task):
            continue
        eid = str(ex.get("id") or "").strip() or _short_id("ex", title, task[:120])
        items.append({"id": eid, "title": title or task[:48], "task": task or title, "answer": answer})
    return items


def _normalize_objectives(raw_obj, pack, title):
    if isinstance(raw_obj, dict) and isinstance(raw_obj.get("groups"), list):
        return raw_obj
    pack_objs = (pack or {}).get("objectives") if isinstance(pack, dict) else None
    if isinstance(pack_objs, list) and pack_objs:
        objs = []
        for idx, item in enumerate(pack_objs, 1):
            text = str(item.get("text") if isinstance(item, dict) else item).strip()
            if text:
                objs.append({"id": f"core.{idx}", "text": text})
        if objs:
            return {"groups": [{"id": "core", "title": title, "objectives": objs}]}
    return {"groups": []}


def _normalize_pills_data(raw_pills):
    if isinstance(raw_pills, dict):
        items = raw_pills.get("pills")
    elif isinstance(raw_pills, list):
        items = raw_pills
    else:
        return []
    return [
        p for p in (items or [])
        if isinstance(p, dict) and p.get("id") and p.get("text")
    ]


def load_course(course_dir, *, active_pack=None):
    """Load one course from courses/<id>/ using course-meta.json, pack.json and optional data/*.json."""
    cdir = Path(course_dir)
    if cdir.is_symlink() or not cdir.is_dir():
        return None
    cid = cdir.name
    if not COURSE_ID_RE.fullmatch(cid):
        return None

    meta = _read_json(cdir / "course-meta.json")
    meta = meta if isinstance(meta, dict) else {}
    pack = active_pack if active_pack is not None else _read_json(cdir / "pack.json")
    pack = pack if isinstance(pack, dict) else None

    data_dir = cdir / "data"
    has_data = data_dir.is_dir() and not data_dir.is_symlink()
    if pack and pack.get("status") not in (None, "published") and not has_data:
        return None

    def read_data(name):
        if not has_data:
            return None
        return _read_json(data_dir / f"{name}.json")

    raw_scenarios = read_data("scenarios")
    raw_phases = read_data("phases")
    raw_ex200 = read_data("ex200-objectives")
    raw_objs = read_data("objectives")
    raw_recall = read_data("recall")
    raw_map = read_data("map")
    raw_pills = read_data("pills")

    has_useful_data = any(
        x is not None for x in (raw_scenarios, raw_recall, raw_pills, raw_ex200, raw_objs)
    )
    if pack is None and not has_useful_data:
        return None

    title = str(meta.get("title") or (pack or {}).get("title") or cid)
    raw_lang = str(meta.get("lang") or (pack or {}).get("lang") or "en").lower()
    lang = raw_lang if raw_lang in LANGS else "en"
    exam_code = str(meta.get("examCode") or "")
    tracks = [str(t) for t in (meta.get("tracks") or []) if isinstance(t, str) and t]
    lab_provider = str(meta.get("labProvider") or (pack or {}).get("lab") or "theory")
    lab_profile = str(meta.get("labProfile") or (pack or {}).get("lab") or cid)

    scenarios = [
        s for s in (raw_scenarios if isinstance(raw_scenarios, list) else [])
        if isinstance(s, dict) and s.get("id") and s.get("title")
    ]
    exercises = _normalize_pack_exercises((pack or {}).get("exercises") if pack else [])

    if isinstance(raw_recall, list) and raw_recall:
        recall = [c for c in raw_recall if isinstance(c, dict) and c.get("id") and c.get("q")]
    else:
        recall = _normalize_pack_cards((pack or {}).get("cards") if pack else [], title)

    extra = cdir/".materials"
    # The active pack already includes reviewed batches, including any exclusions.
    if active_pack is None and extra.is_dir() and not extra.is_symlink():
        for path in sorted(extra.glob("batch-*.json")):
            batch = _read_json(path)
            if isinstance(batch,dict) and batch.get("status") == "published":
                recall.extend(_normalize_pack_cards(batch.get("cards"),title))
                exercises.extend(_normalize_pack_exercises(batch.get("exercises")))
        recall = list({c["id"]: c for c in recall}.values())
        exercises = list({e["id"]: e for e in exercises}.values())
    data_pills = _normalize_pills_data(raw_pills)
    data_pills_present = bool(data_pills)
    if data_pills_present:
        pills = data_pills
    else:
        pills = _normalize_pack_pills((pack or {}).get("chunks") if pack else [])

    phases = raw_phases if isinstance(raw_phases, dict) and isinstance(raw_phases.get("phases"), list) else None
    objectives = _normalize_objectives(raw_ex200 if raw_ex200 is not None else raw_objs, pack, title)
    course_map = raw_map if isinstance(raw_map, dict) else {}
    chapter_gated = bool(tracks and (scenarios or data_pills_present))

    return {
        "id": cid,
        "meta": meta,
        "title": title,
        "lang": lang,
        "exam_code": exam_code,
        "tracks": tracks,
        "lab_provider": lab_provider,
        "lab_profile": lab_profile,
        "pack": pack,
        "scenarios": scenarios,
        "exercises": exercises,
        "recall": recall,
        "pills": pills,
        "phases": phases,
        "objectives": objectives,
        "ex200-objectives": objectives,
        "map": course_map,
        "chapter_gated": chapter_gated,
    }


def load_courses(courses_dir):
    """Discover all valid courses inside courses_dir."""
    root = Path(courses_dir)
    if not root.is_dir() or root.is_symlink():
        return {}
    courses = {}
    for entry in sorted(root.iterdir()):
        course = load_course(entry)
        if course is not None:
            courses[course["id"]] = course
    return courses


def progress_path(progress_dir, cid):
    if not isinstance(cid, str) or not COURSE_ID_RE.fullmatch(cid):
        raise ValueError("Invalid course ID")
    return Path(progress_dir) / f"{cid}.json"


@contextlib.contextmanager
def progress_lock(progress_dir, cid):
    target = progress_path(progress_dir, cid)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = target.with_name(target.name + ".lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield target
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def load_progress(progress_dir, cid):
    """Read progress/<id>.json safely (never follows symlinks)."""
    if not progress_dir:
        return {}
    try:
        p = progress_path(progress_dir, cid)
    except ValueError:
        return {}
    data = _read_json(p)
    if not isinstance(data, dict):
        return {}
    state = data.get("state", data)
    return state if isinstance(state, dict) else {}


def save_progress(progress_dir, cid, state):
    """Atomically write progress/<id>.json with mode 0600 under flock."""
    with progress_lock(progress_dir, cid) as target:
        write_locked(target, state)


def write_locked(target, state):
    """Caller holds progress_lock across the full read-modify-write cycle."""
    fd, tmp_name = tempfile.mkstemp(prefix=".prog-", dir=target.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise
