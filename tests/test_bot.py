"""Tests for core/bot/ (multi-course discovery, commands, callbacks, Leitner, pills, card, security, CLI)."""
import datetime as dt
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import MagicMock, patch
import urllib.error

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from core.bot import Bot, card, catalog, challenge, load_state, pills, quiz, save_state, ui  # noqa: E402

CHAT = 4242
MON = dt.date(2026, 12, 14)
SAT = dt.date(2026, 12, 19)


def at(day, hhmm):
    h, m = map(int, hhmm.split(":"))
    return dt.datetime(day.year, day.month, day.day, h, m).astimezone()


def write_fixture_courses(base):
    # 1. Full scenario-based course (RHCSA-like)
    c1 = base / "linux-lab"
    (c1 / "data").mkdir(parents=True)
    (c1 / "course-meta.json").write_text(json.dumps({
        "id": "linux-lab",
        "title": "Linux Lab",
        "examCode": "EX001",
        "tracks": ["tr1"],
        "labProvider": "proxmox",
        "lang": "en",
    }))
    (c1 / "data" / "scenarios.json").write_text(json.dumps([
        {
            "id": "sc-alpha",
            "title": "Fix <b>alpha</b>",
            "difficulty": "easy",
            "minutes": 10,
            "vm": "vm1",
            "objectives": ["tools.perms"],
            "chapters": ["tr1:1"],
            "hints": ["First <hint>", "Second hint"],
        },
        {
            "id": "sc-beta",
            "title": "Beta task",
            "difficulty": "medium",
            "minutes": 15,
            "vm": "vm1",
            "objectives": ["net.ip"],
            "chapters": ["tr1:2"],
            "hints": ["Hint beta"],
        },
    ]))
    (c1 / "data" / "phases.json").write_text(json.dumps({
        "phases": [{
            "id": 1,
            "course": "tr1",
            "start": "2026-12-01",
            "end": "2026-12-31",
            "weeks": [{"start": "2026-12-01", "end": "2026-12-31", "chapters": [1, 2]}],
        }]
    }))
    (c1 / "data" / "ex200-objectives.json").write_text(json.dumps({
        "groups": [
            {"id": "tools", "title": "Tools", "objectives": [{"id": "tools.perms", "text": "Permissions"}]},
            {"id": "net", "title": "Net", "objectives": [{"id": "net.ip", "text": "IP config"}]},
        ]
    }))
    (c1 / "data" / "recall.json").write_text(json.dumps([
        {"id": "r-1", "topic": "Perms", "q": "What does chmod 750 do?", "a": "rwx for user, rx for group", "chapters": ["tr1:1"], "lesson": 1},
        {"id": "r-2", "topic": "Net", "q": "Show IP addresses?", "a": "ip addr", "chapters": ["tr1:1"], "lesson": 2},
    ]))
    (c1 / "data" / "pills.json").write_text(json.dumps({
        "pills": [
            {"id": "p-1", "chapter": "tr1:1", "title": "chmod <basic>", "text": "Use numeric modes.", "cmd": "chmod 750 dir"},
            {"id": "p-2", "chapter": "tr1:1", "title": "ip tool", "text": "Prefer ip over ifconfig.", "cmd": "ip -br a"},
        ]
    }))
    (c1 / "data" / "map.json").write_text(json.dumps({"tr1": {"1": {"sander": ["L1"]}}}))

    # 2. Pack.json course (course-base format)
    c2 = base / "openshift-demo"
    c2.mkdir(parents=True)
    (c2 / "course-meta.json").write_text(json.dumps({
        "id": "openshift-demo",
        "title": "OpenShift Demo",
        "examCode": "EX280",
        "labProvider": "openshift",
        "labProfile": "ocp",
        "lang": "es",
    }))
    (c2 / "pack.json").write_text(json.dumps({
        "title": "OpenShift Demo",
        "lang": "es",
        "status": "published",
        "lab": "ocp",
        "chunks": [
            {"id": "ch1", "title": "Proyectos", "text": "Usa oc project -q para ver el proyecto activo."},
            {"id": "ch2", "title": "ConfigMaps", "text": "Los ConfigMaps separan configuracion de la imagen."},
        ],
        "cards": [
            {"question": "¿Cómo ver el proyecto activo?", "answer": "oc project -q", "source": "ch1"},
            {"question": "¿Qué guarda un ConfigMap?", "answer": "Clave/valor no sensible", "source": "ch2"},
        ],
        "exercises": [
            {"title": "Proyecto actual", "task": "Muestra el proyecto activo.", "answer": "oc project -q"},
            {"title": "Ver ConfigMap", "task": "Lista el ConfigMap en YAML.", "answer": "oc get cm -o yaml"},
        ],
        "objectives": ["Verificar contexto activo", "Inspeccionar ConfigMaps"],
    }))


class FakeTgAndApi:
    def __init__(self, lab_status="up", scenario_res=None, progress_map=None):
        self.tg_calls = []
        self.api_calls = []
        self.lab_status = lab_status
        self.scenario_res = scenario_res or {"ok": True, "steps": [{"ok": True, "label": "ok"}]}
        self.progress_map = progress_map or {
            "linux-lab": {"version": 2, "videos": {}, "scenarios": {}, "recall": {}, "activity": [], "rh": {"tr1:1": {"status": "alone"}}},
            "openshift-demo": {"version": 2, "videos": {}, "scenarios": {}, "recall": {}, "activity": []},
        }
        self.mid = 10

    def _hash(self, cid):
        return hashlib.sha256(json.dumps(self.progress_map[cid], sort_keys=True).encode()).hexdigest()

    def tg(self, method, params):
        self.tg_calls.append((method, params))
        if method == "sendMessage":
            self.mid += 1
            return {"message_id": self.mid}
        return True

    def api(self, method, path, body, timeout):
        self.api_calls.append((method, path, body))
        if path.startswith("/api/lab"):
            up = self.lab_status == "up"
            return {"configured": True, "vms": [{"name": "vm1", "status": "running" if up else "stopped", "ssh": up}]}
        if path.startswith("/api/progress"):
            cid = path.split("course=")[-1]
            if method == "GET":
                return {"state": self.progress_map[cid], "hash": self._hash(cid)}
            if body.get("base") != self._hash(cid):
                from core.bot.bot import ApiError
                raise ApiError("conflict", status=409)
            self.progress_map[cid] = body["state"]
            return {"state": self.progress_map[cid], "hash": self._hash(cid)}
        return self.scenario_res

    def sent(self, method):
        return [p for m, p in self.tg_calls if m == method]


def msg(text, chat=CHAT, sender=CHAT, chat_type="private"):
    return {"update_id": 1, "message": {"text": text, "from": {"id": sender}, "chat": {"id": chat, "type": chat_type}}}


def cbq(data, mid=11, chat=CHAT, sender=CHAT, chat_type="private"):
    return {"update_id": 2, "callback_query": {"id": "q1", "from": {"id": sender}, "data": data, "message": {"message_id": mid, "chat": {"id": chat, "type": chat_type}}}}


class CatalogAndStateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.courses_dir = self.root / "courses"
        self.progress_dir = self.root / "progress"
        self.courses_dir.mkdir()
        self.progress_dir.mkdir()
        write_fixture_courses(self.courses_dir)

    def test_load_courses_and_isolated_progress(self):
        courses = catalog.load_courses(self.courses_dir)
        self.assertEqual(set(courses.keys()), {"linux-lab", "openshift-demo"})
        self.assertTrue(courses["linux-lab"]["chapter_gated"])
        self.assertFalse(courses["openshift-demo"]["chapter_gated"])
        self.assertEqual(len(courses["openshift-demo"]["recall"]), 2)
        self.assertEqual(len(courses["openshift-demo"]["pills"]), 2)
        self.assertEqual(len(courses["openshift-demo"]["exercises"]), 2)

        catalog.save_progress(self.progress_dir, "linux-lab", {"activity": ["2026-12-14"], "recall": {"r-1": {"box": 2}}})
        catalog.save_progress(self.progress_dir, "openshift-demo", {"activity": ["2026-12-10"]})
        self.assertEqual((self.progress_dir / "linux-lab.json").stat().st_mode & 0o077, 0)
        self.assertEqual(catalog.load_progress(self.progress_dir, "linux-lab")["activity"], ["2026-12-14"])
        self.assertEqual(catalog.load_progress(self.progress_dir, "openshift-demo")["activity"], ["2026-12-10"])
        self.assertEqual(catalog.load_progress(self.progress_dir, "missing"), {})
        with self.assertRaises(ValueError):
            catalog.progress_path(self.progress_dir, "../etc")

    def test_corrupted_state_recovery_and_permissions(self):
        state_file = self.root / "bot-state.json"
        state_file.write_text('{"offset": true, "paused": "yes", "pills_mode": "9", "courses": []}')
        st = load_state(state_file, "linux-lab", "en")
        self.assertEqual(st["offset"], 0)
        self.assertFalse(st["paused"])
        self.assertEqual(st["pills_mode"], pills.DEFAULT_MODE)
        self.assertEqual(st["courses"], {})
        st["paused"] = True
        save_state(state_file, st)
        self.assertEqual(state_file.stat().st_mode & 0o077, 0)
        self.assertTrue(load_state(state_file, "linux-lab", "en")["paused"])

    @unittest.skipUnless((REPO_ROOT/"courses/rhcsa").is_dir(),"private course")
    def test_real_rhcsa_course_loads(self):
        rhcsa = catalog.load_course(REPO_ROOT / "courses" / "rhcsa")
        self.assertIsNotNone(rhcsa)
        self.assertEqual(rhcsa["id"], "rhcsa")
        self.assertEqual(rhcsa["lab_provider"], "proxmox")
        self.assertGreater(len(rhcsa["scenarios"]), 0)
        self.assertGreater(len(rhcsa["recall"]), 0)
        self.assertGreater(len(rhcsa["pills"]), 0)


class BotBehaviorTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.courses_dir = self.root / "courses"
        self.progress_dir = self.root / "progress"
        self.courses_dir.mkdir()
        self.progress_dir.mkdir()
        write_fixture_courses(self.courses_dir)

    def make_bot(self, fake, when=None, use_api=True):
        when = when or at(MON, "13:40")
        return Bot(
            CHAT,
            fake.tg,
            self.root / "bot-state.json",
            courses_dir=self.courses_dir,
            progress_dir=self.progress_dir,
            api=fake.api if use_api else None,
            public_url="https://study.example.internal",
            today=lambda: when.date(),
            now=lambda: when.timestamp(),
            off_flag=str(self.root / "off"),
            log=lambda *_: None,
        )

    def test_first_api_save_and_malformed_local_progress(self):
        b = self.make_bot(FakeTgAndApi())
        writes = []
        def api(method, url, body, timeout):
            if method == "GET":
                return {"state": None, "hash": None}
            writes.append(body)
        b.api = api
        self.assertTrue(b._update_progress("linux-lab", lambda st: st.update(notes="hello")))
        self.assertEqual(writes[0]["state"]["notes"], "hello")
        self.assertIsNone(writes[0]["base"])
        b.api = None
        dest = self.progress_dir/"linux-lab.json"
        dest.write_text("{")
        self.assertFalse(b._update_progress("linux-lab", lambda st: st.update(notes="hello")))
        self.assertEqual(dest.read_text(), "{")

    def test_commands_and_multicourse_quiz_isolation(self):
        fake = FakeTgAndApi()
        b = self.make_bot(fake)
        b.handle(msg("/help"))
        self.assertIn("/courses", fake.sent("sendMessage")[-1]["text"])
        b.handle(msg("/courses"))
        kb = fake.sent("sendMessage")[-1]["reply_markup"]
        self.assertEqual(len(kb["inline_keyboard"]), 2)

        # Switch to pack.json course
        b.handle(cbq("cs:openshift-demo"))
        self.assertEqual(b.st["course"], "openshift-demo")
        b.handle(msg("/lab"))
        self.assertIn("python3 -m providers openshift-demo plan", fake.sent("sendMessage")[-1]["text"])
        b.handle(msg("/challenge"))
        ex_msg = fake.sent("sendMessage")[-1]
        self.assertIn("Proyecto actual", ex_msg["text"])
        ea_cb = ex_msg["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        b.handle(cbq(ea_cb))
        self.assertIn("oc project -q", fake.sent("editMessageText")[-1]["text"])

        # Start quiz in openshift-demo, switch course to linux-lab mid-quiz, then answer original button
        b.handle(msg("/quiz 1"))
        q_msg = fake.sent("sendMessage")[-1]
        qa_cb = q_msg["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        b.handle(msg("/course linux-lab"))
        self.assertEqual(b.st["course"], "linux-lab")
        b.handle(cbq(qa_cb))
        a_msg = fake.sent("editMessageText")[-1]
        qk_cb = a_msg["reply_markup"]["inline_keyboard"][0][0]["callback_data"]
        b.handle(cbq(qk_cb))
        # Grade MUST land in openshift-demo, never in linux-lab
        self.assertTrue(fake.progress_map["openshift-demo"]["recall"])
        self.assertFalse(fake.progress_map["linux-lab"]["recall"])

        b.handle(msg("/lang es"))
        self.assertEqual(b.st["lang"], "es")
        b.handle(msg("/progress"))
        self.assertIn("progreso", fake.sent("sendMessage")[-1]["text"])
        b.handle(msg("/pause"))
        self.assertTrue(b.st["paused"])
        b.handle(msg("/resume"))
        self.assertFalse(b.st["paused"])

    def test_scenario_confirm_hint_check_and_html_escape(self):
        fake = FakeTgAndApi()
        b = self.make_bot(fake)
        b.handle(msg("/course linux-lab"))
        b.handle(msg("/challenge"))
        ch_msg = fake.sent("sendMessage")[-1]
        self.assertIn("&lt;b&gt;alpha&lt;/b&gt;", ch_msg["text"])
        mid = 11
        # Hint escapes HTML and records progress
        b.handle(cbq("h:0:sc-alpha", mid=mid))
        self.assertIn("&lt;hint&gt;", fake.sent("editMessageText")[-1]["text"])
        self.assertEqual(fake.progress_map["linux-lab"]["scenarios"]["sc-alpha"]["hints"], 1)
        # Prepare asks for confirmation first
        b.handle(cbq("p:0:sc-alpha", mid=mid))
        conf_kb = fake.sent("editMessageText")[-1]["reply_markup"]["inline_keyboard"][0]
        self.assertEqual([x["callback_data"] for x in conf_kb], ["y:0:sc-alpha", "n:0:sc-alpha"])
        b.handle(cbq("y:0:sc-alpha", mid=mid))
        self.assertTrue(any(p.startswith("/api/scenario") and body["action"] == "setup" for _, p, body in fake.api_calls))
        b.handle(cbq("c:0:sc-alpha", mid=mid))
        self.assertTrue(fake.progress_map["linux-lab"]["scenarios"]["sc-alpha"]["done"])

    def test_pills_schedule_and_backoff(self):
        fake = FakeTgAndApi()
        b = self.make_bot(fake, when=at(MON, "13:40"))
        self.assertIsNotNone(b.pills_tick())
        self.assertIsNone(b.pills_tick())
        self.assertEqual(len([m for m in fake.sent("sendMessage") if "💊" in m["text"]]), 1)

        b.handle(msg("/pills 3"))
        self.assertEqual(b.st["pills_mode"], "3")
        b.handle(cbq("pm:off", mid=50))
        self.assertEqual(b.pills_mode(), "off")
        self.assertEqual(pills.due_slot(at(MON, "15:01"), "2", []), None)
        self.assertEqual(pills.due_slot(at(SAT, "12:45"), "3", []), "12:30")
        self.assertTrue(pills.quiet(dt.time(22, 0)) and not pills.quiet(dt.time(8, 0)))

        # Undelivered pill must not consume slot
        b.st["pills_mode"] = "2"
        b.st["courses"]["linux-lab"]["pills"]["sent"] = {}
        b.say = lambda *a, **k: None
        self.assertIsNone(b.pills_tick())
        self.assertNotIn(MON.isoformat(), b.st["courses"]["linux-lab"]["pills"]["sent"])

    def test_security_allowlist_callbacks_and_redaction(self):
        fake = FakeTgAndApi()
        b = self.make_bot(fake)
        for bad_upd in (
            msg("/pause", chat=999),
            msg("/pause", sender=999),
            msg("/pause", chat_type="group"),
            cbq("cs:linux-lab", chat=999),
            {"update_id": 9, "message": {"text": "/pause", "from": {"id": str(CHAT)}, "chat": {"id": CHAT, "type": "private"}}},
        ):
            b.handle(bad_upd)
        self.assertEqual(fake.tg_calls, [])
        self.assertFalse(b.st["paused"])

        for bad_cb in ("exec:id", "cs:../etc", "qs:99", "p:9:sc-alpha", "x:" + "a" * 80):
            self.assertIsNone(ui.parse_callback(bad_cb, course_ids=("linux-lab",), scenarios_by_ci={0: {"sc-alpha"}}))

        secret = "12345:SUPERSECRETTOKEN"
        with patch("core.bot.challenge.urllib.request.urlopen", side_effect=urllib.error.URLError(f"boom {secret}")):
            with self.assertRaises(RuntimeError) as ctx:
                challenge.telegram(secret, "getUpdates", {})
        self.assertNotIn(secret, str(ctx.exception))
        self.assertIn("<redacted>", str(ctx.exception))

    def test_card_optional_and_mocked_pillow(self):
        # Without Pillow in this env, functions return None cleanly
        if not card.available():
            self.assertIsNone(card.card("Title", "Domain", (10, 20, 30), 2, 10))
            self.assertIsNone(card.weekly_chart([("Domain", 1, 2, (10, 20, 30))]))
        # Mocked Pillow path exercises drawing and PNG output
        fake_img = MagicMock()
        fake_img.save.side_effect = lambda buf, fmt, optimize=True: buf.write(b"\x89PNG\r\n\x1a\nfake")
        fake_pil_image = MagicMock()
        fake_pil_image.new.return_value = fake_img
        fake_draw = MagicMock()
        fake_draw.textlength.return_value = 50
        fake_pil_draw = MagicMock()
        fake_pil_draw.Draw.return_value = fake_draw
        fake_pil_font = MagicMock()
        with (
            patch.object(card, "Image", fake_pil_image),
            patch.object(card, "ImageDraw", fake_pil_draw),
            patch.object(card, "ImageFont", fake_pil_font),
            patch.object(card, "_font_path", return_value="/fake.ttf"),
        ):
            self.assertTrue(card.available())
            png = card.card("Demo", "Tools", (1, 2, 3), 2, 10)
            self.assertTrue(png.startswith(b"\x89PNG"))
            chart = card.weekly_chart([("Tools", 1, 2, (1, 2, 3))])
            self.assertTrue(chart.startswith(b"\x89PNG"))

    def test_cli_dry_run_and_missing_creds(self):
        proc = subprocess.run(
            [
                sys.executable, "-m", "core.bot",
                "--courses-dir", str(self.courses_dir),
                "--progress-dir", str(self.progress_dir),
                "--course", "openshift-demo",
                "--weekly",
                "--dry-run",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
        data = json.loads(proc.stdout)
        self.assertTrue(data["ok"] and data["dry_run"])
        self.assertEqual(data["course"], "openshift-demo")
        self.assertIn("weekly", data)
        self.assertEqual(data["lab_cmd"], "python3 -m providers openshift-demo plan")

        proc_real = subprocess.run(
            [
                sys.executable, "-m", "core.bot",
                "--courses-dir", str(self.courses_dir),
                "--progress-dir", str(self.progress_dir),
                "--once",
            ],
            cwd=str(REPO_ROOT),
            env={"PATH": ""},
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertNotEqual(proc_real.returncode, 0)

        # Leitner progression smoke check
        s0 = quiz.grade(None, True, MON)
        self.assertEqual((s0["box"], s0["due"]), (1, "2026-12-17"))
        s1 = quiz.grade(s0, False, MON)
        self.assertEqual((s1["box"], s1["lapses"]), (0, 1))

    def test_bot_commands_metadata_valid(self):
        cmds = ui.bot_commands()
        self.assertEqual(ui.COMMANDS, {"/start"} | {f"/{c['command']}" for c in cmds})
        for c in cmds:
            self.assertRegex(c["command"], r"^[a-z0-9_]{1,32}$")
            self.assertTrue(3 <= len(c["description"]) <= 256)


if __name__ == "__main__":
    unittest.main()
