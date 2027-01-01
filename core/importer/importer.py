"""Bridge between core/ai (engine/build) and published courses/<id>/.

inbox(root)            -> list of importable folder names in the inbox
draft(root, body)      -> reviewable pack (course + meta + id), nothing written
publish(pack, courses) -> atomically creates courses/<id>/ (never overwrites)
"""
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import sys
import tempfile

_AI = Path(__file__).resolve().parent.parent / "ai"
for _path in (_AI, _AI.parent):
    if str(_path) not in sys.path:
        sys.path.insert(0, str(_path))

import build  # noqa: E402
import engine  # noqa: E402
import paths  # noqa: E402
import survey  # noqa: E402
import synthesis  # noqa: E402

ID = build.ID
LANG = build.LANG
FOLDER = re.compile(r"[\w][\w .,()&+-]{0,127}")
CTRL = re.compile(r"[\x00-\x1f\x7f]")
BODY_KEYS = {"labProviders", "folder", "id", "title", "lang", "lab", "ai", "transcribe", "videos", "objectives", "path",
             "topic", "omit", "keep", "updating"}
CHUNK_KEYS = ("id", "title", "text", "source", "seconds", "url")
DATA = ("lessons", "cards", "objectives", "exercises", "chunks")
MAX_TITLE = 160


def _root(root):
    root = Path(root)
    if root.is_symlink() or not root.is_dir():
        raise ValueError("Invalid inbox")
    return root.resolve(strict=True)


def inbox(root: Path) -> list[str]:
    root = _root(root)
    names = []
    for entry in sorted(root.iterdir(), key=lambda p: p.name):
        if (entry.name.startswith(".") or entry.is_symlink() or not entry.is_dir()
                or not FOLDER.fullmatch(entry.name) or engine.SECRET.search(entry.name)):
            continue
        names.append(entry.name)
    return names


def _text(value, name, limit=MAX_TITLE):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or CTRL.search(value):
        raise ValueError("Invalid " + name)
    if engine.SECRET.search(value):
        raise ValueError("Sensitive " + name)
    return value.strip()


def _id(value):
    if not isinstance(value, str) or not ID.fullmatch(value):
        raise ValueError("Invalid id")
    return value


def _providers(data):
    """The first choice is the legacy scalar. Only theory excludes other choices."""
    if "labProviders" not in data:
        return [data.get("lab", "theory")]
    from library import PROVIDERS
    values = data["labProviders"]
    if (not isinstance(values, list) or not 1 <= len(values) <= len(PROVIDERS)
            or any(v not in PROVIDERS for v in values) or len(set(values)) != len(values)
            or ("theory" in values and len(values) > 1)
            or data.get("lab", values[0]) != values[0]):
        raise ValueError("Invalid lab providers")
    return values.copy()


def _meta(course_id, title, lang, lab, path_id=""):
    meta = {"id": course_id, "title": title, "lang": lang, "examCode": "",
            "tracks": [course_id], "videoLabel": "", "labProvider": lab}
    if path_id:
        meta["path"] = path_id
    return meta


def draft(root: Path, body: dict, known: str = "") -> dict:
    if not isinstance(body, dict) or set(body) - BODY_KEYS:
        raise ValueError("Invalid body")
    folder = body.get("folder")
    if not isinstance(folder, str) or folder not in inbox(root):
        raise ValueError("Invalid folder")
    base = _root(root)
    path = base / folder
    if path.is_symlink() or path.resolve(strict=True).parent != base:
        raise ValueError("Invalid folder")
    course_id = _id(body.get("id"))
    lang = body.get("lang")
    if lang is not None and lang not in LANG:
        raise ValueError("Invalid lang")
    providers = _providers(body)
    lab = providers[0]
    if not isinstance(lab, str) or not ID.fullmatch(lab):
        raise ValueError("Invalid lab")
    flags = {k: body.get(k, k == "videos") for k in ("ai", "transcribe", "videos")}
    if not all(isinstance(v, bool) for v in flags.values()):
        raise ValueError("Invalid flags")
    title = body.get("title")
    title = _text(title, "title") if title not in (None, "") else None
    raw_objectives = body.get("objectives")
    objectives = None
    if raw_objectives is not None:
        if not isinstance(raw_objectives, list) or len(raw_objectives) > 40:
            raise ValueError("Invalid objectives")
        seen_obj = set()
        objectives = []
        for item in raw_objectives:
            obj_text = _text(item, "objective", 200)
            key = obj_text.casefold()
            if key not in seen_obj:
                seen_obj.add(key)
                objectives.append(obj_text)
        if not objectives:
            raise ValueError("Invalid objectives")
    path_id = body.get("path", "")
    if path_id not in ("", None):
        if not isinstance(path_id, str) or paths.get(path_id) is None:
            raise ValueError("Invalid path")
    else:
        path_id = ""
    topic = body.get("topic") or ""
    if not isinstance(topic, str) or len(topic) > 200 or CTRL.search(topic):
        raise ValueError("Invalid topic")
    if topic and engine.SECRET.search(topic):
        raise ValueError("Sensitive topic")
    updating = body.get("updating", False)
    if type(updating) is not bool:
        raise ValueError("Invalid updating")

    def names(key):
        value = body.get(key) or []
        if not isinstance(value, list) or len(value) > 400:
            raise ValueError("Invalid " + key)
        cleaned = []
        for item in value:
            if not isinstance(item, str):
                raise ValueError("Invalid " + key)
            cleaned.append(_text(item, key, 400))
        return tuple(dict.fromkeys(cleaned))

    # Without a topic, the title the learner typed may say what this is about. The folder name does not.
    course = build.draft(path, lang, **flags, objectives=objectives, topic=topic.strip(), titled=title or "", known=known,
                         omit=names("omit"), keep=names("keep"), updating=updating, path_id=path_id)
    course["title"] = title or _text(str(course.get("title") or folder)[:MAX_TITLE], "title")
    course["lab"] = lab
    if len(providers) > 1:
        course["labProviders"] = providers
    if path_id:
        course["path"] = path_id
    pack = dict(course, id=course_id, meta=_meta(course_id, course["title"], course["lang"], lab, path_id))
    clean = _clean_pack(pack)
    # Only for the report. Publishing cleans the pack again and leaves it out.
    clean["owners"] = course["owners"]
    clean["review_urls"] = course.get("review_urls",{})
    clean["inventory"] = survey.inventory(path, course["skipped"], course["chunks"])
    return clean


def _clean_pack(pack):
    """Whitelist and type-check a pack coming back from the client."""
    if not isinstance(pack, dict):
        raise ValueError("Invalid pack")
    course_id = _id(pack.get("id"))
    title = _text(pack.get("title"), "title")
    lang = pack.get("lang")
    providers = _providers(pack)
    lab = providers[0]
    if lang not in LANG or not isinstance(lab, str) or not ID.fullmatch(lab):
        raise ValueError("Invalid lang or lab")
    meta = pack.get("meta")
    if not isinstance(meta, dict) or meta.get("id") != course_id:
        raise ValueError("Invalid meta")
    scope = None
    if pack.get("scope") is not None:
        scope = synthesis.clean_scope(pack["scope"])
    chunks = pack.get("chunks")
    # An empty draft is only honest when every source was left out on purpose.
    excluded = bool(scope and scope.get("items") and not any(item.get("included") for item in scope["items"]))
    if not isinstance(chunks, list) or (not chunks and not excluded):
        raise ValueError("Invalid or empty draft")
    clean_chunks = []
    for c in chunks:
        if (not isinstance(c, dict) or not all(isinstance(c.get(k), str) for k in ("id", "title", "text"))
                or not isinstance(c.get("source", ""), str) or not isinstance(c.get("url", ""), str)
                or not (c.get("seconds") is None or type(c.get("seconds")) is int)):
            raise ValueError("Invalid chunk")
        clean_chunks.append({k: c.get(k) for k in CHUNK_KEYS})

    def strs(obj, keys):
        return isinstance(obj, dict) and all(isinstance(obj.get(k), str) for k in keys)

    lessons, cards = pack.get("lessons", []), pack.get("cards", [])
    if not isinstance(lessons, list) or not all(
            strs(x, ("title", "summary")) and isinstance(x.get("sources"), list)
            and all(isinstance(s, str) for s in x["sources"])
            and isinstance(x.get("module", ""), str) for x in lessons):
        raise ValueError("Invalid lessons")
    if not isinstance(cards, list) or not all(strs(x, ("question", "answer", "source")) for x in cards):
        raise ValueError("Invalid cards")
    objectives = pack.get("objectives", [])
    if not isinstance(objectives, list) or not all(isinstance(x, str) for x in objectives):
        raise ValueError("Invalid objectives")
    exercises = pack.get("exercises", [])
    if not isinstance(exercises, list) or not all(strs(x, ("title", "task", "answer")) for x in exercises):
        raise ValueError("Invalid exercises")
    refs = {c["id"] for c in clean_chunks}
    if any("source" in x and (not isinstance(x["source"],str) or x["source"] not in refs) for x in exercises):
        raise ValueError("Invalid exercise source")
    for row in cards+exercises:
        ideas,alt = row.get("ideas",[]),row.get("alt",[])
        def phrases(group):
            return isinstance(group,list) and all(isinstance(v,str) and v.strip() for v in group)
        if not phrases(alt) or not isinstance(ideas,list) or not all(phrases(g) and g for g in ideas):
            raise ValueError("Invalid answer variants")
    warnings = pack.get("warnings", [])
    if not isinstance(warnings, list) or not all(isinstance(x, str) for x in warnings):
        raise ValueError("Invalid warnings")
    path_id = pack.get("path") or meta.get("path") or ""
    if path_id not in ("", None):
        if not isinstance(path_id, str) or paths.get(path_id) is None:
            raise ValueError("Invalid path")
    else:
        path_id = ""
    clean = {
        "id": course_id, "title": title, "lang": lang, "lab": lab, "status": "draft",
        "chunks": clean_chunks,
        "lessons": [{k: x[k] for k in ("title", "summary", "sources", "module") if k in x} for x in lessons],
        "cards": [{k: x[k] for k in ("question", "answer", "source", "kind", "alt", "ideas") if k in x and (k!="kind" or isinstance(x[k],str))} for x in cards],
        "objectives": list(objectives),
        "exercises": [{k: x[k] for k in ("title", "task", "answer", "kind", "alt", "ideas", "source") if k in x and (k!="kind" or isinstance(x[k],str))}
                      for x in exercises],
        "warnings": list(warnings),
        "meta": _meta(course_id, title, lang, lab, path_id),
    }
    if len(providers) > 1:
        clean["labProviders"] = providers
        clean["meta"]["labProviders"] = providers.copy()
    if path_id:
        clean["path"] = path_id
    if scope is not None:
        clean["scope"] = scope
    if pack.get("synthesis") is not None:
        clean["synthesis"] = synthesis.validate(pack["synthesis"], {c["id"]: c["text"] for c in clean_chunks})

    if engine.SECRET.search(json.dumps(clean, ensure_ascii=False)):
        raise ValueError("Check sensitive content before preview")
    model = pack.get("embedding_model")
    if model and model == os.getenv("STUDY_EMBED_MODEL"):
        for src, dst in zip(chunks, clean_chunks):
            # References stay in lexical search, outside the embedding model.
            if src.get("url") and "vector" not in src:
                continue
            vector = src.get("vector")
            if not isinstance(vector, list) or not 1 <= len(vector) <= 32768 or not all(
                    type(v) in (float, int) for v in vector):
                raise ValueError("Invalid embedding")
            dst["vector"] = engine._unit(vector)
        clean["embedding_model"] = model
    return clean


def preview(pack):
    """Keep the index private to pack.json."""
    return dict({k: v for k, v in pack.items() if k != "synthesis"},
                chunks=[{k: c[k] for k in CHUNK_KEYS} for c in pack["chunks"]])


def _dump(data, path):
    with open(path, "x", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, allow_nan=False, indent=2)
        f.flush()
        os.fsync(f.fileno())


def publish(pack: dict, courses: Path, *, attach=None) -> None:
    clean = _clean_pack(pack)
    if engine.SECRET.search(json.dumps(clean["meta"], ensure_ascii=False)):
        raise ValueError("Check sensitive content in meta")
    if "synthesis" in clean:
        units, _ = synthesis.synthesize(clean["synthesis"], clean["lang"])
        # catalog.change("review"|"proposal") settles these first: choose, accept a gap or approve.
        if synthesis.blockers(units):
            raise ValueError("Review pending")
        clean["synthesis"] = synthesis.freeze(clean["synthesis"], units)
    courses = Path(courses)
    if courses.is_symlink():
        raise ValueError("Invalid courses dir")
    courses.mkdir(parents=True, exist_ok=True)
    courses = courses.resolve(strict=True)
    target = courses / clean["id"]
    with open(courses / ".publish.lock", "a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if os.path.lexists(target):
            raise FileExistsError("Course already exists")
        tmp = Path(tempfile.mkdtemp(prefix=".publish-" + clean["id"] + "-", dir=courses))
        try:
            # engine.publish re-runs SECRET/URL/source checks and writes pack.json.
            published = engine.publish(clean, tmp / "pack.json")
            _dump(clean["meta"], tmp / "course-meta.json")
            (tmp / "data").mkdir()
            published = preview(published)
            for key in DATA:
                _dump(published.get(key, []), tmp / "data" / (key + ".json"))
            _dump([], tmp / "data/scenarios.json")
            _dump({"sheets": []}, tmp / "data/cheats.json")
            recall = [dict(id=f"{clean['id']}-{n}", q=c["question"], a=c["answer"], topic=c["source"])
                      for n, c in enumerate(published["cards"], 1)]
            _dump(recall, tmp / "data/recall.json")
            _dump(published["exercises"], tmp / "data/drills.json")
            os.chmod(tmp, 0o700)
            if os.path.lexists(target):
                raise FileExistsError("Course already exists")
            if attach:
                attach(tmp)
            os.rename(tmp, target)
        except BaseException:
            shutil.rmtree(tmp, ignore_errors=True)
            raise
