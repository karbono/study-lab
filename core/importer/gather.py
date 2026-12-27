"""Look for more material on the written topic. Nothing from the learner's files is sent.

Searching is not adding. Approved rows are written as stubs, and the next draft
still checks that they belong to the topic.
"""
import json
import re
import shutil
import tempfile
from pathlib import Path

import asked
import community
import discover
import engine
import official
import pages
import reddit
import scope

GROUPS = ("official", "free", "link", "forums", "aside")
_SLUG = re.compile(r"[^a-z0-9]+")
# What the searches say, in plain words and in the language of the learner.
_SAYS = [(re.compile(rule), es, en) for rule, es, en in (
    (r"^Sin una API pública.*", "", ""),
    (r"^(\S+) no responde\.$", r"\1 no responde.", r"\1 does not answer."),
    (r"^Hacker News no responde\.$", "Hacker News no responde.", "Hacker News does not answer."),
    (r"^(\S+) no ha dado el autor\..*", r"\1 no ha dicho el autor de algunas respuestas: queda solo su enlace.", r"\1 did not tell the author of some answers: only their link is kept."),
    (r"^Se ha agotado el cupo diario.*", "Stack Exchange no deja hacer más búsquedas hoy.", "Stack Exchange does not allow more searches today."),
    (r"^Stack Exchange pide esperar.*", "Stack Exchange pide esperar un poco antes de buscar más.", "Stack Exchange asks to wait a little before searching again."),
    (r"^Una duda frecuente en el foro.*", "Una duda frecuente en el foro. No es una fuente oficial.", "A common question in the forum. Not an official source."),
    (r"^Una duda en el foro\..*", "Una duda en el foro. Solo el enlace.", "A question in the forum. Link only."),
    (r"^Pregunta del foro\..*", "Una duda en el foro. Solo el enlace.", "A question in the forum. Link only."),
    (r"^Una conversación en Hacker News\..*", "Una conversación en Hacker News. Solo el enlace.", "A conversation in Hacker News. Link only."),
    (r"^Solo título y enlace\..*", "Solo el título y el enlace.", "Title and link only."),
    (r"^Falta el autor o la licencia\. No se copia el texto\.", "No consta el autor o la licencia: solo el enlace.", "The author or the licence is not stated: link only."),
    (r"^Respuesta de la comunidad, con licencia (.*?)\.(?= |$)", r"Respuesta de la comunidad, con licencia \1.", r"Answer from the community, with licence \1."),
    (r"^Documentación oficial de (.*)\.$", r"Documentación oficial de \1.", r"Official documentation of \1."),
)]


def _say(text, lang):
    text = str(text or "")
    for rule, es, en in _SAYS:
        if rule.search(text):
            text = rule.sub(es if lang == "es" else en, text, count=1)
            break
    return text if lang == "es" else text.replace(" Respuesta antigua.", " Old answer.")


def _told(row, lang):
    if row.get("kind") == "official":
        note = (("Solo el enlace." if lang == "es" else "Link only.") if row.get("copy") is False
                else "Documentación oficial." if lang == "es" else "Official documentation.")
        return dict(row, note=note, why=_say(row.get("why"), lang))
    return dict(row, note=_say(row.get("note"), lang), why=_say(row.get("why"), lang))


def _on_topic(row, topic, lang, ways=()):
    """In Spanish or in English: a book called "Bread" is about "hacer pan"."""
    first = None
    for said in [" ".join(way) for way in ways] or [topic]:
        report = _judged(row, said, lang)
        if report["verdict"] in ("in", "related"):
            return report
        first = first or report
    if ways and asked.share(row.get("title"), ways) > 0:
        return dict(first, verdict="in", why="")
    return first


def _judged(row, topic, lang):
    text = "\n".join(str(row.get(key) or "") for key in ("title", "note", "excerpt", "why"))
    # One result is not a folder. An obvious outsider stays out instead of being kept for being the only row.
    report = scope.judge([{"name": str(row.get("title") or "result")[:160], "text": text}], topic,
                         lang=lang, updating=True)
    return report["items"][0]


def _place(groups, row, topic, lang, ways=()):
    item = _on_topic(row, topic, lang, ways)
    row = dict(row, verdict=item["verdict"], scope=item["why"])
    # Found on the web and it does not even name the topic.
    if item["verdict"] in ("out", "ask", "unknown"):
        groups["aside"].append(row)
        return
    if row.get("group") == "forums" or row.get("kind") == "community":
        groups["forums"].append(row)
    elif row.get("copy") is False:
        groups["link"].append(row)
    elif row.get("group") == "official" or row.get("kind") == "official":
        groups["official"].append(row)
    else:
        groups["free"].append(row)


def seek(topic, lang="es", kinds=None, *, search=None, forums=None, clock=None, reddit_key=None):
    """kinds: official, free, community. The search functions receive the topic and the language only."""
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 80 or engine.SECRET.search(topic):
        raise ValueError("Invalid search")
    topic = " ".join(topic.split())
    lang = "en" if lang == "en" else "es"
    if isinstance(kinds, str):
        kinds = [kinds]
    wanted = set(kinds) if kinds is not None else {"official", "free", "community"}
    if any(not isinstance(k, str) for k in wanted):
        raise ValueError("Invalid search")
    if "none" in wanted:
        wanted = set()
    groups = {name: [] for name in GROUPS}
    notices = []
    # Recorded answers bring their own words. The real search says the subject in both languages.
    # Saying it in English asks Wikipedia: only when somebody wants to search outside.
    ways = [asked.subject(topic)]
    if not (search or forums) and wanted & {"free", "community"}:
        try:
            ways = discover.ways(topic, lang)
        except (OSError, ValueError, TypeError, AttributeError):
            pass  # as it was written
    if "official" in wanted:
        for row in official.match(topic):
            _place(groups, _told(row, lang), topic, lang, ways)
    if "free" in wanted:
        finder = (lambda topic, lang: discover.search(topic, lang, ways)) if search is None else search
        try:
            found = finder(topic, lang)
        except (OSError, ValueError, TypeError, AttributeError):
            notices.append("La búsqueda de material libre no ha respondido." if lang == "es"
                           else "The free-material search did not answer.")
            found = {}
        if isinstance(found, dict):
            for name in found.get("failed") or []:
                notices.append(f"{name} no responde." if lang == "es" else f"{name} did not answer.")
            if found.get("busy"):
                names = (" y " if lang == "es" else " and ").join(found["busy"])
                notices.append(f"{names}: piden esperar un minuto. Vuelve a buscar entonces." if lang == "es"
                               else f"{names}: they ask to wait a minute. Search again then.")
            for row in (found.get("results") or [])[:24]:
                if isinstance(row, dict):
                    _place(groups, dict(row, group="free", copy=True, kind=row.get("kind") or "book", excerpt=""), topic, lang, ways)
    if "community" in wanted:
        forum = (lambda topic, **more: community.search(topic, ways=ways, **more)) if forums is None else forums
        try:
            found = forum(topic, now=clock) if clock is not None else forum(topic)
        except (OSError, ValueError, TypeError, AttributeError):
            notices.append("Los foros no han respondido." if lang == "es" else "The forums did not answer.")
            found = {}
        if isinstance(found, dict):
            notices.extend(filter(None, dict.fromkeys(_say(x, lang) for x in (found.get("notices") or []) if isinstance(x, str))))
            for row in found.get("rows") or []:
                if isinstance(row, dict):
                    _place(groups, _told(row, lang), topic, lang, ways)
        if reddit_key and reddit.load(reddit_key):
            try:
                groups["forums"] += reddit.search(reddit_key, ways, lang)
            except reddit.RedditError as problem:
                notices.append(_reddit_said(str(problem), lang))
    if groups["official"]:
        extra = (" Si no coincide con la documentación oficial, manda la oficial." if lang == "es"
                 else " If it disagrees with the official documentation, the official one wins.")
        for row in groups["forums"]:
            if extra.strip() not in (row.get("note") or ""):
                row["note"] = ((row.get("note") or "").rstrip() + extra)[:500]
    question = "¿Busco más material sobre esto?" if lang == "es" else "Shall I look for more material on this?"
    # Simpler searches, for when there is little: each word of the subject on its own.
    few = sum(len(rows) for name, rows in groups.items() if name != "aside") < 4
    return {"topic": topic, "groups": groups, "notices": notices, "question": question,
            "about": ways[0], "english": ways[1] if len(ways) > 1 else [], "simpler": ways[0] if few and len(ways[0]) > 1 else [],
            "reddit": {"url": reddit.page(" ".join(ways[0])), "connected": bool(reddit_key and reddit.load(reddit_key))} if "community" in wanted else None}


def _reddit_said(why, lang):
    es, en = {
        "key": ("Reddit ha rechazado la clave guardada. Vuelve a conectarlo.", "Reddit refused the saved key. Connect it again."),
        "refused": ("Reddit no deja buscar con esa clave: puede que la aplicación no esté aprobada.", "Reddit does not allow searching with that key: the application may not be approved."),
        "wait": ("Reddit pide esperar un poco.", "Reddit asks to wait a little."),
    }.get(why, ("Reddit no responde ahora.", "Reddit does not answer now."))
    return es if lang == "es" else en


def bring_page(place, body, taken=()):
    """The text of one page that was pasted, or the text somebody copied from a place that does not let it be read."""
    lang = "en" if body.get("lang") == "en" else "es"
    topic = " ".join(str(body.get("topic") or "").split())[:80]
    if engine.SECRET.search(topic):
        raise ValueError("Invalid search")
    url, text = pages.clean(body.get("url")), str(body.get("text") or "").strip()
    if engine.SECRET.search(url):
        raise pages.PageError("address")
    if text:
        if len(text) > 200_000:
            raise pages.PageError("large")
        title = " ".join(str(body.get("title") or "").split())[:150] or _title_of(url)
        name, content = ".md", f"# {title}\n\n{text}\n"
    else:
        title, url, content = pages.read(url)
        if engine.SECRET.search(url):  # where it ended may carry a key of its own: the one that was pasted is kept
            url = pages.clean(body.get("url"))
        name = ".html"
    place = Path(place)
    if place.is_symlink():
        raise ValueError("Invalid folder")
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = ("Web - " + (_slug(title)))[:60]
    folder, n = base, 2
    while folder in set(taken) or (place / folder).exists():
        folder, n = f"{base} ({n})", n + 1
    root = Path(tempfile.mkdtemp(dir=place, prefix=".free-"))
    try:
        file = _slug(title) + name
        (root / file).write_text(content, encoding="utf-8")
        (root / "course.json").write_text(json.dumps({"title": (topic or title)[:160], "lang": lang, "sources": {
            file: {"title": title[:160], "kind": "notes", "date": "", "author": "", "licence": "", "terms": "", "url": url[:500]}}}, ensure_ascii=False, indent=1), encoding="utf-8")
        root.chmod(0o755)
        root.rename(place / folder)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return {"folder": folder, "title": title, "url": url}


def _title_of(url):
    """What a Reddit address says in words: /r/Breadit/comments/abc/cheese_bread/"""
    from urllib.parse import unquote, urlsplit
    part = urlsplit(url)
    said = [x for x in unquote(part.path).split("/") if len(x) > 6]
    return (re.sub(r"[-_]+", " ", said[-1]).strip().capitalize() if said else part.hostname)[:150]


def _slug(text):
    return (_SLUG.sub("-", str(text or "").casefold()).strip("-")[:40] or "fuente")


def _stub(row, lang="es"):
    say = (lambda es, en: es) if lang == "es" else (lambda es, en: en)
    lines = ["# " + str(row.get("title") or say("Fuente", "Source")), ""]
    if row.get("author"):
        lines.append(say("Autor: ", "Author: ") + str(row["author"])[:120])
    if row.get("licence"):
        lines.append(say("Licencia: ", "Licence: ") + str(row["licence"])[:80])
    if row.get("terms"):
        lines.append(say("Términos: ", "Terms: ") + str(row["terms"])[:200])
    lines.append(say("Enlace: ", "Link: ") + str(row.get("url") or ""))
    lines.append("")
    if row.get("copy") and row.get("excerpt") and community.may_copy(row.get("url")):
        lines.append(str(row["excerpt"])[:8000])
    else:
        lines.append(say("No se ha copiado el texto. Léelo y añade lo que quieras.", "The text was not copied. Read it and add whatever you want."))
    if row.get("stale"):
        lines.append("")
        lines.append(say("Respuesta antigua.", "Old answer."))
    return "\n".join(lines) + "\n"


def bring(place, body, taken=()):
    """Write one stub per approved row. Link-only rows do not include the upstream text."""
    if not isinstance(body, dict):
        raise ValueError("Invalid search")
    rows = body.get("rows")
    if not isinstance(rows, list) or not 1 <= len(rows) <= 10:
        raise ValueError("Choose between 1 and 10")
    topic = body.get("topic") or ""
    if not isinstance(topic, str) or len(topic) > 80 or (topic and engine.SECRET.search(topic)):
        raise ValueError("Invalid search")
    for row in rows:
        url = str(row.get("url") or "") if isinstance(row, dict) else ""
        if not url.startswith("https://") or engine.SECRET.search(url):
            raise ValueError("Invalid search")
    lang = "en" if body.get("lang") == "en" else "es"
    place = Path(place)
    if place.is_symlink():
        raise ValueError("Invalid folder")
    place.mkdir(mode=0o700, parents=True, exist_ok=True)
    base = ("Libre - " if lang == "es" else "Free - ") + _slug(asked.short(topic) or "material")
    folder, n = base, 2
    taken = set(taken)
    while folder in taken or (place / folder).exists():
        folder, n = f"{base} ({n})", n + 1
    # It takes its name when everything is written.
    root = Path(tempfile.mkdtemp(dir=place, prefix=".free-"))
    try:
        return _bring(root, place / folder, rows, topic, lang)
    except BaseException:
        shutil.rmtree(root, ignore_errors=True)
        raise


def _bring(root, final, rows, topic, lang):
    folder = final.name
    sources, written = {}, []
    for i, row in enumerate(rows):
        url = str(row["url"])
        name = f"{i + 1:02d}-" + _slug(row.get("title")) + ".md"
        path = root / name
        if path.is_symlink() or path.resolve().parent != root.resolve():
            raise ValueError("Invalid folder")
        safe = dict(row)
        # Without an author and a licence nothing may be copied, whatever the page says.
        if not (safe.get("copy") and community.may_copy(url) and safe.get("author") and community._cc(safe.get("licence"))[0]):
            safe["copy"] = False
            safe["excerpt"] = ""
        path.write_text(_stub(safe, lang), encoding="utf-8")
        kind = safe.get("kind") if safe.get("kind") in ("official", "book", "course", "notes", "community") else "notes"
        date = str(safe.get("date") or "")
        if not re.fullmatch(r"\d{4}", date):
            date = ""
        sources[name] = {
            "title": str(safe.get("title") or name)[:160], "kind": kind, "date": date,
            "author": str(safe.get("author") or "")[:120], "licence": str(safe.get("licence") or "")[:80],
            "terms": str(safe.get("terms") or "")[:200], "url": url[:500],
        }
        written.append(name)
    (root / "course.json").write_text(json.dumps({
        "title": (topic or "Material")[:160], "lang": lang, "sources": sources,
    }, ensure_ascii=False, indent=1), encoding="utf-8")
    root.chmod(0o755)
    root.rename(final)
    return {"folder": folder, "files": written, "credits": discover.credits(final)}
