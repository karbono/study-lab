"""What the learner answered and what the material can give before a course exists. Nothing here uses AI or the network."""
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import re
import tempfile

import engine
import synthesis

GENERIC = ("Resume el punto clave de ","Summarise the key point of ")
CHOICES = dict(goal=("exam","work","learn","refresh"),level=("new","some","advanced"),
               search=("no","official","wide"),ai=("no","local","paid"))
PARTS = ("summary","examples","videos","exercises","tests")  # what a course may have besides its explanation
USES = ("cards","examples","exercises","diagrams","search")
DEFAULTS = dict(goal="learn",target="",date=None,hours=None,minutes=None,days=5,level="new",videos=None,search="no",ai="no",uses=[],parts=None,main="")
KINDS = {"pdf":{".pdf"},"ebook":{".epub",".mobi",".azw3",".djvu",".cbz",".cbr"},"web":{".html",".htm",".url"},
         "notes":{".md",".txt",".rst"},"subtitles":{".vtt",".srt"},"video":{".mp4",".webm",".mkv",".mov"},"audio":{".mp3",".wav",".m4a", ".m4b"},
         "image":{".jpg",".jpeg",".png",".webp",".tif",".tiff",".heic"},"office":{".docx",".doc",".odt",".pptx",".ppt",".odp",".xlsx"},"cards":{".apkg"},
         "archive":{".zip",".rar",".7z",".tar",".gz"}}
MAX_FILES = 20000
BRIEF = 0.25  # of the reading time, for whoever studies with the summaries
SPEED = dict(new=100,some=140,advanced=190)  # words a minute when studying, slower than plain reading
COMMON = dict(
    es=set("el la los las de que y en un una por con para se no es como más del al lo su".split()),
    en=set("the of and to in is that for it with as on are this be by an or from you not".split()),
    fr=set("le la les de des et en un une pour dans sur par avec pas qui que est sont plus au aux".split()),
    de=set("der die das und in zu den von mit ist für auf des im ein eine nicht als auch dem".split()),
    pt=set("o a os as de do da dos das que e em um uma para com por não se na no mais".split()),
    it=set("il lo la gli le di del della dei degli delle che e in un una per con non sono più".split()),
)


def clean(raw,strict=False):
    """The questionnaire. Unknown fields are an error, missing ones take the default."""
    if not isinstance(raw,dict) or set(raw)-set(DEFAULTS):
        raise ValueError("Invalid plan")
    plan = {**DEFAULTS,**raw}
    for key,options in CHOICES.items():
        if plan[key] not in options:
            raise ValueError("Invalid plan")
    text = plan["target"]
    if not isinstance(text,str) or len(text)>120 or re.search(r"[\x00-\x1f\x7f]",text) or engine.SECRET.search(text):
        raise ValueError("Invalid plan")
    if strict and plan["goal"]=="exam" and not text.strip():
        raise ValueError("Invalid plan")
    if plan["date"] is not None:
        if not isinstance(plan["date"],str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",plan["date"]):
            raise ValueError("Invalid plan")
        date.fromisoformat(plan["date"])
    for key,low,high in (("minutes",5,480),("days",1,7),("hours",1,3000)):
        if not (key!="days" and plan[key] is None) and (type(plan[key]) is not int or not low<=plan[key]<=high):
            raise ValueError("Invalid plan")
    if not (plan["videos"] is None or type(plan["videos"]) is bool) or not isinstance(plan["uses"],list) or any(x not in USES for x in plan["uses"]):
        raise ValueError("Invalid plan")
    if not (plan["parts"] is None or isinstance(plan["parts"],list) and all(x in PARTS for x in plan["parts"])) or plan["main"] not in ("",*PARTS):
        raise ValueError("Invalid plan")
    # None is everything, also what a later version may add.
    parts = None if plan["parts"] is None or set(plan["parts"])==set(PARTS) else [x for x in PARTS if x in plan["parts"]]
    return dict(plan,parts=parts,main=plan["main"] if plan["main"] in wanted(dict(parts=parts)) else "",target=text.strip(),uses=[x for x in USES if x in plan["uses"]] if plan["ai"]!="no" else [])


def wanted(plan):
    """The parts the learner wants to see. Nothing is taken out of the course: another choice brings the rest back."""
    parts = (plan or {}).get("parts")
    return list(PARTS) if parts is None else parts


def load(folder):
    path = folder/"plan.json"
    try:
        return clean(json.loads(path.read_text(encoding="utf-8"))) if path.is_file() and not path.is_symlink() else None
    except (OSError,ValueError,RecursionError):
        return None


def store(folder,plan):
    """Kept next to the course and never exported: dates and habits belong to the learner."""
    if folder.is_symlink() or not folder.is_dir() or (folder/"plan.json").is_symlink():
        raise ValueError("Invalid target")
    text = json.dumps(clean(plan),ensure_ascii=False)
    with tempfile.NamedTemporaryFile("w",dir=folder,prefix=".plan-",delete=False,encoding="utf-8") as temporary:
        try:
            temporary.write(text)
            temporary.close()
            os.replace(temporary.name,folder/"plan.json")
        except BaseException:
            Path(temporary.name).unlink(missing_ok=True)
            raise


def kind(path):
    ext = path.suffix.lower()
    return next((k for k,v in KINDS.items() if ext in v),"other")


def _files(root):
    """Regular files, read-only. Hidden ones and links stay out, as in the importer."""
    count = 0
    for folder,names,files in os.walk(root):
        names[:] = sorted(n for n in names if not n.startswith(".") and not Path(folder,n).is_symlink())
        for name in sorted(files):
            path = Path(folder,name)
            if name.startswith(".") or path.is_symlink() or not path.is_file():
                continue
            count += 1
            if count>MAX_FILES:
                return
            yield path


def inventory(root,skipped=None,chunks=()):
    """Files by type and, once the text has been extracted, why some of them gave nothing."""
    counts,problems,size,silent = Counter(),[],0,0
    texts,captions = {},{}
    for c in chunks:
        texts.setdefault(re.sub(r"#[^./]*$","",c["source"]),[]).append(c["title"])
    for path in _files(root):
        name,sort = path.relative_to(root).as_posix(),kind(path)
        if name in ("course.json","proposal.json") or engine.SECRET.search(name):
            continue
        counts[sort] += 1
        size += path.stat().st_size
        if sort in ("video","audio"):
            silent += not engine.captioned(path,captions)
        if skipped is None:
            continue
        reason = skipped.get(name)
        if sort=="image":
            reason = "image"
        elif reason in ("office","anki"):
            pass
        elif path.suffix.lower() not in engine.TEXT and sort in ("office","archive","ebook"):
            reason = "convert"
        elif reason=="empty" and sort=="pdf":
            reason = "scanned"
        elif not reason and sort=="pdf" and name in texts:
            pages = {int(m[1]) for m in (re.search(r"p\. (\d+)$",t) for t in texts[name]) if m}
            if pages and max(pages)-len(pages)>max(2,max(pages)*0.3):
                reason = "partly"
        if reason:
            problems.append(dict(file=name[:300],kind=sort,reason=reason))
    return dict(kinds=dict(counts),files=sum(counts.values()),bytes=size,silent=silent,problems=problems[:200],
                reasons=dict(Counter(p["reason"] for p in problems)))


def language(chunks):
    """Main language of the text, or nothing when it is not clear."""
    words = Counter(w for c in chunks[::max(1,len(chunks)//200)] for w in re.findall(r"[a-zàáâãäçèéêëìíîïñòóôõöùúûü]+",c["text"].lower()))
    scores = sorted(((sum(words[w] for w in stops),code) for code,stops in COMMON.items()),reverse=True)
    top,top_code = scores[0]
    second = scores[1][0] if len(scores)>1 else 0
    return "" if top<20 or (second and top<1.5*second) else top_code


def _words(unit):
    parts = [unit["theory"]["text"],*(n["text"] for n in unit["nuances"]),
             *(x.get("text","")+" "+x.get("code","") for k in ("examples","alternatives") for x in unit[k])]
    return sum(len(p.split()) for p in parts)


def minutes(unit,labs,cards,level,parts=PARTS):
    """An honest estimate: study the text, watch what is recorded, do the practice and see each card about four times."""
    mine = [x for x in labs if x["unit"]==unit["id"]]
    text = unit if "examples" in parts else dict(unit,examples=[],alternatives=[])
    # Recorded lessons take what they last, whatever the learner knows.
    return dict(reading=max(3,round(_words(text)/SPEED[level])),videos=sum(x["minutes"] for x in unit.get("talks",[])) if "videos" in parts else 0,
                # Where there is nothing to solve, what is practised is the examples.
                practice=sum(x["minutes"] for x in mine) if mine and "exercises" in parts else 10 if not mine and "examples" in parts and unit["examples"] else 0,
                review=max(2,2*min(cards,20)) if "tests" in parts else 0)


def effort(units,labs,cards,level,plan=None):
    """Minutes per chapter with what the learner wants of it. cards maps a source excerpt to its number of cards."""
    parts = wanted(plan)
    rows = {u["id"]:minutes(u,labs,_asks(u,cards),level,parts) for u in units}
    if (plan or {}).get("main")=="summary":
        # The summary goes first and the whole text is there for what is not clear.
        brief = {u["id"] for u in units if synthesis.essential(u)["lines"]}
        rows = {k:dict(x,reading=max(3,int(x["reading"]*BRIEF+.5))) if k in brief else x for k,x in rows.items()}
    return rows


def _asks(unit,cards):
    return len(unit["cards"])+sum(cards.get(i,0) for i in unit["chunks"])


def outline(units,labs,cards,level):
    """The course before it exists: what each chapter has and what each part of it takes. The browser adds up what the learner chooses."""
    rows = []
    for u in units:
        whole,bare = (minutes(u,labs,_asks(u,cards),level,parts) for parts in (PARTS,[x for x in PARTS if x!="examples"]))
        rows.append(dict(id=u["id"],title=u["title"],required=u["required"],reading=bare["reading"],
                         minutes=dict(summary=0,examples=whole["reading"]-bare["reading"],videos=whole["videos"],exercises=bare["practice"],tries=whole["practice"]-bare["practice"],tests=whole["review"]),
                         has=dict(summary=int(bool(synthesis.essential(u)["lines"])),examples=len(u["examples"])+len(u["alternatives"]),videos=len(u.get("talks",[])),
                                  exercises=sum(x["unit"]==u["id"] for x in labs),tests=_asks(u,cards))))
    return rows


def sample(units,labs,cards,lang=""):
    """One chapter as it will be, the one that shows the most: what is seen here is what will be studied."""
    def matches_lang(u):
        if lang not in ("es","en"):
            return True
        text = u["theory"]["text"] or ""
        detected = language([{"text":text}]) if len(text)>=120 else ""
        return not detected or detected==lang
    def shows(u):
        mine = [x for x in labs if x["unit"]==u["id"]]
        return matches_lang(u),bool(u["theory"]["text"]),bool(u["examples"])+bool(mine)+bool(u.get("talks"))+any(c["source"] in u["chunks"] for c in cards),len(synthesis.essential(u)["lines"])
    if not units:
        return None
    u = max(units,key=shows)
    shown = next((x for x in u["examples"] if x.get("code")),None)
    ask = next((c for c in [*u["cards"],*(c for c in cards if c["source"] in set(u["chunks"]))] if not c["question"].startswith(GENERIC)),None)
    lab = next((x for x in labs if x["unit"]==u["id"]),None)
    return dict(id=u["id"],title=u["title"],text=u["theory"]["text"][:900],summary=synthesis.essential(u),
                example=dict(code=shown["code"][:600],text=(shown.get("text") or "")[:300]) if shown else None,
                exercise=dict(title=lab["title"],text=(lab.get("statement") or "")[:400]) if lab else None,
                question=dict(question=ask["question"][:300],answer=ask["answer"][:400]) if ask else None,video=u["talks"][0]["title"] if u.get("talks") else "")


def report(pack,units,labs,plan):
    """What the sources give by themselves, what AI would add and what is missing. Codes only: the browser writes the text."""
    plan = clean(plan or {})
    shown = [u for u in units if not u["hidden"]]
    total = len(shown)
    lacks = Counter(g["kind"] for u in shown for g in u["gaps"])
    sources = pack.get("sources") or {}
    several = sum(len(u["matrix"])>1 for u in shown)
    asked = Counter(c["source"] for c in pack["cards"] if not c["question"].startswith(GENERIC))
    specific = sum(bool(u["cards"] or any(asked[i] for i in u["chunks"])) for u in shown)
    every = Counter(c["source"] for c in pack["cards"])
    spent = effort(shown,labs,every,plan["level"],plan)
    def add(rows):
        return {k:sum(x[k] for x in rows) for k in ("reading","videos","practice","review")}
    required = [spent[u["id"]] for u in shown if u["required"]]
    spoken = language(pack["chunks"])
    year = date.today().year
    old = [v["title"] for v in sources.values() if v["date"] and int(v["date"][:4])<=year-3]
    missing = [dict(id="theory",n=lacks["theory"],names=[u["title"] for u in shown if any(g["kind"]=="theory" for g in u["gaps"])][:8]),
               dict(id="single",n=total-several),dict(id="official",n=int(bool(sources) and not any(v["kind"]=="official" for v in sources.values()))),
               dict(id="undated",n=sum(not v["date"] for v in sources.values())),dict(id="old",n=len(old),names=old[:8]),
               dict(id="language",n=int(bool(spoken) and spoken!=pack["lang"]))]
    return dict(chapters=total,extra=sum(u["hidden"] for u in units),sources=len(sources),language=spoken,
                alone=[dict(id=k,n=n,total=total) for k,n in (("theory",total-lacks["theory"]),("examples",total-lacks["example"]),
                       ("practice",total-lacks["practice"]),("assessment",total-lacks["assessment"]),("compared",several))],
                conflicts=sum(len(u["conflicts"]) for u in shown),
                ai=[dict(id=k,n=n) for k,n in (("examples",lacks["example"]),("exercises",lacks["practice"]),("cards",total-specific),
                    ("diagrams",total),("search",lacks["theory"])) if n],
                missing=[x for x in missing if x["n"]],outline=outline(shown,labs,every,plan["level"]),sample=sample(shown,labs,pack["cards"],pack["lang"]),
                need=add(spent.values()),essential=add(required) if required and len(required)<total else None)
