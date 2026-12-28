"""Generate a private, reviewable draft. Use engine.py publish to release it."""
import argparse
from collections import Counter
import json
from pathlib import Path
import re
import sys
import engine
if str(Path(__file__).resolve().parents[1]) not in sys.path:
    sys.path.append(str(Path(__file__).resolve().parents[1]))
import labs
import scope
import synthesis
import webpage

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
LANG = ("es","en")


def enrich(course):
    course.setdefault("lab", "theory")
    course.setdefault("objectives", [lesson["title"] for lesson in course["lessons"]])
    course.setdefault("exercises", [])
    return course


def draft(root, lang=None, ai=False, transcribe=False, videos=True, objectives=None, *, topic="", omit=(), keep=(), updating=False, path_id="", titled="", known=""):
    settings = root / "course.json"
    if settings.is_symlink():
        raise ValueError("Invalid manifest")
    data = json.loads(settings.read_text(encoding="utf-8")) if settings.exists() else {}
    if not isinstance(data,dict):
        raise ValueError("Manifest must be an object")
    detected = engine.detect_meta(root)
    explicit_lang = lang or data.get("lang") or detected.get("lang")
    resolved_lang = explicit_lang or "es"
    if resolved_lang not in LANG:
        raise ValueError("Invalid language")
    title = data.get("title") or detected.get("title") or root.name
    lab = data.get("lab","theory")
    if not isinstance(title,str) or not isinstance(lab,str) or not ID.fullmatch(lab):
        raise ValueError("Invalid title or lab")
    # Pages of a manual, as whoever brought them declared. A title of its own does not make a note a manual.
    declared = data.get("sources") if isinstance(data.get("sources"),dict) else {}
    manuals = {k for k,v in declared.items() if isinstance(v,dict) and (v.get("licence") or v.get("kind")=="official")}
    course = engine.build(root,resolved_lang,title,transcribe=transcribe,
                          transcribe_lang=explicit_lang,videos=videos,manuals=manuals)
    for key,meta in declared.items():
        if isinstance(meta,dict) and type(meta.get("left")) is int and meta["left"]>0:
            ref_url = meta.get("docs_url") or meta.get("url") or ""
            label_name = str(meta.get("title") or key).split(" · ",1)[0]
            if ref_url and engine._safe_url(ref_url):
                course["warnings"].append(
                    f"{label_name}: quedan {meta['left']} páginas más de consulta en {ref_url}" if resolved_lang=="es"
                    else f"{label_name}: {meta['left']} more reference pages available at {ref_url}")
    course["lab"] = lab
    if objectives and "objectives" not in data:
        data = dict(data, objectives=list(objectives))
    if "exercises" in data:
        if not isinstance(data["exercises"],list) or not all(isinstance(e,dict) and
                all(isinstance(e.get(k),str) for k in ("title","task","answer")) for e in data["exercises"]):
            raise ValueError("Invalid exercises")
        course["exercises"] = [{k:e[k] for k in ("title","task","answer","kind","ideas","alt") if k in e} for e in data["exercises"]]
    if "objectives" in data:
        if not isinstance(data["objectives"],list) or not all(isinstance(x,str) for x in data["objectives"]):
            raise ValueError("Invalid objectives")
        course["objectives"] = data["objectives"]
    # The folder name is not a topic, and neither are headings the draft itself invented.
    manifest_title = data.get("title") if isinstance(data.get("title"),str) else ""
    named = str(topic or "").strip()
    asked = named or manifest_title or str(titled or "")
    lessons = syllabus([scope.file_of(o[1]) for o in course["origins"]])
    tops = {f.split("/")[0]+"/" for f in lessons}
    # Three or more numbered folders at the top are the lessons themselves, not several courses.
    whole = any(_LESSON.match(t) for t in tops)
    course["numbered"] = dict.fromkeys(tops,True)
    report = scope.judge(scope.sources_of(course,whole),asked,hint=" ".join([*(objectives or ()),*([manifest_title] if named else [])]),
                         known=known,loose=not named and not objectives and not known,path_id=path_id or "",omit=omit or (),keep=keep or (),
                         updating=bool(updating),lang=resolved_lang,ai=bool(ai))
    course.pop("numbered")
    waiting = report["pending"]
    if ai and waiting:
        # Nothing is sent to a model until the learner has said what belongs to the course.
        raise ValueError("Confirm the material first")
    scope.apply(course,report)
    course["owners"] = scope.owners(course,waiting)
    if ai:
        engine.smart(course,resolved_lang)
    course["synthesis"] = sources(course,data)
    remembered = synthesis.clean_scope(scope.remember(report))
    course["synthesis"].setdefault("decisions",{})
    course["synthesis"]["decisions"]["scope"] = remembered
    course["scope"] = remembered
    return enrich(course)


_LESSON = re.compile(r"^\d{1,3}(?!\.\d)\s*(?:[-–_.)]+\s*|\s)(?=\S)")
_TEST = re.compile(r"(?i)^(?:ex[aá]men(?:es)?|test|quiz|cuestionario|autoevaluaci[oó]n|exam|assessment)\b")
_NUMBER = re.compile(r"\d+(?:\.\d+)+")


def neat(title):
    """'C04-102-2-02-Gestores-de-arranque · p. 1' -> 'Gestores de arranque · p. 1'"""
    name,mark,page = title.partition(" · ")
    name = engine._LOCALE_SUFFIX_RE.sub("",name.strip())
    clean = re.sub(r"^[A-Za-z]?\d+(?:-\d+){1,4}[-_ ]+(?=\D)","",_LESSON.sub("",name))
    if " " not in clean:
        clean = re.sub(r"[-_]+"," ",clean).strip()
    clean = re.sub(r"\.\s*$","",clean)
    return (clean[:1].upper()+clean[1:] if re.search(r"\w",clean) else name)+mark+page


_CODE = re.compile(r"(?:^|\s)-{1,2}[A-Za-z]|=|^\s*(?:sudo|cd|ls|cp|mv|rm|echo|export|mkdir|chmod|chown|systemctl|dnf|apt|yum|git|docker|kubectl)\s|[{};|]\s*$")
_BULLET = re.compile(r"^\s*(?:[•‣▸►▪◦●○■□✓✔➢➔→]|[-–*](?=\s))\s*")


def slides(pages):
    """Readable text from the pages of a PDF: no running headers, real lists and whole lines."""
    rows = [[line.strip() for line in page.splitlines()] for page in pages]
    edge = Counter(x for page in rows for x in {*[y for y in page if y][:1],*[y for y in page if y][-1:]})
    many = {x for x,n in edge.items() if n>=2 and n>=0.3*len(rows) and len(x)<=90}
    out,seen = [],set()
    for page in rows:
        text,kind = [],""
        # Running headers and page numbers live at the edges. The same line in the middle is content.
        filled,drop = [n for n,line in enumerate(page) if line],set()
        for side in (filled,filled[::-1]):
            for n in side:
                if page[n] in many and page[n] not in seen:
                    seen.add(page[n])
                elif page[n] in many or re.fullmatch(r"\d{1,4}",page[n]):
                    drop.add(n)
                else:
                    break
        for n,line in enumerate(page):
            if n in drop:
                continue
            if not line:
                kind = ""
                continue
            item = _BULLET.sub("",line)
            if item!=line and item:
                text.append(("- ","list",item))
                kind = "list"
            elif text and kind and len(text[-1][2])>=45 and not re.search(r"[.:;!?]$",text[-1][2]) and not line.isupper() and not re.match(r"[$#] |/\w",line) and not (_CODE.search(line) and _CODE.search(text[-1][2])):
                # The page was too narrow for the sentence.
                text[-1] = (*text[-1][:2],text[-1][2]+" "+line)
            elif text and kind and line[:1].islower() and len(text[-1][2])>=20 and not re.search(r"[.:;!?]$",text[-1][2]) and not re.search(r"(?:^|\s)-{1,2}\w|\s[/~]\w*",line+" "+text[-1][2]):
                text[-1] = (*text[-1][:2],text[-1][2]+" "+line)
            else:
                text.append(("","line",line))
                kind = "line"
        made,last = "",""
        for mark,sort,line in text:
            made += ("" if not made else "\n" if sort==last else "\n\n")+mark+line
            last = sort
        out.append(made)
    return out


def syllabus(files):
    """{file: (source, lesson folder)} when a course comes in numbered lessons. They are its own table of contents."""
    out,groups = {},{}
    paths = [f for f in files if not f.startswith("course_structure.json#")]
    top = {f.split("/")[0] for f in paths if "/" in f and _LESSON.match(f.split("/")[0])}
    # The chosen folder may be the course itself or hold several sources.
    level = 0 if len(top)>=3 and sum(f.split("/")[0] in top for f in paths)>=0.6*len(paths) else 1
    for f in paths:
        parts = f.split("/")
        if len(parts)>level+1:
            groups.setdefault(parts[0] if level else "",[]).append((f,parts[level]))
    for source,rows in groups.items():
        numbered = [(f,x) for f,x in rows if _LESSON.match(x)]
        if len({x for _,x in numbered})<3 or len(numbered)<0.6*len(rows):
            continue
        names = {x:_LESSON.sub("",x).strip() for _,x in numbered}
        # "LPIC - 101.2 Boot": what most lessons repeat says nothing.
        heads = Counter(m[1].strip() for n in names.values() if (m := re.match(r"([\w .]{2,24}?)\s*-\s+\S",n)))
        common = next((h for h,n in heads.most_common(1) if n>=0.3*len(names)),None)
        if common:
            names = {x:re.sub(r"^"+re.escape(common)+r"\s*-\s+","",n) for x,n in names.items()}
        # A test belongs to the lesson it asks about, or to the one before it.
        home,past = {},[]
        for x in sorted(names,key=lambda x:(int(re.match(r"\d+",x)[0]),x)):
            if _TEST.match(names[x]) and past:
                asked = set(_NUMBER.findall(names[x]))
                home[x] = next((p for p in reversed(past) if asked&set(_NUMBER.findall(names[p]))),past[-1])
            else:
                home[x] = x
                past.append(x)
        # "3 - Practice" and "7 - Practice" are two lessons. The later ones keep their number.
        used = set()
        for x in past:
            if names[x].lower() in used:
                names[x] += f" ({int(re.match(r'[0-9]+',x)[0])})"
            used.add(names[x].lower())
        for f,x in numbered:
            out[f] = (source,names[home[x]],home[x]!=x)
    return out


_FILLER = re.compile(r"(?i)(?:resumen|summary|conclusi(?:[oó]n|ones?)|conclusions?|introducci[oó]n|introduction|overview|visi[oó]n general|contexto|context|motivaci[oó]n|motivation|requisitos(?: previos)?|"
    r"prerequisites|requirements|before you begin|antes de (?:empezar|comenzar)|next(?: steps)?|what.?s next|(?:pr[oó]ximos|siguientes) pasos|a continuaci[oó]n|limpieza|clean ?up|objetivos?|objectives?|notas?|notes?|"
    r"ejemplos?|examples?|(?:ejercicios|preguntas)(?: de \w+)?|(?:sample |review )?(?:exercises|questions)|configuraci[oó]n|configuration|instalaci[oó]n|installation|limitaciones|limitations|crear|create|creaci[oó]n|"
    r"borrar|eliminar|delete|actualizar|update|listar|list|debate|discusi[oó]n|discussion|(?:fundamentos|detalles) del examen|exam essentials|cobertura de los objetivos del plan de estudios|\w)")


def sources(course,data):
    """Starting point for the merge. Each top-level folder or loose file is one source."""
    declared = data.get("sources",{})
    lab_rows = data.get("labs",[])
    if not isinstance(declared,dict) or not isinstance(lab_rows,list):
        raise ValueError("Invalid sources or labs")
    sections,meta,spine = [],{},set()
    origins = course.pop("origins")
    # Declared objectives are the syllabus. Without them, the lessons of a course are.
    lessons = {} if data.get("objectives") else syllabus([file for _,file,_ in origins])
    if lessons:
        # Lesson 10 comes after lesson 2, whatever the order of the file names.
        course_files = iter(sorted((o for o in origins if o[1] in lessons),
                                   key=lambda o:[(int(x) if x.isdecimal() else 0,x) for x in re.split(r"([0-9]+)",o[1])]))
        origins = [next(course_files) if o[1] in lessons else o for o in origins]
    for name,file,records in origins:
        # redes.pdf and redes.md are two sources that may disagree, so loose files keep their extension.
        toc = file.startswith("course_structure.json#")
        base = "course_structure.json" if toc else re.sub(r"#[^./]*$","",file)
        key = synthesis.plain(name if "/" in base else base)[:160]
        extra = {}
        ext = Path(base).suffix.lower()
        if file in lessons:
            source,lesson,test = lessons[file]
            key = synthesis.plain(source or course["title"])[:160]
            name = source or course["title"]
            records = [(neat(title),*rest) for title,*rest in records]
            extra = dict(lesson=synthesis.plain(lesson)[:160],part="test" if test else "talk" if ext in {".srt",".vtt"}|engine.MEDIA else "")
        if ext==".pdf":
            records = [(title,text,*rest) for (title,_,*rest),text in zip(records,slides([r[1] for r in records])) if text]
        rows = synthesis.collect(records,key,file)
        book = ext==".epub" or ext==".md" and any(" › " in s["title"] for s in rows)
        for s in rows:
            s.update(extra)
            if book and not extra:
                chapter,mark,title = s["title"].partition(" › ")
                s.update(lesson=chapter,part="")
                if mark:
                    s["title"] = title or chapter
                    # A problem, its solution and the discussion are about the same thing.
                    subject,_,label = s["title"].rpartition(" › ")
                    subject = subject if webpage.LABEL.match(label) else s["title"]
                    # "Summary" of two books is not the same subject. What it sums up is.
                    subject = chapter if _FILLER.fullmatch(subject.strip(" :.")) else subject
                    s["topic"] = (synthesis.topic(subject) or subject or s["title"])[:160]
        if rows and len(sections)<synthesis.MAX_SECTIONS:
            sections += rows[:synthesis.MAX_SECTIONS-len(sections)]
            if file in lessons:
                spine.add(key)
            row = declared.get(base,declared.get(name,{}))
            if not isinstance(row,dict) or row.get("kind","unknown") not in synthesis.KINDS:
                raise ValueError("Invalid source")
            date = str(row.get("date") or "")
            if date and not re.fullmatch(r"\d{4}(?:-\d{2}(?:-\d{2})?)?",date):
                raise ValueError("Invalid source date")
            title = str(row.get("title") or (course["title"] if toc else name))
            meta[key] = dict(title=synthesis.plain(title)[:160],kind=row.get("kind") or ("course" if key in spine else "book" if ext==".epub" else "unknown"),date=date)
    # Manifests name the objective. Stored labs use its stable ID.
    lab_rows = [dict(x,unit=synthesis._slug(x["unit"])) if isinstance(x,dict) and isinstance(x.get("unit"),str) and x["unit"]
                else x for x in lab_rows]
    state = synthesis.initial(sections,meta,data.get("objectives",[]),[labs.validate(x) for x in lab_rows])
    if spine:
        state["spine"] = sorted(spine)
        # Whatever a book says beyond the syllabus is kept, but hidden until somebody wants it.
        inside = {s["id"] for s in sections if s.get("lesson") and s["source"] in spine and not engine._ADVERT.search(s["lesson"])}
        outside = [u["id"] for u in synthesis.synthesize(state)[0] if not any(s["id"] in inside for m in u["matrix"] for s in m["sections"])]
        if inside and outside:
            state["decisions"]["hide"] = outside
    return state


if __name__=="__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("folder",type=Path)
    cli.add_argument("id")
    cli.add_argument("--lang","--language",choices=LANG,default=None)
    cli.add_argument("--ai",action="store_true")
    cli.add_argument("--transcribe",action="store_true")
    cli.add_argument("--keep",action="append",default=[],metavar="NAME",help="doubtful material that does belong")
    cli.add_argument("--omit",action="append",default=[],metavar="NAME",help="material to leave out")
    args = cli.parse_args()
    if not ID.fullmatch(args.id):
        cli.error("Use a lowercase course ID")
    output = Path("drafts")/(args.id+".json")
    if output.exists():
        cli.error("Choose a new draft ID")
    told = dict(omit=args.omit,keep=args.keep)
    result = draft(args.folder,args.lang,False,args.transcribe,**told)
    if result["scope"]["pending"]:
        cli.error("Does this belong to the course? Repeat with --keep or --omit for each one: "+", ".join(result["scope"]["pending"]))
    if args.ai:
        result = draft(args.folder,args.lang,True,args.transcribe,**told)
    for key in ("skipped","scope","owners"):
        result.pop(key)
    result.pop("synthesis")  # This CLI feeds engine.py publish. The web flow keeps the merge.
    engine._write(result,output)
    print(output,len(result["chunks"]),"chunks")
    for item in result["warnings"]:
        print(item)
    if not result["chunks"]:
        cli.error("No content found")
