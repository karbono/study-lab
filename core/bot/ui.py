"""Pure helpers for the multi-course study-lab Telegram bot: HTML formatting, keyboards, callbacks."""
import datetime as dt
import html

DOMAINS = {
    "tools": ("🧰", "Essential tools", (59, 130, 246)),
    "sw": ("📦", "Software", (168, 85, 247)),
    "script": ("📜", "Shell scripts", (234, 179, 8)),
    "ops": ("⚙️", "Services and system", (20, 184, 166)),
    "storage": ("💾", "Storage", (249, 115, 22)),
    "fs": ("🗂️", "File systems", (244, 114, 182)),
    "deploy": ("🚀", "Deploy and maintain", (99, 102, 241)),
    "net": ("🌐", "Networking", (14, 165, 233)),
    "users": ("👤", "Users and groups", (34, 197, 94)),
    "sec": ("🛡️", "Security and SELinux", (239, 68, 68)),
    "core": ("📘", "Core concepts", (59, 130, 246)),
}
DEFAULT_DOMAIN = ("🎯", "Study", (100, 116, 139))
DIFFICULTY = {"easy": (1, "easy"), "medium": (2, "medium"), "hard": (3, "hard")}
QUOTES = [
    "One challenge a day and the exam gets smaller.",
    "Muscle memory is built in the terminal, not by reading.",
    "If it fails, good: that is where you learn.",
    "Persisting after a reboot is half the exam.",
    "Consistency beats intensity.",
    "man and --help count as studying too.",
    "15 minutes today; tomorrow it comes out on its own.",
    "The exam rewards those who check their work.",
    "Do it without peeking at the solution and you will remember it.",
    "A lab failure now is one less failure on exam day.",
    "Small steps, but today.",
]

SCENARIO_ACTIONS = {"p", "y", "n", "c", "h", "x", "z"}
EXERCISE_ACTIONS = {"ea", "en", "ez"}
COURSE_ACTION = "cs"
QUIZ_ACTIONS = {"qs", "qa", "qk", "qd", "qn"}
PILL_ACTION = "pq"
PILL_MODE_ACTION = "pm"
PILL_NOW_ACTION = "pn"
PILL_MODES = ("off", "2", "3")
MAX_BATCH = 20
MAX_CALLBACK = 64

BOT_COMMANDS = (
    ("courses", "List and switch available courses"),
    ("course", "Switch active course by ID"),
    ("challenge", "Today's lab challenge or exercise"),
    ("quiz", "Quick review quiz (no laptop)"),
    ("pill", "Get a review pill now"),
    ("pills", "Configure daily review pills"),
    ("lab", "Show lab provider and safe plan command"),
    ("progress", "Show active course progress summary"),
    ("lang", "Switch bot language (es|en)"),
    ("pause", "Pause daily challenges and pills"),
    ("resume", "Resume daily challenges and pills"),
    ("help", "Show available commands"),
)
COMMANDS = {"/start"} | {f"/{cmd}" for cmd, _ in BOT_COMMANDS}

DAYS = ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]
MONTHS = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


def bot_commands():
    return [{"command": cmd, "description": desc} for cmd, desc in BOT_COMMANDS]


def redact(text, token):
    raw = str(text)
    return raw.replace(token, "<redacted>") if token else raw


def esc(s):
    return html.escape(str(s), quote=True)


def t(lang, en, es):
    return es if lang == "es" else en


def day_str(day):
    return f"{DAYS[day.weekday()]} {MONTHS[day.month - 1]} {day:%d}"


def short_date(day):
    return f"{MONTHS[day.month - 1]} {day:%d}"


def domain_of(sc, course_title="Study"):
    obj = (sc.get("objectives") or [""])[0]
    key = str(obj).split(".", 1)[0]
    if key in DOMAINS:
        emoji, label, color = DOMAINS[key]
        return key, emoji, label, color
    emoji, _, color = DEFAULT_DOMAIN
    return key or "study", emoji, course_title or "Study", color


def stars(difficulty):
    n, word = DIFFICULTY.get(difficulty, (0, "?"))
    return "★" * n + "☆" * (3 - n) + f" {word}" if n else "? "


def progress_bar(done, total, width=10):
    if total <= 0:
        return "░" * width + " 0/0"
    filled = round(width * done / total)
    return "▓" * filled + "░" * (width - filled) + f" {done}/{total}"


def quote_for(today):
    return QUOTES[today.toordinal() % len(QUOTES)]


def countdown(exam_date, today, exam_code="Exam"):
    try:
        n = (dt.date.fromisoformat(exam_date) - today).days
    except (TypeError, ValueError):
        return None
    if n < 0:
        return None
    label = exam_code or "Exam"
    return f"📅 {label} is today!" if n == 0 else f"📅 {label} in {n} day{'s' if n != 1 else ''}"


def next_hint(sc, shown):
    hints = [h for h in sc.get("hints") or [] if isinstance(h, str) and h.strip()]
    if not isinstance(shown, int) or shown < 0:
        shown = 0
    if shown >= len(hints):
        return None
    return shown + 1, hints[shown]


def hints_html(sc, shown, lang="en"):
    hints = [h for h in sc.get("hints") or [] if isinstance(h, str) and h.strip()]
    n = min(max(shown, 0), len(hints))
    label = t(lang, "Hint", "Pista")
    return "\n".join(f"💡 <b>{label} {i + 1}/{len(hints)}</b>: {esc(hints[i])}" for i in range(n))


def cb(action, arg, course_idx=None):
    data = f"{action}:{arg}" if course_idx is None else f"{action}:{course_idx}:{arg}"
    allowed = SCENARIO_ACTIONS | EXERCISE_ACTIONS | QUIZ_ACTIONS | {COURSE_ACTION, PILL_ACTION, PILL_MODE_ACTION, PILL_NOW_ACTION}
    if action not in allowed or len(data.encode("utf-8")) > MAX_CALLBACK:
        raise ValueError("bad callback")
    return data


def _resolve_parts(rest, active_ci, count):
    if ":" in rest:
        ci_s, arg = rest.split(":", 1)
        if not ci_s.isdigit():
            return None, None
        ci = int(ci_s)
    else:
        ci, arg = active_ci, rest
    if not (0 <= ci < count):
        return None, None
    return ci, arg


def parse_callback(
    data,
    *,
    course_ids=(),
    scenarios_by_ci=None,
    exercises_by_ci=None,
    recall_by_ci=None,
    pills_by_ci=None,
    active_ci=0,
):
    """Validate callback data and return (action, course_idx, arg) or None."""
    if not isinstance(data, str) or len(data.encode("utf-8")) > MAX_CALLBACK or ":" not in data:
        return None
    action, rest = data.split(":", 1)
    course_list = list(course_ids)
    n_courses = len(course_list)

    if action == COURSE_ACTION:
        return (action, None, rest) if rest in course_list else None
    if action == PILL_MODE_ACTION:
        return (action, None, rest) if rest in PILL_MODES else None
    if action == PILL_NOW_ACTION:
        return (action, active_ci if 0 <= active_ci < n_courses else 0, "0") if rest == "0" else None

    if action == "qs":
        ci, arg = _resolve_parts(rest, active_ci, n_courses)
        if ci is None or not arg.isdigit() or len(arg) > 2 or int(arg) > MAX_BATCH:
            return None
        return action, ci, arg

    if action in QUIZ_ACTIONS:
        ci, arg = _resolve_parts(rest, active_ci, n_courses)
        if ci is None:
            return None
        allowed = (recall_by_ci or {}).get(ci, ())
        return (action, ci, arg) if arg in allowed else None

    if action == PILL_ACTION:
        ci, arg = _resolve_parts(rest, active_ci, n_courses)
        if ci is None:
            return None
        allowed = (pills_by_ci or {}).get(ci, ())
        return (action, ci, arg) if arg in allowed else None

    if action in SCENARIO_ACTIONS:
        ci, arg = _resolve_parts(rest, active_ci, n_courses)
        if ci is None:
            return None
        allowed = (scenarios_by_ci or {}).get(ci, ())
        return (action, ci, arg) if arg in allowed else None

    if action in EXERCISE_ACTIONS:
        ci, arg = _resolve_parts(rest, active_ci, n_courses)
        if ci is None:
            return None
        allowed = (exercises_by_ci or {}).get(ci, ())
        return (action, ci, arg) if arg in allowed else None

    return None


def courses_keyboard(courses, active_cid):
    rows = []
    for cid, course in courses.items():
        data = f"{COURSE_ACTION}:{cid}"
        if len(data.encode("utf-8")) > MAX_CALLBACK:
            continue
        mark = "✓ " if cid == active_cid else ""
        rows.append([{"text": f"{mark}{course['title']} ({cid})", "callback_data": data}])
    return {"inline_keyboard": rows}


def quiz_row(lang="en"):
    return [{"text": t(lang, "🧠 Quick quiz (no laptop)", "🧠 Quiz rápido (sin portátil)"), "callback_data": "qs:0"}]


def quiz_only_keyboard(lang="en"):
    return {"inline_keyboard": [quiz_row(lang)]}


def no_keyboard():
    return {"inline_keyboard": []}


def _course_url(public_url, course_id, sid):
    base = (public_url or "").rstrip("/")
    return f"{base}/?course={course_id}#scenario={sid}"


def keyboard(sc, public_url, course_id, course_idx, shown=0, confirm=False, lang="en"):
    sid = sc["id"]
    if confirm:
        return {"inline_keyboard": [[
            {"text": t(lang, "✅ Yes, prepare", "✅ Sí, preparar"), "callback_data": cb("y", sid, course_idx)},
            {"text": t(lang, "✖️ Cancel", "✖️ Cancelar"), "callback_data": cb("n", sid, course_idx)},
        ]]}
    rows = [
        [{"text": t(lang, "▶️ Open challenge", "▶️ Abrir reto"), "url": _course_url(public_url, course_id, sid)}],
        [
            {"text": t(lang, "🧪 Prepare VM", "🧪 Preparar VM"), "callback_data": cb("p", sid, course_idx)},
            {"text": t(lang, "✅ Check", "✅ Comprobar"), "callback_data": cb("c", sid, course_idx)},
        ],
    ]
    total = len([h for h in sc.get("hints") or [] if isinstance(h, str) and h.strip()])
    row = []
    if shown < total:
        lbl = t(lang, "Hint", "Pista")
        row.append({"text": f"💡 {lbl} {shown + 1}/{total}", "callback_data": cb("h", sid, course_idx)})
    row.append({"text": t(lang, "⏭ Another one", "⏭ Otro reto"), "callback_data": cb("x", sid, course_idx)})
    rows.append(row)
    rows.append([{"text": t(lang, "😴 Not today", "😴 Hoy no"), "callback_data": cb("z", sid, course_idx)}])
    rows.append(quiz_row(lang))
    return {"inline_keyboard": rows}


def exercise_keyboard(ex, course_idx, revealed=False, lang="en"):
    eid = ex["id"]
    rows = []
    if not revealed and ex.get("answer"):
        rows.append([{"text": t(lang, "👁 Show answer", "👁 Ver respuesta"), "callback_data": cb("ea", eid, course_idx)}])
    rows.append([
        {"text": t(lang, "⏭ Another one", "⏭ Otro ejercicio"), "callback_data": cb("en", eid, course_idx)},
        {"text": t(lang, "😴 Not today", "😴 Hoy no"), "callback_data": cb("ez", eid, course_idx)},
    ])
    rows.append(quiz_row(lang))
    return {"inline_keyboard": rows}


def locked_keyboard(sc, course_idx, lang="en"):
    return {"inline_keyboard": [
        [{"text": t(lang, "⏭ Another one", "⏭ Otro reto"), "callback_data": cb("x", sc["id"], course_idx)}],
        quiz_row(lang),
    ]}


def app_only_keyboard(public_url, course_id, sid, lang="en"):
    return {"inline_keyboard": [[
        {"text": t(lang, "🖥 Open the app (lab view)", "🖥 Abrir la app (lab)"),
         "url": _course_url(public_url, course_id, sid)}
    ]]}


def check_html(res, limit=6, saved=None, lang="en"):
    if not isinstance(res, dict):
        return t(lang, "⚠️ Unexpected API response.", "⚠️ Respuesta inesperada de la API.")
    steps = [s for s in res.get("steps") or [] if isinstance(s, dict)]
    if not steps:
        err = esc(str(res.get("error") or t(lang, "no steps", "sin pasos"))[:150])
        return t(lang, f"⚠️ Could not check: {err}", f"⚠️ No se pudo comprobar: {err}")
    bad = [s for s in steps if not s.get("ok")]
    total = len(steps)
    if not bad:
        if saved is True:
            return t(
                lang,
                f"✅ <b>Passed!</b> {total}/{total} steps. Saved to your progress.",
                f"✅ <b>¡Superado!</b> {total}/{total} pasos. Guardado en tu progreso.",
            )
        if saved is False:
            return t(
                lang,
                f"✅ <b>Passed!</b> {total}/{total} steps. ⚠️ Could not save to the app.",
                f"✅ <b>¡Superado!</b> {total}/{total} pasos. ⚠️ No se pudo guardar en la app.",
            )
        return t(lang, f"✅ <b>Passed!</b> {total}/{total} steps.", f"✅ <b>¡Superado!</b> {total}/{total} pasos.")
    lines = [t(
        lang,
        f"❌ <b>Not yet</b>: {total - len(bad)}/{total} steps passed.",
        f"❌ <b>Todavía no</b>: {total - len(bad)}/{total} pasos correctos.",
    )]
    for s in bad[:limit]:
        lines.append(f"  • {esc(str(s.get('label', '?'))[:110])}")
    if len(bad) > limit:
        more = len(bad) - limit
        lines.append(t(lang, f"  … and {more} more", f"  … y {more} más"))
    return "\n".join(lines)
