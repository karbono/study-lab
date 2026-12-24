#!/usr/bin/env python3
"""Multi-course Telegram study bot for study-lab (stdlib only; Pillow optional for PNG cards).

Never executes shell or lab commands directly: `/lab` only shows `python3 -m providers <course> plan`.
Reads courses from `courses/<id>/{course-meta.json,pack.json,data/*.json}` and isolated progress
from `progress/<id>.json` (or optionally over HTTP with `--api`).

Env (never committed):
  STUDY_TG_TOKEN / TG_TOKEN (or STUDY_TG_TOKEN_FILE with mode 0600)
  STUDY_TG_CHAT_ID / TG_CHAT_ID
  STUDY_API (optional, e.g. http://127.0.0.1:8010)
  STUDY_API_TOKEN (optional Bearer token)
  STUDY_PUBLIC_URL (optional link base URL)
  STUDY_BOT_STATE (optional state JSON path)
"""
import argparse
import contextlib
import copy
import datetime as dt
import fcntl
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

from . import card as card_mod
from . import catalog
from . import challenge as R
from . import pills as P
from . import quiz as Q
from . import ui as U

REPO_ROOT = Path(__file__).resolve().parents[2]
DEFAULT_COURSES_DIR = Path(os.getenv("STUDY_COURSES_DIR", REPO_ROOT / "courses"))
DEFAULT_PROGRESS_DIR = Path(os.getenv("STUDY_PROGRESS_DIR", REPO_ROOT / "progress"))
DEFAULT_STATE = Path.home() / ".local" / "state" / "study-lab" / "bot-state.json"

POLL_TIMEOUT = 50
HTTP_TIMEOUT = 65
API_TIMEOUT = 15
SETUP_TIMEOUT = 620
CHECK_TIMEOUT = 180
KEEP_MESSAGES = 60
DATA_TTL = 30


class ApiError(Exception):
    def __init__(self, msg, status=None):
        super().__init__(msg)
        self.status = status


class TgError(Exception):
    pass


def _load_token(env=None):
    env = os.environ if env is None else env
    token = (env.get("STUDY_TG_TOKEN") or env.get("TG_TOKEN") or "").strip()
    if token:
        return token
    path = env.get("STUDY_TG_TOKEN_FILE")
    if not path:
        return ""
    p = Path(path)
    info = p.lstat()
    if not stat.S_ISREG(info.st_mode) or (info.st_mode & 0o077):
        raise ValueError("Token file must be a regular file with mode 0600")
    return p.read_text(encoding="utf-8").strip()


@contextlib.contextmanager
def _state_lock(path):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    lock_path = target.with_name(target.name + ".lock")
    fd = os.open(lock_path, os.O_CREAT | os.O_RDWR, 0o600)
    try:
        fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        try:
            fcntl.flock(fd, fcntl.LOCK_UN)
        finally:
            os.close(fd)


def load_state(path, default_course="", default_lang="en"):
    base = {
        "course": default_course,
        "lang": default_lang if default_lang in catalog.LANGS else "en",
        "paused": False,
        "muted": None,
        "pills_mode": P.DEFAULT_MODE,
        "offset": 0,
        "courses": {},
    }
    try:
        p = Path(path)
        if p.is_symlink() or not p.is_file():
            return base
        data = json.loads(p.read_text(encoding="utf-8"))
        if isinstance(data, dict):
            if isinstance(data.get("course"), str):
                base["course"] = data["course"]
            if data.get("lang") in catalog.LANGS:
                base["lang"] = data["lang"]
            if isinstance(data.get("paused"), bool):
                base["paused"] = data["paused"]
            if isinstance(data.get("muted"), str) or data.get("muted") is None:
                base["muted"] = data.get("muted")
            if data.get("pills_mode") in P.MODES:
                base["pills_mode"] = data["pills_mode"]
            if isinstance(data.get("offset"), int) and not isinstance(data.get("offset"), bool):
                base["offset"] = max(0, data["offset"])
            if isinstance(data.get("courses"), dict):
                base["courses"] = data["courses"]
    except (OSError, ValueError):
        pass
    return base


def save_state(path, state):
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp_name = tempfile.mkstemp(prefix=".bot-", dir=target.parent)
    try:
        os.fchmod(fd, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(state, fh, ensure_ascii=False, indent=2, sort_keys=True)
        os.replace(tmp_name, target)
    except Exception:
        try:
            os.unlink(tmp_name)
        except OSError:
            pass
        raise


def api_call(base, method, path, body=None, token="", timeout=API_TIMEOUT):
    headers = {"User-Agent": "study-lab-bot", "Accept": "application/json"}
    data = None
    if body is not None:
        data = json.dumps(body).encode("utf-8")
        headers["Content-Type"] = "application/json"
    if token:
        headers["Authorization"] = "Bearer " + token
    req = urllib.request.Request(base.rstrip("/") + path, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:  # noqa: S310
            return json.load(r)
    except urllib.error.HTTPError as e:
        raise ApiError(f"the API answered HTTP {e.code}", status=e.code) from None
    except (urllib.error.URLError, OSError):
        raise ApiError("could not reach the API") from None
    except ValueError:
        raise ApiError("invalid API response") from None


def tg_call(token, method, params, timeout=HTTP_TIMEOUT):
    try:
        r = R.telegram(token, method, params, timeout=timeout)
    except RuntimeError as e:
        raise TgError(U.redact(e, token)) from None
    if not r.get("ok"):
        raise TgError(U.redact(f"{method}: {str(r.get('description', ''))[:120]}", token))
    return r.get("result")


# ---------- progress.json helpers ----------

def fresh_scenario():
    return {
        "done": False,
        "attempts": [],
        "running": None,
        "prepared": None,
        "hints": 0,
        "solution": False,
        "last": None,
    }


def ensure_scenario(state, sid):
    scenarios = state.get("scenarios")
    if not isinstance(scenarios, dict):
        scenarios = {}
        state["scenarios"] = scenarios
    existing = scenarios.get(sid)
    st = fresh_scenario()
    if isinstance(existing, dict):
        st.update(existing)
    if not isinstance(st.get("attempts"), list):
        st["attempts"] = []
    scenarios[sid] = st
    return st


def mark_activity(state, today_iso):
    cur = state.get("activity")
    days = {d for d in cur if isinstance(d, str) and d} if isinstance(cur, list) else set()
    days.add(today_iso)
    state["activity"] = sorted(days)


def apply_scenario_prepared(state, sid, today_iso, now_ms):
    st = ensure_scenario(state, sid)
    st["prepared"] = today_iso
    st["running"] = now_ms
    st["hints"] = 0
    st["solution"] = False
    st["last"] = None
    mark_activity(state, today_iso)
    return True


def apply_scenario_hint(state, sid, shown, today_iso):
    st = ensure_scenario(state, sid)
    st["hints"] = max(int(st.get("hints") or 0), int(shown))
    mark_activity(state, today_iso)
    return True


def apply_scenario_check(state, sid, steps, today_iso, now_ms, hints=0):
    valid = [s for s in (steps or []) if isinstance(s, dict)]
    if not valid:
        return False
    st = ensure_scenario(state, sid)
    total = len(valid)
    passed = sum(1 for s in valid if s.get("ok"))
    st["last"] = {"date": today_iso, "passed": passed, "total": total}
    st["hints"] = max(int(st.get("hints") or 0), int(hints or 0))
    mark_activity(state, today_iso)
    if passed == total:
        secs = max(0, round((now_ms - st["running"]) / 1000)) if st.get("running") is not None else 0
        if st.get("running") is not None or not st.get("done"):
            st["attempts"].append({
                "date": today_iso,
                "seconds": secs,
                "hints": int(st["hints"]),
                "solution": bool(st.get("solution")),
            })
            st["done"] = True
            st["running"] = None
    return True


def apply_recall_grade(state, cid, knew, today):
    rec = state.get("recall")
    if not isinstance(rec, dict):
        rec = {}
        state["recall"] = rec
    graded = Q.grade(rec.get(cid), knew, today)
    rec[cid] = graded
    mark_activity(state, today.isoformat())
    return graded


# ---------- multi-course Bot ----------

class Bot:
    QUIZ_ACTIVE = 1800
    PILL_RETRY = 300
    MENU_RETRY = 60

    def __init__(
        self,
        chat_id,
        tg,
        state_path,
        *,
        courses_dir=DEFAULT_COURSES_DIR,
        progress_dir=DEFAULT_PROGRESS_DIR,
        courses_loader=None,
        progress_loader=None,
        api=None,
        public_url=R.PUBLIC_URL,
        today=dt.date.today,
        off_flag=R.OFF_FLAG,
        photo=None,
        log=print,
        now=time.time,
        default_course="",
        default_lang="",
    ):
        self.chat_id = int(chat_id)
        self.tg = tg
        self.api = api
        self.courses_dir = Path(courses_dir) if courses_dir is not None else DEFAULT_COURSES_DIR
        self.progress_dir = Path(progress_dir) if progress_dir is not None else None
        self.courses_loader = courses_loader or (lambda: catalog.load_courses(self.courses_dir))
        self.progress_loader = progress_loader or self._default_progress_loader
        self.state_path = Path(state_path) if state_path is not None else None
        self.public_url = public_url
        self.today = today
        self.now = now
        self.off_flag = off_flag or ""
        self.photo = photo
        self.log = log
        self.lock = threading.RLock()
        self._progress_lock = threading.Lock()
        self.busy = set()
        self._cache = None
        self._cache_at = 0.0
        self._menu_synced = False
        self._menu_try = None
        self.st = load_state(self.state_path, default_course, default_lang or "en") if self.state_path else {
            "course": default_course,
            "lang": default_lang if default_lang in catalog.LANGS else "en",
            "paused": False,
            "muted": None,
            "pills_mode": P.DEFAULT_MODE,
            "offset": 0,
            "courses": {},
        }
        self._explicit_lang = default_lang if default_lang in catalog.LANGS else ""

    def _default_progress_loader(self, cid):
        if self.api:
            try:
                cur = self.api("GET", f"/api/progress?course={urllib.parse.quote(cid, safe='')}", None, API_TIMEOUT)
                if isinstance(cur, dict) and isinstance(cur.get("state"), dict):
                    return cur["state"]
            except ApiError:
                pass
        return catalog.load_progress(self.progress_dir, cid)

    def save(self):
        if self.state_path is None:
            return
        with self.lock:
            save_state(self.state_path, self.st)

    # --- course helpers ---
    def courses(self):
        now = time.time()
        if self._cache is None or now - self._cache_at > DATA_TTL:
            loaded = self.courses_loader()
            self._cache = loaded if isinstance(loaded, dict) else {}
            self._cache_at = now
        return self._cache

    def _course_ids(self, courses):
        return list(courses.keys())

    def _active_course_id(self, courses):
        if not courses:
            return ""
        cid = self.st.get("course")
        if cid not in courses:
            cid = next(iter(courses))
            self.st["course"] = cid
        return cid

    def _active_lang(self, course=None):
        lang = self.st.get("lang")
        if lang in catalog.LANGS:
            return lang
        if self._explicit_lang in catalog.LANGS:
            return self._explicit_lang
        if course and course.get("lang") in catalog.LANGS:
            return course["lang"]
        return "en"

    def _cst(self, cid):
        bucket = self.st.setdefault("courses", {}).setdefault(cid, {})
        if not isinstance(bucket, dict):
            bucket = {}
            self.st["courses"][cid] = bucket
        return bucket

    def _msgs(self, cid):
        return self._cst(cid).setdefault("msgs", {})

    def _remember(self, cid, mid, sid, **kw):
        with self.lock:
            m = self._msgs(cid)
            rec = m.setdefault(str(mid), {"sid": sid, "hints": 0, "status": None})
            rec.update(kw)
            for old in list(m)[:-KEEP_MESSAGES]:
                del m[old]
            self.save()
            return rec

    def _progress(self, cid):
        return self.progress_loader(cid) or {}

    def _scenario(self, course, sid):
        return next((s for s in course.get("scenarios") or [] if s["id"] == sid), None)

    def _exercise(self, course, eid):
        return next((e for e in course.get("exercises") or [] if e["id"] == eid), None)

    def _update_progress(self, cid, mutator, retries=3):
        with self._progress_lock:
            if self.api:
                q_cid = urllib.parse.quote(cid, safe="")
                for _ in range(retries):
                    try:
                        cur = self.api("GET", f"/api/progress?course={q_cid}", None, API_TIMEOUT)
                    except ApiError as e:
                        self.log(f"progress sync: {e}")
                        return False
                    srv_state = cur.get("state") if isinstance(cur, dict) else None
                    if isinstance(cur, dict) and "state" in cur and srv_state is None and cur.get("hash") is None:
                        srv_state = {"version": 2, "videos": {}, "scenarios": {}, "recall": {}, "activity": []}
                    if not isinstance(srv_state, dict):
                        self.log("progress sync: invalid server state")
                        return False
                    state = copy.deepcopy(srv_state)
                    base = cur.get("hash")
                    if mutator(state) is False:
                        return True
                    try:
                        self.api("POST", f"/api/progress?course={q_cid}", {"state": state, "base": base}, API_TIMEOUT)
                        return True
                    except ApiError as e:
                        if e.status == 409:
                            continue
                        self.log(f"progress sync: {e}")
                        return False
                self.log("progress sync: conflict after retries")
                return False
            if self.progress_dir is None:
                return False
            try:
                with catalog.progress_lock(self.progress_dir, cid) as target:
                    if target.is_symlink():
                        raise ValueError("Invalid progress path")
                    state = json.loads(target.read_text()) if target.exists() else None
                    if state is None and not target.exists():
                        state = {"version": 2, "videos": {}, "scenarios": {}, "recall": {}, "activity": []}
                    if not isinstance(state, dict):
                        raise ValueError("Invalid progress state")
                    if mutator(state) is False:
                        return True
                    catalog.write_locked(target, state)
                return True
            except (OSError, ValueError) as e:
                self.log(f"progress local save: {e}")
                return False

    # --- security ---
    def authorized(self, upd):
        if not isinstance(upd, dict):
            return False
        if "callback_query" in upd:
            q = upd["callback_query"] or {}
            chat_obj = (q.get("message") or {}).get("chat") or {}
            sender = (q.get("from") or {}).get("id")
        elif "message" in upd:
            m = upd["message"] or {}
            chat_obj = m.get("chat") or {}
            sender = (m.get("from") or {}).get("id")
        else:
            return False
        chat_id = chat_obj.get("id")
        chat_type = chat_obj.get("type")
        if chat_type is not None and chat_type != "private":
            return False
        return (
            isinstance(chat_id, int) and not isinstance(chat_id, bool)
            and isinstance(sender, int) and not isinstance(sender, bool)
            and chat_id == self.chat_id and sender == self.chat_id
        )

    # --- Telegram helpers ---
    def sync_menu(self):
        if self._menu_synced:
            return True
        now = self.now()
        if self._menu_try is not None and 0 <= now - self._menu_try < self.MENU_RETRY:
            return False
        self._menu_try = now
        try:
            self.tg("setMyCommands", {
                "commands": U.bot_commands(),
                "scope": {"type": "chat", "chat_id": self.chat_id},
            })
            self.tg("setChatMenuButton", {
                "chat_id": self.chat_id,
                "menu_button": {"type": "commands"},
            })
        except Exception as e:  # noqa: BLE001
            self.log(f"sync_menu: {type(e).__name__}: {e}")
            return False
        self._menu_synced = True
        return True

    def say(self, text, markup=None):
        r = self.tg("sendMessage", {
            "chat_id": self.chat_id,
            "text": text[:4000],
            "parse_mode": "HTML",
            "disable_web_page_preview": True,
            "reply_markup": markup,
        })
        return (r or {}).get("message_id")

    def edit(self, mid, text, markup):
        try:
            self.tg("editMessageText", {
                "chat_id": self.chat_id,
                "message_id": mid,
                "text": text[:4000],
                "parse_mode": "HTML",
                "disable_web_page_preview": True,
                "reply_markup": markup if markup is not None else U.no_keyboard(),
            })
        except TgError as e:
            if "not modified" not in str(e):
                raise

    def answer(self, qid, text="", alert=False):
        try:
            self.tg("answerCallbackQuery", {"callback_query_id": qid, "text": text[:190], "show_alert": alert})
        except TgError as e:
            self.log(f"answerCallbackQuery: {e}")

    # --- dispatch ---
    def handle(self, upd):
        if not self.authorized(upd):
            return
        if "callback_query" in upd:
            return self.on_callback(upd["callback_query"])
        return self.on_message(upd["message"])

    def on_message(self, m):
        lang = self._active_lang()
        text = (m.get("text") or "").strip()
        if not text.startswith("/"):
            return self.say(U.t(lang, "Use the Menu button, inline buttons, or /help.", "Usa el botón Menú, los botones o /help."))
        parts = text.split()
        cmd = parts[0].split("@")[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""
        if cmd not in U.COMMANDS:
            return self.say(U.t(lang, "Unknown command. /help", "Comando desconocido. /help"))
        if cmd in ("/start", "/help"):
            return self.say(U.t(
                lang,
                "🤖 <b>Study Lab bot</b>\n"
                "/courses — list and switch courses\n"
                "/course &lt;id&gt; — set active course\n"
                "/challenge — today's lab challenge or exercise\n"
                "/quiz [n] — chat-only review quiz (1-20)\n"
                "/pill — send a review pill now\n"
                "/pills off|2|3 — schedule daily pills\n"
                "/lab — show lab provider and plan command\n"
                "/progress — summary for active course\n"
                "/lang es|en — switch language\n"
                "/pause — pause reminders\n"
                "/resume — resume reminders",
                "🤖 <b>Bot Study Lab</b>\n"
                "/courses — listar y cambiar de curso\n"
                "/course &lt;id&gt; — elegir curso activo\n"
                "/challenge — reto o ejercicio de hoy\n"
                "/quiz [n] — quiz rápido sin portátil (1-20)\n"
                "/pill — enviar una píldora ahora\n"
                "/pills off|2|3 — programar píldoras diarias\n"
                "/lab — ver proveedor y comando plan\n"
                "/progress — resumen del curso activo\n"
                "/lang es|en — cambiar idioma\n"
                "/pause — pausar recordatorios\n"
                "/resume — reactivar recordatorios",
            ))
        if cmd == "/lang":
            if arg.lower() not in catalog.LANGS:
                return self.say(U.t(lang, "Use /lang es or /lang en.", "Usa /lang es o /lang en."))
            self.st["lang"] = arg.lower()
            self.save()
            new_lang = self.st["lang"]
            return self.say(U.t(new_lang, "Language set to English.", "Idioma cambiado a español."))
        if cmd == "/pills":
            mode_arg = arg.lower()
            if mode_arg in P.MODES:
                with self.lock:
                    self.st["pills_mode"] = mode_arg
                    self.save()
                return self.say(P.status_html(mode_arg, lang=lang), P.settings_keyboard(mode_arg, lang=lang))
            if mode_arg:
                return self.say(U.t(lang, "Usage: /pills off|2|3", "Uso: /pills off|2|3"))
            mode = self.pills_mode()
            return self.say(P.status_html(mode, lang=lang), P.settings_keyboard(mode, lang=lang))
        if cmd == "/pause":
            self.st["paused"] = True
            self.save()
            return self.say(U.t(lang, "⏸ Paused. /resume to come back.", "⏸ En pausa. Usa /resume para reactivar."))
        if cmd == "/resume":
            self.st["paused"] = False
            self.st["muted"] = None
            self.save()
            extra = ""
            if self.off_flag and Path(self.off_flag).exists():
                extra = U.t(lang, "\n⚠️ Manual off-flag still exists.", "\n⚠️ Sigue activo el fichero de parada manual.")
            return self.say(U.t(lang, "▶️ Resumed.", "▶️ Reactivado.") + extra)

        courses = self.courses()
        if not courses:
            return self.say(U.t(lang, "No courses found.", "No hay cursos disponibles."))
        if cmd == "/courses":
            cid = self._active_course_id(courses)
            return self.say(
                U.t(lang, "Select a course:", "Elige un curso:"),
                U.courses_keyboard(courses, cid),
            )
        if cmd == "/course":
            if arg not in courses:
                return self.say(U.t(lang, "Unknown course ID.", "ID de curso desconocido."))
            self.st["course"] = arg
            self.save()
            course = courses[arg]
            return self.say(f"{U.t(lang, 'Active course', 'Curso activo')}: <b>{U.esc(course['title'])}</b> ({U.esc(arg)})")

        cid = self._active_course_id(courses)
        ci = self._course_ids(courses).index(cid)
        course = courses[cid]
        progress = self._progress(cid)

        if cmd == "/lab":
            provider = course.get("lab_provider") or "theory"
            profile = course.get("lab_profile") or cid
            return self.say(
                f"<b>{U.esc(course['title'])}</b>\n"
                f"{U.t(lang, 'Provider', 'Proveedor')}: <code>{U.esc(provider)}</code>\n"
                f"{U.t(lang, 'Profile', 'Perfil')}: <code>{U.esc(profile)}</code>\n"
                f"<code>python3 -m providers {U.esc(cid)} plan</code>"
            )
        if cmd == "/progress":
            return self.say(self.progress_text(course, progress, lang=lang))
        if cmd == "/pill":
            return self.send_pill_now(cid, ci, course, progress, lang=lang)
        if cmd == "/quiz":
            n_arg = arg or "0"
            if not Q.parse_quiz_callback("qs", n_arg, ()):
                return self.say(U.t(lang, "Usage: /quiz [n] with n from 1 to 20.", "Uso: /quiz [n] con n de 1 a 20."))
            return self.quiz_start(cid, ci, course, progress, int(n_arg), lang=lang)
        return self.send_challenge(cid, ci, course, progress, lang=lang)

    def progress_text(self, course, progress, lang="en"):
        today = self.today()
        title = course.get("title") or course["id"]
        lines = [f"📊 <b>{U.esc(title)} · {U.t(lang, 'progress', 'progreso')}</b>"]
        if course.get("scenarios"):
            phase, bar = R.phase_bar(course, progress, today)
            if phase:
                lines.append(f"{U.t(lang, 'Phase', 'Fase')} {phase['id']}: {bar}")
            else:
                lines.append(f"{U.t(lang, 'Scenarios', 'Escenarios')}: {bar}")
        recall = course.get("recall") or []
        if recall:
            rec_st = (progress or {}).get("recall") or {}
            solid = sum(1 for c in recall if isinstance(rec_st.get(c["id"]), dict) and int(rec_st[c["id"]].get("box") or 0) >= 2)
            now_iso = today.isoformat()
            due = sum(1 for c in recall if not isinstance(rec_st.get(c["id"]), dict) or (rec_st[c["id"]].get("due") or "") <= now_iso)
            lines.append(
                f"🃏 {U.t(lang, 'Due', 'Pendientes')}: {due} · "
                f"{U.t(lang, 'Solid', 'Consolidadas')}: {solid}/{len(recall)}"
            )
        n = R.streak(progress, today)
        if n:
            lines.append(U.t(lang, f"🔥 {n}-day streak", f"🔥 Racha de {n} días"))
        cd = U.countdown(((progress or {}).get("settings") or {}).get("examDate"), today, exam_code=course.get("exam_code") or "Exam")
        if cd:
            lines.append(cd)
        if course.get("scenarios"):
            for label, cov, total, _ in R.domain_rows(course, progress):
                lines.append(f"{U.esc(label)}: {U.progress_bar(cov, total, 6)}")
        return "\n".join(lines)

    # --- quiz ---
    def _qstate(self, cid):
        return self._cst(cid).setdefault("quiz", {}).setdefault("cards", {})

    def _quiz_states(self, cid, progress):
        merged = dict(self._qstate(cid))
        for card_id, srv in ((progress or {}).get("recall") or {}).items():
            if not isinstance(srv, dict):
                continue
            loc = merged.get(card_id)
            if not isinstance(loc, dict) or (
                (srv.get("last") or "", int(srv.get("seen") or 0))
                >= (loc.get("last") or "", int(loc.get("seen") or 0))
            ):
                merged[card_id] = srv
        return merged

    def _quiz_pick(self, cid, course, progress=None, last_lesson=None, exclude=()):
        today = self.today()
        phase = R.current_phase(course.get("phases"), today)
        prog = progress or {}
        lessons = R.lesson_index(course.get("map"), tracks=course.get("tracks") or None)
        chapter_gated = course.get("chapter_gated", True)
        return Q.choose(
            course.get("recall") or [],
            self._quiz_states(cid, prog),
            R.chapter_keys(phase, today),
            today,
            last_lesson,
            exclude,
            is_open=lambda c: R.card_is_open(c, prog, lessons, chapter_gated=chapter_gated),
        )

    def quiz_start(self, cid, ci, course, progress, n, lang="en"):
        sess = {"total": n, "done": 0, "knew": 0, "missed": 0, "last": None, "at": self.now()}
        self._cst(cid).setdefault("quiz", {})["session"] = sess
        c = self._quiz_pick(cid, course, progress)
        if not c:
            return self.say(U.t(
                lang,
                "No quiz cards unlocked yet for this course.",
                "Todavía no hay tarjetas desbloqueadas en este curso.",
            ))
        mid = self.say(
            Q.question_html(c, 0, n, course_title=course["title"], lang=lang),
            Q.question_keyboard(c, course_idx=ci, lang=lang),
        )
        self.save()
        return mid

    def _quiz_callback(self, action, cid, ci, arg, mid, qid, course, progress, lang):
        recall = {c["id"]: c for c in course.get("recall") or []}
        sess = self._cst(cid).setdefault("quiz", {}).setdefault(
            "session", {"total": 0, "done": 0, "knew": 0, "missed": 0, "last": None}
        )
        if action == "qs":
            self.answer(qid)
            return self.quiz_start(cid, ci, course, progress, int(arg), lang=lang)
        card_ = recall[arg]
        if action == "qa":
            self.answer(qid)
            return self.edit(
                mid,
                Q.answer_html(card_, sess["done"], sess["total"], course_title=course["title"], lang=lang),
                Q.answer_keyboard(card_, course_idx=ci, lang=lang),
            )
        today = self.today()
        if action in ("qk", "qd"):
            knew = action == "qk"
            graded = {}

            def _grade(st):
                graded["card"] = apply_recall_grade(st, arg, knew, today)
                return True

            synced = self._update_progress(cid, _grade)
            self._qstate(cid)[arg] = graded["card"] if synced else Q.grade(
                self._quiz_states(cid, progress).get(arg), knew, today
            )
            sess["knew" if knew else "missed"] += 1
            msg = U.t(lang, "Knew it ✅", "Acertaste ✅") if knew else U.t(lang, "Back tomorrow ❌", "Vuelve mañana ❌")
            if not synced and (self.api or self.progress_dir is not None):
                msg += U.t(lang, " (local only)", " (solo local)")
            self.answer(qid, msg)
        else:
            self.answer(qid)
        sess["done"] += 1
        sess["last"] = card_.get("lesson")
        sess["at"] = self.now()
        if sess["total"] and sess["done"] >= sess["total"]:
            self.save()
            return self.edit(
                mid,
                Q.summary_html(sess["knew"], sess["missed"], sess["done"], lang=lang),
                Q.again_keyboard(sess["total"], course_idx=ci, lang=lang),
            )
        nxt = self._quiz_pick(cid, course, progress, sess["last"], exclude=(arg,))
        self.save()
        if not nxt:
            return self.edit(mid, Q.summary_html(sess["knew"], sess["missed"], sess["done"], lang=lang), U.no_keyboard())
        return self.edit(
            mid,
            Q.question_html(nxt, sess["done"], sess["total"], course_title=course["title"], lang=lang),
            Q.question_keyboard(nxt, course_idx=ci, lang=lang),
        )

    # --- pills ---
    def pills_mode(self):
        m = self.st.get("pills_mode")
        return m if m in P.MODES else P.DEFAULT_MODE

    def silenced_now(self, day):
        return (
            bool(self.st.get("paused"))
            or self.st.get("muted") == day.isoformat()
            or (bool(self.off_flag) and Path(self.off_flag).exists())
        )

    def _pill_slot(self, cid, now):
        day = now.date()
        ps = self._cst(cid).setdefault("pills", {})
        slot = P.due_slot(now, self.pills_mode(), ps.setdefault("sent", {}).get(day.isoformat(), []))
        if slot is None or self.silenced_now(day):
            return None
        t_try = ps.get("try")
        if (
            isinstance(t_try, list) and len(t_try) == 3 and t_try[:2] == [day.isoformat(), slot]
            and 0 <= self.now() - t_try[2] < self.PILL_RETRY
        ):
            return None
        return slot

    def _pill_done(self, cid, now, slot, pill_id=None):
        day = now.date()
        ps = self._cst(cid).setdefault("pills", {})
        sent = ps.setdefault("sent", {})
        sent.setdefault(day.isoformat(), []).append(slot)
        ps["sent"] = P.prune(sent, day)
        ps.pop("try", None)
        if pill_id:
            ps.setdefault("last", {})[pill_id] = now.isoformat(timespec="minutes")
        self.save()

    def _pill_slot_still(self, cid, now, slot):
        day = now.date()
        served = (self._cst(cid).get("pills", {}).get("sent", {}) or {}).get(day.isoformat(), [])
        cur = dt.datetime.fromtimestamp(self.now()).astimezone()
        return not (
            self.silenced_now(day)
            or slot in served
            or cur.date() != day
            or P.due_slot(cur, self.pills_mode(), served) != slot
        )

    def pills_tick(self):
        courses = self.courses()
        if not courses:
            return None
        cid = self._active_course_id(courses)
        ci = self._course_ids(courses).index(cid)
        course = courses[cid]
        lang = self._active_lang(course)
        now = dt.datetime.fromtimestamp(self.now()).astimezone()
        with self.lock:
            slot = self._pill_slot(cid, now)
            if slot is None:
                return None
            self._cst(cid)["pills"]["try"] = [now.date().isoformat(), slot, self.now()]
            self.save()
        progress = self._progress(cid)
        pool = P.eligible(course.get("pills") or [], progress, R.reached, R.lock_on, chapter_gated=course.get("chapter_gated", True))
        with self.lock:
            if not self._pill_slot_still(cid, now, slot):
                return None
            p = P.pick(pool, self._cst(cid)["pills"].get("last", {}))
            if not p:
                self._pill_done(cid, now, slot)
                return None
        mid = self.say(P.render(p, course_title=course["title"], lang=lang), P.keyboard(p, course_idx=ci, lang=lang))
        if mid is None:
            return None
        with self.lock:
            self._pill_done(cid, now, slot, p["id"])
        return mid

    def send_pill_now(self, cid, ci, course, progress, lang="en"):
        pool = P.eligible(course.get("pills") or [], progress, R.reached, R.lock_on, chapter_gated=course.get("chapter_gated", True))
        with self.lock:
            last = dict((self._cst(cid).get("pills") or {}).get("last") or {})
        p = P.pick(pool, last)
        if not p:
            return self.say(U.t(lang, "No review pills unlocked yet.", "No hay píldoras desbloqueadas aún."))
        mid = self.say(P.render(p, course_title=course["title"], lang=lang), P.keyboard(p, course_idx=ci, lang=lang))
        if mid is not None:
            now = dt.datetime.fromtimestamp(self.now()).astimezone()
            with self.lock:
                self._cst(cid).setdefault("pills", {}).setdefault("last", {})[p["id"]] = now.isoformat(timespec="minutes")
                self.save()
        return mid

    def _pill_quiz(self, cid, ci, course, pill, qid, progress, lang):
        lessons = R.lesson_index(course.get("map"), tracks=course.get("tracks") or None)
        chapter = pill.get("chapter") or ""
        chapter_gated = course.get("chapter_gated", True)
        if chapter:
            cards = [c for c in course.get("recall") or [] if chapter in (c.get("chapters") or [])]
        else:
            cards = list(course.get("recall") or [])
        c = Q.choose(
            cards,
            self._quiz_states(cid, progress),
            {chapter} if chapter else set(),
            self.today(),
            None,
            (),
            is_open=lambda item: R.card_is_open(item, progress, lessons, chapter_gated=chapter_gated),
        )
        if not c:
            return self.answer(qid, U.t(lang, "No quiz card for this chapter yet", "Sin tarjetas para este capítulo"), True)
        cur = self._cst(cid).get("quiz", {}).get("session") or {}
        if (
            cur.get("total") and cur.get("done", 0) < cur["total"]
            and 0 <= self.now() - float(cur.get("at") or 0) < self.QUIZ_ACTIVE
        ):
            return self.answer(qid, U.t(lang, "Finish the quiz in progress first", "Termina primero el quiz en curso"), True)
        self.answer(qid)
        self._cst(cid).setdefault("quiz", {})["session"] = {
            "total": 1, "done": 0, "knew": 0, "missed": 0, "last": None, "at": self.now()
        }
        mid = self.say(
            Q.question_html(c, 0, 1, course_title=course["title"], lang=lang),
            Q.question_keyboard(c, course_idx=ci, lang=lang),
        )
        self.save()
        return mid

    # --- challenges & exercises ---
    def _current_sid(self, cid):
        cst = self._cst(cid)
        today_iso = self.today().isoformat()
        if cst.get("cur_date") == today_iso and cst.get("cur"):
            return cst["cur"]
        return None

    def send_challenge(self, cid, ci, course, progress, avoid=(), lang="en"):
        today = self.today()
        scenarios = course.get("scenarios") or []
        if not scenarios:
            exercises = course.get("exercises") or []
            ex = R.pick_exercise(exercises, recent=avoid)
            if ex is not None:
                return self.say(
                    R.render_exercise(course, ex, today, reveal=False, lang=lang),
                    U.exercise_keyboard(ex, ci, revealed=False, lang=lang),
                )
            qm = R.quiz_message(course, progress, today, lang=lang)
            if qm:
                return self.say(qm, U.quiz_only_keyboard(lang=lang))
            return self.say(U.t(lang, "No challenges or exercises in this course yet.", "Este curso aún no tiene retos ni ejercicios."))

        chapter_gated = course.get("chapter_gated", True)
        sc = None
        if not avoid:
            sid = self._current_sid(cid)
            sc = self._scenario(course, sid) if sid else None
            if sc is not None and not R.is_open(sc, progress, chapter_gated=chapter_gated):
                sc = None
        if sc is None:
            sc, _ = R.pick(scenarios, progress, course.get("phases"), today, tuple(avoid), chapter_gated=chapter_gated)
        if sc is None:
            kb = U.quiz_only_keyboard(lang=lang) if R.quiz_message(course, progress, today, lang=lang) else None
            return self.say(U.t(lang, "No challenge unlocked yet.", "No hay ningún reto desbloqueado aún."), kb)
        why = R.reason_for(sc, progress, course.get("phases"), today, chapter_gated=chapter_gated)
        if self.photo and card_mod.available():
            _, _, dom, color = U.domain_of(sc, course_title=course["title"])
            png = card_mod.card(
                sc["title"], dom, color, U.DIFFICULTY.get(sc.get("difficulty"), (0,))[0],
                sc.get("minutes", "?"), header=f"{course['title'].upper()} · DAILY CHALLENGE",
            )
            if png:
                try:
                    self.photo(png)
                except (TgError, RuntimeError) as e:
                    self.log(f"sendPhoto: {e}")
        mid = self.say(
            R.render_challenge(course, progress, sc, why, today, public_url=self.public_url, lang=lang),
            U.keyboard(sc, self.public_url, cid, ci, lang=lang),
        )
        cst = self._cst(cid)
        cst["cur"], cst["cur_date"] = sc["id"], today.isoformat()
        self._remember(cid, mid, sc["id"], hints=0, status=None)
        return mid

    # --- callbacks ---
    def on_callback(self, q):
        qid = q.get("id")
        mid = (q.get("message") or {}).get("message_id")
        raw_data = q.get("data")
        lang = self._active_lang()

        if isinstance(raw_data, str) and raw_data.startswith(f"{P.MODE_ACTION}:"):
            parsed = U.parse_callback(raw_data)
            if not parsed or not isinstance(mid, int):
                return self.answer(qid, U.t(lang, "Invalid button", "Botón no válido"))
            mode = parsed[2]
            with self.lock:
                self.st["pills_mode"] = mode
                self.save()
            self.answer(qid, U.t(lang, "Review pills off" if mode == "off" else f"Review pills: {mode}/day",
                                   "Píldoras desactivadas" if mode == "off" else f"Píldoras: {mode}/día"))
            return self.edit(mid, P.status_html(mode, lang=lang), P.settings_keyboard(mode, lang=lang))

        try:
            courses = self.courses()
        except Exception as e:  # noqa: BLE001
            return self.answer(qid, f"No data: {type(e).__name__}", True)
        if not courses or not isinstance(mid, int):
            return self.answer(qid, U.t(lang, "Invalid button", "Botón no válido"))

        cids = self._course_ids(courses)
        active_cid = self._active_course_id(courses)
        active_ci = cids.index(active_cid)
        scenarios_by_ci = {i: {s["id"] for s in courses[k].get("scenarios") or []} for i, k in enumerate(cids)}
        exercises_by_ci = {i: {e["id"] for e in courses[k].get("exercises") or []} for i, k in enumerate(cids)}
        recall_by_ci = {i: Q.valid_ids(courses[k].get("recall") or []) for i, k in enumerate(cids)}
        pills_by_ci = {i: P.valid_ids(courses[k].get("pills") or []) for i, k in enumerate(cids)}

        parsed = U.parse_callback(
            raw_data,
            course_ids=cids,
            scenarios_by_ci=scenarios_by_ci,
            exercises_by_ci=exercises_by_ci,
            recall_by_ci=recall_by_ci,
            pills_by_ci=pills_by_ci,
            active_ci=active_ci,
        )
        if not parsed:
            return self.answer(qid, U.t(lang, "Invalid button", "Botón no válido"))
        action, ci, arg = parsed

        if action == U.COURSE_ACTION:
            self.st["course"] = arg
            self.save()
            course = courses[arg]
            self.answer(qid, f"{course['title']}")
            return self.edit(
                mid,
                f"{U.t(lang, 'Active course', 'Curso activo')}: <b>{U.esc(course['title'])}</b> ({U.esc(arg)})",
                U.courses_keyboard(courses, arg),
            )

        cid = cids[ci]
        course = courses[cid]
        progress = self._progress(cid)

        if action == P.NOW_ACTION:
            self.answer(qid)
            return self.send_pill_now(cid, ci, course, progress, lang=lang)
        if action == P.ACTION:
            pill = next(p for p in course.get("pills") or [] if p["id"] == arg)
            return self._pill_quiz(cid, ci, course, pill, qid, progress, lang=lang)
        if action in Q.QUIZ_ACTIONS:
            return self._quiz_callback(action, cid, ci, arg, mid, qid, course, progress, lang=lang)
        if action in U.EXERCISE_ACTIONS:
            ex = self._exercise(course, arg)
            if action == "ea":
                self.answer(qid)
                return self.edit(
                    mid,
                    R.render_exercise(course, ex, self.today(), reveal=True, lang=lang),
                    U.exercise_keyboard(ex, ci, revealed=True, lang=lang),
                )
            if action == "en":
                self.answer(qid, U.t(lang, "Next exercise…", "Siguiente ejercicio…"))
                cst = self._cst(cid)
                avoid = [arg] + list(cst.get("skipped_ex") or [])
                cst["skipped_ex"] = avoid[:10]
                self.save()
                return self.send_challenge(cid, ci, course, progress, avoid=avoid, lang=lang)
            self.answer(qid, U.t(lang, "See you tomorrow", "Hasta mañana"))
            self.st["muted"] = self.today().isoformat()
            self.save()
            return self.edit(mid, U.t(lang, "😴 Not today.", "😴 Hoy no."), U.quiz_only_keyboard(lang=lang))

        sc = self._scenario(course, arg)
        slow = action in ("y", "c")
        busy_key = f"sc:{cid}:{arg}"
        with self.lock:
            if slow and (mid in self.busy or busy_key in self.busy):
                return self.answer(qid, U.t(lang, "An action is already running", "Ya hay una acción en curso"))
            if slow:
                self.busy.add(mid)
                self.busy.add(busy_key)
        try:
            self._run_scenario_action(action, cid, ci, course, sc, mid, qid, progress, lang)
        except (ApiError, TgError) as e:
            self.log(f"{action}: {e}")
            self._set_status(cid, ci, course, sc, mid, f"⚠️ {U.esc(e)}", lang=lang)
        finally:
            with self.lock:
                if slow:
                    self.busy.discard(mid)
                    self.busy.discard(busy_key)

    def _rec(self, cid, mid, sc):
        return self._msgs(cid).get(str(mid)) or self._remember(cid, mid, sc["id"])

    def _set_status(self, cid, ci, course, sc, mid, status, markup=None, hints=None, lang="en"):
        progress = self._progress(cid)
        rec = self._rec(cid, mid, sc)
        if hints is not None:
            rec["hints"] = hints
        rec["status"] = status
        self.save()
        today = self.today()
        why = R.reason_for(sc, progress, course.get("phases"), today, chapter_gated=course.get("chapter_gated", True))
        self.edit(
            mid,
            R.render_challenge(course, progress, sc, why, today, public_url=self.public_url, shown=rec["hints"], status=status, lang=lang),
            markup if markup is not None else U.keyboard(sc, self.public_url, cid, ci, rec["hints"], lang=lang),
        )

    def _lab_state(self, cid, sc):
        if not self.api:
            return "unknown"
        q_cid = urllib.parse.quote(cid, safe="")
        res = self.api("GET", f"/api/lab?course={q_cid}", None, API_TIMEOUT)
        if not isinstance(res, dict) or not res.get("configured"):
            return "unknown"
        vm = next((v for v in res.get("vms") or [] if v.get("name") == sc.get("vm")), None)
        if not vm:
            return "unknown"
        if vm.get("status") != "running" or vm.get("ssh") is False:
            return "down"
        return "up"

    def _run_scenario_action(self, action, cid, ci, course, sc, mid, qid, progress, lang):
        chapter_gated = course.get("chapter_gated", True)
        if action in ("p", "y", "c", "h") and not R.is_open(sc, progress, chapter_gated=chapter_gated):
            self.answer(qid, U.t(lang, "Locked until you reach its chapters", "Bloqueado hasta avanzar sus capítulos"))
            return self._set_status(
                cid, ci, course, sc, mid,
                U.t(lang, "🔒 Locked until you mark its chapters.", "🔒 Bloqueado hasta marcar sus capítulos."),
                U.locked_keyboard(sc, ci, lang=lang),
                hints=0,
                lang=lang,
            )
        rec = self._rec(cid, mid, sc)
        if action == "h":
            nxt = U.next_hint(sc, rec["hints"])
            if not nxt:
                return self.answer(qid, U.t(lang, "No more hints", "No hay más pistas"))
            self.answer(qid, f"{U.t(lang, 'Hint', 'Pista')} {nxt[0]}")
            self._update_progress(cid, lambda st: apply_scenario_hint(st, sc["id"], nxt[0], self.today().isoformat()))
            return self._set_status(cid, ci, course, sc, mid, rec.get("status"), hints=nxt[0], lang=lang)
        if action == "p":
            self.answer(qid)
            return self._set_status(
                cid, ci, course, sc, mid,
                U.t(
                    lang,
                    f"⚠️ This <b>modifies {U.esc(sc.get('vm'))}</b>. Sure?",
                    f"⚠️ Esto <b>modifica {U.esc(sc.get('vm'))}</b>. ¿Seguro?",
                ),
                U.keyboard(sc, self.public_url, cid, ci, confirm=True, lang=lang),
                lang=lang,
            )
        if action == "n":
            self.answer(qid, U.t(lang, "Cancelled", "Cancelado"))
            return self._set_status(cid, ci, course, sc, mid, None, lang=lang)
        if action in ("y", "c"):
            self.answer(qid, U.t(lang, "Working…", "Trabajando…"))
            if not self.api:
                return self._set_status(
                    cid, ci, course, sc, mid,
                    U.t(lang, "ℹ️ No lab API configured on this bot.", "ℹ️ No hay API de laboratorio configurada en el bot."),
                    U.app_only_keyboard(self.public_url, cid, sc["id"], lang=lang),
                    lang=lang,
                )
            if self._lab_state(cid, sc) != "up":
                return self._set_status(
                    cid, ci, course, sc, mid,
                    U.t(lang, f"🔌 VM {U.esc(sc.get('vm'))} is unavailable or has no SSH.", f"🔌 La VM {U.esc(sc.get('vm'))} no está disponible o no tiene SSH."),
                    U.app_only_keyboard(self.public_url, cid, sc["id"], lang=lang),
                    lang=lang,
                )
            q_cid = urllib.parse.quote(cid, safe="")
            if action == "y":
                self._set_status(cid, ci, course, sc, mid, U.t(lang, "⏳ Preparing the VM…", "⏳ Preparando la VM…"), U.no_keyboard(), lang=lang)
                res = self.api("POST", f"/api/scenario?course={q_cid}", {"id": sc["id"], "action": "setup", "course": cid}, SETUP_TIMEOUT)
                if isinstance(res, dict) and res.get("ok"):
                    saved = self._update_progress(
                        cid,
                        lambda st: apply_scenario_prepared(st, sc["id"], self.today().isoformat(), int(self.now() * 1000)),
                    )
                    msg = U.t(lang, "🧪 <b>VM ready.</b> Solve the challenge and press Check.", "🧪 <b>VM lista.</b> Resuelve el reto y pulsa Comprobar.")
                    if not saved:
                        msg += U.t(lang, "\n⚠️ Could not sync with the app.", "\n⚠️ No se pudo sincronizar con la app.")
                    return self._set_status(cid, ci, course, sc, mid, msg, hints=0, lang=lang)
                detail = "\n" + U.esc(str(res.get("output"))[-200:]) if isinstance(res, dict) and res.get("output") else ""
                return self._set_status(cid, ci, course, sc, mid, U.t(lang, "❌ Could not prepare the VM.", "❌ No se pudo preparar la VM.") + detail, lang=lang)
            self._set_status(cid, ci, course, sc, mid, U.t(lang, "⏳ Checking…", "⏳ Comprobando…"), U.no_keyboard(), lang=lang)
            res = self.api("POST", f"/api/scenario?course={q_cid}", {"id": sc["id"], "action": "check", "course": cid}, CHECK_TIMEOUT)
            saved = None
            if isinstance(res, dict) and res.get("steps"):
                saved = self._update_progress(
                    cid,
                    lambda st: apply_scenario_check(
                        st, sc["id"], res.get("steps"), self.today().isoformat(), int(self.now() * 1000), hints=rec.get("hints", 0)
                    ),
                )
            return self._set_status(cid, ci, course, sc, mid, U.check_html(res, saved=saved, lang=lang), lang=lang)
        if action == "x":
            self.answer(qid, U.t(lang, "Looking for another one…", "Buscando otro…"))
            cst = self._cst(cid)
            avoid = [sc["id"]] + list(cst.get("skipped") or [])
            cst["skipped"] = avoid[:10]
            self._set_status(cid, ci, course, sc, mid, U.t(lang, "⏭ Skipped.", "⏭ Saltado."), U.no_keyboard(), lang=lang)
            return self.send_challenge(cid, ci, course, progress, avoid=avoid, lang=lang)
        self.answer(qid, U.t(lang, "See you tomorrow", "Hasta mañana"))
        self.st["muted"] = self.today().isoformat()
        self.save()
        return self._set_status(cid, ci, course, sc, mid, U.t(lang, "😴 Not today.", "😴 Hoy no."), U.quiz_only_keyboard(lang=lang), lang=lang)

    # --- dry-run preview ---
    def dry_run_summary(self, course_id=None, weekly=False, png_dir=None):
        courses = self.courses()
        if not courses:
            return {"ok": False, "error": "no courses found"}
        cid = course_id if course_id in courses else self._active_course_id(courses)
        course = courses[cid]
        lang = self._active_lang(course)
        progress = self._progress(cid)
        today = self.today()

        ch_text, sid, sc = R.daily_message(course, progress, today, public_url=self.public_url, lang=lang)
        if not ch_text:
            ex = R.pick_exercise(course.get("exercises") or [])
            ch_text = R.render_exercise(course, ex, today, lang=lang) if ex else (R.quiz_message(course, progress, today, lang=lang) or "")
        pool = P.eligible(course.get("pills") or [], progress, R.reached, R.lock_on, chapter_gated=course.get("chapter_gated", True))
        pill = P.pick(pool, (self._cst(cid).get("pills") or {}).get("last", {}))
        pill_text = P.render(pill, course_title=course["title"], lang=lang) if pill else ""
        lessons = R.lesson_index(course.get("map"), tracks=course.get("tracks") or None)
        rec_st = (progress or {}).get("recall") or {}
        now_iso = today.isoformat()
        due_cards = [
            c for c in course.get("recall") or []
            if R.card_is_open(c, progress, lessons, chapter_gated=course.get("chapter_gated", True))
            and (not isinstance(rec_st.get(c["id"]), dict) or (rec_st[c["id"]].get("due") or "") <= now_iso)
        ]

        out = {
            "ok": True,
            "dry_run": True,
            "course": cid,
            "courses": list(courses.keys()),
            "lang": lang,
            "paused": bool(self.st.get("paused")),
            "pills_mode": self.pills_mode(),
            "scenario_id": sid,
            "challenge": ch_text[:600],
            "pill": pill_text[:400],
            "due_count": len(due_cards),
            "due_card": due_cards[0]["q"][:200] if due_cards else "",
            "progress": self.progress_text(course, progress, lang=lang),
            "lab_cmd": f"python3 -m providers {cid} plan",
            "png_available": card_mod.available(),
        }
        if weekly:
            out["weekly"] = R.weekly_message(course, progress, today, lang=lang)
        if png_dir and card_mod.available() and sc is not None:
            Path(png_dir).mkdir(parents=True, exist_ok=True)
            _, _, dom, color = U.domain_of(sc, course_title=course["title"])
            png = card_mod.card(
                sc["title"], dom, color, U.DIFFICULTY.get(sc.get("difficulty"), (0,))[0],
                sc.get("minutes", "?"), header=f"{course['title'].upper()} · DAILY CHALLENGE",
            )
            if png:
                target = Path(png_dir) / f"{cid}-{today}.png"
                target.write_bytes(png)
                out["png"] = str(target)
        return out

    # --- loop ---
    def poll(self, executor=None):
        offset = self.st.get("offset", 0)
        updates = self.tg("getUpdates", {
            "offset": offset,
            "timeout": POLL_TIMEOUT,
            "allowed_updates": ["message", "callback_query"],
        }) or []
        for upd in updates:
            self.st["offset"] = max(self.st.get("offset", 0), int(upd["update_id"]) + 1)
            self.save()
            raw_cb = str((upd.get("callback_query") or {}).get("data", ""))
            slow = executor and isinstance(upd.get("callback_query"), dict) and raw_cb[:2] in ("y:", "c:")
            if slow:
                executor.submit(self.safe, upd)
            else:
                self.safe(upd)

    def safe(self, upd):
        try:
            self.handle(upd)
        except Exception as e:  # noqa: BLE001
            self.log(f"update {upd.get('update_id')}: {type(e).__name__}: {e}"[:300])


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    cli.add_argument("--courses-dir", type=Path, default=DEFAULT_COURSES_DIR)
    cli.add_argument("--progress-dir", type=Path, default=DEFAULT_PROGRESS_DIR)
    cli.add_argument("--course", default=None)
    cli.add_argument("--lang", choices=catalog.LANGS, default=None)
    cli.add_argument("--state", type=Path, default=Path(os.getenv("STUDY_BOT_STATE", DEFAULT_STATE)))
    cli.add_argument("--dry-run", action="store_true")
    cli.add_argument("--once", action="store_true")
    cli.add_argument("--weekly", action="store_true")
    cli.add_argument("--date", default=None, help="YYYY-MM-DD (for dry-run/tests)")
    cli.add_argument("--png-dir", type=Path, default=None)
    cli.add_argument("--api", default=os.environ.get("STUDY_API") or os.environ.get("RHCSA_API") or "")
    cli.add_argument("--public-url", default=R.PUBLIC_URL)
    args = cli.parse_args(argv)

    courses = catalog.load_courses(args.courses_dir)
    if not courses:
        print(json.dumps({"ok": False, "error": "no courses found"}))
        return 1
    default_course = args.course if args.course in courses else next(iter(courses))
    default_lang = args.lang or os.getenv("STUDY_LANGUAGE") or courses[default_course].get("lang", "en")
    today_fn = (lambda: R.d(args.date)) if args.date else dt.date.today

    if args.dry_run:
        bot = Bot(
            0,
            lambda *a, **k: None,
            args.state if args.state.is_file() else None,
            courses_dir=args.courses_dir,
            progress_dir=args.progress_dir,
            public_url=args.public_url,
            today=today_fn,
            default_course=default_course,
            default_lang=default_lang,
            log=lambda *_: None,
        )
        if args.course in courses:
            bot.st["course"] = args.course
        if args.lang:
            bot.st["lang"] = args.lang
        summary = bot.dry_run_summary(course_id=args.course, weekly=args.weekly, png_dir=args.png_dir)
        print(json.dumps(summary, ensure_ascii=False))
        return 0 if summary.get("ok") else 1

    try:
        token = _load_token()
    except (OSError, ValueError) as e:
        print(str(e), file=sys.stderr)
        return 1
    chat_id = (os.environ.get("STUDY_TG_CHAT_ID") or os.environ.get("TG_CHAT_ID") or "").strip()
    if not token or not chat_id or not chat_id.lstrip("-").isdigit():
        print("Missing STUDY_TG_TOKEN (or TG_TOKEN / STUDY_TG_TOKEN_FILE) or STUDY_TG_CHAT_ID (or TG_CHAT_ID)", file=sys.stderr)
        return 1
    api_token = os.environ.get("STUDY_API_TOKEN") or os.environ.get("RHCSA_API_TOKEN") or ""
    api_fn = (
        (lambda method, path, body, timeout: api_call(args.api, method, path, body, api_token, timeout))
        if args.api
        else None
    )

    if args.once:
        with _state_lock(args.state):
            bot = Bot(
                int(chat_id),
                lambda m, p: tg_call(token, m, p),
                args.state,
                courses_dir=args.courses_dir,
                progress_dir=args.progress_dir,
                api=api_fn,
                public_url=args.public_url,
                today=today_fn,
                default_course=default_course,
                default_lang=default_lang,
                log=lambda s: print(U.redact(s, token), file=sys.stderr, flush=True),
            )
            if args.course in courses:
                bot.st["course"] = args.course
            if args.lang:
                bot.st["lang"] = args.lang
            if bot.silenced_now(today_fn()):
                return 0
            cid = bot._active_course_id(courses)
            ci = bot._course_ids(courses).index(cid)
            course = courses[cid]
            lang = bot._active_lang(course)
            if args.weekly:
                bot.say(R.weekly_message(course, bot._progress(cid), today_fn(), lang=lang))
            else:
                bot.send_pill_now(cid, ci, course, bot._progress(cid), lang=lang)
        return 0

    bot = Bot(
        int(chat_id),
        lambda m, p: tg_call(token, m, p),
        args.state,
        courses_dir=args.courses_dir,
        progress_dir=args.progress_dir,
        api=api_fn,
        public_url=args.public_url,
        today=today_fn,
        photo=lambda png: R.telegram(
            token, "sendPhoto", {"chat_id": int(chat_id)},
            files={"photo": ("card.png", png, "image/png")}, timeout=40,
        ),
        default_course=default_course,
        default_lang=default_lang,
        log=lambda s: print(U.redact(s, token), flush=True),
    )
    bot.save()
    pool = ThreadPoolExecutor(max_workers=2)
    wait = 2
    while True:
        try:
            if not bot._menu_synced:
                bot.sync_menu()
            bot.poll(pool)
            wait = 2
            try:
                bot.pills_tick()
            except Exception as e:  # noqa: BLE001
                print(U.redact(f"pills: {type(e).__name__}: {e}", token)[:200], file=sys.stderr, flush=True)
        except (TgError, OSError) as e:
            print(U.redact(f"poll: {type(e).__name__}: {e}", token)[:200], file=sys.stderr, flush=True)
            time.sleep(wait)
            wait = min(wait * 2, 60)


if __name__ == "__main__":
    sys.exit(main())
