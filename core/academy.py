"""How each course is going, computed from its saved progress. Read-only."""
from collections import Counter
from datetime import date, datetime, timedelta
from functools import lru_cache
import json
import math
import re
import time

import catalog
import survey

DAY = re.compile(r"\d{4}-\d{2}-\d{2}")
SPAN = 60  # days of activity sent to the academy
PASSED = ("alone","review")


def today(value=None):
    """The learner's date. Servers often run in UTC, so one day of difference is fine."""
    here = date.today()
    try:
        asked = date.fromisoformat(value or "")
    except ValueError:
        return here
    return asked if abs((asked-here).days)<=1 else here


def _dict(value):
    return value if isinstance(value,dict) else {}


def _rows(value):
    return [x for x in value if isinstance(x,dict)] if isinstance(value,list) else []


def _number(value):
    return value if type(value) in (int,float) and math.isfinite(value) and value>0 else 0


def _day(milliseconds):
    return datetime.fromtimestamp(min(_number(milliseconds)/1000,4e9)).date().isoformat()


def _minutes(state):
    """Minutes per day, sessions or timer, whichever is more. A day with activity but no time counts as 0."""
    days = {}
    for row in _rows(state.get("sessions")):
        if DAY.fullmatch(str(row.get("date"))):
            days[row["date"]] = days.get(row["date"],0)+_number(row.get("minutes"))
    for day,seconds in _dict(state.get("time")).items():
        if DAY.fullmatch(day):
            days[day] = max(days.get(day,0),_number(seconds)/60)
    for row in _rows(state.get("reviews")):
        if _number(row.get("end")):
            days.setdefault(_day(row["end"]),0)
    marks = [*_dict(state.get("rh")).values()]
    for key in ("xlabs","scenarios","mocks","challenges","tickets"):
        for item in _dict(state.get(key)).values():
            marks += _rows(_dict(item).get("attempts"))
    for key in ("units","labs"):
        for item in _dict(state.get(key)).values():
            if _number(_dict(item).get("at")):
                days.setdefault(_day(item["at"]),0)
    for mark in marks:
        if isinstance(mark,dict) and DAY.fullmatch(str(mark.get("date"))):
            days.setdefault(mark["date"],0)
    return days


def _card_key(source,question):
    return json.dumps(["card",source,question],ensure_ascii=False,separators=(",",":"))


def _is_generic_or_cut(text):
    s = str(text or "").strip()
    if not s:
        return True
    if s.startswith(catalog.GENERIC):
        return True
    if s.endswith(("...","…")) or "..." in s or "…" in s:
        return True
    return False


def _clean_title(card,unit):
    if unit and isinstance(unit.get("title"),str) and unit["title"].strip():
        return re.sub(r"\s*[.…]+$","",unit["title"].strip())
    q = str((card or {}).get("question") or "").strip()
    for prefix in catalog.GENERIC:
        if q.startswith(prefix):
            q = q[len(prefix):].strip()
            break
    if " · " in q:
        q = q.split(" · ",1)[0].strip()
    return re.sub(r"\s*[.…]+$","",q).strip(" «»“”")


def _natural_question(card,unit,lang,index=0):
    raw = str((card or {}).get("question") or "").strip()
    if not _is_generic_or_cut(raw):
        return raw
    title = _clean_title(card,unit) or ("este apartado" if lang=="es" else "this section")
    if lang=="es":
        stems = (
            f"¿Qué es lo esencial de «{title}»?",
            f"¿Para qué sirve «{title}» y cómo se aplica?",
            f"¿Qué conviene recordar sobre «{title}»?",
        )
    else:
        stems = (
            f"What is the core idea of “{title}”?",
            f"How does “{title}” work in practice?",
            f"What should you remember about “{title}”?",
        )
    return stems[index % len(stems)]


def _first_paragraph(text):
    for block in str(text or "").split("\n\n"):
        line = re.sub(r"\s+"," ",block).strip()
        if line and not line.startswith("```"):
            return line
    return ""


def _generic(ident,state):
    course = catalog.courses[ident]
    units = [u for u in course.get("units",[]) if not u["hidden"]]
    read = _dict(state.get("read"))
    marks = _dict(state.get("units"))
    # Same keys as the browser: JSON lists of title and source.
    done_lessons = {tuple(_key(k) or ()) for k,on in read.items() if on}
    lessons = course["lessons"]
    def lesson_done(lesson):
        return (lesson["title"],(lesson.get("sources") or [None])[0]) in done_lessons
    def revision(unit):
        mark = marks.get(unit["id"])
        if isinstance(mark,dict):
            return _number(mark.get("rev"))
        own = [x for x in lessons if (x.get("sources") or [None])[0] in unit["chunks"]]
        return unit["rev"] if own and all(map(lesson_done,own)) else 0
    deck_list = [c for c in [*catalog.deck(course),*(c for c in _rows(state.get("extra")) if isinstance(c.get("question"),str))]
                 if isinstance(c,dict) and isinstance(c.get("question"),str)]
    deck_map = {}
    for c in deck_list:
        deck_map[_card_key(c.get("source"),c["question"])] = c
    deck = {tuple(_key(k) or ()) for k in deck_map}
    exercises = {("exercise",x["title"],x["task"]) for x in course["exercises"]}
    stats = _dict(state.get("stats"))
    now = time.time()*1000
    due = weak = 0
    due_keys = []
    for key,mark in stats.items():
        name = _key(key)
        if not name or not isinstance(mark,dict):
            continue
        is_due = tuple(name) in deck and _number(mark.get("due"))<=now
        due += is_due
        if is_due:
            due_keys.append((key,mark))
        weak += mark.get("level")==0 and (tuple(name) in deck or tuple(name) in exercises)
    labs = catalog.visible_labs(course)
    solved = _dict(state.get("labs"))
    # Map each card to its unit (when units exist) so living slices reflect real card fading.
    card_unit = {}
    unit_cards = {u["id"]:[] for u in units}
    for key,card in deck_map.items():
        src = card.get("source")
        qtext = card["question"]
        owner = next((u for u in units if src in u["chunks"] or any(isinstance(x,dict) and x.get("question")==qtext for x in u.get("cards",[]))),None)
        if owner:
            card_unit[key] = owner
            unit_cards[owner["id"]].append((key,card))
    need = 0
    pieces = []
    following = None
    if units:
        done = [u for u in units if revision(u)]
        following = next((u for u in units if not revision(u)),None) or next((u for u in units if revision(u)<u["rev"]),None)
        step = dict(title=following["title"],view="path",item=following["id"]) if following else None
        total = len(units)
        plan = catalog.metadata[ident].get("plan") or survey.DEFAULTS
        spent = survey.effort(units,labs,Counter(c["source"] for c in course["cards"]),plan["level"])
        need = sum(sum(spent[u["id"]].values()) for u in units if not revision(u))
        for u in units:
            rev = revision(u)
            u_labs = [x for x in labs if x.get("unit")==u["id"]]
            u_labs_done = sum(bool(_dict(solved.get(x["id"])).get("done")) for x in u_labs)
            u_cards = unit_cards.get(u["id"],[])
            u_due = 0
            u_seen = 0
            max_overdue = 0.0
            for ckey,_ in u_cards:
                mark = _dict(stats.get(ckey))
                if mark:
                    u_seen += 1
                    d_ms = _number(mark.get("due"))
                    if d_ms and d_ms<=now:
                        u_due += 1
                        max_overdue = max(max_overdue,(now-d_ms)/86400000.0)
            minutes = max(5,int(round(_number(u.get("minutes")) or sum(spent[u["id"]].values()) or 15)))
            fading = 0.0
            if rev and rev < u["rev"]:
                pct,fading,pstate = 0.68,0.45,"updated"
            elif rev:
                pct = 1.0
                if u_due:
                    fading = round(min(1.0,0.30+0.50*(u_due/max(1,len(u_cards)))+0.20*min(1.0,max_overdue/14.0)),2)
                    pstate = "fading"
                else:
                    pstate = "done"
            else:
                ratios = []
                if u_labs:
                    ratios.append(u_labs_done/len(u_labs))
                if u_cards and u_seen:
                    ratios.append(u_seen/len(u_cards))
                partial = (sum(ratios)/len(ratios)) if ratios else 0.0
                if partial>0:
                    pct = round(min(0.85,max(0.18,partial)),2)
                    pstate = "partial"
                else:
                    pct = 0.0
                    pstate = "next" if following and u["id"]==following["id"] else "todo"
            pieces.append(dict(id=u["id"],title=u["title"],minutes=minutes,done=pct,fading=fading,
                               state=pstate,due=u_due,labs=[u_labs_done,len(u_labs)]))
    else:
        done = [x for x in lessons if lesson_done(x)]
        following = next((x for x in lessons if not lesson_done(x)),None)
        step = dict(title=following["title"],view="lessons") if following else None
        total = len(lessons)
        for idx,lesson in enumerate(lessons):
            ok = lesson_done(lesson)
            pieces.append(dict(id=json.dumps([lesson["title"],(lesson.get("sources") or [None])[0]],ensure_ascii=False,separators=(",",":")),
                               title=lesson["title"],minutes=15,done=1.0 if ok else 0.0,fading=0.0,
                               state="done" if ok else ("next" if following is lesson else "todo"),due=0,labs=[0,0]))
    # Real due cards for "study from second one": real non-template questions first, then misses, then most overdue.
    lang = course.get("lang") or catalog.metadata[ident].get("lang") or "es"
    due_keys.sort(key=lambda pair:(
        1 if _is_generic_or_cut((deck_map.get(pair[0]) or {}).get("question","")) else 0,
        0 if _dict(pair[1]).get("level")==0 else 1,
        _number(_dict(pair[1]).get("due")),
    ))
    prompts = []
    for idx,(ckey,mark) in enumerate(due_keys[:12]):
        card = deck_map.get(ckey)
        if not card or not isinstance(card.get("answer"),str) or not card["answer"].strip():
            continue
        owner = card_unit.get(ckey)
        clean_q = _natural_question(card,owner,lang,idx)
        prompts.append(dict(kind="card",key=ckey,question=clean_q,answer=card["answer"].strip(),
                            source=card.get("source") or "",unitId=owner["id"] if owner else "",
                            unitTitle=owner["title"] if owner else "",level=int(_number(mark.get("level")))))
    # Fallback opener: (1) real non-template card in next chapter, (2) real exercise, (3) clean card anywhere,
    # (4) natural rewrite of next chapter's card, (5) natural question from next chapter's theory.
    opener = None
    if following and units:
        for ckey,card in unit_cards.get(following["id"],[]):
            ans = str(card.get("answer") or "").strip()
            if ans and not _is_generic_or_cut(card.get("question","")):
                opener = dict(kind="card",key=ckey,question=card["question"].strip(),answer=ans,
                              source=card.get("source") or "",unitId=following["id"],unitTitle=following["title"],isOpener=True)
                break
    if not opener and course.get("exercises"):
        for ex in course["exercises"]:
            q_ex = (str(ex.get("title") or "")+" · "+str(ex.get("task") or "")).strip(" ·")
            ans_ex = str(ex.get("answer") or "").strip()
            if q_ex and ans_ex and not _is_generic_or_cut(q_ex):
                opener = dict(kind="exercise",key=json.dumps(["exercise",ex["title"],ex["task"]],ensure_ascii=False,separators=(",",":")),
                              question=q_ex,answer=ans_ex,source="",unitId="",unitTitle="",isOpener=True)
                break
    if not opener and deck_map:
        for ckey,card in deck_map.items():
            ans = str(card.get("answer") or "").strip()
            if ans and not _is_generic_or_cut(card.get("question","")):
                owner = card_unit.get(ckey)
                opener = dict(kind="card",key=ckey,question=card["question"].strip(),answer=ans,
                              source=card.get("source") or "",unitId=owner["id"] if owner else "",
                              unitTitle=owner["title"] if owner else "",isOpener=True)
                break
    if not opener and following and units:
        for idx,(ckey,card) in enumerate(unit_cards.get(following["id"],[])):
            ans = str(card.get("answer") or "").strip()
            if ans:
                opener = dict(kind="card",key=ckey,question=_natural_question(card,following,lang,idx),answer=ans,
                              source=card.get("source") or "",unitId=following["id"],unitTitle=following["title"],isOpener=True)
                break
    if not opener and following and units:
        theory = _first_paragraph(_dict(following.get("theory")).get("text"))
        if theory:
            opener = dict(kind="topic",key="",question=_natural_question({},following,lang,0),answer=theory,
                          source="",unitId=following["id"],unitTitle=following["title"],isOpener=True)
    if not opener and deck_map:
        ckey,card = next(iter(deck_map.items()))
        ans = str(card.get("answer") or "").strip()
        if ans:
            owner = card_unit.get(ckey)
            opener = dict(kind="card",key=ckey,question=_natural_question(card,owner,lang,0),answer=ans,
                          source=card.get("source") or "",unitId=owner["id"] if owner else "",
                          unitTitle=owner["title"] if owner else "",isOpener=True)
    for prompt in prompts+([opener] if opener else []):
        src = deck_map.get(prompt["key"]) or (ex if prompt["kind"]=="exercise" else {})
        prompt.update(alt=src.get("alt",[]),ideas=src.get("ideas",[]),answerKind=src.get("kind"))
    return dict(done=len(done),total=total,next=step,due=due,weak=weak,need=need,
                labs=[sum(bool(_dict(solved.get(x["id"])).get("done")) for x in labs),len(labs)],
                pieces=pieces,prompts=prompts,opener=opener,spot=_spot(labs,solved,following["id"] if units and following else None))


def _spot(labs,solved,following=None):
    """The one practice worth showing on the front page: the next one or, with nothing left, the last one checked."""
    left = [x for x in labs if not _dict(solved.get(x["id"])).get("done")]
    if left:
        x = next((x for x in left if following and x.get("unit")==following),left[0])
        return dict(state="next",id=x["id"],title=x["title"],kind=x.get("kind") or "exercise",minutes=int(_number(x.get("minutes"))))
    checked = [(int(_number(_dict(solved.get(x["id"])).get("at"))),x) for x in labs if _dict(solved.get(x["id"])).get("done")=="checked"]
    if not checked:
        return None
    at,x = max(checked,key=lambda pair:pair[0])
    return dict(state="checked",id=x["id"],title=x["title"],kind=x.get("kind") or "exercise",at=_day(at) if at else None)


def _key(text):
    try:
        value = json.loads(text)
    except (ValueError,RecursionError):
        return None
    return value if isinstance(value,list) and all(x is None or isinstance(x,str) for x in value) else None


@lru_cache(maxsize=16)
def _file(path,_changed):
    return json.loads(path.read_text(encoding="utf-8"))


def _data(ident,name):
    path = catalog.ROOT/ident/"data"/(name+".json")
    if path.is_symlink() or not path.is_file():
        return {}
    return _file(path,path.stat().st_mtime_ns)


def _tracks(meta,state,day):
    """The RHCSA curriculum: official courses with a status per chapter. Same order as its Today page."""
    ident = meta["id"]
    status = {k:_dict(v).get("status") for k,v in _dict(state.get("rh")).items()}
    rules = _data(ident,"map")
    phases = _dict(_data(ident,"phases")).get("phases") or []
    scope = {}
    for track in meta.get("tracks") or []:
        skip = {n for n,m in _dict(rules.get(track)).items() if m.get("inExam") is False}
        scope[track] = {c["n"]:c["title"] for c in _dict(_data(ident,track)).get("chapters",[]) if str(c["n"]) not in skip}
    done = sum(status.get(f"{t}:{n}") in PASSED for t in scope for n in scope[t])
    step = None
    for phase in phases:
        track = phase.get("course")
        if not scope.get(track) or all(status.get(f"{track}:{n}") for n in scope[track]):
            continue
        order = list(dict.fromkeys([n for w in phase.get("weeks",[]) for n in w["chapters"]]+list(scope[track])))
        pending = [n for n in order if n in scope[track] and status.get(f"{track}:{n}") not in PASSED]
        pending.sort(key=lambda n:status.get(f"{track}:{n}")=="repeat")
        step = dict(title=f"{track.upper()} · {pending[0]}. {scope[track][pending[0]]}",view="chapters")
        break
    total = sum(map(len,scope.values()))
    if not step and total:
        step = dict(title=str((phases or [{}])[-1].get("title") or "Mocks"),view="mocks")
    # Cards that no longer exist keep their marks, but there is nothing to review.
    deck = {x["id"] for name in ("recall","challenges","tickets") for x in _data(ident,name) or []}
    deck |= {x.get("id") for x in _rows(state.get("customCards")) if isinstance(x.get("id"),str)}
    cards = [x for k,x in _dict(state.get("recall")).items() if k in deck and isinstance(x,dict)]
    labs = _data(ident,"labs") or []
    solved = _dict(state.get("xlabs"))
    exam = _dict(state.get("settings")).get("examDate")
    pieces = []
    for track,chapters in scope.items():
        for n,title in chapters.items():
            st = status.get(f"{track}:{n}")
            if st in PASSED:
                pdone,pfade,pstate = 1.0,0.0,"done"
            elif st=="repeat":
                pdone,pfade,pstate = 0.5,0.45,"fading"
            else:
                pdone,pfade,pstate = 0.0,0.0,"todo"
            pieces.append(dict(id=f"{track}:{n}",title=f"{track.upper()} · {n}. {title}",minutes=25,done=pdone,fading=pfade,state=pstate,due=0,labs=[0,0]))
    return dict(done=done,total=total,next=step,labs=[sum(bool(_dict(solved.get(x["id"])).get("done")) for x in labs),len(labs)],
                due=sum(DAY.fullmatch(str(x.get("due"))) is not None and x["due"]<=day for x in cards),
                weak=sum(not x.get("reviewed") for x in _rows(state.get("weak"))),
                exam=exam if DAY.fullmatch(str(exam)) else None,
                pieces=pieces,prompts=[],opener=None)


def glance(ident,state,day,changed=None):
    """One course at a glance. Damaged progress never hides the course."""
    meta = catalog.metadata[ident]
    result = {k:meta.get(k) for k in ("id","title","examCode","lang","labProvider","native","appearance")}
    result["plan"] = meta.get("plan")
    result.update(need=0,done=0,total=0,due=0,weak=0,labs=[0,0],next=None,exam=None,last=None,days={},pieces=[],prompts=[],opener=None,spot=None)
    try:
        state = _dict(state)
        result.update(_tracks(meta,state,day.isoformat()) if meta["native"] else _generic(ident,state))
        result["exam"] = result["exam"] or (meta.get("plan") or {}).get("date")
        first = (day-timedelta(days=SPAN)).isoformat()
        days = _minutes(state)
        # Phones ahead of the server can already be in tomorrow.
        past = [d for d in days if d<=(day+timedelta(days=1)).isoformat()]
        if not past and changed and (result["done"] or result["due"] or result["labs"][0]):
            past = [_day(changed*1000)]
        result.update(last=max(past,default=None),days={d:round(days[d]) for d in past if d in days and d>=first})
    except (ValueError,TypeError,KeyError,AttributeError,OSError,OverflowError):
        result["problem"] = True
    return result
