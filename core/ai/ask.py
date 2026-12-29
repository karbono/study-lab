"""Questions with a short answer, taken from what the text says. The gap is always a word of its own sentence, so it can be corrected without help."""
import re

import practice

_LABEL = re.compile(r"\*\*[^*\n]{2,40}:\*\*\s*|\*\*")
_FENCE = re.compile(r"(?s)(```|~~~).*?(?:\1|\Z)")
_END = re.compile(r"(?<=[.!?])\s+(?=[¿¡`\"«]?[A-ZÁÉÍÓÚÑ])|\n+")
# What points at another sentence cannot be asked alone.
_POINTS = re.compile(r"(?i)^(?:est[aeo]s?|es[ao]s?|aquell?[ao]s?|ambos|cada un[ao]|otr[ao]s?|sus?|se\b|lo\b|la segunda|el segundo|the (?:second|first|other|same)|these|those|they|he|she|its?|their|both|such|another|each one|no\b|y\b|o\b|and|or|so)\b")
_VAGUE = re.compile(r"(?i)\b(?:figura|tabla|p[aá]gina|cap[ií]tulo|secci[oó]n|ejercicio|arriba|abajo|anterior|siguiente|figure|table|page|chapter|section|exercise|above|below|previous|following)\b")
# The orders of one exercise and its own names, and a phrase that rests on the one before.
_TASK = re.compile(r"(?i)\b(?:study|academ|demo)[-_/]|\bacademi[ac]\b|\b(?:de|la|esta) pr[aá]cticas?\b|\blaboratorio\b|\b(?:the|this) (?:practice|lab|exercise)\b|\bpractice (?:machine|vm|disk)\b|~/|/(?:srv|home|tmp|mnt)\b|^(?:por es[oa]|al rev[eé]s|as[ií]|despu[eé]s|that is why|the other way|therefore|then|for that)\b")
_DEFINES = re.compile(r"^(?:(?:El|La|Los|Las|Una?|An?|The)\s+)?(?P<x>[\w./-]+(?:\s+[\w./-]+){0,2})\s+(?:es|son|is|are)\s+(?:una?|el|la|los|las|an?|the)\s+\w")
_PLAIN = re.compile(r"(?i)^(?:parte|forma|manera|idea|cosa|punto|resultado|objetivo|paso|valor|nombre|error|part|way|idea|thing|point|result|goal|step|value|name|mistake|there|here|what|which|who|qu[eé]|quien|cual|todo|all|this|that|it|you|we)\b|\b(?:there|here|that|which|who|not|aqu[ií]|ah[ií]|que|no|se)$")
_WORDS = (re.compile(r"`([^`\n]{2,40})`"),
          re.compile(r"(?<![\w/.~-])(--[a-z][\w-]{1,24}|~?/(?:[\w.-]+/)*[\w.-]*[\w-]|[A-Z][A-Z0-9_]{1,14}(?: [A-Z]{2,14}\b)*|[a-z][\w-]*\.(?:conf|service|ya?ml|json|log|repo|cfg|ini|sh|py|tf|d))(?![\w/-])"),
          re.compile(r"(?i)\b(?:puerto|port|señal|signal|nivel|level|modo|mode)\s+(\d{1,5})\b"))

# Units, answers and verbs: many other words would fit in that gap.
_POOR = re.compile(r"[A-Z]|OK|NO|S[IÍ]|YES|NOT|AND|OR|ON|IN|IS|AS|BY|IF|VM|PC|[KMGT]I?B")
_VERB = re.compile(r"(?i)\w+(?:ar|er|ir)(?:l[aeo]s?|se)?")


# Field labels and placeholders in prompt templates are not factual prose.
_TEMPLATE = re.compile(r"(?i)\b[\w-]+\s*:\s*\[\s*[^\W\d_][^\]\n]{0,99}\](?!\()")


def template(text):
    return bool(_TEMPLATE.search(text) or re.search(r"(?i)\bWHAT\s*[,/]\s*WHERE\s*[,/]\s*HOW\s*[,/]\s*VERIFY\b",text))


def prose(text):
    """Keep independent paragraphs when another part of a page is a form."""
    return "\n\n".join(p for p in text.split("\n\n") if not template(p)).strip()


def sentences(text):
    before = ""
    for s in _END.split(_LABEL.sub("",_FENCE.sub("\n",text))):
        # A line cut in half does not begin a sentence.
        cut, before = len(before)>60 and before.rstrip()[-1:] not in ".:!?", s
        if template(s):
            before = ""
            continue
        if cut:
            continue
        s = re.sub(r"^[-*•]\s+|^\d+[.)]\s+","",s.strip())
        if (45<=len(s)<=230 and s[-1] in ".!" and re.match(r"[`\"«]?[A-ZÁÉÍÓÚÑ]",s) and "…" not in s and "..." not in s and "://" not in s and "____" not in s and s.count("`")%2==0
                and s.count("(")==s.count(")") and not re.search(r"[|{}<>]|[.!?]\s+[A-ZÁÉÍÓÚÑ]",s) and not (_POINTS.match(s) or practice._LEANS.match(s) or _VAGUE.search(s) or _TASK.search(s))):
            yield s


def _gap(s,title,es):
    """(start, end, answer) of the word to ask for. It is not in the title and is said only once."""
    spots = [(m.start("x"),m.end("x"),m["x"]) for m in [_DEFINES.match(s)] if m and not _PLAIN.search(m["x"]) and len(s)>=60 and
             (m.start("x") or all(w[0].isupper() and not re.search(r"(?i)(?:ing|[aei]r|ndo)(?:l[aeo]s?|se)?$",w) for w in m["x"].split()))]
    spots += [(m.start(1),m.end(1),m[1]) for look in _WORDS for m in look.finditer(s)]
    names = [w[:4] for w in re.findall(r"[^\W_]{3,}",title.casefold())]
    for a,b,word in spots:
        low = word.casefold()
        if len(re.findall(r"(?<!\w)"+re.escape(low)+r"(?!\w)",s.casefold()))==1 and not re.search(r"(?<!\w)"+re.escape(low)+r"(?!\w)",title.casefold()) and not any(w[:4] in names for w in re.findall(r"[^\W_]{3,}",low)) and not _POOR.fullmatch(word) and not (es and _VERB.fullmatch(word)):
            return a,b,word
    return None


def weight(answer):
    """What names a thing first; a loose word in capitals, last."""
    return 0 if re.match(r"[a-záéíóúñ][\w -]+$",answer) else 2 if re.fullmatch(r"[A-Z]{2,}",answer) else 1


def gaps(text,title,es,most=2):
    """[(question, answer)] of a passage, the first ones first."""
    out = []
    for s in sentences(text):
        if spot := _gap(s,title,es):
            a,b,word = spot
            out.append((f"{title} · "+("Completa: " if es else "Fill in: ")+(s[:a]+"____"+s[b:]).replace("`____`","____"),word))
            if len(out)==most:
                break
    return out
