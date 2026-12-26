"""Exercises that the sources already contain. Nothing is invented: every one quotes its excerpt.

Four shapes are recognised: a problem with its solution, the exercises of a chapter with its answers at the end of the book, a recorded practical lesson and a command
introduced by the sentence that says what it does. The last one also yields the terms of a list."""
from collections import Counter
from functools import lru_cache
import hashlib
import math
import re
import unicodedata
import labs

MAX_RECIPES = 5     # per chapter: enough to practise, short enough to finish
MAX_LESSONS = 3
ALIKE,CLEAR = 0.18,1.2  # how close, and how much closer than the next chapter
MAX_ASKED = 4        # exercises of a book whose answers come at the end
MAX_COMMANDS = 10
PROBLEM = re.compile(r"(?i)(?:^|› )(?:problema?|enunciado|planteamiento)$")
SOLUTION = re.compile(r"(?i)(?:^|› )(?:soluci[oó]n|solution|answer|respuesta)$")
MORE = re.compile(r"(?i)(?:^|› )(?:ver tambi[eé]n|see also)$")
ASKED = re.compile(r"(?i)^(?:(?:ejercicios|preguntas)(?: de (?:muestra|ejemplo|pr[aá]ctica|repaso|autoevaluaci[oó]n))?|(?:sample |practice |review )?(?:exercises|questions))$")
_CHAPTER = re.compile(r"(?i)^(?:cap[ií]tulo|chapter)\s+(\d{1,3})\b")
_HANDS = re.compile(r"(?i)\b(?:pr[aá]cticas?|hands-on|laboratorio|practical|workshop|walkthrough)\b")
_BLOCK = re.compile(r"(?ms)^(```|~~~)[^\n]*\n(.*?)^\1[ \t]*$")
# Linux stays first: "$ rpm -qa" must keep winning over a firewall prompt.
_LINUX_PROMPT = r"(?:\[?[\w.-]+@[\w.-]+[^$#\n]{0,30})?[$#]\s+(\S.*)"
# "cat > file" and "echo $name" are commands, not a prompt: only "FGT #" has that space.
_GEAR_PROMPT = r"(?:PS [A-Za-z]:\\[^>\n]*>|\[[^\]\n]{1,80}\] >|[\w.@:~-]{1,64}(?:\([^)\n]{1,40}\))?(?<!-)[#>$]|[A-Z][\w-]{1,40}(?: \([^)\n]{1,40}\))? #|[\w.-]+=#)\s*(\S.*)"
_PROMPT = re.compile(r"^\s*(?:"+_LINUX_PROMPT+"|"+_GEAR_PROMPT+")$")
_COMMAND = re.compile(r"[a-z][a-z0-9_+-]*(?:\.[a-z0-9]+)?")
_BACK = re.compile(r"`([^`\n]{2,80})`")
# "- -i : installs a package" and, on its own line, the example.
_TERM = re.compile(r"^\s*(?:[-•]\s+)?(\S[^:\n]{0,60}?)\s*:\s+(\S[^\n]{14,220})$")
_LINK = re.compile(r"(?i)^(?:a continuaci[oó]n|por ejemplo|en primer lugar|en segundo lugar|primero|por [uú]ltimo|finalmente|luego|despu[eé]s|ahora|for example|first|next|then|finally|now)\s*,?\s+")
_INTRO = re.compile(r"(?i)^(?:(?:el|los|la|las|este|estos|esta|the|this|these)\s+)?(?:(?:siguientes?|primer|segundo|[uú]ltimo|next|following|first|second|last)\s+)?(?:comandos?|ejemplos?|[oó]rden(?:es)?|commands?|examples?)\s+(?:s[oó]lo\s+|only\s+)?(?=\w)")
_NOT = re.compile(r"(?i)^(?:es|son|se ejecuta|se ve|est[aá]n?|ha|he|hay|aseg[uú]rate|sea|tenga?|ten|recuerda|recuerde|antes|cuando|aunque|debes|puede|una opci[oó]n|introduce|ejecuta el|utiliza el siguiente|pru[eé]b|compru[eé]balo|cr[eé]elo|h[aá]zlo|is|are|make sure|note|before|when|although|remember|you (?:can|may|should|must) (?:also )?(?:see|use the following)|run the|use the following|type|enter|try)\b")
_CUT = re.compile(r"(?i)(?:\b(?:de|del|en|el|la|los|las|un|una|con|para|por|a|y|o|que|como|of|to|in|the|a|an|with|for|and|or|as|by)|\b(?:siguientes?|following)(?: \w+)?|\b(?:de este modo|as[ií]|as follows|like this|como est[eao]))$")
# An exercise asks for an action. Other sentences before a command are comments about it.
_VERBS = """abr activ actualiz agreg al[ií]n a[ñn]ad anula apag aplic arranc asign aument averigu baj borr busc cambi cancel captur carg cerr cierr clon coloc compar compil comprim comprob comprueb
 concaten conced concat conect configur consult cont continu convert conviert copi cort cre defin descarg descomprim desactiv deshabilit desinstal desmont detect deten detien determin dupl edit ejecut elimin empaquet encend enciend
 encontr encuentr enlaz enumer env[ií] escrib establec estable evit excl[uy]+ export expuls extend extiend extra filtr finaliz form gener guard habilit identific import imprim imprime incl[uy]+ indic inici inspeccion instal
 invert inviert le[ea] limit limpi list llen localiz lanz mat mezcl mide medi modific monitor mont mostr muestr muev mover oblig obt[eé] obteng ofrec orden otorg par part permit pon poner prob prueb quit
 realiz recarg recib recuper redirig redimension reduc reemplaz registr reinici remplaz renombr repar repit restablec restaur restring retir revis revoc rota sal salir se[ñn]al separ simul sincroniz sobrescrib suspend sustitu
 termin transfer trunc un[ei] verific visualiz v[eé]r? vuelc volc""".split()
_ACTION = re.compile(r"(?i)^(?:para\s+|to\s+)?(?:(?:"+"|".join(_VERBS)+r")(?:[aeoiu]|ar|er|ir|e|[aei]n|ue|gue|que|ce|r)?(?:l[aeo]s?|se)?|"
                     r"add|allow|append|apply|assign|back up|boot|build|cancel|change|check|clean|clear|clone|close|combine|compare|compile|compress|configure|connect|convert|copy|count|create|cut|define|delete|deny|deploy|"
                     r"describe|detach|disable|display|download|drain|dump|edit|enable|expand|export|expose|extend|extract|filter|find|follow|force|format|forward|generate|get|give|grant|identify|import|initiali[sz]e|inspect|install|"
                     r"join|kill|label|launch|limit|link|list|load|locate|lock|log|look|make|mark|merge|mount|move|open|pause|perform|print|prune|publish|pull|push|query|read|reboot|record|redirect|reload|remove|rename|"
                     r"replace|resize|restart|restore|resume|retrieve|revert|roll|run|save|scale|scan|search|see|send|set|show|shut|sort|start|stop|submit|suspend|switch|sync|tag|tail|terminate|test|trace|undo|uninstall|unlock|"
                     r"unmount|unpack|update|upgrade|upload|verify|view|wait|watch|write)(?:e?s)?\b(?=\s)")
_MAY = re.compile(r"(?i)^(?:(?:tambi[eé]n\s+)?(?:puedes|podr[ií]as|puede|podr[ií]a)|you (?:can|could|may)(?: also)?)\s+")
# Sentences that lean on something said before make no sense alone.
_LEANS = re.compile(r"(?i)^(?:si (?:esto|eso|no)\b|esto|eso|as[ií]\b|por ejemplo[:,]?$|ejemplos?\b|aqu[ií]|luego|despu[eé]s|tambi[eé]n|adem[aá]s|pero|en este caso|this\b|that\b|it\b|then\b|also\b|but\b|here\b|for example[:,]?$|examples?\b|if (?:this|that|not)\b)")
_SHOWS = re.compile(r"(?i)\b(?:salida|resultado|deber[ií]as? ver|se ve as[ií]|parecid[oa]|similar|output|looks like|you should see|results? in)\b")
_LOW = re.compile(r"(?<![\w/.-])[a-z][a-z0-9_+-]+(?:\.[a-z0-9]+)?(?![\w/])")
_START = re.compile(r"(?m)^\W*(?:\d+[.)]\s*)?(?:sudo\s+)?([a-z][a-z0-9_+.-]+)(?=[\s:,]|$)")
# They are also everyday words, so prose alone does not prove that a chapter is about them.
_COMMON = set("at file cat set less more time test sort cut head tail split join find watch screen make install service host link last who kill top history type read mail su id date".split())
_FILL = set("para como desde sobre entre tus con los las del una utilizar usar gestionar crear sistema sistemas linux práctica practica comando comandos configurar archivo archivos with from your using create manage system systems command commands practice file files".split())
_SKIP = set("sudo su cd ls cat echo man exit clear nano vi vim the a an and if then else fi do done for while true false end".split())


def _words(text):
    return {w[:6] for w in re.findall(r"[^\W\d_]{4,}",text.casefold()) if w not in _FILL}


def _hash(*parts):
    return hashlib.sha256("\0".join(parts).encode()).hexdigest()[:12]


def _name(line):
    """The program of a command line, past sudo and variables."""
    for word in line.split()[:5]:
        if word=="sudo" or "=" in word or (word.startswith("-") and len(word)<4):
            continue
        if re.fullmatch(r"(?:Get|Test|Resolve)-[A-Za-z]{2,40}",word):
            return word
        # /system is the order itself. /usr/bin/ls is still the program at the end.
        if word.startswith("/") and word.count("/")==1:
            word = word[1:]
        else:
            word = word.rsplit("/",1)[-1]
        return word if _COMMAND.fullmatch(word) else ""
    return ""


def _typed(code):
    """Command lines that somebody types, joined when they continue below."""
    return [next(g for g in m.groups() if g).strip() for line in re.sub(r"\\\n\s*"," ",code).splitlines() if (m := _PROMPT.match(line))]


@lru_cache(maxsize=20_000)
def commands(text):
    """Programs shown in a text after a prompt."""
    return tuple(name for m in _BLOCK.finditer(text) for line in _typed(m[2]) if (name := _name(line)) and name not in _SKIP)


def _lead(text):
    """The sentence right before a command, when it stands on its own."""
    line = text.rstrip().rsplit("\n",1)[-1].strip()
    line = re.sub(r"^\s*(?:[-*>]|\d+[.)])\s+","",re.split(r"(?<=[.!?])\s+(?=[\w¿¡«\"`(])",line)[-1]).strip()
    # A comment of the book in brackets says nothing about the task.
    line = re.sub(r"\s+"," ",re.sub(r"\s*\((?:ver|véase|see|consulta)\b[^)]*\)","",line,flags=re.I)).rstrip(" :.,")
    return line if 3<=len(line.split())<=26 and not _LEANS.match(line) and not _SHOWS.search(line) else ""


def _task(says,listed=False):
    """The sentence as a task: without "the next command" in front. Empty when it is not one."""
    says = re.sub(r"[*]{2}","",says).strip().rstrip(" :.,")
    says = _MAY.sub("",_INTRO.sub("",_LINK.sub("",says))).strip()
    if not listed and not _ACTION.match(says):
        return ""
    if len(says.split())<3 or _LEANS.match(says) or _NOT.match(says) or _CUT.search(says):
        return ""
    return says[:1].upper()+says[1:]


@lru_cache(maxsize=20_000)
def pairs(text,known=frozenset()):
    """[(what it does, command, whether a list defines it)] in reading order."""
    out,end = [],0
    for m in _BLOCK.finditer(text):
        lead,typed,end = _lead(text[end:m.start()]),_typed(m[2]),m.end()
        # Several commands in one block are a procedure. A bare one is a question with one answer.
        if lead and len(typed)==1 and len(typed[0])<=160 and _name(typed[0]) not in ("",*_SKIP):
            out.append((lead,typed[0],False))
    lines = [x for x in _BLOCK.sub("\n",text).splitlines() if x.strip()]
    for line,after in zip(lines,[*lines[1:],""]):
        m = _TERM.match(line)
        if not m:
            continue
        term,says,after = m[1].strip("` "),m[2].strip(),after.strip()
        if term.startswith("-") and _name(after) in known and term.split()[0] in after.split() and not re.search(r":\s|[.;:]$",after) and len(after)<=120:
            out.append((says.rstrip(". "),after,True))
        elif _name(term) in known and re.fullmatch(r"[\x21-\x7e ]+",term) and (len(term.split())>1 or len(term)>3):
            out.append((says.rstrip(". "),term,True))
    return out


def _answers(says,command):
    """The question must not carry its own answer."""
    flat = lambda x:re.sub(r"[`\s]+"," ",x).strip().casefold()
    return flat(command) in flat(says) or (len(command.split())==1 and re.search(r"(?<![\w-])"+re.escape(command)+r"(?![\w-])",says))


def _first(text,limit):
    line = re.split(r"(?<=[.!?])\s+",re.sub(r"\s+"," ",_BLOCK.sub(" ",text)).strip())[0].rstrip(".")
    return line if len(line)<=limit else line[:limit].rsplit(" ",1)[0]+"…"


def recipes(sections):
    """[(title, problem, solution, hints, section)] for a problem followed by its solution."""
    out = []
    for n,s in enumerate(sections[:-1]):
        t = sections[n+1]
        if not PROBLEM.search(s["title"]) or not SOLUTION.search(t["title"]) or (s["source"],s["file"])!=(t["source"],t["file"]):
            continue
        name = s["title"].rpartition(" › ")[0] or _first(s["text"],150)
        if not name:
            continue
        hints = []
        for x in sections[n+2:n+5]:
            if x["file"]!=s["file"] or PROBLEM.search(x["title"]):
                break
            if MORE.search(x["title"]):
                # The manual pages are the help that is allowed in most exams.
                hints = list(dict.fromkeys(re.findall(r"\bman \d?\s?[\w.-]{2,40}",x["text"])))[:4]
        out.append((name,s["text"],t["text"],hints,s,t))
    return out


def _numbered(text):
    """{number: text} of a list that counts 1, 2, 3…"""
    out,at = {},1
    for part in re.split(r"(?m)^(?=\d{1,2}\. )",text):
        m = re.match(r"(\d{1,2})\. (.*)",part,re.S)
        if m and int(m[1])==at:
            out[at],at = m[2].strip(),at+1
        elif out:
            out[at-1] += "\n"+part.strip()
    return out


def asked(sections):
    """[(title, exercise, answer, hints, section, section of the answer)] when a book answers its exercises at the end."""
    last = {}
    for n,s in enumerate(sections):
        for name in (s["title"],s.get("lesson","")):
            if m := _CHAPTER.match(name):
                last.setdefault((s["source"],s["file"],m[1]),[]).append(n)
                break
    out = []
    for n,s in enumerate(sections):
        m = _CHAPTER.match(s.get("lesson",""))
        if not m or not ASKED.match(s["title"].strip()):
            continue
        # The answers are in a later part of the book that names this chapter in a heading.
        key = next((k for k in last.get((s["source"],s["file"],m[1]),[]) if k>n and sections[k].get("lesson")!=s["lesson"]),None)
        if key is None:
            continue
        t,subject = sections[key],re.sub(r"^\W+","",s["lesson"][m.end():])
        exercises,answers = _numbered(s["text"]),_numbered(t["text"])
        for k,text in exercises.items():
            if answers.get(k) and len(text.split())>=8:
                out.append((f"{subject} · {k}",text,answers[k],[],s,t))
    return out


def _bag(text):
    """The words that tell what a text deals with, code included. "Volúmenes", "volumes" and "volume" are one."""
    flat = "".join(c for c in unicodedata.normalize("NFD",re.sub(r"(?<=[a-z])(?=[A-Z])"," ",text)) if not unicodedata.combining(c)).casefold()
    return Counter(w[:6] for w in re.findall(r"[^\W\d_]{4,}",flat) if w not in _FILL)


def find(units,sections,lang="es"):
    """New exercises for the visible chapters. sections: all of them. units: [{id,title,sections,own,hidden}]"""
    es = lang=="es"
    known = Counter(c for s in sections for c in commands(s["text"]))
    # "# the file" is a comment, not a command: a word that prose uses all the time is no program.
    prose = Counter(w for s in sections for w in _LOW.findall(s["text"]) if w in known)
    names = frozenset(c for c,n in known.items() if len(c)>1 and prose[c]<=30*n)
    shown = [u for u in units if not u["hidden"]]
    # What each chapter is about: its title weighs more than what it says, and its own lessons more than the rest.
    about = {}
    for u in shown:
        count = Counter()
        for s in u["own"] or u["sections"]:
            count.update(c for c in commands(s["text"]))
            count.update(w for w in re.findall(r"[a-z][a-z0-9_+.-]+",s["title"].lower()) if w in names for _ in range(6))
            for quoted in _BACK.findall(s["text"]):
                if (c := _name(quoted)) in names:
                    count[c] += 1
            count.update(w for w in _LOW.findall(s["text"]) if w in names and w not in _COMMON)
            if s.get("part")!="talk":
                # Written notes start a line with the program they explain.
                count.update(w for w in _START.findall(s["text"]) if w in names for _ in range(3))
        about[u["id"]] = count
    top = {k:max(count.values(),default=0) for k,count in about.items()}
    home = {s["id"]:u["id"] for u in shown for s in u["sections"]}
    found = recipes(sections)
    # A program used everywhere (systemctl, mount) does not say what an exercise is about.
    uses = Counter(c for *_,t in found for c in set(commands(t["text"])))
    general = {c for c,n in uses.items() if n>max(3,0.06*len(found))}
    heads = {u["id"]:_words(u["title"]+" "+" ".join(s["title"] for s in u["own"] or u["sections"])) for u in shown}
    heard = Counter(w for words in heads.values() for w in words)

    def alike(ident,words):
        """Share of a title that the headings of the chapter also name. Rare words count more."""
        weight = lambda w:math.log(1+len(shown)/max(1,heard[w]))
        return sum(weight(w) for w in words if w in heads[ident])/max(1,sum(map(weight,words)))

    def taught(ident,c):
        return min(1.0,4*about[ident][c]/top[ident])*min(1.0,about[ident][c]/3) if about[ident].get(c) else 0.0

    def place(title,used):
        """(chapter, how well it fits) or ("", 0). Both the programs and the title have a say."""
        words,used = _words(title),set(used)
        weight = {c:0.3 if c in general else 1.0 for c in used}
        best,score = "",0.0
        for k in about:
            share = sum(weight[c]*taught(k,c) for c in used)/sum(weight.values()) if used else 0.0
            near = alike(k,words)
            proven = share>=0.5 and any(c not in general and taught(k,c)>=0.5 for c in used)
            if (proven or near>=0.6 or (near>=0.3 and share>=0.4)) and share+near>score:
                best,score = k,share+near
        return best,score

    # When every exercise uses the same program (kubectl, git), the rest of the words say what it is about.
    bags = {u["id"]:_bag("\n".join((s["title"]+" ")*5+s["text"] for s in u["own"] or u["sections"])) for u in shown
            if sum(len(s["text"].split()) for s in u["own"] or u["sections"])>=300}
    spread = Counter(w for bag in bags.values() for w in bag)
    names_of = {u["id"]:_words(re.split(r"\s[-–—]\s|:\s",u["title"])[0]) for u in shown}
    vectors = {}
    for k,bag in bags.items():
        row = {w:(1+math.log(n))*math.log(len(shown)/spread[w]) for w,n in bag.items() if spread[w]<len(shown)}
        size = math.sqrt(sum(x*x for x in row.values())) or 1
        vectors[k] = {w:x/size for w,x in row.items()}

    def speaks(text):
        """(chapter, how well it fits, {chapter: fit}) by vocabulary. Only a clear winner counts."""
        bag = _bag(text)
        row = {w:(1+math.log(n))*math.log(len(shown)/spread[w]) for w,n in bag.items() if 0<spread[w]<len(shown)}
        size = math.sqrt(sum(x*x for x in row.values())) or 1
        ranked = sorted(((sum(x*vectors[k].get(w,0) for w,x in row.items())/size,k) for k in vectors),reverse=True)
        fits = {k:x for x,k in ranked}
        if not ranked or ranked[0][0]<ALIKE:
            return "",0,fits
        # Two chapters in a row about the same ("Volumes: concepts" and "Volumes: types") do not compete.
        rival = next((x for x,k in ranked[1:] if len(names_of[k]&names_of[ranked[0][1]])<0.3*len(names_of[k]|names_of[ranked[0][1]])),0)
        if ranked[0][0]<CLEAR*rival:
            return "",0,fits
        return ranked[0][1],ranked[0][0],fits

    @lru_cache(maxsize=None)
    def teaches(command):
        """The chapter that deals with one program."""
        best = max(about,key=lambda k:taught(k,command)*(1+about[k][command]/max(1,sum(x[command] for x in about.values()))),default="")
        return (best,taught(best,command)) if best and command not in general and taught(best,command)>=0.5 else ("",0)

    everywhere = {c for c in uses if sum(taught(k,c)>=0.5 for k in about)>max(3,0.2*len(shown))}
    rows = {u["id"]:dict(recipe=[],asked=[],lesson=[],command=[]) for u in shown}
    for shape,title,problem,solution,hints,s,t in [*(("recipe",*x) for x in found),*(("asked",*x) for x in asked(sections))]:
        used = commands(solution)
        if s["id"] in home and s.get("own"):
            ident,score = home[s["id"]],3
        else:
            ident,score = place(title,used)
            said,close,fits = speaks((title+"\n")*4+problem+"\n"+solution)
            # In a course about one program (kubectl), its name proves nothing and any other turns up by chance: the words decide.
            if not ident or everywhere and (used and set(used)<=everywhere or fits.get(ident,1)<0.4*max(fits.values(),default=0)):
                ident,score = said,close
        if ident:
            rows[ident][shape].append((score,dict(id="lab-"+_hash(shape,s["id"],*([title] if shape=="asked" else [])),unit=ident,title=title[:160],statement=problem[:4000],hints=hints,
                                                     solution=solution[:8000],level=1 if len(used)<=2 else 2,minutes=10 if len(used)<=2 else 20,sources=[*s["chunks"][:1],*t["chunks"][:3]])))
    for u in shown:
        for s in u["sections"]:
            if s.get("part")=="talk" and _HANDS.search(s["title"]) and len(s["text"].split())>=120:
                took = max(5,round(len(s["text"].split())/140))
                text = (f"El profesor hace esta práctica paso a paso en la clase «{s['title']}» (unos {took} min). Mírala una vez, repítela en tu equipo con la clase delante y hazla otra vez sin mirar."
                        if es else f"The teacher does this practice step by step in the lesson “{s['title']}” (about {took} min). Watch it once, repeat it on your machine along with the lesson and do it again without looking.")
                rows[u["id"]]["lesson"].append((1,dict(id="lab-"+_hash("lesson",s["id"]),unit=u["id"],title=s["title"][:160],statement=text,
                                                       level=1,minutes=min(60,took*2+5),sources=s["chunks"][:40])))
    for s in sections:
        if s.get("part")=="test" or PROBLEM.search(s["title"]):
            continue
        for n,(says,command,listed) in enumerate(pairs(s["text"],names)):
            says = _task(says,listed)
            if not says or _answers(says,command):
                continue
            # The lesson's own notes stay in their chapter. A book goes where its command is taught.
            ident,score = (home[s["id"]],3) if s["id"] in home and s.get("own") else teaches(_name(command))
            if ident:
                rows[ident]["command"].append((score-n/1000,says,command,s["chunks"][0]))
    out = []
    for ident,found in rows.items():
        seen = set()
        for shape,most in (("recipe",MAX_RECIPES),("asked",MAX_ASKED)):
            count = 0
            for _,row in sorted(found[shape],key=lambda x:(-x[0],x[1]["level"],x[1]["id"])):
                words = frozenset(re.findall(r"\w{4,}",row["statement"].casefold()))
                if count<most and not any(len(words&x)>=0.7*max(1,min(len(words),len(x))) for x in seen):
                    seen.add(words)
                    count += 1
                    out.append(row)
        out += [row for _,row in found["lesson"][:MAX_LESSONS]]
        quiz,used = [],Counter()
        for _,says,command,chunk in sorted(found["command"],key=lambda x:-x[0]):
            # A round covers the chapter instead of asking ten times for the same program.
            if len(quiz)<MAX_COMMANDS and used[_name(command)]<4 and all(says!=a and command!=b for a,b,_ in quiz):
                used[_name(command)] += 1
                quiz.append((says,command,chunk))
        if len(quiz)>=3:
            title = next(u["title"] for u in shown if u["id"]==ident)
            out.append(dict(id="lab-"+_hash("commands",ident),unit=ident,title=(("Comandos de memoria · " if es else "Commands from memory · ")+title)[:160],
                            statement="Escribe la orden que hace cada cosa, sin consultar. Compara después: puede haber otra forma válida." if es else
                                      "Write the command for each task from memory. Then compare: there may be another valid way.",
                            tasks=[a[:600] for a,_,_ in quiz],solution="\n".join(f"{n}. {b}" for n,(_,b,_) in enumerate(quiz,1)),
                            level=1,minutes=max(5,len(quiz)),sources=list(dict.fromkeys(c for *_,c in quiz))))
    return [labs.validate(dict(row,kind="exercise",origin="source")) for row in out]
