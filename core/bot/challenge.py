"""Multi-course daily challenges, exercises, progress summaries and safe Telegram HTTP calls."""
import datetime as dt
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from . import ui as U

BASE_URL = os.environ.get("STUDY_API") or os.environ.get("RHCSA_API") or "http://127.0.0.1:8010"
PUBLIC_URL = os.environ.get("STUDY_PUBLIC_URL") or os.environ.get("RHCSA_PUBLIC_URL") or "http://127.0.0.1:8010"
OFF_FLAG = os.environ.get("STUDY_BOT_OFF") or os.environ.get("RHCSA_RETO_OFF") or ""
INTERVALS = [1, 3, 7, 14]
RECENT = 2


def d(s):
    return dt.date.fromisoformat(s)


def current_phase(phases, today):
    items = (phases or {}).get("phases") or []
    if not items:
        return None
    for p in items:
        if d(p["start"]) <= today <= d(p["end"]):
            return p
    started = [p for p in items if d(p["start"]) <= today]
    return started[-1] if started else items[0]


def chapter_keys(phase, today=None):
    if not phase:
        return set()
    keys = set()
    for w in phase.get("weeks", []):
        if today is not None and d(w["start"]) > today:
            continue
        for n in w.get("chapters", []):
            keys.add(f"{phase.get('course')}:{n}")
    return keys


def week_chapter_keys(phase, today):
    if not phase:
        return set()
    for w in phase.get("weeks", []):
        if d(w["start"]) <= today <= d(w["end"]):
            return {f"{phase.get('course')}:{n}" for n in w.get("chapters", [])}
    return set()


def sc_state(progress, sid):
    return ((progress or {}).get("scenarios") or {}).get(sid) or {}


def last_solved(st):
    dates = [a.get("date") for a in st.get("attempts") or [] if a.get("date")]
    return d(max(dates)) if dates else None


def classify(st):
    if not st:
        return "new"
    if st.get("running") is not None:
        return "working"
    if not st.get("done"):
        last = st.get("last")
        return "failed" if last and last.get("passed", 0) < last.get("total", 0) else "new"
    att = st.get("attempts") or []
    if att and att[-1].get("solution"):
        return "helped"
    return "done"


def due_ratio(st, today):
    att = st.get("attempts") or []
    last = last_solved(st)
    days = (today - last).days if last else 999
    interval = INTERVALS[min(max(len(att), 1) - 1, len(INTERVALS) - 1)]
    return days / interval, days


def reached(progress, key):
    c = ((progress or {}).get("rh") or {}).get(key)
    return bool(isinstance(c, dict) and c.get("status"))


def lock_on(progress):
    return ((progress or {}).get("settings") or {}).get("lockPractice") is not False


def lesson_index(map_, tracks=None):
    idx = {}
    if not isinstance(map_, dict):
        return idx
    keys = list(tracks) if tracks is not None else [k for k, v in map_.items() if isinstance(v, dict)]
    for track in keys:
        for n, m in (map_.get(track) or {}).items():
            if n == "note" or not isinstance(m, dict):
                continue
            refs = m.get("sander") or m.get("lessons") or []
            for ref in refs:
                head = str(ref).removeprefix("L").split(".")[0]
                if head.isdigit() and int(head) > 0:
                    idx.setdefault(int(head), []).append(f"{track}:{n}")
    return idx


def groups_open(progress, groups):
    return all(any(reached(progress, k) for k in g) for g in groups if g)


def is_open(sc, progress, chapter_gated=True):
    if not chapter_gated or not lock_on(progress):
        return True
    if ((progress or {}).get("unlocked") or {}).get(f"scenario:{sc['id']}"):
        return True
    return groups_open(progress, [[k] for k in sc.get("chapters", [])])


def card_is_open(card, progress, lessons, chapter_gated=True):
    if not chapter_gated or not lock_on(progress):
        return True
    if ((progress or {}).get("unlocked") or {}).get(f"challenge:{card.get('id')}"):
        return True
    if not card.get("chapters") and not lessons:
        return False
    chs = card.get("chapters") or lessons.get(card.get("lesson")) or []
    return groups_open(progress, [chs])


def pick(scenarios, progress, phases, today, recent=(), console_ok=None, chapter_gated=True):
    if console_ok is None:
        console_ok = today.weekday() >= 5
    phase = current_phase(phases, today)
    phase_keys = chapter_keys(phase, today)
    week_keys = week_chapter_keys(phase, today)
    pool = [s for s in scenarios or [] if is_open(s, progress, chapter_gated=chapter_gated)]
    cands = []
    for i, sc in enumerate(pool):
        st = sc_state(progress, sc["id"])
        kind = classify(st)
        chs = set(sc.get("chapters", []))
        ratio, days = due_ratio(st, today)
        if kind in ("working", "failed"):
            rank, sub, why = 0, 0, "left half done" if kind == "working" else "failed the last check"
        elif kind == "new":
            if phase and (chs & phase_keys):
                rank, sub = 1, 0 if chs & week_keys else 1
                why = f"new, phase {phase['id']}" + (" (this week)" if sub == 0 else "")
            else:
                rank, sub, why = 2, 0, "new" if not phase else "new, from earlier phases"
        elif kind == "helped":
            rank, sub, why = 3, 0, "solved with the solution: repeat it without help"
        elif ratio >= 1:
            rank, sub, why = 4, -ratio, f"spaced review (done {days} d ago)"
        else:
            rank, sub, why = 5, -days, f"review (done {days} d ago)"
        cands.append(((sc["id"] in recent, bool(sc.get("console")) and not console_ok, rank, sub, i), sc, why))
    if not cands:
        return None, ""
    best = min(cands, key=lambda c: c[0])
    return best[1], best[2]


def pick_exercise(exercises, recent=()):
    items = list(exercises or [])
    if not items:
        return None
    for ex in items:
        if ex["id"] not in recent:
            return ex
    return items[0]


def active_days(progress):
    days = set((progress or {}).get("activity") or [])
    for s in (progress or {}).get("sessions") or []:
        if isinstance(s, dict) and s.get("date"):
            days.add(s["date"])
    for st in ((progress or {}).get("scenarios") or {}).values():
        if isinstance(st, dict):
            for a in st.get("attempts") or []:
                if isinstance(a, dict) and a.get("date"):
                    days.add(a["date"])
    for r in ((progress or {}).get("recall") or {}).values():
        if isinstance(r, dict) and r.get("last"):
            days.add(r["last"])
    out = set()
    for x in days:
        try:
            out.add(d(x))
        except (TypeError, ValueError):
            pass
    return out


def streak(progress, today):
    days = active_days(progress)
    cur = today if today in days else today - dt.timedelta(days=1)
    n = 0
    while cur in days:
        n += 1
        cur -= dt.timedelta(days=1)
    return n


def pending_in_phase(scenarios, progress, phases, today):
    phase = current_phase(phases, today)
    keys = chapter_keys(phase, today)
    if not phase:
        todo = [s for s in scenarios or [] if classify(sc_state(progress, s["id"])) in ("new", "working", "failed", "helped")]
        return None, todo
    todo = [
        s for s in scenarios or []
        if set(s.get("chapters", [])) & keys
        and classify(sc_state(progress, s["id"])) in ("new", "working", "failed", "helped")
    ]
    return phase, todo


def objective_text(objs, oid):
    for g in (objs or {}).get("groups", []):
        for o in g.get("objectives", []):
            if o.get("id") == oid:
                return o.get("text")
    return None


def link(public_url, course_id, sid):
    base = (public_url or "").rstrip("/")
    return f"{base}/?course={course_id}#scenario={sid}"


def phase_bar(course, progress, today):
    scenarios = course.get("scenarios") or []
    phases = course.get("phases")
    phase, todo = pending_in_phase(scenarios, progress, phases, today)
    if not phase:
        total = len(scenarios)
        return None, U.progress_bar(total - len(todo), total)
    keys = chapter_keys(phase, today)
    total = len([s for s in scenarios if set(s.get("chapters", [])) & keys])
    return phase, U.progress_bar(total - len(todo), total)


def reason_for(sc, progress, phases, today, chapter_gated=True):
    got, why = pick([sc], progress, phases, today, chapter_gated=chapter_gated)
    return why if got else ""


def domain_rows(course, progress):
    covered = set()
    for sc in course.get("scenarios") or []:
        if classify(sc_state(progress, sc["id"])) in ("done", "helped"):
            covered |= set(sc.get("objectives") or [])
    rows = []
    for g in (course.get("objectives") or {}).get("groups", []):
        ids = [o["id"] for o in g.get("objectives", []) if isinstance(o, dict) and o.get("id")]
        if ids:
            if g.get("id") in U.DOMAINS:
                _, label, color = U.DOMAINS[g["id"]]
            else:
                label = str(g.get("title") or g.get("id") or course.get("title") or "Course")
                color = U.DEFAULT_DOMAIN[2]
            rows.append((label, sum(1 for i in ids if i in covered), len(ids), color))
    return rows


def render_challenge(course, progress, sc, why, today, public_url=PUBLIC_URL, shown=0, status=None, lang="en"):
    title = course.get("title") or course.get("id") or "Study"
    exam_code = course.get("exam_code") or "Exam"
    _, emoji, dom, _ = U.domain_of(sc, course_title=title)
    n = streak(progress, today)
    phase, bar = phase_bar(course, progress, today)
    ex = objective_text(course.get("objectives"), (sc.get("objectives") or [""])[0])
    vm = f"🖥 {U.esc(sc.get('vm', '?'))}" + (" · console" if sc.get("console") else "")
    head_lbl = U.t(lang, "challenge of the day", "reto del día")
    lines = [
        f"<b>{U.esc(title)} · {head_lbl}</b> · {U.day_str(today)}",
        f"{emoji} <b><a href=\"{U.esc(link(public_url, course['id'], sc['id']))}\">{U.esc(sc['title'])}</a></b>",
        f"{U.esc(dom)} · {U.stars(sc.get('difficulty'))} · ⏱ ~{U.esc(sc.get('minutes', '?'))} min",
    ]
    if ex:
        lines.append(f"🎯 {U.esc(exam_code)}: {U.esc(ex[:90])}")
    lines.append(vm)
    if why:
        lines.append(f"📌 {U.esc(why)}")
    if phase:
        lines.append(f"{U.t(lang, 'Phase', 'Fase')} {phase['id']}: {bar}")
    elif course.get("scenarios"):
        lines.append(f"{U.t(lang, 'Scenarios', 'Escenarios')}: {bar}")
    extras = []
    if n >= 2:
        extras.append(U.t(lang, f"🔥 {n}-day streak", f"🔥 Racha de {n} días"))
    cd = U.countdown(((progress or {}).get("settings") or {}).get("examDate"), today, exam_code=exam_code)
    if cd:
        extras.append(cd)
    if extras:
        lines.append(" · ".join(extras))
    lines.append(f"<i>{U.esc(U.quote_for(today))}</i>")
    hh = U.hints_html(sc, shown, lang=lang)
    if hh:
        lines += [""] + hh.splitlines()
    tail_text = str(status)[:4000] if status else ""
    budget = 4000 - (len(tail_text) + 2 if tail_text else 0)
    out, total = [], 0
    for line in lines:
        add = len(line) + (1 if out else 0)
        if total + add > budget:
            if not out and budget > 0:
                out.append(line[:budget])
            break
        out.append(line)
        total += add
    head = "\n".join(out).rstrip("\n")
    if tail_text:
        return f"{head}\n\n{tail_text}" if head else tail_text
    return head


def render_exercise(course, ex, today, reveal=False, lang="en"):
    title = course.get("title") or course.get("id") or "Study"
    head_lbl = U.t(lang, "exercise of the day", "ejercicio del día")
    lines = [
        f"<b>{U.esc(title)} · {head_lbl}</b> · {U.day_str(today)}",
        f"🧪 <b>{U.esc(ex['title'])}</b>",
        "",
        U.esc(ex["task"]),
    ]
    if reveal and ex.get("answer"):
        ans_lbl = U.t(lang, "Answer", "Respuesta")
        lines += ["", f"<b>{ans_lbl}:</b>", f"<pre>{U.esc(ex['answer'][:1500])}</pre>"]
    lines += ["", f"<i>{U.esc(U.quote_for(today))}</i>"]
    return "\n".join(lines)[:4000]


def daily_message(course, progress, today, recent=(), public_url=PUBLIC_URL, lang="en"):
    sc, why = pick(
        course.get("scenarios") or [],
        progress,
        course.get("phases"),
        today,
        recent,
        chapter_gated=course.get("chapter_gated", True),
    )
    if not sc:
        return None, None, None
    return render_challenge(course, progress, sc, why, today, public_url=public_url, lang=lang), sc["id"], sc


def quiz_message(course, progress, today, lang="en"):
    lessons = lesson_index(course.get("map"), tracks=course.get("tracks") or None)
    chapter_gated = course.get("chapter_gated", True)
    cards = [
        c for c in course.get("recall") or []
        if isinstance(c, dict) and c.get("id") and card_is_open(c, progress, lessons, chapter_gated=chapter_gated)
    ]
    if not cards:
        return None
    states = (progress or {}).get("recall") or {}
    now = today.isoformat()
    due = sum(1 for c in cards if isinstance(states.get(c["id"]), dict) and (states[c["id"]].get("due") or "") <= now)
    new = sum(1 for c in cards if not states.get(c["id"]))
    title = course.get("title") or course.get("id") or "Study"
    lines = [
        f"<b>{U.esc(title)} · {U.t(lang, 'quick quiz', 'quiz rápido')}</b> · {U.day_str(today)}",
        f"🃏 {len(cards)} {U.t(lang, 'cards open', 'tarjetas')} · {due} {U.t(lang, 'due', 'pendientes')} · {new} {U.t(lang, 'new', 'nuevas')}",
    ]
    n = streak(progress, today)
    if n >= 2:
        lines.append(U.t(lang, f"🔥 {n}-day streak", f"🔥 Racha de {n} días"))
    lines.append(f"<i>{U.esc(U.quote_for(today))}</i>")
    return "\n".join(lines)


def weekly_message(course, progress, today, lang="en"):
    mon = today - dt.timedelta(days=today.weekday())
    sun = mon + dt.timedelta(days=6)
    title = course.get("title") or course.get("id") or "Study"
    scs = course.get("scenarios") or []
    solved_week = []
    for sc in scs:
        for a in sc_state(progress, sc["id"]).get("attempts") or []:
            if a.get("date"):
                try:
                    if mon <= d(a["date"]) <= sun:
                        solved_week.append(sc)
                        break
                except ValueError:
                    pass
    days = {x for x in active_days(progress) if mon <= x <= sun}
    minutes = 0
    for s in (progress or {}).get("sessions") or []:
        if isinstance(s, dict) and s.get("date"):
            try:
                if mon <= d(s["date"]) <= sun:
                    minutes += int(s.get("minutes") or 0)
            except (TypeError, ValueError):
                pass
    lines = [
        f"📊 <b>{U.esc(title)} · {U.t(lang, 'weekly summary', 'resumen semanal')}</b> ({U.short_date(mon)}–{U.short_date(sun)})",
        f"✅ {U.t(lang, 'Challenges solved', 'Retos resueltos')}: {len(solved_week)} · 📆 {U.t(lang, 'active days', 'días activos')}: {len(days)}/7 · ⏱ {minutes} min",
    ]
    phase = current_phase(course.get("phases"), today)
    if phase:
        wk = week_chapter_keys(phase, today)
        plan = [s for s in scs if set(s.get("chapters", [])) & wk]
        plan_done = [s for s in plan if classify(sc_state(progress, s["id"])) in ("done", "helped")]
        if plan:
            lines.append(f"🗓 {U.t(lang, 'Week plan', 'Plan semanal')} ({phase['id']}): {U.progress_bar(len(plan_done), len(plan))}")
    recall = course.get("recall") or []
    rec_state = (progress or {}).get("recall") or {}
    if recall:
        solid = sum(1 for c in recall if isinstance(rec_state.get(c["id"]), dict) and int(rec_state[c["id"]].get("box") or 0) >= 2)
        lines.append(f"🃏 {U.t(lang, 'Recall solid', 'Tarjetas consolidadas')}: {solid}/{len(recall)}")
    rows = sorted(domain_rows(course, progress), key=lambda r: r[1] / r[2])
    if rows and scs:
        least = ", ".join(f"{U.esc(r[0])} {r[1]}/{r[2]}" for r in rows[:3])
        lines.append(f"📉 {U.t(lang, 'Least covered', 'Menos cubierto')}: {least}")
    return "\n".join(lines)


def telegram(token, method, params, files=None, timeout=20):
    """POST to the Telegram Bot API. Never leaks token in errors."""
    fields = {k: (v if isinstance(v, str) else json.dumps(v)) for k, v in params.items() if v is not None}
    if files:
        boundary = "studylab" + os.urandom(8).hex()
        parts = []
        for k, v in fields.items():
            parts.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n'.encode())
        for k, (fname, blob, ctype) in files.items():
            parts.append(
                (f'--{boundary}\r\nContent-Disposition: form-data; name="{k}"; filename="{fname}"\r\n'
                 f"Content-Type: {ctype}\r\n\r\n").encode() + blob + b"\r\n"
            )
        parts.append(f"--{boundary}--\r\n".encode())
        body, ctype = b"".join(parts), f"multipart/form-data; boundary={boundary}"
    else:
        body, ctype = urllib.parse.urlencode(fields).encode(), "application/x-www-form-urlencoded"
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/{method}",
        data=body,
        headers={"Content-Type": ctype},
    )
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            desc = json.load(e).get("description", "")
        except ValueError:
            desc = ""
        raise RuntimeError(U.redact(f"Telegram {method}: HTTP {e.code} {desc}", token)[:200]) from None
    except (urllib.error.URLError, OSError, ValueError) as e:
        raise RuntimeError(U.redact(f"Telegram {method}: {type(e).__name__}: {e}", token)[:200]) from None


def send_telegram(token, chat, text, markup=None, photo=None, thread_id=None):
    tid = int(thread_id) if thread_id is not None and not isinstance(thread_id, bool) else None
    if photo:
        try:
            params = {"chat_id": chat}
            if tid is not None:
                params["message_thread_id"] = tid
            telegram(token, "sendPhoto", params, files={"photo": ("card.png", photo, "image/png")}, timeout=40)
        except RuntimeError:
            pass
    params = {
        "chat_id": chat,
        "text": text,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
        "reply_markup": markup,
    }
    if tid is not None:
        params["message_thread_id"] = tid
    r = telegram(token, "sendMessage", params)
    return (r.get("result") or {}).get("message_id")
