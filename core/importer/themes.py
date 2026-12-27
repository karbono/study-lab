"""What a request is about: which subjects it has, whether they belong together and how each one is called.

"devops linux ci cd platform engineer" is four subjects, not six words that a book must have at once.
"devops con carpinteria" is two courses. Nothing here uses the network.
"""
from dataclasses import dataclass, field
import difflib
import json
from pathlib import Path
import re

import asked
import community
from words import (_ANYWHERE, _ASIDE, _DOUBLE, _ENGLISH, _FAMILY, _KIN, _MORE, _PEOPLE, _PLAIN, _SENSE, _SPOKEN, _TABLE, _WEAK)


@dataclass(frozen=True)
class Theme:
    id: str
    es: str
    en: str
    names: tuple          # everything it is called, folded, the most used first
    forum: tuple = ()
    vague: bool = False
    tool: bool = False
    parts: tuple = ()
    docs: tuple = ()

    def label(self, lang):
        return self.es if lang == "es" else self.en


def plain(text):
    """Folded, with one space between words. "CI/CD", "ci-cd" and "ci cd" are the same; "C++", "C#" and ".NET" keep their marks."""
    return " ".join(x for x in re.sub(r"[^\w+#.]+|_", " ", asked.fold(text).replace("java script", "javascript")).split() for x in [x.rstrip(".") if x != "." else ""] if x)


def _load():
    out = {}
    for line in _TABLE.strip().splitlines():
        ident, es, en, more, forum, flags, parts, docs = line.split("|")
        # "MySQL y MariaDB" is how it is shown, not something that is written.
        names = [n for n in (en, es, *more.split(";")) if n and not re.search(r" (?:y|and) ", n) or n in more.split(";") and n]
        out[ident] = Theme(ident, es, en, tuple(dict.fromkeys(n if n in ("C", "R", "Go") else plain(n) for n in names)), tuple(forum.split(":", 1)) if forum else (),
                           "vague" in flags, "tool" in flags, tuple(filter(None, parts.split(","))), tuple(filter(None, docs.split(","))))
    return out


THEMES = _load()
# One letter, or a verb in English, only counts written as the name it is.
_EXACT = {n: t for t in THEMES.values() for n in t.names if n in ("C", "R", "Go")}
_NAMES = {n: t for t in THEMES.values() for n in t.names if n not in _EXACT}
_LONGEST = max(len(n.split()) for n in _NAMES)

_LANGUAGES = frozenset("english spanish french german italian japanese portuguese chinese russian arabic catalan korean".split())


def _vocabulary():
    """What each word is about, for the many trades, sports and arts that nobody would list here."""
    try:
        return json.loads(Path(__file__).with_name("fields.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


_BIG = _vocabulary()
_FIELD, _SAID = {}, {}
for _source in (_BIG, community.SUBJECTS, _MORE):
    for _name, _words in _source.items():
        if _name == "double":
            continue
        for _w in (plain(x) for x in (_words.split() if isinstance(_words, str) else [*_words.get("es", ()), *_words.get("en", ())])):
            (_SAID if " " in _w else _FIELD)[_w] = "languages" if _name in _LANGUAGES else _name
# Said in several words, and not what each word says on its own.
_PHRASES = {
    "business": "redes sociales;red social;social media;social networks;social network;recursos humanos;gestion de proyectos;project management;marketing digital;digital marketing;growth hacking;comercio electronico", "cooking": "cast iron pan;cast iron skillet;cast iron cookware;wood fired;ruby chocolate;vegetables pickling;ice cream;masa madre;pan de molde;kitchen knives;aceite de oliva",
    "crafts": "punto de cruz;cross stitch;red de pesca", "history": "historia de roma;segunda guerra mundial;world war;edad media;middle ages;ruta de la seda", "astronomy": "agujeros negros;black holes;agujero negro", "nature": "", "health": "primeros auxilios;first aid", "mechanics": "aire acondicionado;motor de coche",
    "physics": "mecanica cuantica;quantum mechanics;fisica cuantica", "music": "bajo electrico;produccion musical;music production", "fitness": "artes marciales;martial arts;pesas", "electronics": "energia solar;placas solares;solar panels", "money": "bolsa de valores;educacion financiera;personal finance;stock market", "pets": "python regius;ball python;serpiente piton",
    "travel": "isla de java;java island;camino de santiago", "psychology": "lenguaje corporal;body language", "literature": "franz kafka;kafka la metamorfosis", "chess": "aperturas de ajedrez", "words": "", "religion": "", "sign": "",
}
for _w, _name in (("rust", "metalwork diy gardening mechanics"), ("python", "pets biology"), ("helm", "outdoors fitness"), ("ruby", "crafts cooking metalwork"), ("ember", "cooking")):
    if _w in _NAMES:
        _DOUBLE |= {_w}
        _SENSE[_w] = " ".join(filter(None, (_SENSE.get(_w), _name)))
_SAID.update({plain(p): name for name, all_ in _PHRASES.items() for p in all_.split(";") if p})
_TIES = frozenset("para for de del of en in sobre aplicado aplicada aplicados aplicadas applied a al to contra usando using mediante dentro inside from desde".split())
_JOINS = frozenset("y e and u o or mas plus ademas tambien also junto mientras while alongside whilst during durante".split())
# Many words that only say "and": as they are, they would pass for a subject or for a tie.
_AND = re.compile(r"(?i)\s(?:y\s+)?(?:mientras(?:\s+que)?|while|whilst|alongside|adem[aá]s\s+de(?:l)?|junto\s+(?:con|a)|a\s+la\s+vez\s+que|al\s+mismo\s+tiempo\s+que|al\s+tiempo\s+que|as[ií]\s+como|y\s+(?:tambi[eé]n|adem[aá]s|de\s+paso|a\s+la\s+vez)|as\s+well\s+as|along\s+with|together\s+with|at\s+the\s+same\s+time\s+as|and\s+(?:also|then))\s")
# What the person already knows, or does not want, is not what the course is about: "para gente que ya sabe JavaScript", "timers en lugar de cron".
_GIVEN = re.compile(r"(?i)(?:\b(?:que\s+|quienes\s+)?ya\s+(?:se|s[eé]|sabe\w*|conoce\w*|conozco|domina\w*|maneja\w*|usa\w*)|\b(?:sabiendo|conociendo|dominando)(?:\s+ya)?|\b(?:who|that|if|i|we|you|they)?\s*(?:already\s+(?:know\w*|use\w*|master\w*))|"
                    r"\b(?:sin|con|without|with|no)\s+(?:any\s+|ning[uú]n\s+|tener\s+)?(?:conocimientos?(?:\s+(?:previos?|b[aá]sicos?))?|experiencia(?:\s+previa)?|nociones(?:\s+previas)?|(?:prior\s+|previous\s+|basic\s+)?(?:knowledge|experience|background))(?:\s+(?:de|en|con|of|in|with))?)"
                    r"\b(?:[^,;.()]|\.(?=\w))*?(?=[,;()]|\.(?!\w)|\s(?:para|con|pero|(?:[ye]\s+)?(?:ahora\s+)?(?:me\s+gustar\w+|quier\w+|quisier\w+|necesit\w+|busc\w+|ens[eé][nñ]a\w*)|for|with|but|(?:(?:and|so)\s+)?(?:(?:i|we|he|she|they)\s+)?(?:now\s+)?(?:want|need|would|teach)\w*|unas?\s+\d+|\d+\s*h)\b|$)|"
                    r"\b(?:en\s+(?:lugar|vez)\s+de|instead\s+of|rather\s+than)\s+(?:usar\s+|using\s+|el\s+|la\s+|the\s+)?[\w.+#-]+")
_WITHOUT_KNOWING = re.compile(r"(?i)\b(?:sin|without|no|con|with)\s+(?:any\s+|ning[uú]n\s+|tener\s+)?(?:prior\s+|previous\s+|basic\s+)?(?:conocimientos?|experiencia|nociones|knowledge|experience|background)(?:\s+(?:previ[oa]s?|b[aá]sic[oa]s?))?(?:\s+(?:de|en|con|of|in|with)\b)?")
_BREAK = re.compile(r"[,;\n|•·]|\s[+/&-]\s|\.\s")


@dataclass
class Atom:
    field: str = ""        # "" when nobody here knows the word
    theme: Theme = None
    word: str = ""         # as it was written
    at: int = 0            # first token
    end: int = 0
    typed: str = ""        # when it was corrected
    known: bool = True

    def label(self, lang):
        # "iptables" is looked for with the firewalls, but it is shown as what was asked.
        if self.theme and self.theme.id == "firewall" and not modifier(self):
            return self.word
        return self.theme.label(lang) if self.theme else self.word


@dataclass
class Request:
    units: list = field(default_factory=list)       # each a list of atoms: more than one theme means both at once
    sides: list = field(default_factory=list)       # what does not belong together, each side a list of units
    verdict: str = "ok"                             # ok, apart (two courses), doubt (it has to be asked), nothing (no subject in it)
    fixed: dict = field(default_factory=dict)
    left: list = field(default_factory=list)        # subjects beyond the ones that are looked for at once
    unknown: list = field(default_factory=list)

    @property
    def computing(self):
        return any(a.field == "it" or a.theme for u in self.units for a in u)


def _words_of_paths():
    """The words of the routes: details of a computer subject, as "ingress" or "cuantiles"."""
    try:
        data = json.loads((Path(__file__).with_name("paths.json")).read_text("utf-8"))
    except (OSError, ValueError):
        return frozenset()
    out = set()
    for item in data["paths"]:
        for part in ("queries",):
            for texts in item.get(part, {}).values():
                out.update(w for t in texts for w in plain(t).split() if len(w) > 2)
    return frozenset(w for w in out if w not in _FIELD and w not in _ASIDE and w not in asked._LOOSE)


_DETAIL = _words_of_paths()  # they are known, but they decide nothing: "tuning" is also said of a bicycle
for _w in [w for w in _SAID if w in _NAMES]:
    del _SAID[_w]
_STEMS = {asked._stem(w): f for w, f in _FIELD.items() if len(w) > 3}
_SINGLE = sorted({n for n in _NAMES if " " not in n and len(n) > 4} | {w for source in (community.SUBJECTS, _MORE) for words in source.values() for w in words.split() if len(w) > 5})


def _roots():
    """Beginnings that belong to one field only: "vidri" is glass, whatever comes after it."""
    out = {}
    for w, f in _FIELD.items():
        for n in range(5, len(w) + 1):
            out[w[:n]] = f if f != "it" and out.get(w[:n], f) == f else ""
    return out


_ROOTS = _roots()
_CURATED = frozenset(plain(w) for source in (community.SUBJECTS, _MORE) for words in source.values() for w in words.split()) | frozenset(_SAID)


def _weight(a):
    """How sure its field is: a subject, a word chosen by hand or several words, one of the big list, a relative of one, a nationality."""
    word = asked.fold(a.word)
    if a.theme:
        return 4
    if a.field in _TONGUES:
        return 0
    if a.typed or word in _CURATED or " " in word:
        return 3
    return 1 if word not in _FIELD and asked._stem(word) not in _STEMS and field_of(word) == a.field else 2


def _heads(toks, atoms):
    """What each piece between "and", "with" and commas is about. A doubtful word only speaks when its piece has nothing better."""
    pieces, last = [], None
    for a in atoms:
        if last is None or _tie(toks, last, a):
            pieces.append([])
        pieces[-1].append(a)
        last = a
    out = []
    for piece in pieces:
        with_field = [a for a in piece if a.field]
        sure = [a for a in with_field if _weight(a) > 2]
        out += sure or sorted(with_field, key=lambda a: (-_weight(a), a.at))[:1]
    return out


def field_of(word):
    word = asked.fold(word)
    if len(word) < 3 or word in _FIELD:
        return _FIELD.get(word, "")
    if found := _STEMS.get(asked._stem(word)):
        return found
    # A relative of a word that is known: most of it is the same, and no other field begins like that.
    size = max(5, len(word) * 2 // 3)
    if len(word) > 6 and word not in _PLAIN and (found := _ROOTS.get(word[:size])):
        return found
    # "palinologia", "limnology": some science. "toneleria": some trade.
    return "science" if re.search(r"(?:logia|logy|grafia|graphy|nomia|nomy|metria|metry)$", word) and len(word) > 8 and not re.search(r"^(?:tecno|techno|metod|method|termin|crono|chrono|ideo|topo)", word) \
        else "crafts" if re.search(r"(?:[lnrt]eria|smithing|making)$", word) and len(word) > 7 and not re.search(r"^(?:ingenier|bateri|materi|galeri|loteri|decision|film)", word) else ""


def _known(word):
    """A name with its version stuck to it is that name: "python3", "rhel10"."""
    if word in _NAMES:
        return word
    bare = re.sub(r"\d+(?:\.\d+)*$", "", word)
    return bare if bare != word and len(bare) > 2 and bare in _NAMES else ""


def _corrected(word):
    """"kuberentes" is kubernetes. Only a word that nobody knows, and only when one name is clearly the nearest."""
    if len(word) < 4 or any(c.isdigit() for c in word):
        return ""
    # Two letters in the wrong order, or one that is missing.
    swapped = [n for n in _SINGLE if len(n) == len(word) > 4 and n[0] == word[0] and sorted(n) == sorted(word)]
    missing = [n for n in _SINGLE if n in _NAMES and len(n) == len(word) + 1 and any(n[:k] + n[k + 1:] == word for k in range(1, len(n)))]
    for found in (swapped, missing):
        if len(found) == 1:
            return found[0]
    if len(word) < 5:
        return ""
    near = difflib.get_close_matches(word, _SINGLE, 2, .8 if len(word) > 6 else .83)
    if not near or near[0][0] != word[0] and difflib.SequenceMatcher(None, word, near[0]).ratio() < .9:
        return ""
    if near[0].startswith(word) or word.startswith(near[0]):  # another form of a word, not a mistake
        return near[0] if near[0] in _NAMES and abs(len(near[0]) - len(word)) == 1 else ""
    # The names of programs are unlike any other word. The ones of a hobby are not, so they have to be nearer.
    return near[0] if near[0] in _NAMES or difflib.SequenceMatcher(None, word, near[0]).ratio() > .87 else ""


def _tokens(text):
    """(written, folded, whether something before it separates it from the previous one)"""
    out, last = [], 0
    text = re.sub(r"(?i)\b(node|next|react|vue|express|nuxt|alpine|nest)\.js\b", r"\1js", re.sub(r"(?i)\bjava script\b", "JavaScript", str(text or "")))
    for m in re.finditer(r"[\w+#.]*[\w#][\w+#.]*", text):
        between, last = text[last:m.start()], m.end()
        written = m.group().strip("_").rstrip(".")
        ended = m.group() != m.group().rstrip(".") and m.end() < len(text)
        simple = plain(written)
        glued = [x for x in re.split(r"(?<![+])\+(?=[^\W\d_])|(?<=\+\+)\+(?=\w)", written) if x]
        if len(glued) > 1 and all(_known(plain(x)) or field_of(plain(x)) for x in glued):  # "docker+kubernetes"
            out += [[x, plain(x), k > 0 or bool(_BREAK.search(between)), False] for k, x in enumerate(glued)]
            continue
        if len(written) > 15 and sum(c.isdigit() for c in written) > 3 or re.fullmatch(r"[0-9a-f]{4,}", written) and re.search(r"\d", written) and re.search(r"[a-f]", written) and not re.fullmatch(r"ed\d+", written):
            continue  # a key or an identifier
        if simple:
            out.append([written, simple, bool(_BREAK.search(between)) or bool(out and out[-1][3]), ended])
    # "foo+bar" is two words; "C++" and "security+" are one.
    return out


def _atoms(text):
    toks, atoms, n = _tokens(text), [], 0
    skip = _without(toks)
    # From "for people who..." to the end of that piece.
    for k, t in enumerate(toks):
        if k and t[1] in ("para", "for", "pensado", "aimed") and any(x[1] in _PEOPLE for x in toks[k + 1:k + 4]) and any(x[1] in _NAMES or field_of(x[1]) for j, x in enumerate(toks[:k]) if j not in skip):
            m = k
            while m < len(toks) and (m == k or not toks[m][2]) and toks[m][1] not in ("con", "with", "sin", "without") and not (toks[m][1] in ("y", "and") and m + 1 < len(toks) and _known(toks[m + 1][1]) and not any(_known(x[1]) or field_of(x[1]) not in ("", "it") for x in toks[k + 1:m])):
                skip.add(m)
                m += 1
    lone = lambda i: toks[i][0] in ("C", "R") or toks[i][1] in ("c", "r") and i and toks[i - 1][1] in ("con", "en", "with", "in", "lenguaje") or toks[i][1] == "go" and (i + 1 == len(toks) or toks[i + 1][1] not in asked._LOOSE - {"desde", "from", "para", "for", "y", "and"}) and (toks[i][0] != "GO" or text.isupper())
    while n < len(toks):
        if n in skip:
            n += 1
            continue
        for size in range(min(_LONGEST, len(toks) - n), 0, -1):
            span = toks[n:n + size]
            if any(t[2] for t in span[1:]) or skip & set(range(n, n + size)):
                continue
            name = " ".join(t[1] for t in span)
            if size > 1 and name in _SAID:
                atoms.append(Atom(_SAID[name], None, " ".join(t[0] for t in span), n, n + size))
                break
            theme = _NAMES.get(name) if size > 1 else _NAMES.get(_known(name)) or (_EXACT["Go" if name == "go" else name.upper()] if lone(n) else None)
            if theme and not (size == 1 and name in _ASIDE):
                atoms.append(Atom(_theme_field(theme), theme, " ".join(t[0] for t in span), n, n + size))
                break
        else:
            size, (written, name, *_) = 1, toks[n]
            if name in asked._LOOSE or _aside(toks, n) or not re.search(r"[^\W\d_]", name) or len(name) < 2:
                n += 1
                continue
            atoms.append(Atom(field_of(name), None, written, n, n + 1, known=name in _DETAIL or bool(field_of(name))))
        n += size
    return toks, atoms


_TONGUES = frozenset(("languages",))


def _aside(toks, n):
    """What does not say the subject. "Curso de Python en francés" is about Python; "inglés para informáticos" is about English."""
    word, before, after = toks[n][1], toks[n - 1][1] if n else "", toks[n + 1][1] if n + 1 < len(toks) else ""
    if field_of(word) in _TONGUES:
        return before in ("en", "in")
    if word in ("video", "videos", "libros", "proyectos"):
        return before not in _JOINS and after not in _JOINS and len(toks) > 1
    return word in _ASIDE


def _theme_field(theme):
    return {"ai": "ai", "machine-learning": "datascience", "data-science": "datascience"}.get(theme.id, "it")


def _without(toks):
    """The tokens that say what must not be there: "sin gluten ni lactosa", "sin usar frameworks externos"."""
    out, words = set(), [t[1] for t in toks]
    for n, w in enumerate(words):
        if n in out or not asked.without(w, words):
            continue
        out.add(n)
        room, m = asked._WITHOUT[w], n + 1
        while m < len(words) and not toks[m][2]:
            if words[m] in asked._ARTICLES or words[m] in ("usar", "using", "uso", "use", "need", "necesidad", "tener"):
                room = max(room, 2 if words[m] not in asked._ARTICLES else room)
            elif words[m] in ("ni", "nor", "or", "o") or words[m] in ("de", "of") and m > n + 1:
                room = max(room, 1)
            elif words[m] in asked._LOOSE or not room:
                break
            else:
                room -= 1
            out.add(m)
            m += 1
    return out


def _tie(toks, a, b):
    """How two things are joined: "tied" (seguridad en docker), "listed" (pan, sql), "with" (sql con python) or "" (sql python)."""
    a, b = (a, b) if a.at < b.at else (b, a)
    between = toks[a.end:b.at]
    words = {t[1] for t in between}
    if any(t[2] for t in toks[a.end:b.at + 1]) or words & _JOINS:
        return "listed"
    if words & {"con", "with"}:
        return "with"
    # "monitorizar kubernetes": a verb and what it is done to.
    return "tied" if words & _TIES or not between and re.search(r"(?:izar|ear|trar)$", asked.fold(a.word)) else ""


def _together(a, b, tie):
    """ok, apart or doubt, for two different fields."""
    one, two = a.field, b.field
    if not one or not two:
        return "ok"  # nobody here knows that word: whoever asks outside will tell
    if one == two or any(one in f and two in f for f in _FAMILY):
        return "ok"
    if {one, two} == {"health", "cooking"} and re.match(r"(?:nutri|diet|aliment|food)", asked.fold((a if one == "health" else b).word)):
        return "ok"
    if {one, two} & _TONGUES and not {a.theme, b.theme} - {None}:
        return "ok"  # Italian cooking, Russian literature
    if any(x.theme and y.field in _KIN.get(x.theme.id, "").split() for x, y in ((a, b), (b, a))):
        return "ok"
    tool = next((x for x in (a, b) if x.theme and x.theme.tool), None)
    if tool:
        other = b if tool is a else a
        if other.field in _FAMILY_SCIENCE or tie == "tied":
            return "ok"
        return "doubt" if other.field in _ANYWHERE else "apart"
    if {one, two} & _ANYWHERE:
        return "ok" if tie == "tied" else "doubt"
    return "doubt" if tie == "tied" else "apart"


_FAMILY_SCIENCE = frozenset("math stats physics chemistry biology astronomy electronics datascience ai it geography science".split())


def _drop_double(toks, atoms):
    """"red de pesca", "kafka y la literatura": a name with two meanings follows the rest of the request."""
    double = lambda a: a.theme and a.end - a.at == 1 and asked.fold(a.word) in _DOUBLE
    sure = [a for a in atoms if a.theme and not double(a) or not a.theme and a.field in ("it", "ai", "datascience")]
    other = [a for a in atoms if not a.theme and a.field not in ("", "it", "ai", "datascience") and asked.fold(a.word) not in _WEAK]
    if sure:
        for a in atoms:
            if not a.theme and asked.fold(a.word) in _WEAK:
                a.field = ""
        return atoms
    for a in atoms:
        if double(a) and other:
            near = next((x for x in other if x.field in _SENSE.get(asked.fold(a.word), "").split()), None) or min(other, key=lambda x: abs(x.at - a.at))
            # "helm y bordado" is a list, and embroidery says nothing of any helm.
            if near.field in _SENSE.get(asked.fold(a.word), "").split() or _tie(toks, a, near) == "":
                a.theme, a.field = None, near.field
    return atoms


def _own(word):
    """A subject that is not in the table, by its own name: "kustomize"."""
    return Theme(plain(word), word, word, (plain(word),), ("stackoverflow", plain(word).replace(" ", "-")), True)


# Programs that have no line in the table and are also something else, or are too rare to be guessed.
for _w in "caddy varnish squid consul nomad celery parquet crystal elixir hive forth lean netbox lilypond praat octave supercollider typst tla+ fontforge zig nim salt nushell zephyr guix gentoo".split():
    if _w not in _NAMES:
        _NAMES[_w] = _own(_w[:1].upper() + _w[1:])
for _w, _name in _BIG.get("double", {}).items():
    if _name and plain(_w) in _NAMES:
        _DOUBLE |= {plain(_w)}
        _SENSE[plain(_w)] = " ".join(dict.fromkeys((_SENSE.get(plain(_w), "") + " " + _name).split()))
_ROWS = re.compile("|".join({row[n:n + 4] for keys in ("qwertyuiop", "asdfghjkl", "zxcvbnm", "qazwsxedcrfv") for row in (keys, keys[::-1]) for n in range(len(row) - 3)}))


# Names of programs that look like an address.
_DOTTED = frozenset("asp.net vb.net ado.net ml.net socket.io draw.io".split())


# What a product is, said next to its name: "bases de datos mysql".
_KINDS = {"networking": "cisco mikrotik juniper", "databases": "postgresql mysql sqlserver oracle mongodb redis sqlite duckdb clickhouse cassandra neo4j influxdb",
          "containers": "docker podman lxc", "cloud": "aws azure gcp openstack",
          "virtualization": "proxmox vmware", "monitoring": "prometheus grafana zabbix", "os": "linux windows bsd nixos",
          "iac": "terraform opentofu ansible puppet chef saltstack pulumi"}


def _kind_of(a, b):
    return a.theme.id == "programming" or b.theme.id in _KINDS.get(a.theme.id, "").split() and plain(a.word) in {plain(a.theme.es), plain(a.theme.en), *_GENERIC}


_GENERIC = frozenset("red|redes|network|networks|networking|base de datos|bases de datos|database|databases|contenedor|contenedores|container|containers|nube|cloud|monitoring|virtualization|sistema operativo|operating system".split("|"))


def _mashed(word):
    """Keys pressed at random: "asdfgh", "hjkl"."""
    return len(word) > 3 and word.isalpha() and bool(m := _ROWS.search(word)) and (len(word) < 8 or len(_ROWS.sub("", word)) < len(word) / 2) and m.group() != "erty" and not re.search(r"^(?:propert|libert|expert|w?powert)", word)


def read(text, most=5, learn=None):
    """The whole request understood. learn(words), when given, says the field of the words that nobody here knows."""
    asked_for = Request()
    if re.search(r"^\s*(?:/[\w.-]+){2,}|^\s*[A-Za-z]:\\|^\s*[{\[]|\b(?:SELECT|DELETE FROM|INSERT INTO|UPDATE)\b.*[=*;]|^\s*(?:sudo|curl|kubectl|docker|helm|systemctl)\s(?:.*\s)?(?:--?|/)\w", str(text or "")):
        asked_for.verdict = "nothing"  # a path, a command or a piece of code that was pasted by mistake
        return asked_for
    if re.fullmatch(r"\s*(?:https?://|www\.)\S+\s*", str(text or "")) or re.fullmatch(r"\s*[\w.-]+\.(?:com|org|net|io|es|dev)(?:/\S*)?\s*", str(text or "")) and plain(text) not in _DOTTED:
        asked_for.verdict = "link"
        return asked_for
    # One piece with letters, numbers and signs is a password, not a subject.
    if re.fullmatch(r"\s*(?=\S*[a-z])(?=\S*[A-Z])(?=\S*\d)(?=\S*[^\w\s.,/+-])\S{8,}\s*", str(text or "")) and not any(_known(w) for w in plain(text).split()):
        asked_for.verdict = "nothing"
        return asked_for
    whole = str(text or "")[:400]
    text = _GIVEN.sub(" ", whole)
    # "Curso sin experiencia previa de cocina": what looked known was the only subject there is.
    if text != whole and not _atoms(_AND.sub(" , ", text))[1]:
        text = _WITHOUT_KNOWING.sub(" ", whole)
    text = _AND.sub(" , ", text)
    toks, atoms = _atoms(text)
    atoms = [a for a in atoms if a.known or not _mashed(asked.fold(a.word))]
    # "aprender c": a letter that is all that is left.
    if not atoms and (letters := [n for n, t in enumerate(toks) if t[1] in ("c", "r") and n not in _without(toks)]):
        n = letters[0]
        atoms = [Atom("it", _EXACT[toks[n][1].upper()], toks[n][0].upper(), n, n + 1)]
    fixed = {}
    for a in atoms:
        if (not a.known or a.field and not a.theme and _weight(a) < 2) and (right := _corrected(asked.fold(a.word))) and right != asked.fold(a.word):
            theme = _NAMES.get(right)
            fixed[id(a)] = (a, a.word, a.field, a.known)
            a.typed, a.word, a.theme, a.field, a.known = a.word, right, theme, _theme_field(theme) if theme else field_of(right), True
    # A correction that breaks the request was not a mistake: "coffee roasting" is not about routing.
    # In a list ("kuberentes y carpinteria") the two were meant.
    for key, (x, word, its, known) in list(fixed.items()):
        if any(_together(x, y, tie) != "ok" for y in atoms if y is not x and y.field and (tie := _tie(toks, x, y)) != "listed"):
            x.typed, x.word, x.theme, x.field, x.known = "", word, None, its, known
            del fixed[key]
    asked_for.fixed = {word: a.word for a, word, *_ in fixed.values()}
    atoms = _drop_double(toks, atoms)
    # "Python programming" is Python, and "redes cisco" is Cisco. "Docker y programación" are two things.
    atoms = [a for a in atoms if not (a.theme and any(b.theme and b.theme is not a.theme and _kind_of(a, b) and 0 <= max(a.at - b.end, b.at - a.end) < 2 and _tie(toks, a, b) in ("", "tied") for b in atoms))]
    if not atoms or foreign(text) and not any(a.known for a in atoms):
        asked_for.verdict = "nothing"
        return asked_for
    # Next to another subject, an unknown word may be one more detail or a different course.
    if learn and (strange := [a for a in atoms if not a.known]):
        found = learn([a.word for a in strange]) or {}
        for a in strange:
            a.field = found.get(a.word, "")
            a.known = bool(a.field)
    asked_for.unknown = [a.word for a in atoms if not a.known]
    # In a list of programs, a name that is not in the table is one more: "kubernetes, helm y kustomize".
    computing = any(a.theme for a in atoms)
    for k, a in enumerate(atoms):
        if not a.theme and (a.field == "it" or not a.field and computing and k and _tie(toks, atoms[k - 1], a) == "listed" and (k + 1 == len(atoms) or _tie(toks, a, atoms[k + 1]) == "listed")):
            a.theme, a.field = _own(a.word), "it"
    asked_for.units = _units(toks, atoms)
    _weigh(asked_for, toks, atoms)
    asked_for.units, asked_for.left = asked_for.units[:most], asked_for.units[most:]
    return asked_for


_PARTS = {"backup": {"backup", "backups", "copia de seguridad", "copias de seguridad"}, "testing": {"testing", "software testing", "pruebas de software"},
          "firewall": {"firewall", "firewalls", "cortafuegos"}, "monitoring": {"alertas", "alerting"}}


def modifier(a):
    """Whether it says which part of another subject: the backups of PostgreSQL, the firewall of a router."""
    return bool(a.theme) and plain(a.word) in _PARTS.get(a.theme.id, ())


def _units(toks, atoms):
    """What is looked for apart. "seguridad en docker" is one thing; "docker, linux" and "docker linux" are two."""
    themed = [a for a in atoms if a.theme]
    if not themed:
        # A list is one search each. The words of a sentence stay together: "pan con queso".
        parts, last = [[atoms[0]]], atoms[0]
        for a in atoms[1:]:
            listed = _tie(toks, last, a) == "listed"
            parts.append([a]) if listed else parts[-1].append(a)
            last = a
        return parts if len(parts) > 2 or len(parts) == 2 and any(t[2] for t in toks) or {a.field for a in atoms if a.field} - {atoms[0].field} else [atoms]
    units, last, now = [], None, None  # now is the one that is being said
    for a in atoms:
        tie = _tie(toks, last, a) if last else ""
        listed = tie == "listed"
        if not a.theme:
            # A loose word narrows the subject it is next to.
            if now is None or listed and a.field not in ("", "it"):
                units.append(now := [])
            now.append(a)
        elif now is None or (listed or not tie and modifier(a) == modifier(last)) and any(x.theme for x in now) or listed and any(x.field not in ("", "it") for x in now):
            now = next((u for u in units if any(x.theme is a.theme for x in u)), None)
            if now is None:
                units.append(now := [a])
        elif not any(x.theme is a.theme for x in now):
            now.append(a)
        last = a
    # Only words before the first subject ("rendimiento de postgresql") belong to it.
    if len(units) > 1 and not any(x.theme for x in units[0]) and all(x.field in ("", "it") for x in units[0]):
        first = units.pop(0)
        units[0][:0] = first
    return units


def _weigh(out, toks, atoms):
    """Whether everything belongs to one course."""
    known = _heads(toks, atoms)
    worst, links = "ok", {id(a): {id(a)} for a in atoms}
    for i, a in enumerate(known):
        for b in known[i + 1:]:
            verdict = _together(a, b, _tie(toks, a, b))
            if verdict == "apart" and min(_weight(a), _weight(b)) < 2:
                verdict = "doubt"
            if verdict == "ok":
                links[id(a)].add(id(b)), links[id(b)].add(id(a))
            elif worst != "apart":
                worst = verdict
    if worst == "ok":
        return
    # Each side is what does hold together. A word that nobody knows goes with the one before it.
    sides, by = [], {id(a): a for a in atoms}
    seen = set()
    for a in known:
        if id(a) in seen:
            continue
        group, todo = [], [id(a)]
        while todo:
            x = todo.pop()
            if x not in seen:
                seen.add(x)
                group.append(by[x])
                todo += links[x]
        sides.append(sorted(group, key=lambda x: x.at))
    if len(sides) < 2:
        return  # something between them joins them: "python, estadistica y biologia"
    for a in atoms:
        if not any(a is x for x in known):
            near = min((x for s in sides for x in s), key=lambda x: abs(x.at - a.at))
            next(s for s in sides if near in s).append(a)
    out.verdict, out.sides = worst, [sorted(s, key=lambda x: x.at) for s in sides]


def said(atoms, lang):
    """A side or a unit, in words that can be searched again."""
    names = []
    for a in atoms:
        name = a.label(lang)
        if name not in names:
            names.append(name)
    text = (" + " if sum(bool(a.theme) for a in atoms) > 1 else " ").join(names)
    return text[:1].upper() + text[1:]


def guess(about):
    """The field of a page of an encyclopaedia, from its categories and its short description."""
    votes, text = {}, plain(about)
    for w in text.split():
        name = "it" if w in _COMPUTER else field_of(w) if w not in _WEAK else ""
        if name:
            votes[name] = votes.get(name, 0) + (2 if w in _CURATED or name == "it" else 1)
    if not votes:
        return ""
    best = max(votes, key=votes.get)
    return best if votes[best] > sum(votes.values()) / 3 else ""


_COMPUTER = frozenset("software informatica computacion computing computer programacion programming linux unix internet servidores server protocolos protocol redes network nube cloud computadora ordenador "
                      "datos database codigo open-source libre virtualizacion containerization devops sistemas operativos seguridad informatico microsoft google apache kubernetes".split())
_CONTEXT = re.compile(r"\b(?:software|linux|server|servidor\w*|cloud|devops|computer|comput\w+|inform[aá]tic\w+|program\w+|code|developer\w*|deploy\w*|desplieg\w*|automat\w+|open.?source|c[oó]digo|sistemas|systems|database\w*|datos|data|api|web|kubernetes|docker|github|gitlab|tutorial|"
                      r"cluster\w*|framework|library|network\w*|redes|security|seguridad|tech\w*|container\w*|contenedor\w*|pipeline\w*|engineering|ingenier[ií]a|infrastructure|infraestructura|admin\w*|scripting|python|java|javascript|aws|azure|unix|windows|git)\b", re.I)


def _hits(theme, text):
    """The names of a subject that a text says."""
    spaced, out = f" {plain(text)} ", []
    for name in theme.names:
        if name in _EXACT:
            if name == "Go":
                hit = re.search(r"(?i)\bgolang\b|\bGo (?:program|lenguaje|language|concurren)|(?:lenguaje|programa\w*|programming|learn\w*|aprend\w+)(?: en| in| with| con)? Go\b", text) or re.search(r"\b(?:Go(?:lang)?)\b(?! to\b)", text) and _CONTEXT.search(text)
            else:
                hit = re.search(rf"(?<![\w.'&-]){re.escape(name)}(?![\w+#.'&-])", text) and re.search(r"(?i)program|lenguaje|language|statistic|estad[ií]stic|compil|stdio|cran\b", text)
        else:
            hit = f" {name} " in spaced or " " not in name and (f" {name}s " in spaced or len(name) > 6 and name not in _DOUBLE and (f" {name}" in spaced or f"{name} " in spaced))
        if hit:
            out.append(name)
    return out


def called(theme, text):
    """Whether a text names a subject, by any of its names."""
    return bool(_hits(theme, text))


def fits(theme, text, technical=False):
    """The same, and with the meaning it has here: "Puppet" next to "theatre" is not a program, nor is every network of computers."""
    names = _hits(theme, text)
    if not names:
        return False
    if technical:
        return True
    if any(n in ("C", "R") for n in names) or "Go" in names and re.search(r"(?i)golang|\bgo (?:program|lang)", text):
        return True  # those already had to speak of programming
    clear = [n for n in names if n not in _DOUBLE and n not in _EXACT]
    if any(len(n) > 6 for n in clear) and not theme.vague:
        return True
    rest = f" {plain(text)} "
    for name in names:
        rest = rest.replace(f" {name} ", " ").replace(f" {name}s ", " ")
    around = {m.group().lower() for m in _CONTEXT.finditer(rest)} | {n for n in _NAMES if len(n) > 3 and n not in _DOUBLE and f" {n} " in rest}
    # A name that is an everyday word needs more company than one that is not.
    return len(around) >= (1 if clear else 2)


def foreign(text):
    """Whether a text is plainly in a language that is neither Spanish nor English."""
    letters = [c for c in str(text) if c.isalpha()]
    if sum(ord(c) > 0x24F for c in letters) * 6 > len(letters) > 0:
        return True
    words = plain(text).split()
    votes = {code: sum(w in own for w in words) for code, own in _SPOKEN.items()}
    best = max(votes, key=votes.get)
    return best not in ("es", "en") and votes[best] >= 3 and votes[best] > 1.25 * max(votes["es"], votes["en"])


_LESSON = re.compile(r"(?i)\b(?:recetas?|recipes?|cook\w*|how to|cómo|como\s+\w+[aei]r|learn\w*|course|curso|tutorial\w*|guide|gu[ií]a|handbook|manual|m[eé]todo|method|lessons?|lecci\w+|introduc\w+|principles|principios|elements|elementos|treatise|tratado|art of|arte de|history of|historia de|t[eé]cnicas?|techniques?|for beginners|principiantes|exercises|ejercicios)\b")


def speaks(text, fields, said=()):
    """Whether a text is about one of these fields, beyond the words that were looked for."""
    mine = {asked._stem(asked.fold(w)) for w in said}
    return bool(_LESSON.search(text)) or any(asked._stem(w) not in mine and w not in _WEAK and field_of(w) in fields for w in plain(text).split())


def in_english(words):
    """The words in English, when every one of them is among the most usual, or nothing."""
    out = [_ENGLISH.get(asked.fold(w)) or _ENGLISH.get(w.casefold()) for w in words]
    return out if out and all(out) else []
