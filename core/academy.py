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
    need = 0
    if units:
        done = [u for u in units if revision(u)]
        following = next((u for u in units if not revision(u)),None) or next((u for u in units if revision(u)<u["rev"]),None)
        step = dict(title=following["title"],view="path",item=following["id"]) if following else None
        total = len(units)
        plan = catalog.metadata[ident].get("plan") or survey.DEFAULTS
        spent = survey.effort(units,catalog.visible_labs(course),Counter(c["source"] for c in course["cards"]),plan["level"])
        need = sum(sum(spent[u["id"]].values()) for u in units if not revision(u))
    else:
        done = [x for x in lessons if lesson_done(x)]
        following = next((x for x in lessons if not lesson_done(x)),None)
        step = dict(title=following["title"],view="lessons") if following else None
        total = len(lessons)
    deck = {("card",c.get("source"),c["question"]) for c in
            [*catalog.deck(course),*(c for c in _rows(state.get("extra")) if isinstance(c.get("question"),str))]}
    exercises = {("exercise",x["title"],x["task"]) for x in course["exercises"]}
    now = time.time()*1000
    due = weak = 0
    for key,mark in _dict(state.get("stats")).items():
        name = _key(key)
        if not name or not isinstance(mark,dict):
            continue
        due += tuple(name) in deck and _number(mark.get("due"))<=now
        weak += mark.get("level")==0 and (tuple(name) in deck or tuple(name) in exercises)
    labs = catalog.visible_labs(course)
    solved = _dict(state.get("labs"))
    return dict(done=len(done),total=total,next=step,due=due,weak=weak,need=need,
                labs=[sum(bool(_dict(solved.get(x["id"])).get("done")) for x in labs),len(labs)])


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
    return dict(done=done,total=total,next=step,labs=[sum(bool(_dict(solved.get(x["id"])).get("done")) for x in labs),len(labs)],
                due=sum(DAY.fullmatch(str(x.get("due"))) is not None and x["due"]<=day for x in cards),
                weak=sum(not x.get("reviewed") for x in _rows(state.get("weak"))),
                exam=exam if DAY.fullmatch(str(exam)) else None)


def glance(ident,state,day,changed=None):
    """One course at a glance. Damaged progress never hides the course."""
    meta = catalog.metadata[ident]
    result = {k:meta.get(k) for k in ("id","title","examCode","lang","labProvider","native","appearance")}
    result["plan"] = meta.get("plan")
    result.update(need=0,done=0,total=0,due=0,weak=0,labs=[0,0],next=None,exam=None,last=None,days={})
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
