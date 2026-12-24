"""Private course registry. Only reviewed packs can be published by the server."""
from pathlib import Path
import hashlib
import importlib.util
import json
import os
import secrets
import shutil
import threading
import time
import engine
import semantic
if importlib.util.find_spec("rhcsa"):
    import rhcsa
else:  # the public edition does not carry the RHCSA course
    rhcsa = None
import importer
import library
import covers
import discover
import packages
import survey
import synthesis
import logging
import re
from build import ID, LANG, enrich

BASE = Path(__file__).resolve().parents[1]
ROOT = Path(os.getenv("STUDY_COURSES_DIR", BASE/"courses")).absolute()
INBOX = Path(os.getenv("STUDY_INBOX_DIR", BASE/"inbox"))
SUBS = Path(os.getenv("STUDY_SUBS_DIR", BASE/"subs"))
# "auto": the pages follow the browser of each learner.
AUTO = os.getenv("STUDY_LANGUAGE")=="auto"
LANGUAGE = "en" if AUTO else os.getenv("STUDY_LANGUAGE","es")
SLOTS = threading.BoundedSemaphore(3)
lock = threading.Lock()
jobs = threading.Lock()
job = None      # the one long import that goes on without the page
drafts = {}
MAX_DRAFTS = 4
FIND = ("find","collect","found","remove")
KEEP = 7*86400  # reading and approving every chapter on a phone takes more than one sitting
EXAMPLES = BASE/"examples"
SAMPLES = ("linux-en","linux-es","devops","devops-update")
store = None    # private folder for unpublished drafts, set by the server
shelf = None    # private folder for the covers, next to it
free = None     # private folder for the free material somebody chose to bring
courses = {}
metadata = {}


def register(folder):
    ident = folder.name
    if not ID.fullmatch(ident) or folder.is_symlink() or not folder.is_dir():
        return
    files = [folder/"course-meta.json",folder/"pack.json"]
    if any(f.is_symlink() for f in files) or not files[0].is_file():
        return
    meta = json.loads(files[0].read_text())
    if meta["id"] != ident:
        raise ValueError("ID mismatch")
    meta["native"] = rhcsa is not None and ident=="rhcsa" and not files[1].exists() and (folder/"data/course.json").is_file()
    if meta["native"]:
        pack = rhcsa.load(folder,SUBS/ident if (SUBS/ident).is_dir() else None)
        pack["lab"] = meta["labProvider"]
    else:
        pack = json.loads(files[1].read_text())
    if pack.get("status") != "published":
        return
    for batch in library.batches(folder):
        library.merge(pack,batch)
    if not meta["native"]:
        _units(pack,folder)
    counts = [engine.Counter(engine._terms(c["title"]+" "+c["text"])) for c in pack["chunks"]]
    pack["_counts"] = counts
    pack["_latent"] = semantic.index(counts)
    courses[ident] = enrich(pack)
    title = meta["title"]
    color = next((v for pattern,v in [
        ("openshift|kubernetes|cloud|docker", "#3b6fe0"),
        ("security|seguridad|network|redes", "#b04cc0"),
        ("linux|rhel|rhcsa|unix", "#e8b33c"),
        ("python|datos|data|sql", "#1b9ab5")
    ] if re.search(pattern,title+" "+ident,re.I)), "#1f9d6c")
    words = re.findall("[A-Z0-9]+",title.upper())
    icon = "".join(w[0] for w in words[:2]) if len(words)>1 else (words or ["SL"])[0][:2]
    if meta["native"]:
        color,icon = "#e3262b","RH"
    style = meta.get("appearance",{})
    meta["appearance"] = dict(
        color=style.get("color") if re.fullmatch("#[0-9A-Fa-f]{6}",str(style.get("color"))) else color,
        icon=style.get("icon") if re.fullmatch("[A-Z0-9]{1,2}",str(style.get("icon"))) else icon,
        short=str(style.get("short") or (title if len(title)<=20 else title[:21].rsplit(" ",1)[0]))[:20])
    meta["credits"] = _credits(folder)
    meta["plan"] = None if meta["native"] else survey.load(folder)
    metadata[ident] = meta


def _units(pack,folder):
    """Attach the merged course. A damaged revision falls back to the one before it."""
    texts = {c["id"]:c["text"] for c in pack["chunks"]}
    states = [pack.get("synthesis"),*library.revisions(folder)]
    for state in [x for x in reversed(states) if x]:
        try:
            pack["synthesis"] = synthesis.validate(state,texts)
            break
        except (ValueError,TypeError,KeyError,AttributeError):
            logging.warning("Ignoring invalid revision in %s",folder.name)
    else:
        pack["synthesis"] = synthesis.from_course(pack)
    pack["units"],pack["labs"] = synthesis.synthesize(pack["synthesis"],pack["lang"])


def samples():
    """Synthetic folders shipped with the app. A folder of the same name in the inbox wins."""
    mine = _inbox()
    return [x for x in SAMPLES if x not in mine and (EXAMPLES/x).is_dir()]


def brought():
    """Folders with free material. The inbox may be read-only, so they live next to the drafts."""
    try:
        return [x for x in importer.inbox(free) if x not in _inbox()] if free and free.is_dir() else []
    except (ValueError,OSError):
        return []


def _inbox():
    try:
        return importer.inbox(INBOX)
    except (ValueError,OSError):
        return []


def _root(folder):
    """Where a folder of material lives."""
    return EXAMPLES if folder in samples() else free if folder in brought() else INBOX


def _file(token):
    return store/(hashlib.sha256(token.encode()).hexdigest()[:32]+".json")


def _keep(token,item):
    """Unpublished work survives a restart. The published course is never touched here."""
    item = dict(item,until=time.time()+KEEP)
    if store:
        # Disk first: a decision that could not be saved must not look saved.
        try:
            store.mkdir(mode=0o700,parents=True,exist_ok=True)
            engine._write(dict(token=token,plan=item.get("plan"),**{k:item[k] for k in ("pack","update","state","base","included","until")},folder=item.get("folder"),credits=item.get("credits")),_file(token))
        except OSError as error:
            raise ValueError("Draft not saved") from error
    drafts[token] = item


def _forget(token):
    drafts.pop(token,None)
    if store:
        try:
            _file(token).unlink(missing_ok=True)
        except OSError:
            logging.warning("Could not remove a finished draft")


def _full():
    return sum(d.get("saved",True) for d in drafts.values())>=MAX_DRAFTS


def _restore():
    rows = []
    for path in store.glob("*.json") if store and store.is_dir() and not store.is_symlink() else ():
        try:
            if path.is_symlink():
                raise ValueError("link")
            item = json.loads(path.read_text())
            token = item.pop("token")
            if path!=_file(token):
                raise ValueError("name")
            if item["until"]<time.time():
                path.unlink()
                continue
            if item["state"]:
                _refresh(item)
            rows.append((item["until"],token,item))
        except (OSError,ValueError,TypeError,KeyError,AttributeError,RecursionError):
            logging.warning("Ignoring unreadable draft %s",path.name)
    drafts.update((token,item) for _,token,item in sorted(rows,key=lambda x:x[0]))


def init(folder=None,pictures=None,material=None):
    global store,shelf,free
    store,shelf,free = folder,pictures,material
    if LANGUAGE not in LANG:
        raise ValueError("STUDY_LANGUAGE must be en, es or auto")
    ROOT.mkdir(parents=True,exist_ok=True)
    for course in sorted(ROOT.iterdir(),key=lambda p:(p.name!="rhcsa",p.name)):
        register(course)
    _restore()
    _resume()


GENERIC = ("Resume el punto clave de ","Summarise the key point of ")


def _refresh(item):
    """Recompute a draft after every reviewer change."""
    pack = item["pack"]
    texts = {c["id"]:c["text"] for c in pack["chunks"]}
    if item["update"]:
        texts.update((c["id"],c["text"]) for c in courses[pack["id"]]["chunks"])
    item["texts"] = texts
    item["state"] = synthesis.validate(item["state"],texts)
    item["units"],item["labs"] = synthesis.synthesize(item["state"],pack["lang"])


def _preview(item):
    result = importer.preview(item["pack"])
    result["plan"] = item.get("plan")
    if item["state"]:
        state = item["state"]
        if item["pack"].get("inventory"):
            plan = item.get("plan") or metadata.get(item["pack"]["id"],{}).get("plan")
            result["report"] = survey.report(dict(item["pack"],sources=state["sources"]),item["units"],item["labs"],plan)
        result.update(units=item["units"],labs=item["labs"],review=dict(
            sources=state["sources"],decisions=state["decisions"],revision=state["revision"],update=item["update"],included=bool(item["included"]),
            blockers=synthesis.blockers(item["units"]),weak=synthesis.weak_support(item["units"],item["texts"])))
    return result


def _trim(pack,units):
    """Skip repeated generic cards: one source explains each idea, so one set is enough."""
    main = {i for u in units for i in u["theory"]["sources"]}
    specific = {i for u in units if u["cards"] for i in u["chunks"]}
    grouped = {i for u in units if len(u["matrix"])>1 for i in u["chunks"]}
    pack["cards"] = [c for c in pack["cards"] if not c["question"].startswith(GENERIC) or
                     (c["source"] not in specific and (c["source"] in main or c["source"] not in grouped))]


def _publish(item):
    pack,state = item["pack"],item["state"]
    if state:
        pending = synthesis.blockers(item["units"])
        if pending:
            return 409,{"error":"Review pending","blockers":pending}
        pack = dict(pack)  # The draft stays whole in case publishing fails.
        _trim(pack,item["units"])
    folder = ROOT/pack["id"]
    if not item["update"]:
        importer.publish(dict(pack,synthesis=state) if state else pack,ROOT)
        if item.get("plan"):
            try:
                survey.store(folder,item["plan"])
            except (OSError,ValueError):
                logging.warning("Course published without its plan")
                item["plan_lost"] = True
        return None
    if state and courses[pack["id"]]["synthesis"]["revision"]!=item["base"]:
        return 409,{"error":"The course changed meanwhile. Prepare the update again"}
    added = library.append(folder,pack,courses[pack["id"]]) if pack["chunks"] else None
    if state:
        try:
            library.revise(folder,synthesis.freeze(state,item["units"]))
        except Exception:
            # Material and review go together. The same draft can then be published again.
            if added:
                added.unlink(missing_ok=True)
            raise
    return None


def _pictures(item):
    """Covers to choose from, taken from the material once the course exists. It never delays or stops it."""
    name = item.get("folder")
    root = _root(name)
    if shelf and isinstance(name,str) and name in (*samples(),*brought(),*_inbox()):
        threading.Thread(target=covers.harvest,args=(shelf,item["pack"]["id"],root/name),daemon=True).start()


def _draft(body):
    body = body.copy()
    update = body.pop("append",False)
    plan = body.pop("plan",None)
    if plan is not None:
        plan = survey.clean(plan)
    ident = body.get("id")
    if type(update) is not bool:
        raise ValueError("append")
    if update:
        meta = metadata[ident]
        body.update(title=meta["title"],lang=meta["lang"],lab=meta["labProvider"])
    elif ident in metadata:
        return 409,{"error":"Course already exists"}
    included = None
    if "package" in body:
        if update:
            raise ValueError("append")
        pack = packages.draft(body["package"],ident)
        if pack["id"] in metadata:
            return 409,{"error":"Course already exists"}
    else:
        root = _root(body.get("folder"))
        pack = library.prepare(root,body)
        included = _included(root,body.get("folder"))
    if update and pack["chunks"]:
        known = {c["id"] for c in courses[ident]["chunks"]}
        if all(c["id"] in known for c in pack["chunks"]):
            return 409,{"error":"Already added"}
    if not pack["chunks"]:
        return 400,{"error":"No usable content","warnings":pack["warnings"]}
    folder = body.get("folder") if "package" not in body else None
    state,base = pack.pop("synthesis",None),0
    if update:
        # RHCSA keeps its own curriculum. Extra material feeds its search and tutor.
        old = courses[ident].get("synthesis")
        state,base = (synthesis.extend(old,state),old["revision"]) if old else (None,0)
    return dict(pack=pack,update=update,state=state,base=base,included=included,plan=None if update else plan,
                folder=folder,credits=discover.credits(root/folder) if folder else [])


def _included(root,folder):
    """An AI answer already prepared next to the sources. It goes through the same review."""
    path = root/folder/"proposal.json" if folder else None
    if not path or path.is_symlink() or not path.is_file() or path.stat().st_size>4_000_000:
        return None
    try:
        return json.loads(path.read_text())
    except (ValueError,RecursionError):
        return None


def _note(value):
    """Kept on disk so a restart in the middle is told instead of forgotten."""
    global job
    job = value
    if store:
        try:
            if value:
                store.mkdir(mode=0o700,parents=True,exist_ok=True)
                engine._write(value,store/"job.state")
            else:
                (store/"job.state").unlink(missing_ok=True)
        except OSError:
            logging.warning("Could not save the state of an import")


def _resume():
    global job
    job = None
    path = store/"job.state" if store else None
    if not path or path.is_symlink() or not path.is_file():
        return
    try:
        old = json.loads(path.read_text())
        job = {k:str(old[k])[:200] for k in ("key","id","title","state","token","error")}|{"update":old["update"] is True}
        if job["state"]=="working":
            _note(dict(job,state="failed",error="Interrupted"))
    except (OSError,ValueError,TypeError,KeyError,RecursionError):
        logging.warning("Ignoring an unreadable import state")


def _work(mine,body):
    try:
        # Another short request may hold the lock for a moment.
        for _ in range(600):
            status,result = change("draft",body)
            if status!=409 or result["error"]!="Import in progress":
                break
            time.sleep(0.5)
        done = dict(state="done",token=result["token"]) if status==200 else dict(state="failed",error=result["error"])
    except Exception:
        logging.exception("Import failed")
        done = dict(state="failed",error="Import failed")
    with jobs:
        _note(dict(mine,**done))


def start(body):
    """Read the material in the background. The page can be closed meanwhile."""
    ident = body.get("id")
    if not isinstance(ident,str) or not ID.fullmatch(ident):
        return 400,{"error":"Check folder, course ID and source files"}
    with jobs:
        if job and job["state"]=="working":
            return 409,{"error":"Import in progress"}
        title = body.get("title") or metadata.get(ident,{}).get("title") or ident
        mine = dict(key=secrets.token_hex(8),id=ident,title=str(title)[:200],update=body.get("append") is True,state="working",token="",error="")
        _note(mine)
    threading.Thread(target=_work,args=(mine,{k:v for k,v in body.items() if k!="background"}),daemon=True).start()
    return 202,{"job":mine}


def look(body):
    """The running or last import. Naming its key says that somebody has seen how it ended."""
    with jobs:
        if job and job["state"]!="working" and (body.get("seen")==job["key"] or job["state"]=="done" and job["token"] not in drafts):
            _note(None)
        return 200,{"job":job}


def _listed():
    return 200,{"drafts":[dict(token=k,id=d["pack"]["id"],title=d["pack"]["title"],update=d["update"],
                               revising=d["update"] and not d["pack"]["chunks"],
                               pending=len(synthesis.blockers(d["units"])) if d["state"] else 0)
                          for k,d in list(drafts.items()) if d.get("saved",True) and d["until"]>=time.time()]}


def _credit(folder,rows):
    """Free material asks to name its author and licence for as long as the course uses it."""
    path = folder/"credits.json"
    if not rows:
        return
    try:
        engine._write(discover.clean([*_credits(folder),*rows]),path)
    except OSError:
        logging.warning("Could not save the credits of a course")


def _credits(folder):
    path = folder/"credits.json"
    try:
        return discover.clean(json.loads(path.read_text())) if path.is_file() and not path.is_symlink() else []
    except (OSError,ValueError,RecursionError):
        return []


def find(action,body):
    """Free material. None of this waits for an import, and none of it changes a course."""
    try:
        if action=="found":
            return 200,discover.status()
        if action=="collect":
            return 202,discover.collect(free,body,(*_inbox(),*samples()))
        if action=="remove":
            # Only what this search brought. The inbox is never touched.
            name = body.get("folder")
            if name not in brought():
                return 404,{"error":"Unknown folder"}
            if not lock.acquire(False):
                return 409,{"error":"Import in progress"}
            try:
                shutil.rmtree(free/name)
            finally:
                lock.release()
            return 200,{"removed":name}
        if not SLOTS.acquire(blocking=False):
            return 409,{"error":"Busy"}
        try:
            return 200,discover.search(body.get("text"),body.get("lang"))
        finally:
            SLOTS.release()
    except (ValueError,TypeError,AttributeError) as error:
        return 400,{"error":str(error)[:200] if isinstance(error,ValueError) else "Invalid search"}
    except OSError:
        logging.warning("Free material: no access to the folder")
        return 503,{"error":"Could not save"}


def change(action,body):
    if action in FIND:
        return find(action,body)
    if action=="job":
        return look(body)
    if action=="draft" and body.get("background") is True:
        return start(body)
    if action=="drafts" and lock.locked():
        return _listed()  # Reading the list does not wait for an import.
    if not lock.acquire(False):
        return 409,{"error":"Import in progress"}
    try:
        for key in list(drafts):
            if drafts[key]["until"] < time.time():
                _forget(key)
        if action=="drafts":
            return _listed()
        if action in ("draft","revise"):
            # Saved work is never dropped to make room. The learner finishes or deletes a draft.
            # A draft made again takes the place of the old one, even if nobody is looking when it ends.
            body = dict(body)
            old_one = body.pop("replaces",None)
            old_one = old_one if isinstance(old_one,str) and old_one in drafts and drafts[old_one]["update"]==(body.get("append") is True) and drafts[old_one]["pack"]["id"]==body.get("id") else None
            if _full() and not old_one:
                return 409,{"error":"Too many drafts"}
            if action=="revise":
                # Review a published course again, for example to apply an AI proposal.
                old = courses[body["id"]]
                empty = {k:[] for k in (*library.FIELDS,"warnings")}
                item = dict(pack=dict({k:old[k] for k in ("id","title","lang","lab")},**empty,status="draft",
                                      meta=metadata[body["id"]]),update=True,state=old["synthesis"],
                            base=old["synthesis"]["revision"],included=None)
            else:
                item = _draft(body)
                if isinstance(item,tuple):
                    return item
            if item["state"]:
                _refresh(item)
            token = secrets.token_urlsafe(32)
            if action=="revise":
                # Opening a course for review is not work yet. The first change is.
                idle = [k for k,d in drafts.items() if not d.get("saved",True)]
                for old in idle[:max(0,len(idle)-MAX_DRAFTS+1)]:
                    drafts.pop(old)
                drafts[token] = dict(item,until=time.time()+KEEP,saved=False)
            else:
                _keep(token,item)
                if old_one:
                    _forget(old_one)
            return 200,{"draft":_preview(item),"token":token}
        if action=="scan":
            folder = body.get("folder")
            root = _root(folder)
            if folder not in importer.inbox(root):
                raise ValueError("folder")
            return 200,survey.inventory(root/folder)
        if action=="plan" and "id" in body:
            # The plan of a published course. Its content and progress stay as they are.
            ident = body["id"]
            if metadata[ident]["native"]:
                raise ValueError("plan")
            survey.store(ROOT/ident,body.get("plan"))
            metadata[ident]["plan"] = survey.load(ROOT/ident)
            return 200,{"plan":metadata[ident]["plan"]}
        key = body.get("token")
        if not isinstance(key,str) or key not in drafts:
            return 404,{"error":"Unknown or expired draft"}
        item = drafts[key]
        pack = item["pack"]
        if action=="open":
            return 200,{"draft":_preview(item),"token":key}
        if action=="discard":
            _forget(key)
            return 200,{"discarded":True}
        if action=="publish":
            problem = _publish(item)
            if problem:
                return problem
            _forget(key)
            _credit(ROOT/pack["id"],item.get("credits"))
            register(ROOT/pack["id"])
            _pictures(item)
            return 201,{"id":pack["id"],**({"plan":False} if item.get("plan_lost") else {})}
        if action=="plan":
            if item["update"]:
                raise ValueError("plan")  # The course keeps its own, edited in Settings.
            changed = dict(item,plan=survey.clean(body.get("plan")))
            _keep(key,changed)
            return 200,{"draft":_preview(changed),"token":key}
        if not item["state"]:
            raise ValueError("No merge in this draft")
        if action=="brief":
            only = body.get("units")
            return 200,synthesis.brief(pack["id"],pack["title"],pack["lang"],item["units"],item["state"],only)
        if not item.get("saved",True) and _full():
            return 409,{"error":"Too many drafts"}
        trial = {k:v for k,v in item.items() if k!="saved"}
        if action=="review":
            trial["state"] = synthesis.decide(item["state"],body.get("decisions"))
        elif action=="proposal":
            trial["state"] = synthesis.propose(item["state"],item["units"],item["included"] if body.get("included") is True else body.get("proposal"),item["texts"])
        else:
            raise ValueError("action")
        _refresh(trial)
        # Keep the draft untouched unless the whole change was valid.
        _keep(key,trial)
        return 200,{"draft":_preview(trial),"token":key}
    except FileExistsError:
        return 409,{"error":"Course or material already exists"}
    except PermissionError:
        logging.warning("Import %s: unreadable files",action)
        return 400,{"error":"Unreadable files"}
    except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError) as error:
        if isinstance(error,ValueError) and (action in ("review","proposal") or str(error)=="Draft not saved"):
            return 400,{"error":str(error)[:200]}
        if str(error).startswith("Check sensitive content"):
            return 400,{"error":"Sensitive content"}
        return 400,{"error":"Check folder, course ID and source files"}
    finally:
        lock.release()


def visible_labs(course):
    away = {u["id"] for u in course.get("units",[]) if u["hidden"]}
    return [x for x in course.get("labs",[]) if x["unit"] not in away]


def deck(course):
    """The cards a learner sees. Those of hidden chapters are left out."""
    shown = [u for u in course.get("units",[]) if not u["hidden"]]
    gone = {i for u in course.get("units",[]) if u["hidden"] for i in u["chunks"]}-{i for u in shown for i in u["chunks"]}
    return [*(c for c in course["cards"] if c["source"] not in gone),*(c for u in shown for c in u["cards"])]


def respond(courses, body=None, *, embedded=False, lang=None):
    if body is None:
        default = next(iter(courses.values()),{}).get("lang","en")
        return {"embedded":embedded, "lang":lang or default,
                "courses":[dict(id=k,**{f:c[f] for f in ("title","lang","status","lab")})
                           for k,c in courses.items()]}
    if not isinstance(body,dict) or not isinstance(body.get("course"),str):
        raise ValueError("course")
    course = courses[body["course"]]
    action = body.get("action")
    lang = body.get("lang",course["lang"])
    q = body.get("query","")
    if lang not in LANG or not isinstance(q,str) or len(q)>2000 or engine.SECRET.search(q):
        raise ValueError("query")
    if action=="overview":
        units = [u for u in course.get("units",[]) if not u["hidden"]]
        result = {k:course[k] for k in ("title","lang","status","lab","lessons","cards",
                                        "objectives","exercises","warnings")}
        result["cards"] = deck(course)
        plan = metadata.get(body["course"],{}).get("plan") or survey.DEFAULTS
        spent = survey.effort(units,visible_labs(course),engine.Counter(c["source"] for c in course["cards"]),plan["level"])
        units = [dict(u,minutes=sum(spent[u["id"]].values())) for u in units]
        return dict(result,units=units,labs=visible_labs(course),
                    sources=course.get("synthesis",{}).get("sources",{}),
                    merged=bool(course.get("units")) and not course["synthesis"].get("legacy"))
    if action=="source":
        return {"sources":[{k:v for k,v in c.items() if k!="vector"} for c in course["chunks"]
                           if c["id"] == body.get("source")][:1]}
    if not SLOTS.acquire(blocking=False):
        raise BlockingIOError()
    try:
        if action=="search":
            return {"sources":engine.search(course,q,12)}
        if action=="generate":
            subset = {"chunks":engine.search(course,q,8)} if q else course
            return {"cards":engine.generate(subset,lang)}
        if action=="tutor" and body.get("mode") in ("hint","quiz","explain","exercise"):
            return engine.tutor(course,q,lang,body["mode"])
        raise ValueError("action")
    finally:
        SLOTS.release()


def api(handler,courses,body=None,**options):
    try:
        result = respond(courses,body,**options)
    except (ValueError,TypeError,KeyError):
        return handler.send_json({"error":"invalid request"},400)
    except BlockingIOError:
        return handler.send_json({"error":"busy"},429)
    except OSError:
        return handler.send_json({"error":"unavailable"},503)
    return handler.send_json(result)
