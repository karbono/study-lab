"""Chat-only spaced-repetition quiz (Leitner 1/3/7/16/35 days). Stdlib only."""
import datetime as dt

from . import ui as U

BOXES = [1, 3, 7, 16, 35]
MAX_BATCH = 20
QUIZ_ACTIONS = {"qs": "start", "qa": "answer", "qk": "knew", "qd": "didnt", "qn": "next"}


def valid_ids(recall):
    return {c["id"] for c in recall or [] if isinstance(c, dict) and isinstance(c.get("id"), str)}


def grade(st, knew, today):
    cur = st if isinstance(st, dict) else {}
    prev_box = cur.get("box") if isinstance(cur.get("box"), int) and not isinstance(cur.get("box"), bool) else -1
    seen = int(cur.get("seen") or 0) + 1
    lapses = int(cur.get("lapses") or 0)
    if knew:
        box = min(prev_box + (2 if prev_box < 0 else 1), len(BOXES) - 1)
    else:
        box = 0
        lapses += 1
    return {
        "box": box,
        "due": (today + dt.timedelta(days=BOXES[box])).isoformat(),
        "seen": seen,
        "lapses": lapses,
        "last": today.isoformat(),
    }


def choose(recall, states, phase_keys, today, last_lesson=None, exclude=(), is_open=None):
    now = today.isoformat()
    ranked = []
    phase_set = set(phase_keys or ())
    for i, c in enumerate(recall or []):
        if c["id"] in exclude or (is_open is not None and not is_open(c)):
            continue
        st = states.get(c["id"])
        bucket = 1 if not st else 0 if (st.get("due") or "") <= now else 2
        in_phase = 0 if phase_set and (set(c.get("chapters") or []) & phase_set) else 1
        ranked.append(((bucket, in_phase, (st or {}).get("due", ""), i), c))
    ranked.sort(key=lambda x: x[0])
    for _, c in ranked:
        if last_lesson is None or c.get("lesson") != last_lesson:
            return c
    return ranked[0][1] if ranked else None


def question_html(card, done=0, total=0, course_title="", lang="en"):
    title_part = f" · {U.esc(course_title)}" if course_title else ""
    count_part = f" · {done + 1}/{total}" if total else ""
    topic_part = f" · {U.esc(card.get('topic', ''))}" if card.get("topic") else ""
    head = f"🧠 <b>{U.t(lang, 'Quick quiz', 'Quiz rápido')}</b>{title_part}{count_part}{topic_part}"
    return f"{head}\n\n❓ {U.esc(card['q'])}"


def answer_html(card, done=0, total=0, course_title="", lang="en"):
    lbl = U.t(lang, "Answer", "Respuesta")
    return question_html(card, done, total, course_title=course_title, lang=lang) + f"\n\n💡 <b>{lbl}</b>\n{U.esc(card.get('a', ''))}"


def question_keyboard(card, course_idx=None, lang="en"):
    return {"inline_keyboard": [[
        {"text": U.t(lang, "👁 Show answer", "👁 Ver respuesta"), "callback_data": qcb("qa", card["id"], course_idx)}
    ]]}


def answer_keyboard(card, course_idx=None, lang="en"):
    return {"inline_keyboard": [
        [
            {"text": U.t(lang, "✅ Knew it", "✅ Acerté"), "callback_data": qcb("qk", card["id"], course_idx)},
            {"text": U.t(lang, "❌ Didn't", "❌ Fallé"), "callback_data": qcb("qd", card["id"], course_idx)},
        ],
        [{"text": U.t(lang, "⏭ Next", "⏭ Siguiente"), "callback_data": qcb("qn", card["id"], course_idx)}],
    ]}


def summary_html(knew, missed, done, lang="en"):
    skipped = done - knew - missed
    if lang == "es":
        line = f"🧠 <b>Quiz terminado</b>: {done} tarjeta{'s' if done != 1 else ''} · ✅ {knew} acertadas · ❌ {missed} por repasar"
        return line + (f" · ⏭ {skipped} saltadas" if skipped else "")
    line = f"🧠 <b>Quiz done</b>: {done} card{'s' if done != 1 else ''} · ✅ {knew} knew it · ❌ {missed} to review"
    return line + (f" · ⏭ {skipped} skipped" if skipped else "")


def again_keyboard(n, course_idx=None, lang="en"):
    return {"inline_keyboard": [[
        {"text": U.t(lang, "🧠 Another round", "🧠 Otra ronda"), "callback_data": qcb("qs", str(n), course_idx)}
    ]]}


def qcb(action, arg, course_idx=None):
    data = f"{action}:{arg}" if course_idx is None else f"{action}:{course_idx}:{arg}"
    if action not in QUIZ_ACTIONS or len(data.encode("utf-8")) > U.MAX_CALLBACK:
        raise ValueError("bad callback")
    return data


def parse_quiz_callback(action, arg, recall_ids):
    if action == "qs":
        return arg.isdigit() and len(arg) <= 2 and int(arg) <= MAX_BATCH
    return arg in recall_ids
