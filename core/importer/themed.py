"""Look for each subject of a request in the places where it is spoken of, and keep only what is about it.

Every row that leaves here has been read again: its own words must name the subject, with the meaning it has here.
"""
import concurrent.futures
from dataclasses import replace
import logging
import re
import time
from urllib import error, parse

import asked
import community
import discover
import themes
import quality

_BOOKS = ("wikibooks", "wikiversity")
# What a repository calls itself is more exact than any word in its description.
_TOPIC = {"cicd": "ci-cd", "platform": "platform-engineering", "iac": "infrastructure-as-code", "machine-learning": "machine-learning", "data-science": "data-science", "clang": "c", "golang": "golang", "rust": "rust",
          "csharp": "csharp", "cpp": "cpp", "sysadmin": "sysadmin", "networking": "networking", "security": "cybersecurity", "web": "web-development", "programming": "programming", "ai": "llm", "apis": "api", "javascript": "javascript",
          "databases": "database", "logs": "observability", "webservers": "nginx", "vpn": "wireguard", "os": "operating-systems", "computing": "computer-science", "rlang": "r", "awk": "regex", "mobile": "android", "testing": "testing",
          "architecture": "system-design", "agile": "scrum", "iot": "home-assistant", "gamedev": "gamedev", "virtualization": "virtualization", "rhel": "rhel", "gcp": "gcp", "hardware": "hardware", "automation": "automation", "storage": "storage"}
# Books that a publisher sells, uploaded by somebody else as if they were free.
_SOLD = re.compile(r"(?i)\b(?:complete reference|training guide|exam ref|for dummies|para dummies|head first|in a nutshell|o'?reilly|mcgraw|wiley|apress|manning|no starch|pearson|addison|prentice|cengage|sybex|marcombo|alfaomega|ra-?ma|anaya|gran libro|la biblia de|bible|\d+(?:st|nd|rd|th)? (?:edition|edici[oó]n)|\d+ed)\b")
_OTHER = re.compile(r"(?i)\bgreat firewall\b|\bpython regius\b|\bjava (?:island|sea)\b|\bpuppet (?:show|theat)|\bdata dump\b|\bre-?uploaded\b|\btrailer\b|\bgameplay\b|\bsocial networks?\b|\bin (?:tamil|hindi|telugu|bangla|urdu|marathi|malayalam|kannada)\b|\bredes sociales\b")


def _query_names(theme, most=5):
    """The names that are worth asking for: a catalogue asked for "red" or "ci" answers with anything."""
    names = [n for n in theme.names if n not in themes._EXACT and len(n) > 2 and not (n in themes._DOUBLE and len(theme.names) > 1)]
    return (names or list(theme.names))[:most]


def _ask(url, **query):
    """The answer to the same question is good for a day. These places count what they are asked."""
    full = url + "?" + parse.urlencode(query, doseq=True)
    with discover.lock:
        when, kept = discover._kept.get(full, (0, None))
    if kept is None or time.time() - when > discover.KEEP:
        kept = discover._json(url, **query)
        with discover.lock:
            if len(discover._kept) > 300:
                discover._kept.clear()
            discover._kept[full] = time.time(), kept
    return kept


def _archive(unit):
    def either(field, names):
        return f"{field}:(" + " OR ".join(f'"{n}"' for n in names) + ")"
    group = " AND ".join(f"({either('title', _query_names(t))} OR {either('subject', _query_names(t))})" for t in _themes(unit))
    for word in _details(unit)[:2]:
        group += f' AND (title:"{word}" OR subject:"{word}" OR description:"{word}")'
    out = []
    for media, rows in (("texts", 20), ("movies", 12)):
        found = _ask("https://archive.org/advancedsearch.php", q=f"{group} AND licenseurl:*creativecommons* AND mediatype:{media}",
                               **{"fl[]": ["identifier", "title", "licenseurl", "creator", "language", "year", "description", "subject"], "sort[]": "downloads desc"}, rows=rows, output="json")
        for x in found["response"]["docs"]:
            rights = discover.licence(discover._line(x.get("licenseurl")))
            # Nobody gives up a recent book on computers: there, "public domain" is nearly always a copy that somebody had no right to share.
            taken = media == "texts" and rights and rights[0] in ("CC0", "Public domain") or _SOLD.search(" ".join(discover._line(x.get(k), 600) for k in ("title", "creator")))
            if rights and not taken and not discover._paid(x, media == "texts"):
                row = discover._row("archive", x["identifier"], x.get("title"), "https://archive.org/details/" + parse.quote(x["identifier"]), rights, x.get("creator"),
                                    "book" if media == "texts" else "video", discover._lang(x.get("language")), x.get("description"), x.get("year"))
                out.append(row)
    return out


def _github(unit):
    first, *others = _themes(unit)
    words = [f"topic:{_TOPIC.get(first.id) or first.names[0].replace(' ', '-')}", *(f'"{_query_names(t, 1)[0]}"' for t in others[:1]), *_details(unit)[:1]]
    found = _ask("https://api.github.com/search/repositories", q=" ".join([*words, *("license:" + k for k in discover._GIT)]), sort="stars", per_page=25)
    out = []
    for x in found["items"]:
        if (x.get("license") or {}).get("key") not in discover._GIT or x.get("fork") or x.get("archived"):
            continue
        row = discover._row("github", x["full_name"], x["full_name"], "https://github.com/" + x["full_name"], discover._GIT[x["license"]["key"]], x["owner"]["login"], "docs", "", x.get("description"), x.get("pushed_at"))
        name = re.sub(r"[-_]+", " ", x["full_name"].partition("/")[2]).strip()
        row["title"] = name[:1].upper() + name[1:] or x["full_name"]
        out.append(row)
    return out


def _videos(unit):
    found = _ask("https://sepiasearch.org/api/v1/search/videos", search=" ".join([*(_query_names(t, 1)[0] for t in _themes(unit)), *_details(unit)[:1]]), count=20, sort="-match")
    return discover._peertube_rows(found["data"])


def _library(site, lang, wanted):
    """The books or courses of every subject in one request: these places allow few."""
    names = list(dict.fromkeys(n for t in wanted for n in [themes.plain(t.label(lang)), *_query_names(t, 2)] if n not in themes._EXACT))[:14]
    found = discover._wikimedia(f"https://{lang}.{site}.org/w/api.php", action="query", list="search", srsearch=" OR ".join(f'intitle:"{n}"' for n in names), srlimit=50, format="json")
    out, seen = [], set()
    for x in found["query"]["search"]:
        name, _, page = x["title"].partition("/")
        about = [t for t in wanted if themes.fits(t, name, technical=True)]
        title = label = name
        if not about and page:
            leaf = page.split("/")[-1]
            if not quality.chapter(leaf, name):
                continue
            about = [t for t in wanted if themes.fits(t, leaf, technical=True)]
            title, label = x["title"], leaf + " · " + name
        if not about or title in seen or title == x["title"] and x.get("size", 9999) < 600:
            continue
        seen.add(title)
        out.append(discover._row(site, f"{lang}:{title}", label, f"https://{lang}.{site}.org/wiki/" + parse.quote(title.replace(" ", "_"), safe="/:(),'"),
                                 ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"), discover.SITES[site], "book" if site == "wikibooks" else "course", lang, x.get("snippet")))
    return out


def _articles(lang, wanted):
    """The page of the encyclopaedia with that exact name."""
    title = lambda t: t.es if lang == "es" else t.en
    asked_for = {title(t): t for t in wanted}
    found = discover._wikimedia(f"https://{lang}.wikipedia.org/w/api.php", action="query", titles="|".join(asked_for), prop="extracts|pageprops", exintro=1, explaintext=1, exlimit=20, exchars=240, ppprop="disambiguation", redirects=1, format="json", formatversion=2)["query"]
    moved = {}
    for kind in ("normalized", "redirects"):
        for x in found.get(kind, []):
            moved[x["to"]] = moved.get(x["from"], x["from"])
    out = []
    for page in found.get("pages", []):
        name = page["title"]
        theme = asked_for.get(moved.get(name, name))
        text = page.get("extract") or ""
        if theme and not page.get("missing") and "disambiguation" not in (page.get("pageprops") or {}) and themes._CONTEXT.search(text):
            row = discover._row("wikipedia", f"{lang}:{name}", name, f"https://{lang}.wikipedia.org/wiki/" + parse.quote(name.replace(" ", "_"), safe="/:(),'"),
                                ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/"), "Wikipedia", "article", lang, text)
            row["theme_id"] = theme.id  # "Continuous integration" is the page of CI/CD, whatever it is called there
            out.append(row)
    return out


def _themes(unit):
    return list(dict.fromkeys(a.theme for a in unit if a.theme))


def _details(unit):
    aliases = {"copias": "backup", "copia": "backup", "copias de seguridad": "backup",
               "copia de seguridad": "backup", "pruebas de software": "testing", "alertas": "alerts"}
    return [aliases.get(themes.plain(a.word), a.word) for a in unit if not a.theme]


def _focus(unit):
    """The product is what is looked for. "Copias" next to PostgreSQL only says which part of it."""
    def product(a):
        if a.theme and a.theme.id == "firewall" and not themes.modifier(a):
            # A named firewall must not match other products in the same family.
            name = themes.plain(a.word)
            return replace(a, theme=replace(a.theme, names=(name,), es=a.word, en=a.word, forum=("serverfault", name)))
        return a

    main = [a for a in unit if a.theme and not themes.modifier(a)]
    if len(main) == 1:
        return [replace(a, theme=None) if themes.modifier(a) else product(a) for a in unit]
    return [product(a) for a in unit]


def score(row, unit):
    """Only count subjects named in the title or the opening of a repository."""
    if not quality.useful(row, " ".join(a.word for a in unit)):
        return 0
    wanted, text = _themes(unit), quality.text_of(row)
    title = re.sub(r"\s[Bb]y (?:(?:[A-Z][\w.&]*|with|and),? ?){2,12}$", "", row["title"].replace("/", " "))  # a writer may be called Cisco
    if _OTHER.search(title) or re.search(r"[■█▶★◆∀∈]", title):
        return 0
    head = re.split(r"[.!?]\s", text, maxsplit=1)[0] if row["site"] == "github" else title
    trusted = row["site"] in ("github", *_BOOKS)
    hits = 0
    lesson = quality.lesson(text)
    for t in wanted:
        if not quality.relevant(t.id, text):
            continue
        named = themes.called(t, head)
        if t.id in ("git", "vim") and not any(asked.says(head, a.word) for a in unit if a.theme == t):
            continue
        if t.id == "monitoring" and not themes._CONTEXT.search(text):
            continue
        technical = trusted or lesson and (not t.vague or t.id == "git")
        if row.get("theme_id") == t.id or named and themes.fits(t, text, technical):
            hits += 1
    return hits / len(wanted) if wanted else 0


def _exam(unit):
    return any(re.fullmatch(r"lpic(?: \d+)?|lfcs", themes.plain(a.word)) for a in unit)


def _specific(unit):
    # A translated label or a role ("platform engineer") is not a request for a subtopic.
    return len(unit) > 1 or _exam(unit) or any(
        a.theme and a.theme.id not in ("bash", "cicd", "platform")
        and themes.plain(a.word) not in {themes.plain(n) for n in (a.theme.es, a.theme.en, a.theme.names[0])}
        for a in unit)


def _matches(row, unit):
    text = quality.text_of(row)
    tools = [a.word for a in unit if a.theme and re.fullmatch(r"[a-z]+\d+", a.word, re.I)]
    if tools:  # "k6 for a REST API": the name decides, the rest only says what for
        return all(asked.says(text, word) for word in tools)
    if not all(themes.called(t, text) or row.get("theme_id") == t.id for t in _themes(unit)):
        return False
    details = _details(unit)
    if "multi stage" in themes.plain(" ".join(details)):
        return asked.says(text, "multi stage") or asked.says(text, "multistage")
    if details:
        return any(asked.says(text, w) for w in details + [a.word for a in unit if not a.theme] if len(w) > 1)
    return len(unit) > 1 or any(asked.says(text, a.word) for a in unit)


def _key(row):
    return row["site"], asked.fold(row["title"])[:60], row["lang"]


def _enough(rows):
    return len({_key(row) for row in rows if quality.level(row) >= 3}) >= 3


def select(rows, unit, lang, notices, name=""):
    specific = _specific(unit)
    matches = [x for x in rows if _matches(x, unit)] if specific else rows

    def rank(x):
        title = x["title"]
        direct = any(asked.says(title, a.word) for a in unit if a.theme)
        return (-x["value"], quality.aside(x), not quality.lesson(quality.text_of(x)), -quality.level(x), not direct, x["lang"] != lang)

    unique = {}
    for row in sorted(matches, key=rank):
        unique.setdefault(_key(row), row)
    if specific and not _enough(matches):
        # Keep good general books for certification requests even when none mention the exam.
        limit = 8 if _exam(unit) else min(8, len(unique) + 3)
        for row in sorted(rows, key=rank):
            if quality.level(row) >= 3:
                unique.setdefault(_key(row), row)
        if unique and not matches and (_details(unit) or _exam(unit) or len(_themes(unit)) > 1):
            name = name or themes.said(unit, lang)
            notices.append(f"Para «{name}» solo hay material general, sin contenido específico." if lang == "es" else
                           f"Only general material is available for “{name}”.")
        return quality.limited(unique.values(), limit)
    return quality.limited(unique.values())


def _fetch(plans, failed, busy):
    found = []
    with concurrent.futures.ThreadPoolExecutor(8) as pool:
        for (site, n, *_), answer in [(p, pool.submit(p[2], *p[3])) for p in plans]:
            try:
                rows = answer.result()
            except error.HTTPError as problem:
                (busy if problem.code in (403, 429, 503) else failed).add(site)
                continue
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as problem:
                logging.warning("No answer from %s: %s", site, type(problem).__name__)
                failed.add(site)
                continue
            found += [(n, row) for row in rows]
    return found


def _plans(n, unit):
    return [("archive", n, _archive, (unit,)), ("github", n, _github, (unit,)), ("peertube", n, _videos, (unit,))]


def search(units, lang="es", kinds=("free", "community"), label=themes.said):
    """{"free": rows, "forums": rows, "failed", "busy", "bare"} for the units that have a subject known here."""
    names = [label(u, lang) for u in units]  # as the person was told, before narrowing them
    units = [_focus(u) for u in units]
    wanted = list(dict.fromkeys(t for u in units for t in _themes(u)))
    plans, langs = [], ("es", "en") if lang == "es" else ("en",)
    if "free" in kinds:
        for n, unit in enumerate(units):
            plans += _plans(n, unit)
        for spoken in langs:
            plans += [(site, None, _library, (site, spoken, wanted)) for site in _BOOKS] + [("wikipedia", None, _articles, (spoken, wanted))]
    failed, busy, notices = set(), set(), []
    found = _fetch(plans, failed, busy)
    if "community" in kinds:
        # Stack Exchange can ask us to stop after any response.
        for n, unit in enumerate(units):
            try:
                rows, said = community.tagged(_themes(unit), _details(unit))
            except (OSError, ValueError, KeyError, TypeError, AttributeError):
                notices.append("Stack Exchange no responde." if lang == "es" else "Stack Exchange did not answer.")
                break
            found.extend((n, row) for row in rows)
            notices.extend(said)
            if any("Stack Exchange" in note for note in said):
                break
    out, forums, seen = [], [], set()
    several = len(units) > 1
    per_unit = {n: [] for n in range(len(units))}
    for n, row in found:
        best = max(((1.0 if row.get("group") == "forums" else score(row, u), -k) for k, u in enumerate(units) if n in (None, k)), default=(0, 0))
        if best[0] <= 0 or row["url"] in seen or row.get("lang") not in (None, "", "en", lang):
            continue
        seen.add(row["url"])
        n = -best[1]
        if several:
            row["theme"] = names[n]
        if row.get("group") == "forums":
            forums.append((n, row))
        else:
            row["value"] = best[0]
            per_unit[n].append(row)
    if "free" in kinds:
        for n, rows in per_unit.items():
            # A single broader pass, still ranked against the entire request.
            unit = units[n]
            if len(unit) > 1 and not _enough(row for row in rows if _matches(row, unit)):
                wider = [plan for a in unit if a.theme for plan in _plans(n, [a]) if plan[0] not in busy | failed]
                for _, row in _fetch(wider, failed, busy):
                    value = score(row, unit)
                    if value and row["url"] not in seen and row["lang"] in ("", "en", lang):
                        seen.add(row["url"])
                        if several:
                            row["theme"] = names[n]
                        rows.append(dict(row, value=value))
            per_unit[n] = select(rows, unit, lang, notices, names[n])
    # One of each subject in turn, so that none is buried under the others.
    for k in range(max(map(len, per_unit.values()), default=0)):
        out += [rows[k] for rows in per_unit.values() if k < len(rows)]
    for row in out:
        row.pop("value", None)
        row.pop("theme_id", None)
    return {"free": out[:48], "forums": _in_turn(forums, len(units))[:15], "notices": list(dict.fromkeys(notices)),
            "failed": [discover.SITES[k] for k in discover.SITES if k in failed], "busy": [discover.SITES[k] for k in discover.SITES if k in busy],
            "bare": [names[n] for n, rows in per_unit.items() if not rows] if "free" in kinds else []}


def _in_turn(rows, many):
    by = {n: [x for k, x in rows if k == n] for n in range(many)}
    return [by[n][k] for k in range(max(map(len, by.values()), default=0)) for n in by if k < len(by[n])]
