"""Text transcripts of video courses and the order of their chapters."""
from collections import Counter
import re

_MARK = re.compile(r"^\[(?:(\d{1,2}):)?(\d{1,3}):([0-5]\d)\]\s*(.*)$")
_NAMED = re.compile(r"(?i)[ _.-]+transcript(?:ion|o)?$|[ _.-]+transcripci[oó]n$")
_KIND = re.compile(r"(?i)^(chapter|lesson|module|section|cap[ií]tulo|lecci[oó]n|m[oó]dulo|secci[oó]n)\s*(\d{1,3})(?![.\d])\s*[-–—:._|]*\s*")
_NUMBERED = re.compile(r"^(\d{1,3})\s*[-–_.)]+\s*(.*)$")
_FICHA = re.compile(r"(?im)^(t[ií]tulo|autor|editorial|a[ñn]o|isbn|idioma|formato(?:/s)?|sinopsis|url de portada|duraci[oó]n)\s*:")


def cues(text, sure=False):
    """[(seconds, words)] when the text is a transcript with a time mark on its lines, else [].

    sure: the file name already says it is a transcript, so a one-minute welcome counts too."""
    rows, other = [], 0
    for line in text.lstrip("﻿").splitlines():
        line = line.strip()
        if not line:
            continue
        found = _MARK.match(line)
        if found:
            hour, minute, second, words = found.groups()
            # A speaker change is written as a leading dash, which is not a list.
            words = re.sub(r"^(?:[-–—]|>>)\s*", "", words)
            if words:
                rows.append((int(hour or 0)*3600 + int(minute)*60 + int(second), words))
        else:
            other += 1
            if rows:
                # A line that went on without its own mark is still part of what was said.
                rows[-1] = (rows[-1][0], rows[-1][1]+" "+line)
    # Somebody's notes that quote a few moments of a video are not a transcript.
    return rows if len(rows) >= (1 if sure else 5) and other <= len(rows)//4 else []


def passages(rows):
    """[(seconds, paragraph)] of about half a minute, closing at the end of a sentence when there is one near."""
    out, paragraph, start = [], "", 0
    for second, words in rows:
        spent, size = second-start, len(paragraph)+len(words)
        ended = paragraph.endswith((".", "?", "!", "…"))
        if paragraph and (spent >= 60 or size > 1000 or ended and spent >= 30):
            out.append((start, paragraph))
            paragraph = ""
        if not paragraph:
            start = second
        paragraph = (paragraph+" "+words).strip()
    if paragraph:
        out.append((start, paragraph))
    return out


def title(stem):
    return _NAMED.sub("", stem).strip() or stem


def named(stem):
    """The file says it is what was spoken."""
    return bool(_NAMED.search(stem))


def ficha(text):
    """The card of a book or course: title, publisher, ISBN. It describes the material, it is not part of it."""
    fields = {m[1].lower() for m in _FICHA.finditer(text[:4000])}
    return len(fields) >= 4 and "sinopsis" in fields and bool(fields & {"título", "titulo"})


# About 900 characters are a minute of talk.
LONG, ENOUGH, MOST = 24_000, 9_000, 20_000
_OPENING = re.compile(r"(?i)\b(introducti?on|introducci[oó]n|overview|welcome|bienvenida|summary|resumen|conclusion|learning objectives|objetivos|what.s next|recap)\b")

_HANDS = re.compile(r"(?i)\b(lab|laboratorio|exercise|ejercicio|solution|soluci[oó]n)\b")


def blocks(videos):
    """[[(file, title, size)]] of a long chapter: consecutive recordings that make a sitting of ten to twenty minutes."""
    out, block, size = [], [], 0
    for video in videos:
        if block and (size >= ENOUGH or size+video[2] > MOST and size >= ENOUGH//3):
            out.append(block)
            block, size = [], 0
        block.append(video)
        size += video[2]
    if block:
        # A goodbye of two minutes is not a unit of its own.
        if out and size < ENOUGH//3:
            out[-1] += block
        else:
            out.append(block)
    return out


def passing(chapter, size):
    return size < 1200 or bool(_OPENING.search(chapter))


def heading(block):
    """The recording that says most, leaving out welcomes and summaries."""
    told = [v for v in block if not _OPENING.search(v[1])] or block
    # Nor a lab: the unit is called after what it explains.
    told = [v for v in told if not _HANDS.search(v[1])] or told
    return max(told, key=lambda v: v[2])[1]


def _natural(text):
    return [(int(x), "") if x.isdecimal() else (0, x) for x in re.split(r"(\d+)", text.lower()) if x]


def _plain(name):
    # A folder cannot hold ":" and may be cut short.
    return re.sub(r"\W|_", "", name.lower())[:60]


def listed(structure, folders):
    """{folder: number} taken from the ids of the videos in course_structure.json, which follow the course.

    Its chapters are written in alphabetical order, so their position there says nothing."""
    if not isinstance(structure, dict):
        return {}
    spans = []
    for name, part in structure.items():
        videos = part.get("Videos") if isinstance(part, dict) else None
        videos = videos if isinstance(videos, list) else None
        ids = [str(v.get("url") or "").rstrip("/").rsplit("/", 1)[-1] for v in videos or () if isinstance(v, dict)]
        keys = [_natural(i) for i in ids if re.search(r"\d", i)]
        if not keys or len(keys) != len(ids):
            return {}
        spans.append((min(keys), max(keys), _plain(name)))
    spans.sort()
    # Ids that jump from one chapter to another are not an order.
    if any(a[1] >= b[0] for a, b in zip(spans, spans[1:])):
        return {}
    place = {name: n for n, (_, _, name) in enumerate(spans)}
    out = {}
    for folder in folders:
        numbered = _NUMBERED.match(folder)
        name = _plain(numbered[2] if numbered else folder)
        if name not in place:
            return {}
        out[folder] = place[name]
    return out


def chapters(folders):
    """{folder: (number, name)} for the folders that say which chapter or lesson they are, when most of them do.

    The downloader numbers folders by the alphabetical order of their names, where chapter 10 comes before chapter 2."""
    found = {}
    for folder in folders:
        numbered = _NUMBERED.match(folder)
        inner = numbered[2] if numbered else folder
        if kind := _KIND.match(inner):
            found[folder] = (kind[1].lower(), int(kind[2]), inner[kind.end():].strip(" -–—:|") or inner)
    kinds = Counter(k for k, _, _ in found.values())
    if not kinds:
        return {}
    main, count = kinds.most_common(1)[0]
    out = {f: (n, name) for f, (k, n, name) in found.items() if k == main}
    numbers = [n for n, _ in out.values()]
    return out if 2*count >= len(folders) and len(set(numbers)) == len(numbers) else {}


def ranks(folders, structure=None):
    """{folder: sortable place in the course}. The video ids first, then the chapter numbers, then the folder number."""
    folders = list(folders)
    if known := listed(structure, folders):
        return {f: (n,) for f, n in known.items()}
    numbered = {f: int(m[1]) if (m := _NUMBERED.match(f)) else 0 for f in folders}
    told = chapters(folders)
    if not told:
        return {f: (n,) for f, n in numbered.items()}
    out = {f: (1, n) for f, (n, _) in told.items()}
    first = min(numbered[f] for f in told)
    for folder in folders:
        if folder not in out:
            # Without a chapter number: what the downloader put before every chapter opens the course, the rest closes it.
            out[folder] = (0 if numbered[folder] < first else 2, numbered[folder])
    return out
