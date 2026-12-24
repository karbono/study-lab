"""Multi-course review pills: scheduling, eligibility and HTML rendering. Stdlib only."""
import datetime as dt
import html

from . import ui as U

MODES = ("off", "2", "3")
DEFAULT_MODE = "2"
WEEKDAY_SLOTS = {"2": ("13:30", "20:30"), "3": ("08:30", "13:30", "20:30")}
WEEKEND_SLOTS = ("12:30",)
QUIET_START, QUIET_END = dt.time(22, 0), dt.time(8, 0)
MAX_LATE = dt.timedelta(minutes=90)
KEEP_DAYS = 7
ACTION = "pq"
MODE_ACTION = "pm"
NOW_ACTION = "pn"


def valid_ids(pills):
    return {p["id"] for p in pills or [] if isinstance(p, dict) and isinstance(p.get("id"), str)}


def pills_of(data):
    raw = (data or {}).get("pills")
    if isinstance(raw, dict):
        items = raw.get("pills")
    elif isinstance(raw, list):
        items = raw
    else:
        items = []
    return [p for p in items or [] if isinstance(p, dict) and p.get("id") and p.get("text")]


def slots(day, mode):
    if mode not in WEEKDAY_SLOTS:
        return ()
    return WEEKEND_SLOTS if day.weekday() >= 5 else WEEKDAY_SLOTS[mode]


def quiet(t):
    return t >= QUIET_START or t < QUIET_END


def due_slot(now, mode, sent):
    if quiet(now.time()):
        return None
    for s in reversed(slots(now.date(), mode)):
        at = dt.datetime.combine(now.date(), dt.time.fromisoformat(s), tzinfo=now.tzinfo)
        if at <= now:
            return s if s not in sent and now - at <= MAX_LATE else None
    return None


def eligible(pills, progress, reached, lock_on, chapter_gated=True):
    if not chapter_gated or not lock_on(progress):
        return list(pills)
    return [p for p in pills if not p.get("chapter") or reached(progress, p["chapter"])]


def pick(pills, last_sent):
    if not pills:
        return None
    order = {p["id"]: i for i, p in enumerate(pills)}
    return min(pills, key=lambda p: (last_sent.get(p["id"], ""), order[p["id"]]))


def render(p, course_title="", lang="en"):
    title = p.get("title") or U.t(lang, "Review pill", "Píldora de repaso")
    head = f"💊 <b>{html.escape(title)}</b>"
    if course_title:
        head = f"<b>{html.escape(course_title)}</b>\n{head}"
    lines = [head, "", html.escape(p["text"])]
    if p.get("cmd"):
        lines += ["", f"<pre>{html.escape(p['cmd'])}</pre>"]
    chapter = str(p.get("chapter") or "")
    if chapter:
        track, _, num = chapter.partition(":")
        if num:
            ch_lbl = U.t(lang, "ch.", "cap.")
            lines += ["", f"<i>{html.escape(track.upper())} {ch_lbl} {html.escape(num)}</i>"]
        else:
            lines += ["", f"<i>{html.escape(chapter)}</i>"]
    return "\n".join(lines)


def keyboard(p, course_idx=None, lang="en"):
    cb_data = f"{ACTION}:{p['id']}" if course_idx is None else f"{ACTION}:{course_idx}:{p['id']}"
    return {"inline_keyboard": [[
        {"text": U.t(lang, "🧠 Quiz me on this", "🧠 Pregúntame esto"), "callback_data": cb_data}
    ]]}


def status_html(mode, lang="en"):
    if mode == "off":
        return U.t(
            lang,
            "💊 Review pills are off. Pick a pace below (or /pills 2|3):",
            "💊 Píldoras desactivadas. Elige un ritmo abajo (o /pills 2|3):",
        )
    return U.t(
        lang,
        f"💊 Review pills: {mode} a day Mon-Fri, 1 on weekends (quiet 22:00-08:00).",
        f"💊 Píldoras: {mode} al día L-V, 1 en finde (silencio 22:00-08:00).",
    )


def settings_keyboard(mode, lang="en"):
    labels = (("off", U.t(lang, "Off", "No")), ("2", U.t(lang, "2/day", "2/día")), ("3", U.t(lang, "3/day", "3/día")))
    row = [
        {"text": ("✓ " if mode == m else "") + lbl, "callback_data": f"{MODE_ACTION}:{m}"}
        for m, lbl in labels
    ]
    return {"inline_keyboard": [
        row,
        [{"text": U.t(lang, "💊 Send a pill now", "💊 Enviar una ahora"), "callback_data": f"{NOW_ACTION}:0"}],
    ]}


def parse_pill_callback(action, arg, pill_ids=()):
    if action == ACTION:
        return arg in pill_ids
    if action == MODE_ACTION:
        return arg in MODES
    if action == NOW_ACTION:
        return arg == "0"
    return False


def prune(sent, today, keep=KEEP_DAYS):
    limit = (today - dt.timedelta(days=keep)).isoformat()
    return {k: v for k, v in sent.items() if k >= limit}
