"""Shared checks on public catalogue entries."""
from datetime import date
import re
import unicodedata

import themes


def _words(pattern):
    return re.compile(r"\b(?:" + pattern + r")\b", re.I)


_OTHER = _words(r"docenti|avancé|guida|appunti|avec|pédagogique|français|deutsch|erklärt|"
                r"conferenza|lezioni|corso|della|degli|delle|sviluppo|introduzione|apprendre|cours|débutants|"
                r"programmation|logiciel|aplicações|programação|introdução|desenvolvimento|aprenda|"
                r"einführung|grundlagen|anleitung|programmierung|anfänger|livro|desenvolvido|instalação|português|rekaman|kuliah|wykrywanie|belajar|bahasa")
_EN = set("guide book course notes learn learning lessons concepts tutorial manual training workshop study introduction "
          "recipes cookbook beginner beginners exercises basics handbook programming overview cheatsheet cheat sheet labs tutorials courses intro".split())
_ES = set("guia libro curso apuntes aprender lecciones introduccion recetas cocina ejercicios principiantes talleres".split())


def language(text):
    """es, en, "" when it is another one, or "?" when it is too short to tell."""
    words = themes.plain(text).split()
    if _OTHER.search(text) or themes.foreign(text):
        return ""
    votes = {code: sum(w in own for w in words) for code, own in themes._SPOKEN.items()}
    for code, extra in (("en", _EN), ("es", _ES)):
        votes[code] += sum(w in extra for w in words)
    best = max(("en", "es"), key=votes.get)
    if not max(votes.values()):
        return "?"
    return best if votes[best] >= max(votes.values()) else ""


_PAPER = _words(r"doi|arxiv|journal of|proceedings|transactions on|thesis|dissertation|tesis|actas de|"
                r"this (?:paper|article|study|research)|we (?:propose|present|investigate)|este (?:trabajo|artículo|estudio)|"
                r"(?:results|findings|outcomes) of (?:the |a )?(?:research |funded )?project|research project results|"
                r"resultados del proyecto de investigación|abstract(?=:)|resumen(?=:)|vol\.? \d+|pp\. \d+|a (?:systematic )?(?:review|survey)|case study")
_RESEARCH = _words(r"preprint|et al|in this (?:paper|article|study|work)|we introduce|optimization algorithm|(?:detection|prediction|prevention|classification|recognition) (?:using|of|with)|an? (?:integral|empirical|experimental|exploratory)|manuscripts?|typescript of|forensic audit|real time monitoring system|a comparative|efficiency using|research paper|this work|comparative study|comparing performance|enhancement of|design of|a novel|a non-invasive|production from|type migration|analysis of|evaluation of|state of the art|towards a|proposed|novel approach|impacto de la")
_SHOW = _words(r"showing off|view our (?:amazon )?store|podcasts?|live[ -]?stream\w*|streamed live|en directo|tertulia|mesa redonda|interview(?! questions?\b)|entrevista|"
               r"sponsor|spotlight|keynote|panel discussion|ask me anything|ama|crowdfunding|magazine|"
               r"s\d+\s*ep?\d+|\d{1,2}x\d{2}|\d+:\d+ [ap]m|promotional film|sponsored by|industrial film|educational filmstrip|trailer|gameplay")
_EVENT = _words(r"conference|conferencia|congreso|summit|meetup|fosdem|(?:py|kube|docker|drupal|ruby|js|deb|postgres|emacs|linux|php|rust|gopher|django|nix|pg|rails)conf?|devconf|def ?con|devops ?days|"
                r"lca\d{4}|schedule/presentation|linux\.?conf\w*|[a-z]+talks|forum 20[0-9]{2}|(?:annual|monthly|group|users?) meeting|lightning talk|tech talk|lca|convention|presented at|charla|talk (?:at|by|from|given)|(?:a|this|my|his|her) (?:short |lightning )?talk")
_OLD = _words(r"windows (?:xp|95|98|2000|vista|7|8)|(?:office|excel|word|access|server|visual studio) (?:97|xp|19\d\d|200\d|201[0-3])|"
              r"python 2|ubuntu 1[0-6]|(?:rhel|centos) ?[4-6]|mysql 5|kubernetes 1\.(?:[0-9]|1\d)")
_DRAFT = _words(r"draft|stub|borrador|esbozo|under construction|en construcción|undefined reference|we must develop|"
                r"manual of style|student projects?|wikijournal|guide for writing and editing|todo list|page does not exist")
_SOLD = _words(r"\d+(?:st|nd|rd|th) edition|udemy|coursera|pluralsight|packt\w*|manning|o['’]?reilly|apress|in a month of lunches|"
               r"accompany\w*|companion to|source code for|companion (?:code|repo\w*)|(?:code|samples?|examples?|files|repository|materials?) (?:from|for|of|to) (?:my |the |a )?(?:\w+ ){0,4}(?:book|course)|"
               r"código (?:del|para el) (?:libro|curso)")
_PROJECT = _words(r"awesome|link directory|links to|curated|list of|lista de|best websites|collection of (?:links|resources)|free coding courses|"
                  r"lista de enlaces|blog|github\.io|medium\.com|personal notes|portfolio|dotfiles|template|boilerplate|starter|"
                  r"example for|fixtures?|wraps|wrapper|demo of|service demo|wake word|(?<!database )management (?:system|website)|"
                  r"cli tool|web app|mobile app|application for|app for|dataset|plugin for|interview(?! questions?\b)|directorio de enlaces")
_COURSE = _words(r"courses?|curso\w*|book|libro|textbook|bootcamp|curriculum|cookbook")
_GUIDE = _words(r"learn\w*|aprende\w*|tutorial\w*|guide|gu[ií]a|handbook|manual|notes|apuntes|exercises|ejercicios|"
                r"concepts|interview questions?|workshop|training|cheat ?sheet|introduc\w+|basics|fundament\w+|101|lessons?|lecci\w+|study|labs?|"
                r"recipes?|recetas?|how to|c[oó]mo|getting started|get started|reference|playbook|wiki|clases|from scratch")
_FICTION = _words(r"fictional|science fiction|sci-fi|ciencia ficción|ficticio|biography|biografía|novelist|surname")
_CONTEXT = {
    "ansible": _words(r"automation|automate\w*|automatiza\w*|playbooks?|awx|devops|configuration|configuración|sysadmins?|servers?|linux|red hat|infrastructure|molecule|roles|inventory"),
    "terraform": _words(r"cheat ?sheet|cloud|infraestructura|infrastructure|hashicorp|devops|providers?|aws|azure|gcp|iac|modules?|kubernetes|provision\w*"),
    "jenkins": _words(r"cheat ?sheet|ci|cd|continuous|continua|pipelines?|devops|builds?|automation|deployment|jenkinsfile|plugins?|servers?"),
    "kafka": _words(r"apache|stream\w*|messaging|brokers?|events?|topics?|distributed|consumers?"),
}


def text_of(row):
    return row["title"] + " " + (row.get("note") or "")


def relevant(key, text):
    if key not in _CONTEXT:
        return True
    return bool(_CONTEXT[key].search(text)) and not _FICTION.search(text)


def talk(row):
    if row["site"] not in ("archive", "peertube"):
        return False
    return bool(re.search(r"(?i)\b(?:talk|meeting)\b", row["title"]) or _EVENT.search(text_of(row) + " " + row.get("author", ""))
                or re.match(r"^(?:[A-Z]{2,6} )+[\w ]{2,30} 20\d\d\s+[-–—]", row["title"]))


def lesson(text):
    return bool(_GUIDE.search(text) or _COURSE.search(text))


def level(row):
    title = row["title"]
    if talk(row):
        return 0
    if row.get("kind") == "article":
        return 1
    if _CHAPTER.search(title):
        return 2
    if _COURSE.search(title) or row.get("kind") == "course":
        return 4
    if _GUIDE.search(title):
        return 3
    if row.get("kind") == "book":
        return 4
    return 3 if lesson(row.get("note", "")) else 2


_CHAPTER = _words(r"chapter|capítulo|part \d+|parte \d+|lesson \d+")


_PARENT = _words(r"latin|scouting|student projects?|wikijournal|business english|punjabi|german vocabulary|english-chinese|community college")
_EVENT_LISTING = re.compile(r"europython|\blanyrd\b|conferenza|\[[^\]]{1,60}\b20\d\d\]", re.I)
_ISSUE = re.compile(r"\[typescript\]|(?<!\w)#\d+\b", re.I)
_READING = _words(r"comic books?|macbooks?|readme\.md|reading lists?|recommended reading|what to read|lista de lecturas")
_ORGANIZATION = _words(r"(?:is|was|es|fue) (?:an?|una?) (?:[\w-]+ ){0,7}"
                       r"(?:company|business|magazine|corporation|non[ -]?profit|charity|ngo|empresa|revista|ong|organización sin ánimo de lucro)")
_STUDY = _words(r"for .{1,90} using|model for|assessment for|simplification of|"
                r"\w+-driven .{1,60}: (?:advancing|enhancing|improving)")
_EPISODE = _words(r"episodes?|episodios?|ep\.? ?\d+")
_TIMELESS = _words(r"introduction|introducción|fundamentals|fundamentos|basics|crash course|getting started|from scratch|"
                   r"desde cero|tutorial|workshop|in an hour|beginners|principiantes|overview|best practices|indexes|"
                   r"optimizer|for search|patterns|algorithms|principles")
# "DevOps for Trustworthy Smart IoT Systems": one very particular use of what was asked for.
_PARTICULAR = re.compile(r"\b(?:for|in|at|para) (?:the |an? )?(?:[A-Z]\w+ ){2,}[A-Z]\w+|\b(?:in|at) the \w+ \w+")
_NEWS = _words(r"upcoming|roadmap|new (?:in|features)|what['’]s new|release notes|novedades")


def aside(row):
    """A talk that does not set out to teach, or one very particular use: fine, but after everything else."""
    title = row["title"]
    return row["site"] in ("archive", "peertube") and not lesson(title) and bool(talk(row) and not _TIMELESS.search(title) or _PARTICULAR.search(title))


def chapter(title, parent):
    return not _PARENT.search(parent) and not _DRAFT.search(title)


def useful(row, query=""):
    site, title, text = row["site"], row["title"], text_of(row)
    # Ignore phonetic transcriptions and isolated mathematical symbols.
    prose = re.sub(r"/[^/\s]{1,40}/", "", text) if site == "wikipedia" else text
    letters = [c for c in unicodedata.normalize("NFKC", prose) if c.isalpha()]
    foreign = [c for c in letters if "LATIN" not in unicodedata.name(c, "")]
    if len(foreign) > 1 or foreign and foreign[0] not in "μπλΔΣ":
        return False
    # A repository that does not even say what it is has nothing to learn from. A short title of a video may be enough.
    if row.get("lang") not in (None, "", "es", "en") or not row.get("lang") and (language(text) in (("", "?") if site == "github" else ("",))):
        return False
    if _ISSUE.search(title) or _EVENT_LISTING.search(text) or row.get("lang") and _OTHER.search(text):
        return False
    if _SOLD.search(text) or re.search(r"(?i)\b(?:draft|borrador)\b", title):
        return False
    if re.search(r"(?i)\b(?:early draft|is a draft|en borrador|work in progress|page (?:is )?under construction|página en construcción)\b", text):
        return False
    if site == "wikipedia":
        lead = re.split(r"[.!?]\s", row.get("note") or "", maxsplit=1)[0]
        # Some product pages define both the maker and the product in the lead.
        dual = re.search(r"(?i)\band is (?:also )?an? ", lead)
        if re.match(r"(?i)list of |lista de ", title) or _ORGANIZATION.search(lead) and not dual:
            return False
    if site in ("wikibooks", "wikiversity"):
        if "/Applications/" in text:
            return False
        if re.search(r"(?i)\b[b-c][12]\b", query) and re.search(r"(?i)\b(?:elementario|elementary|a1|a2)\b", title):
            return False
        return chapter(text, title.partition(" · ")[2])
    if site == "github":
        repo = text + " " + row.get("ref", "")
        if _READING.search(text) or _READING.search(title.replace("-", " ")):
            return False
        if re.search(r"(?i)\bpwa\b", repo) and not re.search(r"(?i)\b(?:basics|concepts|tutorial)\b", text):
            return False
        return lesson(text) and not _PROJECT.search(repo) and not _SOLD.search(repo)
    if site in ("archive", "peertube"):
        if re.search(r"(?i)\bcourse (?:materials|files)\b.{0,50}\b(?:virtual machine|vm image|disk image)\b", text):
            return False
        if _PAPER.search(text) or _RESEARCH.search(text) and not lesson(title):
            return False
        # "Learning" in "machine learning" is not evidence of a lesson.
        if _STUDY.search(title) and not lesson(re.sub(r"(?i)\b(?:machine|deep|reinforcement) learning\b", "", title)):
            return False
        if _OLD.search(title) or _SHOW.search(text):
            return False
        if _EPISODE.search(text) and not (lesson(text) or re.search(r"(?i)\b(?:covers|explains|explica|enseña)\b", text)):
            return False
        if not re.search(r"(?i)\b(?:history|historia)\b", query) and re.search(r"(?i)19[2-7]\ds?.*film|film.*19[2-7]\d", text):
            return False
        if talk(row):
            years = re.findall(r"(?<!\d)(?:19|20)\d\d(?!\d)", str(row.get("year", "")) + " " + text)
            old = years and min(map(int, years)) <= date.today().year - 5
            if _OLD.search(text) or old and (_NEWS.search(text) or not _TIMELESS.search(text.replace("_", " "))):
                return False
    return True


def limited(rows, limit=8):
    out, talks = [], 0
    for row in rows:
        if talk(row):
            if talks >= 2:
                continue
            talks += 1
        out.append(row)
        if len(out) == limit:
            break
    return out
