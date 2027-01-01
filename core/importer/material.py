"""Map of the material of a course, before creating it: what each unit would teach, what backs it and which links add to it.

python3 core/importer/material.py FOLDER --out DIR [--lang es|en] [--link URL ...] [--no-links]

FOLDER holds courses with their transcripts, books and a links.txt, as for "Create course". It is only read.
The units are the ones the application would make: the same engine builds both."""
import argparse
from collections import Counter
import json
import math
from pathlib import Path
import sys

_CORE = Path(__file__).resolve().parents[1]
for _path in (_CORE, _CORE/"ai", _CORE/"importer"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))

import build
import engine
import pages
import quality
import synthesis
import webpage

TALK_CHARS, READ_CHARS = 900, 1100   # a minute of each
THIN = 2000                          # under this a unit has next to nothing to study
BACKS = 0.12                         # a book section talks about the same as the unit
ADD, DOUBT = 0.14, 0.07              # a web page against the closest unit
MAX_LINKS = 40

_WHY = {"address": "solo se leen direcciones https", "refused": "la web no deja leerla", "missing": "ya no existe",
        "down": "no responde", "kind": "no es una página de texto (PDF, vídeo…)", "large": "demasiado grande",
        "empty": "casi sin texto o pide iniciar sesión", "reddit": "Reddit se revisa a mano"}


def _vectors(texts, among=None):
    """TF-IDF of each text, with the rarity of a word measured in the course."""
    bags = [Counter(w for w in synthesis._terms(t) if not w.isdigit()) for t in texts]
    base = bags if among is None else among
    seen = Counter(w for bag in base for w in bag)
    total = len(base)
    out = []
    for bag in bags:
        vector = {w: (1+math.log(n))*math.log(1+total/(1+seen[w])) for w, n in bag.items()}
        norm = math.sqrt(sum(v*v for v in vector.values())) or 1
        out.append({w: v/norm for w, v in vector.items()})
    return bags, out


def _close(one, other):
    if len(other) < len(one):
        one, other = other, one
    return sum(v*other.get(w, 0) for w, v in one.items())


def _text(unit):
    return unit["title"]+"\n"+unit["theory"]["text"]+"\n"+"\n".join(e["code"] for e in unit["examples"])


def _units(course):
    """The units as "Create course" would show them, with the minutes each source puts in."""
    state = course["synthesis"]
    sections = {s["id"]: s for s in state["sections"]}
    kinds = {key: row["kind"] for key, row in state["sources"].items()}
    spine = set(state.get("spine") or ())
    rows = []
    units, labs = synthesis.synthesize(state, course["lang"])
    practice = Counter(row["unit"] for row in labs)
    for unit in units:
        given, talk, read, parts = {}, 0, 0, []
        for cell in unit["matrix"]:
            for ref in cell["sections"]:
                s = sections.get(ref["id"])
                if not s:
                    continue
                size = len(s["text"])
                spoken = s.get("part") == "talk"
                talk += size if spoken else 0
                read += 0 if spoken else size
                given.setdefault(cell["source"], []).append(s["title"])
                parts.append((s.get("lesson") or "", s["title"], s["text"]))
        rows.append(dict(title=unit["title"], hidden=unit["hidden"], video_minutes=round(talk/TALK_CHARS),
                         reading_minutes=round(read/READ_CHARS), code=len(unit["examples"]), size=talk+read,
                         exercises=practice[unit["id"]], cards=len(unit["cards"]),
                         sources={k: dict(kind=kinds.get(k, "unknown"), sections=v[:12]) for k, v in given.items()},
                         main=bool(not spine or spine & set(given)), text=_text(unit), parts=parts))
    return rows


def _support(main, extra):
    """For each unit of the course, which sections of the rest of the material talk about it."""
    passages = [(unit, chapter, title, text) for unit in extra for chapter, title, text in unit["parts"] if len(text) >= 600]
    if not main or not passages:
        return
    bags, vectors = _vectors([u["text"] for u in main]+[title+"\n"+text for _, _, title, text in passages])
    for i, unit in enumerate(main):
        scored = sorted(((_close(vectors[i], vectors[len(main)+j]), j) for j in range(len(passages))), reverse=True)
        heading = set(synthesis._terms(unit["title"]))
        unit["support"] = []
        for score, j in scored[:40]:
            other, chapter, title, _ = passages[j]
            shared = set(bags[i]) & set(bags[len(main)+j])
            # Common words of a trade add up. The section also has to name what the unit is about.
            named = len(heading & set(bags[len(main)+j]))
            if score < BACKS or len(shared) < 20 or named < min(2, len(heading)):
                continue
            place = f"{chapter} › {title}" if chapter and chapter != title else title
            if len(unit["support"]) < 2 and place not in [s["title"] for s in unit["support"]]:
                unit["support"].append(dict(title=place, source=", ".join(other["sources"]), score=round(score, 2)))
                other["used"] = True


def judge(url, units, lang, *, read=pages.read):
    """Whether a web page is worth adding as an outside link of this course, and to which unit."""
    try:
        name, address, html = read(url)
    except pages.PageError as problem:
        return dict(url=url, verdict="revisar", why=_WHY.get(str(problem), "no se ha podido leer"), units=[])
    except ValueError:
        return dict(url=url, verdict="revisar", why="dirección no válida", units=[])
    parts = webpage.sections(name, html) or []
    text = name+"\n"+"\n".join(title+"\n"+body for title, body in parts)
    words = len(text.split())
    told = quality.language(text[:20_000])
    bags, course = _vectors([u["text"] for u in units])
    _, (page,) = _vectors([text[:200_000]], bags)
    scored = sorted(((_close(page, v), i) for i, v in enumerate(course)), reverse=True)
    near = []
    for score, i in scored[:3]:
        if score >= DOUBT:
            # A unit gathers several videos: say which one the page is about.
            parts = units[i].get("parts") or []
            closest = ""
            if len(parts) > 1:
                _, vectors = _vectors([title+"\n"+body for _, title, body in parts], bags)
                closest = parts[max(range(len(parts)), key=lambda j: _close(page, vectors[j]))][1]
            near.append(dict(title=units[i]["title"], section=closest, score=round(score, 2)))
    row = dict(url=address, title=name, words=words, minutes=max(1, round(words/200)), units=near)
    best = scored[0][0] if scored else 0
    if words < 250:
        return dict(row, verdict="descartar", why=f"muy breve ({words} palabras)")
    if told in ("es", "en") and told != lang:
        # Words of two languages hardly match, so the figure says nothing.
        return dict(row, verdict="revisar", why="está en otro idioma que el curso y no se puede comparar")
    if best >= ADD:
        section = near[0]["section"]
        inside = f" (apartado «{section}»)" if section and section != near[0]["title"] else ""
        return dict(row, verdict="añadir", why=f"trata lo mismo que «{near[0]['title']}»{inside}")
    if best >= DOUBT:
        return dict(row, verdict="revisar", why="coincide solo en parte")
    return dict(row, verdict="descartar", why="no trata el temario de este curso")


def survey(folder, lang=None, links=(), follow=True, *, read=pages.read):
    course = build.draft(Path(folder), lang)
    units = _units(course)
    main = [u for u in units if u["main"] and not u["hidden"]]
    extra = [u for u in units if not u["main"] or u["hidden"]]
    _support(main, extra)
    wanted = list(links)
    if follow:
        wanted += [c["url"] for c in course["chunks"] if c.get("url")]
    wanted = list(dict.fromkeys(wanted))
    judged = [judge(url, main, course["lang"], read=read) for url in wanted[:MAX_LINKS]] if main else []
    notes = list(course["warnings"])
    if len(wanted) > MAX_LINKS:
        notes.append(f"Hay {len(wanted)} enlaces y solo se han analizado {MAX_LINKS}.")
    if course["scope"]["pending"]:
        notes.append("Por confirmar si pertenece al curso: "+", ".join(course["scope"]["pending"][:10]))
    unread = Counter(course.get("skipped", {}).values())
    if unread:
        notes.append("Archivos sin usar: "+", ".join(f"{why} {n}" for why, n in unread.most_common()))
    rest = [u for u in extra if not u.get("used")]
    for unit in units:
        del unit["text"], unit["parts"]
        unit.pop("used", None)
    return dict(title=course["title"], lang=course["lang"], units=main, beyond=rest, links=judged, notes=notes)


def _line(text):
    return " ".join(str(text).split()).replace("|", "/").replace("<", "‹").replace("[", "(").replace("]", ")")


def report(found):
    main = found["units"]
    talk, read = sum(u["video_minutes"] for u in main), sum(u["reading_minutes"] for u in main)
    out = [f"# {_line(found['title'])}", "",
           f"{len(main)} unidades · {talk} min de vídeo (estimados) · {read} min de lectura", "", "## Reparto", "",
           "| # | Unidad | Vídeo | Lectura | Código | Ejercicios | Tarjetas | Apoyo en otro material |", "|---|---|---|---|---|---|---|---|"]
    for n, u in enumerate(main, 1):
        support = "; ".join(f"{_line(s['title'])} ({_line(s['source'])[:40]})" for s in u.get("support", []))
        flag = " ⚠ poco contenido" if u["size"] < THIN else ""
        out.append(f"| {n} | {_line(u['title'])}{flag} | {u['video_minutes']} | {u['reading_minutes']} | {u['code']} | {u['exercises']} | {u['cards']} | {support} |")
    if found["beyond"]:
        out += ["", "## Fuera del temario (ampliación opcional)", ""]
        out += [f"- {_line(u['title'])} ({_line(', '.join(u['sources']))[:60]})" for u in found["beyond"][:150]]
        if len(found["beyond"]) > 150:
            out.append(f"- … y {len(found['beyond'])-150} más en material.json")
    if found["links"]:
        out += ["", "## Enlaces externos", "", "| Veredicto | Enlace | Motivo |", "|---|---|---|"]
        for row in sorted(found["links"], key=lambda r: ("añadir", "revisar", "descartar").index(r["verdict"])):
            out.append(f"| {row['verdict']} | {_line(row.get('title') or '')} <{row['url'].replace('|', '%7C').replace('>', '%3E')}> | {_line(row['why'])} |")
        out += ["", "El veredicto compara palabras con el temario: no dice si la página es correcta ni está al día."]
    if found["notes"]:
        out += ["", "## Avisos", ""]+[f"- {_line(n)}" for n in found["notes"][:40]]
    return "\n".join(out)+"\n"


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("folder", type=Path)
    cli.add_argument("--out", type=Path, required=True, help="where to leave material.md and material.json")
    cli.add_argument("--lang", choices=("es", "en"))
    cli.add_argument("--link", action="append", default=[], metavar="URL", help="a web page to judge, may be repeated")
    cli.add_argument("--no-links", action="store_true", help="do not visit the links found in the material")
    args = cli.parse_args(argv)
    if not args.folder.is_dir():
        cli.error("No such folder")
    folder, out = args.folder.resolve(), args.out.resolve()
    if out == folder or folder in out.parents:
        cli.error("Write the report outside the material, which is never changed")
    try:
        found = survey(folder, args.lang, args.link, not args.no_links)
    except ValueError as problem:
        cli.error(str(problem))
    out.mkdir(parents=True, exist_ok=True)
    (out/"material.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
    (out/"material.md").write_text(report(found), encoding="utf-8")
    print(out/"material.md", f"{len(found['units'])} unidades, {len(found['links'])} enlaces")


if __name__ == "__main__":
    main()
