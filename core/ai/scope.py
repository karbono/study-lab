"""Whether a source belongs to the course the learner asked for.

No model and no network. A source is on topic, related (Prometheus with
Grafana, Docker with Kubernetes, SQL with PostgreSQL) or clearly something
else. Nothing doubtful is decided here: it waits in "pending" until the learner
says yes or no, and the course cannot be published before that. The original
file is never deleted.
"""
import json
import math
import re
import unicodedata
from collections import Counter, namedtuple
from functools import lru_cache
from pathlib import Path
import sys

_CORE = Path(__file__).resolve().parents[1]
if str(_CORE) not in sys.path:
    sys.path.append(str(_CORE))

import platforms  # noqa: E402
import software  # noqa: E402

_PATHS = _CORE / "importer" / "paths.json"
_WORD = re.compile(r"[a-z0-9]{3,}")
_HEAD = re.compile(r"(?m)^#{1,3}[ \t]+(.+?)[ \t]*$")
# Function words and the words every course uses to talk about itself.
# A domain word (prometheus, docker, sql, linux) is not one of these.
STOP = frozenset("""
el la los las una uno unos unas del al con por para que sus son como mas pero
esta este esto esa ese eso muy tambien entre sobre desde hasta cuando donde
cual cada todo toda todos todas otro otra otros otras puede pueden hacer hace
tiene tienen hay porque pues sin bajo tras durante quien hacia segun mismo
misma bien mal solo nos fue eran era sido ser estar estan les the and for with
that this from are was were you your not but can has have had its into about
what when where which who how why all any some more than then them they their
there here just also only other over under after before because while each
such these those been being will would could should may might must shall does
did via per our his her she him using used use one two new see way make made
capitulo chapter ejercicio ejercicios exercise exercises ejemplo ejemplos
example examples introduccion introduction resumen summary curso course
objetivo objetivos objective objectives nota notas notes leccion lesson
lessons pregunta preguntas question questions respuesta answer practica
practice tema topic parte part guia guide tutorial basico basic basics
conceptos concept concepts explica explain explanation siguiente next anterior
previous general overview
""".split())
_TITLE_STOP = STOP | frozenset(
    "apuntes manual libro book doc docs documentacion documentation archivo archivos file files material pdf txt md slides diapositivas".split()
)
_SHORT_STOP = frozenset(
    "de en el la al un no si lo se su mi me tu te es os as in on of to by at or an is be do it if so up we he my us".split()
)
_LEAD_NUM = re.compile(r"^(?:\d{1,3}[\s._)-]+)+")
MAX_FILES = 400
# "Linux" does not name SR Linux, nor "cloud" Google Cloud.
PLAIN = frozenset("active check cloud database directory google linux microsoft point server storage".split())
SKIP_PLATFORM = frozenset({"network"})
_Hit = namedtuple("Hit", "path area score tools name")


def _fold(text):
    text = unicodedata.normalize("NFD", str(text or "")).casefold()
    return "".join(c for c in text if not unicodedata.combining(c))


def tokens(text):
    """Distinctive words. Accents and one-letter words do not count."""
    return [w for w in _WORD.findall(_fold(text)) if w not in STOP]


def _bag(text):
    return frozenset(tokens(text))


@lru_cache(maxsize=1)
def world():
    """Paths, software and platforms. Install order is not a topic relation."""
    data = json.loads(_PATHS.read_text(encoding="utf-8"))
    tools = []
    for sid, item in software.SOFTWARE.items():
        try:
            pattern = re.compile(item.get("words") or sid, re.I)
        except re.error:
            pattern = re.compile(re.escape(sid), re.I)
        tools.append((sid, item.get("name") or sid, item.get("group") or "", pattern))
    plats = []
    for pid, item in platforms.PLATFORMS.items():
        if pid in SKIP_PLATFORM:
            continue
        name = item.get("name") or ""
        # "PAN-OS" must not match the word "pan" in a recipe.
        name_words = frozenset(w for w in _bag(name) if len(w) >= 5)
        plats.append((pid, name, item.get("group") or "", name_words))
    raw_paths = []
    counted = Counter()
    for item in data.get("paths") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        blob = " ".join([
            item["id"].replace("-", " "),
            item.get("area") or "",
            " ".join((item.get("title") or {}).values()) if isinstance(item.get("title"), dict) else "",
            " ".join(x for lang in (item.get("objectives") or {}).values() for x in lang) if isinstance(item.get("objectives"), dict) else "",
            " ".join(x for lang in (item.get("queries") or {}).values() for x in lang) if isinstance(item.get("queries"), dict) else "",
            " ".join((item.get("audience") or {}).values()) if isinstance(item.get("audience"), dict) else "",
        ])
        terms = _bag(blob)
        sw = frozenset(item.get("software") or [])
        pl = frozenset(p for p in (item.get("platforms") or []) if p not in SKIP_PLATFORM)
        raw_paths.append({
            "id": item["id"], "area": item.get("area") or "",
            "title": (item.get("title") or {}).get("es") or (item.get("title") or {}).get("en") or item["id"],
            "terms": terms, "software": sw, "platforms": pl,
        })
        counted.update(terms)
    many = len(raw_paths) or 1
    common = {w for w, n in counted.items() if n > 8 or n / many > 0.25}
    always = {sid for sid, *_ in tools} | {pid for pid, *_ in plats}
    paths = []
    for row in raw_paths:
        row["terms"] = frozenset(w for w in row["terms"] if w not in common or w in always)
        paths.append(row)
    by_id = {p["id"]: p for p in paths}
    listed = {}
    for row in paths:
        for sid in row["software"]:
            listed.setdefault(sid, set()).add(row["id"])
        for pid in row["platforms"]:
            listed.setdefault(pid, set()).add(row["id"])
    return tuple(tools), tuple(plats), tuple(paths), by_id, listed


def _window(text):
    text = str(text or "")
    if len(text) <= 8000:
        return text
    return text[:5000] + "\n" + text[-2000:]


@lru_cache(maxsize=512)
def _hits_cached(window):
    """Catalogue entries this text is clearly about. Score 2, or one rare term, is enough."""
    tools, plats, paths, by_id, listed = world()
    folded = _fold(window)
    words = _bag(window)
    if not words and not folded:
        return []
    found_sw = [row for row in tools if row[3].search(folded)]
    compact = folded.replace("-", "")
    found_pl = [row for row in plats if row[0] in words or (len(row[0]) >= 4 and row[0] in compact)
                or row[3] & words - PLAIN or len(row[3]) > 1 and row[3] <= words]
    score = Counter()
    used = {}
    for sid, name, group, _pat in found_sw:
        homes = listed.get(sid) or set()
        if not homes:
            key = "software:" + sid
            score[key] += 3
            used.setdefault(key, set()).add(name)
            continue
        for pid in homes:
            score[pid] += 3
            used.setdefault(pid, set()).add(name)
    for pid, name, group, _bag_ in found_pl:
        homes = listed.get(pid) or set()
        label = name or pid
        if not homes:
            key = "platform:" + pid
            score[key] += 3
            used.setdefault(key, set()).add(label)
            continue
        for home in homes:
            score[home] += 3
            used.setdefault(home, set()).add(label)
    rare = set()
    for row in paths:
        overlap = words & row["terms"]
        if overlap:
            score[row["id"]] += len(overlap)
            # A word that belongs to one path is enough on its own (sysctl, promql).
            if any(sum(1 for other in paths if w in other["terms"]) <= 2 and len(w) >= 5 for w in overlap):
                rare.add(row["id"])
    hits = []
    for pid, value in score.items():
        if value < 2 and pid not in rare:
            continue
        row = by_id.get(pid)
        if row:
            hits.append(_Hit(pid, row["area"], value, frozenset(used.get(pid, ())), row["title"]))
        else:
            area = pid.split(":", 1)[0]
            if area == "software":
                area = next((g for sid, _n, g, _p in tools if "software:" + sid == pid), "")
            elif area == "platform":
                area = next((g for i, _n, g, _b in plats if "platform:" + i == pid), "")
            label = next(iter(used.get(pid, ())), pid)
            hits.append(_Hit(pid, area, value, frozenset(used.get(pid, ())), label))
    hits.sort(key=lambda h: (-h.score, h.path))
    return tuple(hits)


def _hits(text):
    return list(_hits_cached(_window(text)))


def _top(hits):
    """Only the strongest catalogue hits. A passing word must not make two topics related."""
    if not hits:
        return []
    best = hits[0].score
    return [h for h in hits if h.score == best]


def _related(a, b):
    a, b = _top(a), _top(b)
    if not a or not b:
        return False
    if {h.path for h in a} & {h.path for h in b}:
        return True
    if {h.area for h in a if h.area} & {h.area for h in b if h.area}:
        return True
    return False


def _label(source_hits, topic_hits):
    topic_tools = {n for h in topic_hits for n in h.tools}
    for hit in source_hits:
        for name in sorted(hit.tools):
            if name not in topic_tools:
                return name
    if source_hits:
        return source_hits[0].name
    return ""


# Measured on real books, manuals and courses and on the sample courses (tests/test_scope.py):
# a chapter and its own course are around 0.27, two unrelated subjects around 0.02.
SAME = 0.08     # from here on, two texts speak of the same thing
APART = 0.03    # below this they share nothing but common words
WORDS = 14      # different words a file needs before leaving it out can be suggested
PART = 25       # and a page or a section before it is questioned at all
FEW = 12        # fewer than this say nothing
TOP = 400
_EXAMPLES = _CORE.parent / "examples"


@lru_cache(maxsize=1)
def _common():
    """How many unrelated subjects use each word. A word of all of them says nothing about any."""
    subjects = {}
    if _EXAMPLES.is_dir():
        for note in sorted(_EXAMPLES.glob("*/notes/*.md")):
            subjects.setdefault(note.parts[-3].split("-")[0], set()).update(tokens(note.read_text(encoding="utf-8", errors="replace")))
    if len(subjects) < 5:
        subjects = {row["id"]: row["terms"] for row in world()[2]}
    return Counter(w for words in subjects.values() for w in words), len(subjects)


def _weight(word):
    seen, many = _common()
    return max(0.0, math.log((many + 1) / (seen[word] + 0.5)))


def _vector(text):
    counted = Counter(tokens(text))
    # Counter keeps the order of the text, and so does the sort when two words weigh the same.
    rows = sorted(((w, (1 + math.log(n)) * _weight(w)) for w, n in counted.items()), key=lambda x: -x[1])[:TOP]
    size = math.sqrt(sum(x * x for _w, x in rows)) or 1.0
    return {w: x / size for w, x in rows if x > 0}


def _alike(a, b):
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


def _sample(text, limit=200000):
    """Beginning, middle and end of something long, so a library stays fast."""
    if len(text) <= limit:
        return text
    size = limit // 20
    step = (len(text) - size) // 19
    return "\n".join(text[n * step:n * step + size] for n in range(20))


def _about(vector, text, many=3):
    """The words that tell what a text is about, as they were written."""
    out = []
    for word in vector:
        if len(word) < 4 or word.isdigit():
            continue
        found = next((m for m in re.finditer(r"[^\W\d_]{4,}", text[:60000]) if _fold(m[0]) == word), None)
        if found and not any(_near(word, _fold(x)) for x in out):
            out.append(found[0].lower())
        if len(out) == many:
            break
    return out


def _sentence(lang, kind, topic="", label=""):
    es = lang != "en"
    topic = (topic or ("este tema" if es else "this topic")).strip()
    topic = topic[:80]
    if kind == "in":
        return "Encaja con el tema." if es else "It fits the topic."
    if kind == "related":
        return (f"Relacionado: entra como {label}." if es else f"Related: included as {label}.")
    if kind == "out":
        about = (f" Habla de {label}." if es else f" It is about {label}.") if label else ""
        return (f"No parece de {topic}." if es else f"This does not seem to be about {topic}.") + about
    if kind == "ask":
        if label and topic:
            return f"Habla sobre todo de {label}." if es else f"It is mostly about {label}."
        return "No está claro que sea del mismo tema." if es else "It is not clear that this is the same topic."
    if kind == "same":
        return "Habla de lo mismo que el resto." if es else "It speaks of the same things as the rest."
    if kind == "free":
        return "No has escrito un tema con el que compararlo." if es else "There is no written topic to compare it with."
    if kind == "keep":
        return "Lo pediste en el curso." if es else "You asked to keep it in the course."
    if kind == "omit":
        return "Lo dejaste fuera." if es else "You left it out."
    return "Hay poco texto para saberlo." if es else "There is too little text to tell."


def _item(name, verdict, why, included, label=""):
    return {"file": name[:400], "verdict": verdict, "why": why[:300], "as": (label or "")[:80], "included": included}


def _asked(topic):
    """Words the learner used, including a short name such as SQL or pan."""
    return _bag(topic)


def _topic_hits(topic):
    """Paths named by the question, including a short title such as SQL."""
    hits = _hits(topic)
    if hits:
        return hits
    words = _bag(topic)
    extra = []
    for row in world()[2]:
        share = words & row["terms"]
        if share:
            extra.append(_Hit(row["id"], row["area"], len(share), frozenset(), row["title"]))
    extra.sort(key=lambda h: (-h.score, h.path))
    return extra[:4]


def _blocks(text):
    """Headings of a long note. Fewer than three and the file stays whole."""
    found = list(_HEAD.finditer(text))
    if len(found) < 3:
        return []
    rows = []
    for n, match in enumerate(found):
        end = found[n + 1].start() if n + 1 < len(found) else len(text)
        title = match.group(1).strip()
        body = text[match.end():end]
        if title:
            rows.append((title[:160], body))
    return rows


def _head(title):
    return str(title or "").split("›")[-1].strip()


def file_of(source):
    """The file of a source, without the chapter the reader added: «book.epub#ch2». A name such as «C# guide.md» stays."""
    return re.sub(r"(\.\w{1,8})#[^/]*$", r"\1", str(source))


def sources_of(course, whole=False):
    """What the learner brought, as they see it: each folder or loose file is one source.

    `whole`: the chosen folder is a numbered course, so its folders are lessons and not sources.
    """
    found, order = {}, []
    for _name, file, records in course.get("origins") or []:
        base = file_of(file)
        top, slash, rest = base.partition("/")
        key = ("/" if whole else top + "/") if slash else base
        if key not in found:
            order.append(key)
            found[key] = {}
        found[key].setdefault((base if whole else rest) if slash else "", []).extend(
            (_head(r[0]) or str(r[0]), str(r[1])) for r in records or [] if len(r) > 1)
    out = []
    for key in order:
        files = {f: "\n".join(t + "\n" + b for t, b in recs) for f, recs in found[key].items()}
        share = max(400, 400000 // len(files))
        row = {"name": key, "text": "\n".join(_sample(t, share) for t in files.values()), "blocks": [], "files": []}
        if key.endswith("/"):
            # The lessons of a numbered course are not questioned one by one.
            row["files"] = [] if whole or course.get("numbered", {}).get(key) else list(files.items())
        else:
            row["blocks"] = found[key][""]
        out.append(row)
    return out


def _near(a, b):
    return a == b or len(a) > 5 and len(b) > 5 and a[:6] == b[:6]


def _and(words, lang):
    return ", ".join(words[:-1]) + (" y " if lang != "en" else " and ") + words[-1] if len(words) > 1 else "".join(words)


def _names(name):
    """What a file name says, without its folders' numbering or its extension."""
    return re.sub(r"\.[A-Za-z0-9]{1,5}$", "", name.replace("/", " ").replace("_", " "))


def _own_name(path):
    base = str(path or "").rstrip("/").rsplit("/", 1)[-1]
    base = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", base)
    base = _LEAD_NUM.sub("", base)
    return base.replace("_", " ").replace("-", " ").strip()


def _doc_title(row):
    head = _HEAD.search(str(row.get("text") or "")[:2000])
    if head:
        return head.group(1).strip()
    blocks = row.get("blocks") or []
    return str(blocks[0][0]).strip() if blocks and blocks[0] else ""


def _candidate_in_label(candidate, label):
    if not candidate or not label:
        return False
    label_folded = _fold(label)
    label_words = _asked(label)
    words = [w for w in _WORD.findall(_fold(candidate)) if w not in _TITLE_STOP]
    if words:
        return all(any(w == lw or _near(w, lw) for lw in label_words) for w in words)
    stem = re.sub(r"[^a-z0-9#]+", " ", _fold(candidate)).strip()
    if len(stem) == 2 and not stem.isdigit() and stem not in _SHORT_STOP and " " not in stem:
        return bool(re.search(r"(?<![a-z0-9])" + re.escape(stem) + r"(?![a-z0-9])", label_folded))
    return False


def _named_in_course(row, label):
    return bool(label) and (
        _candidate_in_label(_own_name(row["name"]), label)
        or _candidate_in_label(_doc_title(row), label)
    )


def _part_in_course(key, label):
    if not label:
        return False
    part = key.split("#", 1)[1] if "#" in key else _own_name(key)
    return _candidate_in_label(part, label)


def judge(files, topic="", *, hint="", known="", loose=False, path_id="", omit=(), keep=(), updating=False, lang="es", ai=False):
    """Classify each source. `ai` is accepted and never required: it does not change a verdict.

    `hint` are more words about the topic that are not its name. `loose` means nobody said
    what the course is about: "My notes" is a title and says nothing about its material.
    `known` is the text of the course that grows with this material.
    """
    by_id = world()[3]
    lang = "en" if lang == "en" else "es"
    topic = label = " ".join(str(topic or "").split())[:200]
    if path_id and path_id in by_id:
        topic = (topic + " " + by_id[path_id]["title"]).strip()
        label = label or topic
    if hint:
        topic = (topic + " " + " ".join(str(hint).split())).strip()[:2000]
    omit, keep = set(omit or ()), set(keep or ())
    rows = []
    for raw in list(files)[:MAX_FILES]:
        if isinstance(raw, dict):
            name, text, blocks, inner = str(raw.get("name") or ""), str(raw.get("text") or ""), raw.get("blocks"), raw.get("files") or []
        else:
            name, text, blocks, inner = str(raw[0]), str(raw[1]), None, []
        text = _sample(text)
        blocks = _blocks(text) if blocks is None else blocks
        vector = _vector(text)
        rows.append(dict(name=name[:400], text=text, vector=vector, many=len(_bag(text[:20000])),
                         strong=_bag(_names(name)) | set(list(vector)[:40]) | (_bag(text) if len(text) < 1500 else set()),
                         # Long texts name every tool sooner or later. What they are about is in their name and their main words.
                         hits=_hits(text if len(text) < 1500 else _names(name) + " " + " ".join(list(vector)[:40])),
                         blocks=[(str(a)[:160], str(b)[:50000]) for a, b in list(blocks)[:60]], files=inner))
    asked = _asked(label) or _asked(topic)
    # "Servers with Python": Python decides. Common words only count when there is nothing better.
    asked = {w for w in asked if _weight(w) >= 1} or asked
    if loose and not any(asked & r["strong"] or _named_in_course(r, label) for r in rows):
        topic = label = ""
        asked = set()
    topic_hits = _topic_hits(label) or _topic_hits(topic) if topic else []

    def item(name, kind, verdict, included=True, about="", as_=""):
        return _item(name, verdict, _sentence(lang, kind, label, about or as_), included, as_)

    out, open_ = {}, []
    for r in rows:
        name = r["name"]
        if name in keep:
            out[name] = item(name, "keep", "in")
        elif name in omit:
            out[name] = item(name, "omit", "out", False)
        elif asked & r["strong"] or _named_in_course(r, label):
            out[name] = item(name, "in", "in")
        elif topic_hits and r["hits"] and r["many"] >= 5 and _related(topic_hits, r["hits"]):
            out[name] = item(name, "related", "related", as_=_label(r["hits"], topic_hits) or label)
        elif r["many"] < FEW:
            out[name] = item(name, "unknown", "unknown")
        else:
            open_.append(r)
    sure = [r for r in rows if out.get(r["name"], {}).get("verdict") in ("in", "related")]
    if known:
        sure.append(dict(name="", text=_sample(known), vector=_vector(_sample(known)), strong=_bag(known)))
    others = lambda r: [x for x in rows if x is not r and x["name"] not in omit]
    # What is already known to belong decides about the rest. A second look, because the first may have widened it.
    for turn in (1, 2):
        base = _vector("\n".join(_sample(r["text"], 60000) for r in sure)) if sure else {}
        for r in list(open_):
            near = _alike(r["vector"], base) if sure else 0
            if not topic and not sure and len(rows) > 1:
                near = SAME * (_alike(r["vector"], _vector("\n".join(_sample(x["text"], 60000) for x in others(r)))) >= APART
                               or r["many"] < WORDS or any(_related(r["hits"], x["hits"]) for x in others(r)))
            elif not topic:
                near = SAME
            # The name of a book says what it is, whatever words it shares.
            named = [h for h in _hits(_names(r["name"])) if h.tools] if topic else []
            told = set().union(*(x["strong"] for x in sure)) if sure else set()
            if named and (not _related(topic_hits, named) if topic_hits else not any(_bag(t) & told for h in named for t in h.tools)):
                near = min(near, SAME / 2)
            r["near"] = near
            if near >= SAME:
                out[r["name"]] = item(r["name"], "same" if topic else "free", "in" if topic else "unknown")
                open_.remove(r)
                if topic:
                    sure.append(r)
    for r in open_:
        # A whole book is known by its name. Three loose words of it would only confuse.
        about = _and(_about(r["vector"], r["text"]), lang) if len(r["text"]) < 20000 else ""
        if sure and topic and r["near"] < APART and r["many"] >= WORDS and not (r["hits"] and (topic_hits or any(x.get("hits") for x in sure))):
            out[r["name"]] = item(r["name"], "out", "out", False, about)
        else:
            out[r["name"]] = _item(r["name"], "ask", _sentence(lang, "ask", label or "-", about), True)
    items = []
    for r in rows:
        mine = out[r["name"]]
        items.append(mine)
        if mine["verdict"] not in ("in", "related", "unknown") or r["name"] in keep:
            continue
        # A page of a folder, or a section of a long note, that shares nothing with what is around it.
        # Several sections called the same cannot be told apart later: those stay.
        same = Counter(_fold(t) for t, _b in r["blocks"])
        parts = [(r["name"] + f, t) for f, t in r["files"]] or [(r["name"] + "#" + t, t + "\n" + b) for t, b in r["blocks"] if t and same[_fold(t)] == 1]
        odd, base = [], None
        for key, text in parts if len(parts) >= 3 else ():
            if key in keep:
                items.append(item(key, "keep", "in"))
            elif key in omit:
                items.append(item(key, "omit", "out", False))
            elif len(_bag(text[:20000])) >= PART:
                vector = _vector(_sample(text, 60000))
                part = key.split("#", 1)[1] if "#" in key else key.rsplit("/", 1)[-1]  # the file or its folder say nothing of one section
                if (asked & (_bag(_names(part)) | set(list(vector)[:40]))
                        or _part_in_course(key, label)
                        or (topic_hits and _related(topic_hits, _hits(_names(part) + " " + text[:4000])))
                        or _alike(vector, _vector(_sample("\n".join(t for k, t in parts if k != key)))) >= APART):
                    continue
                if base is None:
                    base = _vector("\n".join(_sample(x["text"], 60000) for x in sure if x is not r))
                if _alike(vector, base) < APART:
                    about = _and(_about(vector, text), lang)
                    odd.append(item(key, "out", "out", False, about) if label else _item(key, "ask", _sentence(lang, "ask", "-", about), True))
        # When most of it is odd, it is a mixed folder and not one with intruders.
        items += odd if len(odd) <= max(1, len(parts) // 4) else []
    files_ = [i for i in items if i["file"] in out]
    missing = bool(topic and asked and not known) and not any(i["verdict"] in ("in", "related") and i["file"] not in keep for i in files_)
    waiting = [i["file"] for i in items if i["verdict"] in ("ask", "out") and i["file"] not in omit]
    split = sum(i["verdict"] == "ask" for i in files_) >= (1 if sure else 2)
    present = set().union(*(r["vector"].keys() | r["strong"] for r in sure)) if sure else set()
    absent = [w for w in dict.fromkeys(re.findall(r"\w{4,}", label)) if tokens(w) and not any(_near(tokens(w)[0], x) for x in present)][:3]
    es = lang == "es"
    if missing:
        contrast = "El tema no está en el material. Puedo buscarlo." if es else "The topic is not in the material. I can look for it."
    elif absent and not loose:
        contrast = ("Falta en el material: " if es else "Missing from the material: ") + ", ".join(absent) + "."
    else:
        contrast = ("El material cubre el tema." if es else "The material covers the topic.") if topic else ""
    return {
        "topic": label[:200], "missing": missing, "mismatch": missing and bool(rows), "split": bool(split),
        "omit": sorted(omit), "keep": sorted(keep), "items": items, "pending": waiting,
        "contrast": contrast[:400], "offer": "search" if missing else "", "ai": "optional" if ai else "",
    }


def remember(report):
    """The decision that must survive the next import. Left-out files stay left out."""
    return {
        "topic": report.get("topic") or "",
        "missing": bool(report.get("missing")),
        "mismatch": bool(report.get("mismatch")),
        "split": bool(report.get("split")),
        "omit": list(report.get("omit") or [])[:500],
        "keep": list(report.get("keep") or [])[:500],
        "items": list(report.get("items") or [])[:500],
        "pending": list(report.get("pending") or [])[:500],
        "contrast": report.get("contrast") or "",
        "offer": report.get("offer") or "",
        "ai": report.get("ai") or "",
    }


def excluded_source(file, names):
    """Match the same whole-file and numbered-folder choices for text and shortcuts."""
    base = file_of(file)
    group = next((g for g in (base.partition("/")[0] + "/", "/") if "/" in base and g in names), None)
    return group or (base if base in names else file if file in names else None)


def _parts(course, names):
    """(name in `names` or None, file, record) for every record of the draft."""
    for _name, file, records in course.get("origins") or []:
        base = file_of(file)
        heads = {_fold(n[len(base) + 1:]): n for n in names if n.startswith(base + "#")}
        whole = excluded_source(file, names)
        for rec in records or []:
            yield whole or heads.get(_fold(_head(rec[0] if rec else ""))), rec


def _ids(rec):
    return set(rec[3]) if len(rec) > 3 and isinstance(rec[3], list) else set()


def owners(course, names):
    """{name: excerpts that only it brings}, so an answer can be applied later without reading the files again."""
    found, shared = {n: set() for n in names}, set()
    for name, rec in _parts(course, set(names)):
        (found[name] if name else shared).update(_ids(rec))
    return {n: sorted(ids - shared) for n, ids in found.items()}


def strip(pack, gone, *, published=False):
    """Take some excerpts out of a draft, with everything that was made from them."""
    gone = set(gone)
    if not gone:
        return pack
    # Removing the last teaching excerpt must not leave a publishable course of links.
    left = [c for c in pack.get("chunks") or [] if c.get("id") not in gone]
    if not published and left and all(c.get("url") for c in left):
        gone.update(c["id"] for c in left)
        left = []
    pack["chunks"] = left
    away, lessons = set(), []
    for lesson in pack.get("lessons") or []:
        left = [i for i in lesson.get("sources") or [] if i not in gone]
        if left:
            lessons.append(dict(lesson, sources=left))
        else:
            away.add(lesson.get("title"))
    pack["lessons"] = lessons
    away -= {x.get("title") for x in lessons}
    pack["cards"] = [c for c in pack.get("cards") or [] if c.get("source") not in gone]
    if "objectives" in pack:
        pack["objectives"] = [o for o in pack["objectives"] if o not in away]
    if "exercises" in pack:
        # Older exercises lack a source reference. Check their command against the remaining text.
        text = "\n".join(c.get("text") or "" for c in pack["chunks"])
        titles = {x.get("title") for x in lessons}
        def keep(x):
            if x.get("source"):
                return x["source"] not in gone
            return x.get("title") in titles or (x.get("title") not in away and
                    (x.get("kind") != "command" or (x.get("answer") or "") in text))
        pack["exercises"] = [x for x in pack["exercises"] if keep(x)]
    return pack


def apply(course, report):
    """Drop what the learner left out. What is only suspicious stays in the draft, waiting. The folder stays as it was."""
    omit = set(report.get("omit") or [])
    if not omit:
        return course
    dropped, kept = set(), set()
    for name, rec in _parts(course, omit):
        (dropped if name else kept).update(_ids(rec))
    origins = []
    for name, file, records in course.get("origins") or []:
        left = [rec for owner, rec in _parts({"origins": [(name, file, records)]}, omit) if not owner]
        if left:
            origins.append((name, file, left))
    course["origins"] = origins
    return strip(course, dropped - kept)


def answer(scope, keep, omit):
    """The stored decision once the learner has said yes or no to some of what was waiting."""
    waiting = scope.get("pending") or []
    if not isinstance(keep, list) or not isinstance(omit, list) or not {*keep, *omit} <= set(waiting) or set(keep) & set(omit):
        raise ValueError("Invalid answer")
    # The reason quoted words of the text. They are not kept once there is an answer.
    items = [dict(i, included=True, why="") if i["file"] in keep else dict(i, included=False, why="") if i["file"] in omit else i
             for i in scope.get("items") or []]
    left = [n for n in waiting if n not in keep and n not in omit]
    return dict(scope, items=items, pending=left, split=bool(scope.get("split")) and bool(left),
                keep=list(dict.fromkeys([*(scope.get("keep") or []), *keep])),
                omit=list(dict.fromkeys([*(scope.get("omit") or []), *omit])))
