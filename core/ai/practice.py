"""Exercises that the sources already contain. Nothing is invented: every one quotes its excerpt.

Four shapes are recognised: a problem with its solution, the exercises of a chapter with its answers at the end of the book, a recorded practical lesson and a command
introduced by the sentence that says what it does. The last one also yields the terms of a list."""
from collections import Counter
from functools import lru_cache
import hashlib
import math
from pathlib import Path
import re
import sys
import unicodedata

_CORE = Path(__file__).resolve().parents[1]
if str(_CORE) not in sys.path:
    sys.path.append(str(_CORE))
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
_VERBS = """abr activ actualiz agreg al[ií]n a[ñn]ad anula apag aplic apunt arranc archiv asign aument averigu baj borr busc cambi cancel captur carg cerr cierr clon coloc compar compil comprim comprob comprueb
 concaten conced concat conect configur confirm configur consult cont continu construy constru convert conviert copi cort cre cuent defin descarg descomprim desactiv deshabilit desinstal desmont desplieg despleg detect deten detien determin dupl edit ejecut elimin empaquet encend enciend
 encontr encuentr enlaz enumer env[ií] escrib establec estable etiquet evit excl[uy]+ export expuls extend extiend extra filtr finaliz form gener guard habilit identific import imprim imprime incl[uy]+ indic inici inspeccion instal
 invert inviert le[ea] levant limit limpi list llen localiz lanz mat mezcl mide medi mir modific monitor mont mostr muestr muev mover oblig obt[eé] obteng ofrec orden otorg par part permit pon poner prepar prob prueb public quit
 realiz recarg recib recuper redirig redimension reduc reemplaz registr reinici remplaz renombr repar repit restablec restaur restring retir revis revoc rota sal salir se[ñn]al separ serv sirv simul sincroniz sobrescrib suspend sustitu
 termin transfer trunc un[ei] valid verific visualiz v[eé]r? vuelc volc agrup asegur expon expong""".split()
_EN_VERBS = (
                     r"add|allow|append|apply|archive|assign|attach|back up|boot|bootstrap|build|cancel|change|check|clean|clear|clone|close|combine|commit|compare|compile|compress|configure|confirm|connect|convert|copy|count|create|cut|debug|define|delete|deny|deploy|"
                     r"describe|detach|disable|display|download|drain|dump|edit|enable|expand|export|expose|extend|extract|fetch|filter|find|follow|force|format|forward|generate|get|give|grant|group|identify|import|initiali[sz]e|inspect|install|"
                     r"join|kill|label|launch|limit|link|list|load|locate|lock|log|look|make|mark|merge|mount|move|open|pause|perform|point|prepare|print|prune|publish|pull|push|query|read|reboot|record|redirect|reload|remove|rename|"
                     r"replace|resize|restart|restore|resume|retrieve|revert|roll|run|save|scale|scan|search|see|send|serve|set|show|shut|sort|stage|start|stop|submit|suspend|switch|sync|tag|tail|terminate|test|trace|undo|uninstall|unlock|"
                     r"unmount|unpack|update|upgrade|upload|validate|verify|view|wait|watch|write")
_EN_ACTION = re.compile(r"(?i)^(?:to\s+)?(?:"+_EN_VERBS+r")(?:e?s)?\b(?=\s)")
_ACTION = re.compile(r"(?i)^(?:para\s+|to\s+)?(?:(?:"+"|".join(_VERBS)+r")(?:[aeoiu]|ar|er|ir|e|[aei]n|ue|gue|que|ce|r)?(?:l[aeo]s?|se)?|"+
                     _EN_VERBS+r")(?:e?s)?\b(?=\s)")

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
    """Programs shown in a text after a prompt or inside a shell-tagged code block."""
    out = []
    for m in _BLOCK_LANG.finditer(text):
        tag = (m[2] or "").strip().split()[:1]
        shell_tagged = bool(tag and tag[0].lower() in _SHELL_LANG)
        typed = _typed(m[3])
        if typed:
            for line in typed:
                if (name := _name(line)) and name not in _SKIP:
                    out.append(name)
        elif shell_tagged:
            code = re.sub(r"\\\n\s*"," ",m[3])
            for raw in code.splitlines():
                cmd,_ = _parse_shell_line(raw,True)
                if cmd and (name := _name(cmd)) and name not in _SKIP:
                    out.append(name)
    return tuple(out)


_SHELL_LANG = frozenset("sh bash shell zsh console powershell ps1".split())
_BLOCK_LANG = re.compile(r"(?ms)^[ \t]*(```|~~~)([^\n]*)\n(.*?)^[ \t]*\1[ \t]*$")
_HEAD = re.compile(r"(?m)^(#{1,4})\s+(.+?)\s*$")
_GENERIC_HEAD = re.compile(r"(?i)^(?:ejemplo|example|c[oó]mo se hace|how to do it|pr[aá]ctica|practice|soluci[oó]n|solution)\b")
_SHELL_CTRL = re.compile(r"^(?:if|then|else|elif|fi|for|while|until|do|done|case|esac|function|select|\{|\}|\(|\)|<<)\b|<<\s*['\"]?\w+")
_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_COMMENT = re.compile(r"^\s*#\s*(.+?)\s*$")
_INLINE_COMMENT = re.compile(r"\s+#\s+([^#]+?)\s*$")
_CLI_FLAG_OR_PATH = re.compile(r"(?:^|\s)--?[A-Za-z0-9]|/")
_KNOWN_CLI = frozenset("""
docker kubectl oc git grep find tar chmod chown chgrp usermod useradd systemctl journalctl
nmcli firewall-cmd dnf rpm ip ss mount semanage restorecon setsebool podman ln cp mv mkdir
head tail cut sort uniq awk sed tr wc curl wget ssh scp rsync ping dig ps kill free df du
lsblk sysctl apt helm tofu terraform ansible ansible-playbook ansible-vault promtool nginx
openssl lvextend lvcreate vgcreate crontab ufw nft iptables
""".split())


def _lead_candidates(text):
    """Candidate task sentences from the paragraph immediately before a code block."""
    lines = []
    for raw in reversed(text.rstrip().splitlines()):
        s = raw.strip()
        if s.startswith("#"):
            break  # what is above the heading speaks of something else
        if not s:
            if lines:
                break
            continue
        if s.startswith(("```","~~~","|")):
            break
        lines.append(s)
        if re.match(r"(?:[-*>+]|\d+[.)])\s",s):  # the last item of a list, not the whole list
            break
    if not lines:
        return []
    para = " ".join(reversed(lines))
    sents = [re.sub(r"^\s*(?:[-*>]|\d+[.)])\s+","",x).strip()
             for x in re.split(r"(?<=[.!?])\s+(?=[\w¿¡«\"`(])",para)]
    sents = [re.sub(r"\s+"," ",re.sub(r"\s*\((?:ver|véase|see|consulta)\b[^)]*\)","",s,flags=re.I)).rstrip(" :.,")
             for s in sents if s]
    out = []
    for s in reversed(sents[-2:] if len(sents)<=3 else sents[-1:]):
        if 3<=len(s.split())<=26 and not _LEANS.match(s) and not _SHOWS.search(s):
            out.append(s)
    return out


def _lead(text):
    """The sentence right before a command, when it stands on its own."""
    candidates = _lead_candidates(text)
    for cand in candidates:
        if _task(cand):
            return cand
    return candidates[0] if candidates else ""


def _parse_shell_line(line,shell_tagged):
    """(command, inline_comment) for a prompted line, or an unprompted CLI line inside a shell fence."""
    m = _PROMPT.match(line)
    if m:
        return next(g for g in m.groups() if g).strip(),""
    if not shell_tagged:
        return "",""
    s = line.strip()
    if not s or s.startswith("#") or _SHELL_CTRL.match(s) or _ASSIGN.match(s) or s.startswith(("(",")","{","}")):
        return "",""
    inline = ""
    cm = _INLINE_COMMENT.search(s)
    if cm and s[:cm.start()].count("'")%2==0 and s[:cm.start()].count('"')%2==0:
        inline = cm[1].strip()
        s = s[:cm.start()].strip()
    prog = _name(s)
    if not prog or prog in _SKIP:
        return "",""
    if prog not in _KNOWN_CLI and not _CLI_FLAG_OR_PATH.search(s):
        return "",""
    return s,inline


def command_exercises(entries,lang="es",*,unsafe=None,secret=None,limit=12):
    """Safe CLI command exercises whose source explicitly states what task to solve.

    Nothing is invented: commands without a task sentence, comment or definition are skipped."""
    found, fallback = [], []
    seen_cmd,seen_task = set(),set()
    for doc_title,text,*context in entries:
        # A comment of a command is not a heading. The blanks keep every place where it was.
        prose = _BLOCK_LANG.sub(lambda m:re.sub(r"[^\n]"," ",m[0]),text)
        headings = [(m.start(),len(m[1]),m[2].strip()) for m in _HEAD.finditer(prose)]

        def heading_at(pos):
            stack = []
            for hpos,lvl,htxt in headings:
                if hpos>pos:
                    break
                while stack and stack[-1][0]>=lvl:
                    stack.pop()
                stack.append((lvl,htxt))
            for _lvl,htxt in reversed(stack):
                if not _GENERIC_HEAD.match(htxt):
                    return htxt
            return stack[-1][1] if stack else doc_title

        def add(says,cmd,sec_title,listed=False):
            if len(found)>=limit:
                return
            if not cmd or len(cmd)>160 or len(cmd.split())<2 or cmd.endswith((".",":",",")):
                return
            prog = _name(cmd)
            if not prog or prog in _SKIP:
                return
            if (unsafe and unsafe.search(cmd)) or (secret and secret.search(cmd)):
                return
            task = _alone(_task(says,listed),cmd)
            if not task or _answers(task,cmd):
                return
            # French infinitives also match Spanish stems (list-er, copi-er).
            if re.search(r"(?i)\b(?:dans|avec|pour|tous|toutes|fichiers?|afficher|lister|copier|les? (?:fichiers?|répertoires?))\b",task):
                return
            if re.fullmatch(r"(?i)\w+ (?:the|el|la) (?:service|servicio|app|application|aplicación|server|servidor|container|contenedor)",task):
                return
            english = bool(_EN_ACTION.match(task))
            if lang=="en" and not english and _ACTION.match(task):
                return
            dest = fallback if english and lang=="es" else found
            if len(dest)>=limit:
                return
            k_cmd,k_task = (english,cmd.casefold()),(english,task.casefold())
            if k_cmd in seen_cmd or k_task in seen_task:
                return
            seen_cmd.add(k_cmd)
            seen_task.add(k_task)
            row = dict(kind="command",title=f"{prog} · {sec_title[:60]}",task=task,answer=cmd)
            if context:
                # Flattened chunks lose shell line breaks. Require both the command
                # and its description, and never guess between repeated examples.
                exact = re.compile(r"(?<!\S)"+re.escape(cmd)+r"(?=$|\s*(?:#|```|~~~)|`)")
                matches = [c for c in context[0] if exact.search(c["text"]) and task.casefold() in c["text"].casefold()]
                if len(matches)==1:
                    row["source"] = matches[0]["id"]
            dest.append(row)

        end,known = 0,set()
        for m in _BLOCK_LANG.finditer(text):
            tag = (m[2] or "").strip().split()[:1]
            shell_tagged = bool(tag and tag[0].lower() in _SHELL_LANG)
            before = text[end:m.start()]
            end = m.end()
            code = re.sub(r"\\\n\s*"," ",m[3])
            has_script = any(_SHELL_CTRL.match(l.strip()) or "<<" in l for l in code.splitlines() if l.strip() and not l.strip().startswith("#"))
            lines = code.splitlines()
            typed_lines = _typed(m[3])
            cmds,pending_comment = [],""
            for raw in lines:
                s = raw.strip()
                if not s:
                    pending_comment = ""
                    continue
                cm = _COMMENT.match(raw)
                if cm:
                    pending_comment = cm[1]
                    continue
                cmd,inline = _parse_shell_line(raw,shell_tagged)
                if cmd:
                    cmds.append((cmd,pending_comment or inline))
                    if (prog := _name(cmd)) and prog not in _SKIP:
                        known.add(prog)
                pending_comment = ""
            sec_title = heading_at(m.start())
            has_unprompted = shell_tagged and any(not _PROMPT.match(l) and _parse_shell_line(l,True)[0] for l in lines)
            if len(typed_lines)==1 and not has_unprompted:
                cmd = typed_lines[0]
                cmt = next((c for x,c in cmds if x==cmd),"")
                if cmt:
                    add(cmt,cmd,sec_title)
                else:
                    for cand in _lead_candidates(before):
                        t = _task(cand)
                        if t and not _answers(t,cmd):
                            add(cand,cmd,sec_title)
                            break
            else:
                non_comment = [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
                if not has_script and len(non_comment)==1 and len(cmds)==1:
                    cmd,cmt = cmds[0]
                    if cmt:
                        add(cmt,cmd,sec_title)
                    else:
                        for cand in _lead_candidates(before):
                            t = _task(cand)
                            if t and not _answers(t,cmd):
                                add(cand,cmd,sec_title)
                                break
                else:
                    for cmd,cmt in cmds:
                        if cmt:
                            add(cmt,cmd,sec_title)
            if len(found)>=limit:
                return found

        plain = _BLOCK_LANG.sub("\n",text)
        term_lines = [x for x in plain.splitlines() if x.strip()]
        for line,after in zip(term_lines,[*term_lines[1:],""]):
            if len(found)>=limit:
                return found
            m = _TERM.match(line)
            if not m:
                continue
            raw_term = m[1].strip()
            backticked = len(raw_term)>=2 and raw_term[0]=="`" and raw_term[-1]=="`"
            term,says,after = raw_term.strip("` "),m[2].strip(),after.strip()
            pos = text.find(line)
            sec_title = heading_at(pos if pos>=0 else 0)
            if term.startswith("-") and _name(after) in known and term.split()[0] in after.split() and not re.search(r":\s|[.;:]$",after) and len(after)<=120:
                add(says.rstrip(". "),after,sec_title,listed=True)
            elif (_name(term) in known or (backticked and _name(term) in _KNOWN_CLI)) and re.fullmatch(r"[\x21-\x7e ]+",term) and len(term.split())>=2:
                add(says.rstrip(". "),term,sec_title,listed=True)
    return found or fallback


# What is only understood next to another paragraph does not say what to do on its own.
_NEEDS = re.compile(r"(?i)\b(?:anterior(?:es|mente)?|siguientes?|arriba|abajo|averiguarlo|hacerlo|lograrlo|conseguirlo|comprobarlo|es[ao]s|est[ao]s|dich[ao]s?|previous(?:ly)?|following|above|below|these|those|do (?:this|that|so|it)|como quieras|as you (?:like|want))\b")
_USES = re.compile(r"(?i)[,;]?\s+(?:puede[sn]? (?:usar|utilizar|ejecutar)|ejecut[ae]|us[ae]|utiliz[ae]|you can (?:use|run)|run|use)(?:\s+(?:el|la|the)(?:\s+(?:comando|orden|command))?)?$")


def _alone(says,command):
    """The task of an exercise, readable by itself and without naming its command. Empty when it cannot be."""
    says = re.sub(r"(?i)^(?:para|to)\s+","",_USES.sub("",says)).strip(" ,;:")
    if len(says.split())<3 or _NEEDS.search(says) or re.search(r"(?i),\s+(?:puede[sn]?|you (?:can|may))\b",says):
        return ""
    words = [w for w in re.findall(r"[\w.-]+",command) if w not in ("sudo",)][:2]
    if words and any(code.strip().removeprefix("sudo ").startswith(" ".join(words)) for code in re.findall(r"`([^`]+)`",says)):
        return ""
    return says[:1].upper()+says[1:]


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
    for m in _BLOCK_LANG.finditer(text):
        tag = (m[2] or "").strip().split()[:1]
        shell_tagged = bool(tag and tag[0].lower() in _SHELL_LANG)
        lead,typed,end = _lead(text[end:m.start()]),_typed(m[3]),m.end()
        # Several commands in one block are a procedure. A bare one is a question with one answer.
        if lead and len(typed)==1 and len(typed[0])<=160 and _name(typed[0]) not in ("",*_SKIP):
            out.append((lead,typed[0],False))
        elif lead and shell_tagged and not typed:
            code = re.sub(r"\\\n\s*"," ",m[3])
            non_comment = [l.strip() for l in code.splitlines() if l.strip() and not l.strip().startswith("#")]
            if len(non_comment)==1 and not _SHELL_CTRL.match(non_comment[0]) and "<<" not in non_comment[0]:
                cmd,_ = _parse_shell_line(non_comment[0],True)
                if cmd and len(cmd)<=160 and len(cmd.split())>=2 and _name(cmd) not in ("",*_SKIP):
                    out.append((lead,cmd,False))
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


_LAB = re.compile(r"(?i)\b(?:lab|exercise|challenge|laboratorio|ejercicio|reto)\b")
_SOLVED = re.compile(r"(?i)\s*[-–—:]?\s*\(?\b(?:solution|soluci[oó]n)\b\)?(?:\s+(?:del?|to|for)\b)?")


def recorded(sections):
    """[(title, task, walkthrough, [], section, section)] for a recorded lab and the recording that solves it."""
    videos = {}
    for s in sections:
        if s.get("part")=="talk":
            videos.setdefault((s["source"],s["file"]),[]).append(s)
    asked,solved = {},{}
    for (source,_),rows in videos.items():
        title = rows[0]["title"].split(" · ")[0]
        if not _LAB.search(title):
            continue
        box = solved if _SOLVED.search(title) else asked
        # "Lab" and "Lab Solution" repeat in every chapter: they pair within their own folder.
        key = (source,rows[0]["file"].rpartition("/")[0]," ".join(re.findall(r"\w+",_SOLVED.sub(" ",title).lower())))
        box.setdefault(key,rows)
    out = []
    for key,rows in asked.items():
        if key in solved:
            task,answer = ("\n\n".join(s["text"] for s in part) for part in (rows,solved[key]))
            out.append((rows[0]["title"],task,answer,[],rows[0],solved[key][0]))
    return out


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
    found = recipes(sections)+recorded(sections)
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
            says = _alone(_task(says,listed),command)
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
