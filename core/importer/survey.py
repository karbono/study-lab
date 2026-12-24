"""What the learner answered and what the material can give before a course exists. Nothing here uses AI or the network."""
from collections import Counter
from datetime import date
import json
import os
from pathlib import Path
import re
import tempfile

import engine

CHOICES = dict(goal=("exam","work","learn","refresh"),level=("new","some","advanced"),
               search=("no","official","wide"),ai=("no","local","paid"))
USES = ("cards","examples","exercises","diagrams","search")
DEFAULTS = dict(goal="learn",target="",date=None,hours=None,minutes=None,days=5,level="new",videos=None,search="no",ai="no",uses=[])
KINDS = {"pdf":{".pdf"},"ebook":{".epub",".mobi",".azw3",".djvu",".cbz",".cbr"},"web":{".html",".htm",".url"},
         "notes":{".md",".txt",".rst"},"subtitles":{".vtt",".srt"},"video":{".mp4",".webm",".mkv",".mov"},"audio":{".mp3",".wav",".m4a"},
         "image":{".jpg",".jpeg",".png",".webp",".tif",".tiff",".heic"},"office":{".docx",".doc",".odt",".pptx",".ppt",".odp",".xlsx"},
         "archive":{".zip",".rar",".7z",".tar",".gz"}}
MAX_FILES = 20000
SPEED = dict(new=100,some=140,advanced=190)  # words a minute when studying, slower than plain reading
COMMON = dict(es=set("el la los las de que y en un una por con para se no es como más del al lo su".split()),
              en=set("the of and to in is that for it with as on are this be by an or from you not".split()))


def clean(raw):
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
    if plan["date"] is not None:
        if not isinstance(plan["date"],str) or not re.fullmatch(r"\d{4}-\d{2}-\d{2}",plan["date"]):
            raise ValueError("Invalid plan")
        date.fromisoformat(plan["date"])
    for key,low,high in (("minutes",5,480),("days",1,7),("hours",1,3000)):
        if not (key!="days" and plan[key] is None) and (type(plan[key]) is not int or not low<=plan[key]<=high):
            raise ValueError("Invalid plan")
    if not (plan["videos"] is None or type(plan["videos"]) is bool) or not isinstance(plan["uses"],list) or any(x not in USES for x in plan["uses"]):
        raise ValueError("Invalid plan")
    return dict(plan,target=text.strip(),uses=[x for x in USES if x in plan["uses"]] if plan["ai"]!="no" else [])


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
        elif sort in ("office","archive") or (sort=="ebook" and path.suffix.lower()!=".epub"):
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
    words = Counter(w for c in chunks[::max(1,len(chunks)//200)] for w in re.findall(r"[a-záéíóúñü]+",c["text"].lower()))
    es,en = (sum(words[w] for w in COMMON[x]) for x in ("es","en"))
    return "" if max(es,en)<20 or max(es,en)<1.5*min(es,en) else "es" if es>en else "en"


def _words(unit):
    parts = [unit["theory"]["text"],*(n["text"] for n in unit["nuances"]),
             *(x.get("text","")+" "+x.get("code","") for k in ("examples","alternatives") for x in unit[k])]
    return sum(len(p.split()) for p in parts)


def minutes(unit,labs,cards,level):
    """An honest estimate: study the text, do the practice and see each card about four times."""
    mine = [x for x in labs if x["unit"]==unit["id"]]
    # Recorded lessons take what they last, whatever the learner knows.
    return dict(reading=max(3,round(_words(unit)/SPEED[level])+sum(x["minutes"] for x in unit.get("talks",[]))),
                practice=sum(x["minutes"] for x in mine) or (10 if unit["examples"] else 0),review=max(2,2*min(cards,20)))


def effort(units,labs,cards,level):
    """Minutes per chapter. cards maps a source excerpt to its number of cards."""
    return {u["id"]:minutes(u,labs,len(u["cards"])+sum(cards.get(i,0) for i in u["chunks"]),level) for u in units}


def report(pack,units,labs,plan):
    """What the sources give by themselves, what AI would add and what is missing. Codes only: the browser writes the text."""
    plan = clean(plan or {})
    shown = [u for u in units if not u["hidden"]]
    total = len(shown)
    lacks = Counter(g["kind"] for u in shown for g in u["gaps"])
    sources = pack.get("sources") or {}
    several = sum(len(u["matrix"])>1 for u in shown)
    asked = Counter(c["source"] for c in pack["cards"] if not c["question"].startswith(("Resume el punto clave de ","Summarise the key point of ")))
    specific = sum(bool(u["cards"] or any(asked[i] for i in u["chunks"])) for u in shown)
    spent = effort(shown,labs,Counter(c["source"] for c in pack["cards"]),plan["level"])
    def add(rows):
        return {k:sum(x[k] for x in rows) for k in ("reading","practice","review")}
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
                missing=[x for x in missing if x["n"]],
                need=add(spent.values()),essential=add(required) if required and len(required)<total else None)
