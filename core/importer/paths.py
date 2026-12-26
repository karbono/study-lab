"""Curated IT learning paths and dynamic discovery of ready-made courses."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

_CORE = Path(__file__).resolve().parent.parent
for _p in (_CORE, _CORE / "ai", _CORE / "importer"):
    if str(_p) not in sys.path:
        sys.path.insert(0, str(_p))

import build  # noqa: E402
import discover  # noqa: E402
import engine  # noqa: E402
import library  # noqa: E402
import platforms  # noqa: E402
import software  # noqa: E402

DATA = Path(__file__).with_name("paths.json")
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
LANGS = ("es", "en")
MIN_PATHS = 45
MIN_OBJECTIVES = 8
MAX_OBJECTIVES = 14
REQUIRED_AREAS = frozenset({
    "systems",
    "networking",
    "security",
    "programming",
    "databases",
    "data-ai",
    "containers",
    "devops",
    "cloud",
    "monitoring",
    "storage",
    "virtualization",
    "web",
})
DYNAMIC_EXAMPLES = {
    "python-basics": "python",
    "sql-postgresql": "sql",
    "docker-compose": "containers",
    "monitoring-prometheus": "monitoring",
    "linux-storage": "storage",
    "kubernetes-admin": "kubernetes",
    "ansible-automation": "automation",
    "iac-opentofu": "automation",
    "aws-architect": "cloud",
    "linux-hardening": "security",
}


def load(file_path=None):
    """Read and parse the learning paths catalog JSON."""
    target = Path(file_path) if file_path else DATA
    data = json.loads(target.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("paths catalog must be a JSON object")
    return data


def _bilingual(value, label, errors, allow_list=False):
    if not isinstance(value, dict):
        errors.append(f"{label}: expected bilingual object")
        return
    for lang in LANGS:
        item = value.get(lang)
        if allow_list:
            if not isinstance(item, list) or not item:
                errors.append(f"{label}.{lang}: expected non-empty list")
        elif not isinstance(item, str) or not item.strip():
            errors.append(f"{label}.{lang}: expected non-empty string")


def _course_file(folder):
    if not folder.is_dir() or folder.is_symlink() or folder.name.startswith("."):
        return None
    if (folder / "proposal.json").exists():
        return None
    course = folder / "course.json"
    if not course.is_file() or course.is_symlink():
        return None
    return course


def _example_folders(data, examples_root):
    result = {}
    root = Path(examples_root) if examples_root else None
    for path in data.get("paths") or []:
        if not isinstance(path, dict):
            continue
        pid = path.get("id", "")
        raw = path.get("example")
        found = {}
        if isinstance(raw, dict):
            for lang in LANGS:
                folder = raw.get(lang)
                if isinstance(folder, str) and folder:
                    if root is None or _course_file(root / folder) is not None:
                        found[lang] = folder
        if not found and root is not None and pid in DYNAMIC_EXAMPLES:
            stem = DYNAMIC_EXAMPLES[pid]
            for lang in LANGS:
                folder = f"{stem}-{lang}"
                if _course_file(root / folder) is not None:
                    found[lang] = folder
        if found:
            result[pid] = found
    return result


def validate(data=None, examples_root=None, require_examples=False):
    """Validate schema, languages, IDs, queries, software and example links."""
    data = load() if data is None else data
    errors = []
    areas = data.get("areas")
    paths_list = data.get("paths")
    if not isinstance(areas, list) or not isinstance(paths_list, list):
        return ["areas and paths must be lists"]

    area_ids = set()
    for index, area in enumerate(areas):
        if not isinstance(area, dict):
            errors.append(f"areas[{index}]: expected object")
            continue
        aid = area.get("id", "")
        if not isinstance(aid, str) or not SLUG.match(aid):
            errors.append(f"areas[{index}]: invalid id {aid!r}")
        elif aid in area_ids:
            errors.append(f"areas[{index}]: duplicate id {aid!r}")
        aid = str(aid)
        area_ids.add(aid)
        if not isinstance(area.get("icon"), str) or not area["icon"].strip():
            errors.append(f"area {aid}: missing icon")
        _bilingual(area.get("title"), f"area {aid}.title", errors)

    missing_areas = sorted(REQUIRED_AREAS - area_ids)
    if missing_areas:
        errors.append(f"missing required areas: {', '.join(missing_areas)}")

    if len(paths_list) < MIN_PATHS:
        errors.append(f"expected at least {MIN_PATHS} paths, got {len(paths_list)}")

    seen = set()
    root = Path(examples_root) if examples_root else None
    for index, item in enumerate(paths_list):
        if not isinstance(item, dict):
            errors.append(f"paths[{index}]: expected object")
            continue
        pid = item.get("id", "")
        if not isinstance(pid, str) or not SLUG.match(pid):
            errors.append(f"paths[{index}]: invalid id {pid!r}")
        elif pid in seen:
            errors.append(f"paths[{index}]: duplicate id {pid!r}")
        seen.add(pid)
        label = pid or f"paths[{index}]"

        area = item.get("area")
        if area not in area_ids:
            errors.append(f"{label}: unknown area {area!r}")

        lab = item.get("lab")
        if lab not in library.PROVIDERS:
            errors.append(f"{label}: unknown lab provider {lab!r}")

        _bilingual(item.get("title"), f"{label}.title", errors)
        _bilingual(item.get("audience"), f"{label}.audience", errors)
        _bilingual(item.get("objectives"), f"{label}.objectives", errors, allow_list=True)
        _bilingual(item.get("queries"), f"{label}.queries", errors, allow_list=True)

        objs = item.get("objectives")
        if isinstance(objs, dict):
            counts = {}
            for lang in LANGS:
                entries = objs.get(lang)
                if not isinstance(entries, list):
                    continue
                counts[lang] = len(entries)
                if not (MIN_OBJECTIVES <= len(entries) <= MAX_OBJECTIVES):
                    errors.append(f"{label}.objectives.{lang}: expected {MIN_OBJECTIVES}-{MAX_OBJECTIVES} items, got {len(entries)}")
                lowered = set()
                for text in entries:
                    if not isinstance(text, str) or not text.strip():
                        errors.append(f"{label}.objectives.{lang}: empty objective")
                        continue
                    if engine.SECRET.search(text):
                        errors.append(f"{label}.objectives.{lang}: secret-like pattern")
                    key = text.strip().casefold()
                    if key in lowered:
                        errors.append(f"{label}.objectives.{lang}: duplicate objective {text!r}")
                    lowered.add(key)
            if len(counts) == len(LANGS) and len(set(counts.values())) != 1:
                errors.append(f"{label}.objectives: ES/EN count mismatch {counts}")

        queries = item.get("queries")
        if isinstance(queries, dict):
            for lang in LANGS:
                entries = queries.get(lang)
                if not isinstance(entries, list):
                    continue
                if not (2 <= len(entries) <= 4):
                    errors.append(f"{label}.queries.{lang}: expected 2-4 queries, got {len(entries)}")
                for query in entries:
                    if not isinstance(query, str) or not query.strip():
                        errors.append(f"{label}.queries.{lang}: empty query")
                        continue
                    if engine.SECRET.search(query):
                        errors.append(f"{label}.queries.{lang}: secret-like query")
                    try:
                        valid_words = bool(discover._words(query))
                    except ValueError:
                        valid_words = False
                    if not valid_words:
                        errors.append(f"{label}.queries.{lang}: rejected by discover._words: {query!r}")

        sw = item.get("software")
        if not isinstance(sw, list):
            errors.append(f"{label}.software: expected list")
        else:
            if len(sw) != len(set(sw)):
                errors.append(f"{label}.software: duplicate entries")
            unknown_sw = [x for x in sw if x not in software.SOFTWARE]
            if unknown_sw:
                errors.append(f"{label}.software: unknown software {unknown_sw}")
            else:
                try:
                    software.order({"software": sw})
                except Exception as err:
                    errors.append(f"{label}.software: invalid combination ({err})")

        plats = item.get("platforms")
        if not isinstance(plats, list):
            errors.append(f"{label}.platforms: expected list")
        else:
            if len(plats) != len(set(plats)):
                errors.append(f"{label}.platforms: duplicate entries")
            unknown_pl = [x for x in plats if x not in platforms.PLATFORMS]
            if unknown_pl:
                errors.append(f"{label}.platforms: unknown platforms {unknown_pl}")

        raw_example = item.get("example")
        if raw_example is not None:
            if not isinstance(raw_example, dict) or not raw_example:
                errors.append(f"{label}.example: expected non-empty object")
            else:
                for lang, folder_name in raw_example.items():
                    if lang not in LANGS:
                        errors.append(f"{label}.example: invalid lang {lang!r}")
                        continue
                    if not isinstance(folder_name, str) or not build.ID.match(folder_name):
                        errors.append(f"{label}.example.{lang}: invalid folder {folder_name!r}")
                        continue
                    if root is not None:
                        target = root / folder_name
                        if target.exists() or target.is_symlink():
                            if _course_file(target) is None:
                                errors.append(f"{label}.example.{lang}: invalid ready course {folder_name!r}")
                        elif require_examples:
                            errors.append(f"{label}.example.{lang}: missing ready course {folder_name!r}")

    return errors


def get(path_id, file_path=None):
    """Return one path entry by slug, or None if not found."""
    if not isinstance(path_id, str) or not SLUG.match(path_id):
        return None
    for item in load(file_path).get("paths") or []:
        if item.get("id") == path_id:
            return dict(item)
    return None


def software_for(path_id, file_path=None):
    """Return valid software IDs declared for a learning path."""
    item = get(path_id, file_path=file_path)
    if not item:
        return []
    return [sid for sid in item.get("software") or [] if sid in software.SOFTWARE]


def examples(examples_root, existing=(), file_path=None):
    """Discover ready-made courses inside examples_root (without proposal.json)."""
    root = Path(examples_root)
    if not root.is_dir():
        return []
    data = load(file_path)
    by_folder = {}
    resolved = _example_folders(data, root)
    for item in data.get("paths") or []:
        pid = item.get("id", "")
        for lang, folder in (resolved.get(pid) or {}).items():
            by_folder.setdefault(folder, []).append(item)

    existing_ids = set(existing or ())
    found = []
    for folder in sorted(root.iterdir(), key=lambda p: p.name):
        if not build.ID.match(folder.name):
            continue
        course_path = _course_file(folder)
        if course_path is None:
            continue
        try:
            course = json.loads(course_path.read_text(encoding="utf-8"))
        except (OSError, ValueError, RecursionError):
            continue
        if not isinstance(course, dict) or any(not isinstance(course.get(k) or [], list) for k in ("chapters", "objectives", "labs")):
            continue
        cid = course.get("id") or folder.name
        if not isinstance(cid, str) or not build.ID.match(cid):
            continue
        raw_chapters = [ch for ch in course.get("chapters") or [] if isinstance(ch, dict)]
        raw_objectives = [x.strip() for x in course.get("objectives") or [] if isinstance(x, str) and x.strip()]
        raw_labs = [lb for lb in course.get("labs") or [] if isinstance(lb, dict)]
        if not course.get("title") or not (raw_chapters or raw_objectives or raw_labs):
            continue
        chapter_titles = [str(ch.get("title") or "").strip() for ch in raw_chapters if str(ch.get("title") or "").strip()] or raw_objectives
        labs_count = len(raw_labs) + sum(len(ch["labs"]) for ch in raw_chapters if isinstance(ch.get("labs"), list))
        lang = course.get("lang") if course.get("lang") in LANGS else ("es" if folder.name.endswith("-es") else "en")
        matched_list = by_folder.get(folder.name) or []
        matched = matched_list[0] if matched_list else None
        merged_sw = list(dict.fromkeys(s for m in matched_list for s in m.get("software") or []))
        merged_pl = list(dict.fromkeys(p for m in matched_list for p in m.get("platforms") or []))
        found.append({
            "folder": folder.name,
            "id": cid,
            "title": str(course["title"]),
            "subtitle": str(course.get("subtitle") or ""),
            "lang": lang,
            "lab": course.get("lab") if course.get("lab") in library.PROVIDERS else (matched or {}).get("lab", "theory"),
            "chapters": len(raw_chapters) or len(raw_objectives),
            "chapter_titles": chapter_titles,
            "labs": labs_count,
            "objectives": len(raw_objectives),
            "installed": cid in existing_ids,
            "path": matched["id"] if matched else "",
            "software": merged_sw,
            "platforms": merged_pl,
        })
    return found


def catalogue(examples_root, existing=(), file_path=None):
    """Build the API payload for GET /api/import/paths."""
    data = load(file_path)
    root = Path(examples_root)
    resolved = _example_folders(data, root)
    ready = examples(root, existing=existing, file_path=file_path)
    ready_by_folder = {item["folder"]: item for item in ready}

    counts = {}
    out_paths = []
    for item in data.get("paths") or []:
        area = item["area"]
        counts[area] = counts.get(area, 0) + 1
        entry = {
            "id": item["id"],
            "area": area,
            "lab": item["lab"],
            "title": item["title"],
            "audience": item["audience"],
            "objectives": item["objectives"],
            "queries": item["queries"],
            "software": list(item.get("software") or []),
            "platforms": list(item.get("platforms") or []),
        }
        folders = {lang: folder for lang, folder in (resolved.get(item["id"]) or {}).items() if folder in ready_by_folder}
        if folders:
            entry["example"] = dict(folders)
            entry["example_installed"] = {
                lang: bool(ready_by_folder.get(folder, {}).get("installed"))
                for lang, folder in folders.items()
            }
        out_paths.append(entry)

    out_areas = []
    for area in data.get("areas") or []:
        out_areas.append({
            "id": area["id"],
            "icon": area["icon"],
            "title": area["title"],
            "count": counts.get(area["id"], 0),
        })

    sw_names = {
        key: item.get("name", key)
        for key, item in software.SOFTWARE.items()
    }
    pl_names = {
        key: item.get("name", key)
        for key, item in platforms.PLATFORMS.items()
    }
    return {
        "areas": out_areas,
        "paths": out_paths,
        "examples": ready,
        "software": sw_names,
        "platforms": pl_names,
    }
