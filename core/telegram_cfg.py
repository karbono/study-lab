"""Web-managed Telegram bots, per-course bindings, forum topics, on-demand delivery and scheduler.

Stores config in <folder>/config.json with mode 0600 and atomic replacement.
Bot tokens are write-only from the API: status() only exposes presence, a short hint and @username.
"""
import datetime as dt
import json
import logging
import os
from pathlib import Path
import re
import secrets
import tempfile
import threading
import time
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from bot import catalog
from bot import challenge as R
from bot import pills as P
from bot import quiz as Q
from bot import ui as U

BOT_ID_RE = re.compile(r"^[a-z0-9][a-z0-9_-]{0,31}$")
TOKEN_RE = re.compile(r"^\d{5,20}:[A-Za-z0-9_-]{20,100}$")
CHAT_ID_RE = re.compile(r"^-?\d{5,20}$")
TIME_RE = re.compile(r"^([01]\d|2[0-3]):([0-5]\d)$")
RESOURCES = ("pills", "quiz", "challenge", "pending")
SEND_KINDS = ("pill", "quiz", "challenge", "pending", "note")
MAX_TIMES = 8
MAX_NOTE = 2000
MAX_LABEL = 60
MAX_TOPIC_NAME = 128

_lock = threading.Lock()
_watching = set()


class TelegramError(Exception):
    """Short error codes understood by the web UI."""


def _default_config():
    return {"version": 1, "bots": {}, "courses": {}}


def _config_path(folder):
    return Path(folder) / "config.json"


def _ensure_dir(folder):
    p = Path(folder)
    p.mkdir(parents=True, exist_ok=True)
    try:
        os.chmod(p, 0o700)
    except OSError:
        pass
    return p


def _read_config(folder):
    path = _config_path(folder)
    if path.is_symlink() or not path.is_file():
        return _default_config()
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, UnicodeError):
        return _default_config()
    if not isinstance(raw, dict):
        return _default_config()
    cfg = _default_config()
    if isinstance(raw.get("bots"), dict):
        cfg["bots"] = {k: v for k, v in raw["bots"].items() if isinstance(k, str) and isinstance(v, dict)}
    if isinstance(raw.get("courses"), dict):
        cfg["courses"] = {k: v for k, v in raw["courses"].items() if isinstance(k, str) and isinstance(v, dict)}
    return cfg


def _write_config(folder, cfg):
    parent = _ensure_dir(folder)
    target = parent / "config.json"
    fd, tmp_name = tempfile.mkstemp(prefix=".tg-", dir=parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, ensure_ascii=False, indent=2, sort_keys=True)
            fh.write("\n")
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def _token_hint(token):
    if not token or len(token) < 8:
        return ""
    return "••••" + token[-4:]


def _clean_chat_id(value, required=False):
    text = str(value or "").strip()
    if not text:
        if required:
            raise TelegramError("chat")
        return ""
    if not CHAT_ID_RE.fullmatch(text):
        raise TelegramError("chat")
    return text


def _clean_thread_id(value):
    if value is None or value == "" or value is False:
        return None
    if isinstance(value, bool):
        raise TelegramError("thread")
    text = str(value).strip()
    if not text:
        return None
    if not text.isdigit():
        raise TelegramError("thread")
    tid = int(text)
    if not (1 <= tid <= 2_000_000_000):
        raise TelegramError("thread")
    return tid


def _clean_times(values):
    if values is None:
        return ["09:00", "20:00"]
    if isinstance(values, str):
        values = [part.strip() for part in values.replace(";", ",").split(",") if part.strip()]
    if not isinstance(values, list):
        raise TelegramError("time")
    out = []
    for item in values:
        t = str(item or "").strip()
        if not t:
            continue
        if not TIME_RE.fullmatch(t):
            raise TelegramError("time")
        if t not in out:
            out.append(t)
    if len(out) > MAX_TIMES:
        raise TelegramError("time")
    return sorted(out)


def _clean_days(values):
    if values is None:
        return [0, 1, 2, 3, 4, 5, 6]
    if not isinstance(values, list):
        raise TelegramError("invalid")
    out = []
    for item in values:
        if isinstance(item, bool) or not isinstance(item, int) or not (0 <= item <= 6):
            raise TelegramError("invalid")
        if item not in out:
            out.append(item)
    return sorted(out)


def _clean_tz(value):
    name = str(value or "Europe/Madrid").strip() or "UTC"
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError, KeyError):
        raise TelegramError("timezone") from None
    return name


def _clean_resources(raw):
    if raw is None:
        return {k: True for k in RESOURCES}
    if not isinstance(raw, dict):
        raise TelegramError("resource")
    return {k: bool(raw.get(k, False)) for k in RESOURCES}


def _clean_hhmm(value, fallback):
    text = str(value or "").strip()
    if not text:
        return fallback
    if not TIME_RE.fullmatch(text):
        raise TelegramError("time")
    return text


def _in_quiet(hhmm, start, end):
    if not start or not end or start == end:
        return False
    if start < end:
        return start <= hhmm < end
    return hhmm >= start or hhmm < end


def _public_bot(bot):
    token = str(bot.get("token") or "")
    return {
        "id": bot.get("id", ""),
        "label": bot.get("label", ""),
        "username": bot.get("username", ""),
        "defaultChatId": bot.get("defaultChatId", ""),
        "hasToken": bool(token),
        "tokenHint": _token_hint(token),
        "createdAt": bot.get("createdAt", 0),
    }


def _public_course(cid, entry):
    return {
        "courseId": cid,
        "botId": entry.get("botId", ""),
        "chatId": entry.get("chatId", ""),
        "threadId": entry.get("threadId"),
        "topicName": entry.get("topicName", ""),
        "mode": entry.get("mode", "direct"),
        "enabled": bool(entry.get("enabled", True)),
        "lang": entry.get("lang") if entry.get("lang") in catalog.LANGS else "es",
        "resources": {k: bool((entry.get("resources") or {}).get(k, False)) for k in RESOURCES},
        "schedule": {
            "enabled": bool((entry.get("schedule") or {}).get("enabled", False)),
            "times": list((entry.get("schedule") or {}).get("times") or []),
            "days": list((entry.get("schedule") or {}).get("days") or []),
            "timezone": (entry.get("schedule") or {}).get("timezone") or "Europe/Madrid",
            "quietStart": (entry.get("schedule") or {}).get("quietStart") or "22:00",
            "quietEnd": (entry.get("schedule") or {}).get("quietEnd") or "08:00",
        },
        "lastSentAt": entry.get("lastSentAt", 0),
        "lastKind": entry.get("lastKind", ""),
        "lastSlot": entry.get("lastSlot", ""),
        "lastError": entry.get("lastError", ""),
    }


def _load_course(course_dir):
    # The server has already applied additions and the latest reviewed revision.
    import catalog as registry
    if Path(course_dir).parent == registry.ROOT:
        cid = Path(course_dir).name
        active = registry.courses.get(cid)
        if not active:
            return None
        if not registry.metadata.get(cid,{}).get("native"):
            return catalog.load_course(course_dir,active_pack=active)
    return catalog.load_course(course_dir)


def _course_summary(course_dir):
    course = _load_course(course_dir)
    if not course:
        return None
    return {
        "id": course["id"],
        "title": course.get("title") or course["id"],
        "counts": {
            "pills": len(course.get("pills") or []),
            "quiz": len(course.get("recall") or []),
            "challenge": len(course.get("scenarios") or []) + len(course.get("exercises") or []),
            "objectives": sum(len(g.get("objectives") or []) for g in (course.get("objectives") or {}).get("groups", [])),
        },
    }


def status(folder, courses_dir=None):
    with _lock:
        cfg = _read_config(folder)
    bots = [_public_bot(b) for b in cfg["bots"].values()]
    bots.sort(key=lambda b: (b.get("createdAt") or 0, b.get("label") or b.get("id")))
    bindings = {cid: _public_course(cid, e) for cid, e in cfg["courses"].items()}
    courses = []
    if courses_dir is not None:
        base = Path(courses_dir)
        if base.is_dir():
            for child in sorted(base.iterdir()):
                info = _course_summary(child)
                if info:
                    courses.append(info)
    return {"bots": bots, "bindings": bindings, "courses": courses}


def _load_progress(progress_dir, cid):
    if not progress_dir:
        return {}
    p = catalog.progress_path(progress_dir, cid)
    if not p or p.is_symlink() or not p.is_file():
        return {}
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError, UnicodeError):
        return {}


def _tg_call(tg_fn, token, method, params, timeout=20):
    fn = tg_fn or R.telegram
    try:
        return fn(token, method, params, timeout=timeout)
    except RuntimeError as e:
        raise TelegramError(U.redact(str(e), token)[:200]) from None


def _build_pending_html(course, progress, lang, today):
    title = U.esc(course.get("title") or course["id"])
    lines = [R.weekly_message(course, progress, today, lang=lang)]
    pending_parts = []
    scenarios = course.get("scenarios") or []
    if scenarios:
        left = [s for s in scenarios if R.classify(R.sc_state(progress, s.get("id"))) != "solid"]
        if left:
            pending_parts.append(U.t(lang, f"{len(left)} lab scenario(s) to consolidate", f"{len(left)} escenario(s) práctico(s) por consolidar"))
    recall = course.get("recall") or []
    if recall:
        rstate = progress.get("recall") if isinstance(progress.get("recall"), dict) else {}
        due = 0
        for card in recall:
            cid = card.get("id")
            st = rstate.get(cid) if isinstance(rstate.get(cid), dict) else {}
            nxt = st.get("next") or st.get("due")
            if not nxt or str(nxt)[:10] <= today.isoformat():
                due += 1
        if due:
            pending_parts.append(U.t(lang, f"{due} flashcard(s) due", f"{due} tarjeta(s) de repaso pendientes"))
    exercises = course.get("exercises") or []
    if exercises and not scenarios:
        pending_parts.append(U.t(lang, f"{len(exercises)} practice exercise(s) available", f"{len(exercises)} ejercicio(s) disponibles"))
    if pending_parts:
        lines.append("")
        lines.append(f"<b>{U.t(lang, 'Pending tasks', 'Tareas pendientes')} · {title}</b>")
        for part in pending_parts:
            lines.append(f"• {U.esc(part)}")
    return "\n".join(lines)


def _render_resource(kind, course, progress, lang, today, public_url="", note_text="", recent=None):
    title = course.get("title") or course["id"]
    if kind == "note":
        text = str(note_text or "").strip()
        if not text:
            raise TelegramError("empty_note")
        return f"📝 <b>{U.esc(title)}</b>\n\n{U.esc(text[:MAX_NOTE])}"
    if kind == "pill":
        pills = course.get("pills") or []
        if not pills:
            return None
        chosen = P.pick(pills, recent or {})
        if not chosen:
            chosen = pills[0]
        return P.render(chosen, course_title=title, lang=lang)
    if kind == "quiz":
        recall = course.get("recall") or []
        if not recall:
            return None
        rstate = progress.get("recall") if isinstance(progress.get("recall"), dict) else {}
        card = Q.choose(recall, rstate, set(), today)
        if not card:
            card = recall[0]
        q_html = Q.question_html(card, course_title=title, lang=lang)
        a_html = U.esc(str(card.get("a") or "").strip())
        label = U.t(lang, "Answer", "Respuesta")
        return f"{q_html}\n\n<b>{label}:</b> <tg-spoiler>{a_html}</tg-spoiler>"
    if kind == "challenge":
        msg, _sid, _sc = R.daily_message(course, progress, today, public_url=public_url, lang=lang)
        if msg:
            return msg
        ex = R.pick_exercise(course.get("exercises") or [])
        if not ex:
            return None
        return R.render_exercise(course, ex, today, lang=lang)
    if kind == "pending":
        return _build_pending_html(course, progress, lang, today)
    raise TelegramError("resource")


def _send_html(tg_fn, token, chat_id, html, thread_id=None):
    params = {
        "chat_id": chat_id,
        "text": html,
        "parse_mode": "HTML",
        "disable_web_page_preview": "true",
    }
    if thread_id is not None:
        params["message_thread_id"] = int(thread_id)
    resp = _tg_call(tg_fn, token, "sendMessage", params, timeout=20)
    return (resp.get("result") or {}).get("message_id")


def _resolve_target(cfg, binding):
    bot = cfg["bots"].get(binding.get("botId") or "")
    if not bot or not bot.get("token"):
        raise TelegramError("bot_missing")
    chat_id = (binding.get("chatId") or bot.get("defaultChatId") or "").strip()
    if not CHAT_ID_RE.fullmatch(chat_id):
        raise TelegramError("chat")
    thread_id = binding.get("threadId")
    if binding.get("mode") == "topic" and (not isinstance(thread_id, int) or thread_id <= 0):
        raise TelegramError("no_topic")
    return bot, chat_id, thread_id


def _same_target(a, b):
    return all(a.get(k) == b.get(k) for k in ("botId", "chatId", "threadId", "mode"))


def _deliver(folder, course_id, kind, courses_dir, progress_dir, public_url="", note_text="", tg_fn=None, now=None):
    with _lock:
        cfg = _read_config(folder)
        binding = cfg["courses"].get(course_id)
        if not binding:
            raise TelegramError("course")
        bot, chat_id, thread_id = _resolve_target(cfg, binding)
        token = bot["token"]
        lang = binding.get("lang") if binding.get("lang") in catalog.LANGS else "es"

    course = _load_course(Path(courses_dir) / course_id)
    if not course:
        raise TelegramError("course")
    progress = _load_progress(progress_dir, course_id)
    today = (now or dt.datetime.now(dt.timezone.utc)).date()
    html = _render_resource(kind, course, progress, lang, today, public_url=public_url, note_text=note_text)
    if not html:
        raise TelegramError("no_content")
    mid = _send_html(tg_fn, token, chat_id, html, thread_id=thread_id)
    with _lock:
        cfg = _read_config(folder)
        entry = cfg["courses"].get(course_id)
        if entry is not None:
            entry["lastSentAt"] = int(time.time())
            entry["lastKind"] = kind
            entry["lastError"] = ""
            _write_config(folder, cfg)
    return {"ok": True, "kind": kind, "messageId": mid}


def _next_kind(binding):
    enabled = [k for k in RESOURCES if (binding.get("resources") or {}).get(k)]
    if not enabled:
        return []
    idx = int(binding.get("roundRobin") or 0) % len(enabled)
    return enabled[idx:] + enabled[:idx]


def _kind_map(res_name):
    return "pill" if res_name == "pills" else res_name


def act(folder, body, courses_dir=None, progress_dir=None, public_url="", tg_fn=None):
    if not isinstance(body, dict):
        raise TelegramError("invalid")
    action = str(body.get("action") or "").strip()

    if action == "save_bot":
        raw_id = str(body.get("id") or "").strip().lower()
        label = str(body.get("label") or "").strip()[:MAX_LABEL]
        token = str(body.get("token") or "").strip()
        default_chat = _clean_chat_id(body.get("defaultChatId"), required=False)
        with _lock:
            cfg = _read_config(folder)
            if raw_id:
                if not BOT_ID_RE.fullmatch(raw_id):
                    raise TelegramError("invalid")
                existing = cfg["bots"].get(raw_id) or {}
            else:
                existing = {}
                raw_id = "bot-" + secrets.token_hex(4)
            use_token = token or str(existing.get("token") or "")
            if not TOKEN_RE.fullmatch(use_token):
                raise TelegramError("token")
            token_changed = bool(token and token != existing.get("token"))
        username = existing.get("username", "")
        if token_changed or not username:
            resp = _tg_call(tg_fn, use_token, "getMe", {})
            me = resp.get("result") or {}
            if not me.get("id"):
                raise TelegramError("token")
            username = str(me.get("username") or "")
        with _lock:
            cfg = _read_config(folder)
            cfg["bots"][raw_id] = {
                "id": raw_id,
                "label": label or (f"@{username}" if username else raw_id),
                "token": use_token,
                "username": username,
                "defaultChatId": default_chat,
                "createdAt": int(existing.get("createdAt") or time.time()),
            }
            _write_config(folder, cfg)
        return dict(status(folder, courses_dir), botId=raw_id)

    if action == "delete_bot":
        bot_id = str(body.get("botId") or body.get("id") or "").strip()
        with _lock:
            cfg = _read_config(folder)
            if bot_id not in cfg["bots"]:
                raise TelegramError("bot_missing")
            del cfg["bots"][bot_id]
            for cid in [k for k, v in cfg["courses"].items() if v.get("botId") == bot_id]:
                del cfg["courses"][cid]
            _write_config(folder, cfg)
        return status(folder, courses_dir)

    if action == "verify_bot":
        bot_id = str(body.get("botId") or "").strip()
        with _lock:
            cfg = _read_config(folder)
            bot = cfg["bots"].get(bot_id)
            if not bot:
                raise TelegramError("bot_missing")
            token = bot["token"]
        resp = _tg_call(tg_fn, token, "getMe", {})
        me = resp.get("result") or {}
        if not me.get("id"):
            raise TelegramError("token")
        username = str(me.get("username") or "")
        with _lock:
            cfg = _read_config(folder)
            if bot_id in cfg["bots"]:
                cfg["bots"][bot_id]["username"] = username
                _write_config(folder, cfg)
        return dict(status(folder, courses_dir), ok=True, username=username)

    if action == "detect_chats":
        bot_id = str(body.get("botId") or "").strip()
        with _lock:
            cfg = _read_config(folder)
            bot = cfg["bots"].get(bot_id)
            if not bot:
                raise TelegramError("bot_missing")
            token = bot["token"]
        resp = _tg_call(tg_fn, token, "getUpdates", {"limit": 30, "timeout": 0})
        seen = {}
        for upd in resp.get("result") or []:
            msg = upd.get("message") or upd.get("channel_post") or (upd.get("my_chat_member") or {})
            chat = msg.get("chat") if isinstance(msg, dict) else None
            if not isinstance(chat, dict) or chat.get("id") is None:
                continue
            cid = str(chat["id"])
            title = chat.get("title") or chat.get("username") or chat.get("first_name") or cid
            seen[cid] = {
                "chatId": cid,
                "title": str(title)[:80],
                "type": str(chat.get("type") or ""),
                "isForum": bool(chat.get("is_forum")),
            }
        return {"chats": list(seen.values())}

    if action == "create_topic":
        bot_id = str(body.get("botId") or "").strip()
        chat_id = _clean_chat_id(body.get("chatId"), required=True)
        name = str(body.get("name") or "").strip()[:MAX_TOPIC_NAME]
        course_id = str(body.get("courseId") or "").strip()
        if not name:
            raise TelegramError("invalid")
        with _lock:
            cfg = _read_config(folder)
            bot = cfg["bots"].get(bot_id)
            if not bot:
                raise TelegramError("bot_missing")
            token = bot["token"]
        resp = _tg_call(tg_fn, token, "createForumTopic", {"chat_id": chat_id, "name": name})
        topic = resp.get("result") or {}
        tid = topic.get("message_thread_id")
        if tid is None:
            raise TelegramError("no_topic")
        # Return the created topic without mutating the course binding; save_course persists it.
        return dict(status(folder, courses_dir), threadId=int(tid), topicName=name)

    if action == "save_course":
        course_id = str(body.get("courseId") or "").strip()
        if not catalog.COURSE_ID_RE.fullmatch(course_id):
            raise TelegramError("course")
        bot_id = str(body.get("botId") or "").strip()
        mode = body.get("mode") if body.get("mode") in ("direct", "topic") else "direct"
        chat_id = _clean_chat_id(body.get("chatId"), required=False)
        thread_id = _clean_thread_id(body.get("threadId"))
        if mode == "topic" and not thread_id:
            raise TelegramError("no_topic")
        topic_name = str(body.get("topicName") or "").strip()[:MAX_TOPIC_NAME]
        lang = body.get("lang") if body.get("lang") in catalog.LANGS else "es"
        enabled = bool(body.get("enabled", True))
        resources = _clean_resources(body.get("resources"))
        raw_sched = body.get("schedule") if isinstance(body.get("schedule"), dict) else {}
        schedule = {
            "enabled": bool(raw_sched.get("enabled", False)),
            "times": _clean_times(raw_sched.get("times")),
            "days": _clean_days(raw_sched.get("days")),
            "timezone": _clean_tz(raw_sched.get("timezone")),
            "quietStart": _clean_hhmm(raw_sched.get("quietStart"), "22:00"),
            "quietEnd": _clean_hhmm(raw_sched.get("quietEnd"), "08:00"),
        }
        if schedule["enabled"]:
            if not schedule["times"] or not schedule["days"]:
                raise TelegramError("time")
            if not any(resources.values()):
                raise TelegramError("resource")
        with _lock:
            cfg = _read_config(folder)
            bot = cfg["bots"].get(bot_id)
            if not bot:
                raise TelegramError("bot_missing")
            effective_chat = chat_id or str(bot.get("defaultChatId") or "").strip()
            if not CHAT_ID_RE.fullmatch(effective_chat):
                raise TelegramError("chat")
            prev = cfg["courses"].get(course_id) or {}
            cfg["courses"][course_id] = {
                "botId": bot_id,
                "chatId": chat_id,
                "threadId": thread_id if mode == "topic" else None,
                "topicName": topic_name if mode == "topic" else "",
                "mode": mode,
                "enabled": enabled,
                "lang": lang,
                "resources": resources,
                "schedule": schedule,
                "roundRobin": int(prev.get("roundRobin") or 0),
                "lastSlot": str(prev.get("lastSlot") or ""),
                "lastSentAt": int(prev.get("lastSentAt") or 0),
                "lastKind": str(prev.get("lastKind") or ""),
                "lastError": "",
            }
            _write_config(folder, cfg)
        return status(folder, courses_dir)

    if action == "delete_course":
        course_id = str(body.get("courseId") or "").strip()
        with _lock:
            cfg = _read_config(folder)
            cfg["courses"].pop(course_id, None)
            _write_config(folder, cfg)
        return status(folder, courses_dir)

    if action == "test":
        course_id = str(body.get("courseId") or "").strip()
        if course_id:
            with _lock:
                cfg = _read_config(folder)
                binding = cfg["courses"].get(course_id)
                if not binding:
                    raise TelegramError("course")
                bot, chat_id, thread_id = _resolve_target(cfg, binding)
                token = bot["token"]
                lang = binding.get("lang") if binding.get("lang") in catalog.LANGS else "es"
        else:
            bot_id = str(body.get("botId") or "").strip()
            with _lock:
                cfg = _read_config(folder)
                bot = cfg["bots"].get(bot_id)
                if not bot:
                    raise TelegramError("bot_missing")
                token = bot["token"]
                chat_id = _clean_chat_id(body.get("chatId") or bot.get("defaultChatId"), required=True)
                thread_id = _clean_thread_id(body.get("threadId"))
                lang = body.get("lang") if body.get("lang") in catalog.LANGS else "es"
        text = U.t(
            lang,
            "✅ <b>Study Lab connected</b>\nThis chat is ready to receive study notes, quizzes and scheduled reminders.",
            "✅ <b>Study Lab conectado</b>\nEste chat está listo para recibir apuntes, quizzes y recordatorios programados.",
        )
        mid = _send_html(tg_fn, token, chat_id, text, thread_id=thread_id)
        return {"ok": True, "messageId": mid}

    if action == "send":
        course_id = str(body.get("courseId") or "").strip()
        kind = str(body.get("kind") or "").strip()
        if kind not in SEND_KINDS:
            raise TelegramError("resource")
        if not courses_dir:
            raise TelegramError("course")
        return _deliver(
            folder, course_id, kind, courses_dir, progress_dir,
            public_url=public_url, note_text=body.get("text") or "", tg_fn=tg_fn,
        )

    raise TelegramError("invalid")


def tick(folder, courses_dir, progress_dir, public_url="", tg_fn=None, now=None):
    """Send scheduled resources that match the current minute slot. Returns count sent."""
    if not courses_dir:
        return 0
    utc_now = now or dt.datetime.now(dt.timezone.utc)
    if utc_now.tzinfo is None:
        utc_now = utc_now.replace(tzinfo=dt.timezone.utc)
    with _lock:
        cfg = _read_config(folder)
        due = []
        for cid, entry in cfg["courses"].items():
            if not entry.get("enabled"):
                continue
            sched = entry.get("schedule") or {}
            if not sched.get("enabled"):
                continue
            times = sched.get("times") or []
            days = sched.get("days")
            if days is None:
                days = [0, 1, 2, 3, 4, 5, 6]
            try:
                local_now = utc_now.astimezone(ZoneInfo(sched.get("timezone") or "UTC"))
            except (ZoneInfoNotFoundError, ValueError):
                local_now = utc_now
            if local_now.weekday() not in days:
                continue
            hhmm = local_now.strftime("%H:%M")
            if hhmm not in times:
                continue
            if _in_quiet(hhmm, sched.get("quietStart") or "", sched.get("quietEnd") or ""):
                continue
            slot = local_now.strftime("%Y-%m-%d %H:%M")
            if entry.get("lastSlot") == slot:
                continue
            candidates = _next_kind(entry)
            if not candidates:
                continue
            due.append((cid, slot, candidates, dict(entry), local_now))

    sent = 0
    for cid, slot, candidates, entry, local_now in due:
        course = _load_course(Path(courses_dir) / cid)
        if not course:
            continue
        progress = _load_progress(progress_dir, cid)
        lang = entry.get("lang") if entry.get("lang") in catalog.LANGS else "es"
        chosen_kind = None
        html = None
        for res_name in candidates:
            kind = _kind_map(res_name)
            try:
                rendered = _render_resource(kind, course, progress, lang, local_now.date(), public_url=public_url)
            except TelegramError:
                continue
            if rendered:
                chosen_kind = kind
                html = rendered
                break
        if not html:
            continue
        try:
            with _lock:
                cfg = _read_config(folder)
                cur = cfg["courses"].get(cid)
                if cur != entry:
                    continue
                bot, chat_id, thread_id = _resolve_target(cfg, cur)
                token = bot["token"]
            _send_html(tg_fn, token, chat_id, html, thread_id=thread_id)
            with _lock:
                cfg = _read_config(folder)
                cur = cfg["courses"].get(cid)
                if cur and _same_target(cur, entry):  # also after other edits during the delivery, or it would be sent twice
                    cur["lastSlot"] = slot
                    cur["lastSentAt"] = int(time.time())
                    cur["lastKind"] = chosen_kind
                    cur["lastError"] = ""
                    cur["roundRobin"] = (int(cur.get("roundRobin") or 0) + 1) % max(1, len(candidates))
                    _write_config(folder, cfg)
            sent += 1
        except (TelegramError, OSError, RuntimeError) as e:
            err = str(e)[:180]
            with _lock:
                cfg = _read_config(folder)
                cur = cfg["courses"].get(cid)
                if cur and _same_target(cur, entry):  # also after other edits during the delivery, or it would be sent twice
                    cur["lastSlot"] = slot
                    cur["lastError"] = err
                    _write_config(folder, cfg)
            logging.warning("Telegram scheduled send failed for %s: %s", cid, err)
    return sent


def watch(folder, courses_dir, progress_dir, public_url="", tg_fn=None, interval=30):
    """Start a background daemon thread that checks scheduled Telegram deliveries."""
    key = str(Path(folder).resolve())
    with _lock:
        if key in _watching:
            return
        _watching.add(key)

    def loop():
        while True:
            try:
                tick(folder, courses_dir, progress_dir, public_url=public_url, tg_fn=tg_fn)
            except Exception:
                logging.exception("Telegram scheduler")
            time.sleep(interval)

    threading.Thread(target=loop, daemon=True, name="study-telegram").start()
