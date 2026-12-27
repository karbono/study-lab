"""What somebody asks for, in plain words: what it is about, what it must not have, and how it is said in English.

"cómo hacer pan con queso sin panificadora" is about bread and cheese. The rest of the words are not a subject,
and asking a catalogue for all of them finds nothing.
"""
import re
import unicodedata

_WORD = re.compile(r"[\w+#.-]{1,30}")
# Words that join others or say what somebody wants to do, not about what.
_LOOSE = frozenset("""
a al algo algun alguna ante antes aprende aprender aqui asi bien cada casa cero como con conocer crear cual cuales cualquier cuando
de del desde donde el ella ellos empezar en entender entre era es esa ese eso esta estar este esto facil facilmente gusta gustaria hacer hacerlo hago
hasta hay la las lo los mas me mejor mejorar mi mis mucho muy nada necesito ni no nos o para paso pasos pero poco poder por porque puedo que quiero
rapido saber se ser si sin sobre solo son su sus tener tipo todo tu un una unas uno unos usando usar utilizar ver y ya yo
about all am an and any are as at be best better by can could do does easy easily for from get good have home how i in into is it its know learn like make making
me my need no of on or our out some step steps that the their them this to understand us use using want way we what when where which who why will with without you your
""".split())
# How many words what is left out may take: "sin panificadora", "without a bread machine".
_WITHOUT = {"sin":1,"without":2,"sense":1,"sans":1}
_ARTICLES = {"a","an","el","la","los","las","the","un","una","any","ningun","ninguna"}
_MARKS = re.compile(r"[\u0300-\u036f]")


def fold(text):
    return _MARKS.sub("",unicodedata.normalize("NFD",str(text or "")).casefold())


_ELSEWHERE = frozenset("curs cours amb vull aprendre apprendre pour avec les des une et dans cuina cuisine".split())


def without(word,words):
    """Whether a word says "without" here. "Sense" and "sans" are Catalan and French: in English one is a word and the other a kind of letter."""
    return word in _WITHOUT and (word not in ("sense","sans") or bool(_ELSEWHERE.intersection(words)))


def subject(text,most=6):
    """The words that say the subject, as they were written. All of them when nothing else is left."""
    words = [w.strip(".-") for w in _WORD.findall(str(text or ""))]
    # "C" and "R" are whole names. Any other letter on its own says nothing.
    words = [w for w in words if len(w)>1 or w in ("C","R")]
    core,skip,said = [],0,[fold(w) for w in words]
    for w in words:
        plain = fold(w)
        if without(plain,said):
            skip = _WITHOUT[plain]
        elif plain in _LOOSE and not (w.isupper() and not str(text).isupper()):
            skip = skip if plain in _ARTICLES else 0
            continue
        elif skip:
            skip -= 1  # "without a bread machine": what it must not have is not what it is about
        else:
            core.append(w)
    return list(dict.fromkeys(core or words))[:most]


def short(text,most=40):
    """The same words up to a length, never cut in the middle nor left hanging in a "with" or a "without"."""
    words = " ".join(str(text or "").split())
    if len(words)<=most:
        return words
    kept = words[:most+1].rsplit(" ",1)[0][:most].split()
    while len(kept)>1 and fold(kept[-1]) in _LOOSE:
        kept.pop()
    return " ".join(kept)


def excluded(text):
    """What was asked to be left out: "sin panificadora"."""
    words,out = [fold(w).strip(".-") for w in _WORD.findall(str(text or ""))],[]
    for n,w in enumerate(words):
        if without(w,words):
            rest = words[n+1:]
            while rest and rest[0] in _ARTICLES:
                rest = rest[1:]
            some = []
            for x in rest[:_WITHOUT[w]]:
                if x in _LOOSE:
                    break
                some.append(x)
            if some:
                out.append(" ".join(some))
    return out


def _stem(word):
    """Enough to see that "panes" and "pan", or "breads" and "bread", are the same word."""
    return re.sub(r"(?<=\w{3})(?:es|s)$","",word)


def says(text,word):
    """Whether a text names a word. "pan" is not in "panel"; "kubernetes" is in "learn_kubernetes"."""
    text,word = re.sub(r"[_\W]+"," ",fold(text)),re.sub(r"[_\W]+"," ",fold(word)).strip()
    if not word:
        return False
    if len(word)>=6 and " " not in word:
        return word in text
    if " " in word:
        return f" {word} " in f" {text} "
    return any(w==word or _stem(w)==_stem(word) for w in text.split())


def share(text,ways):
    """How much of the subject a text names, from 0 to 1, in the language where it names most."""
    return max((sum(says(text,w) for w in way)/len(way) for way in ways if way),default=0)


def _entry(page):
    """The English name of one encyclopaedia page, when it is about one thing."""
    link = (page.get("langlinks") or [{}])[0]
    name = link.get("title") or link.get("*") or ""
    if not name or "disambiguation" in (page.get("pageprops") or {}):
        return ""
    return re.sub(r"\s*\([^)]*\)$","",name)


def _spans(text,core):
    """Pieces of the text that begin and end in words of the subject: "bases de datos", "república romana"."""
    words,mine = [w.strip(".-") for w in _WORD.findall(str(text or ""))],set(core)
    said = [fold(w) for w in words]
    out = []
    for n in range(len(words)):
        for m in range(n,min(n+5,len(words))):
            if words[n] in mine and words[m] in mine and not any(without(fold(w),said) for w in words[n:m]):
                out.append(words[n:m+1])
    return sorted(out,key=len,reverse=True)[:40]


def _initials(name):
    return "".join(w[0] for w in fold(name).split() if w not in _LOOSE)


def english(text,core,ask):
    """Ways to say the subject in English, the fullest first, from the links between the Spanish and the English Wikipedia.

    ask(titles) returns the reply of the encyclopaedia. A name that is already the same in English needs nothing."""
    title = lambda ws: " ".join(ws)[:1].upper()+" ".join(ws)[1:]
    spans = _spans(text,core)
    found = ask([title(x) for x in spans]).get("query",{}) if spans else {}
    pages = {p["title"]:p for p in found.get("pages",[])}
    moved = {x["from"]:x["to"] for k in ("normalized","redirects") for x in found.get(k,[])}
    said = {}
    for span in spans:
        if set(span)&set(said):
            continue
        name = title(span)
        for _ in range(3):
            name = moved.get(name,name)
        if len(span)==1 and len(span[0])<4 and not fold(name).startswith(fold(span[0])) and _initials(name)!=fold(span[0]):
            continue  # "cd" leads to cadmium, "ia" does to "Inteligencia artificial"
        name = _entry(pages.get(name,{}))
        # "Kafka" is a program and also a writer: a word that is already in the name stays as it is.
        if name and not (len(span)==1 and fold(span[0]) in fold(name)):
            new = [x for x in re.findall(r"[\w+#-]{2,30}",name) if fold(x) not in _LOOSE][:3]
            if new:  # "Home" says nothing on its own
                said.update({w:new if n==0 else [] for n,w in enumerate(span)})
    if not said:
        return []
    full = list(dict.fromkeys(x for w in core for x in said.get(w,[w])))[:6]
    sure = list(dict.fromkeys(x for w in core for x in said.get(w,[])))[:6]
    return [full,sure] if sure!=full else [full]
