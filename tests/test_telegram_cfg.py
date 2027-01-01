"""Unit tests for core.telegram_cfg and forum topic support in core.bot.challenge."""
import datetime as dt
import json
import os
from pathlib import Path
import stat
import sys
import tempfile
import unittest
from unittest import mock

CORE = Path(__file__).resolve().parents[1] / "core"
# The same folders that the server adds.
for folder in (CORE, CORE / "ai", CORE / "importer", CORE.parent / "providers"):
    if str(folder) not in sys.path:
        sys.path.insert(0, str(folder))

import telegram_cfg
from bot import challenge as R


FAKE_TOKEN = "123456789:ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefg"


def _make_course(root, cid="linux101", title="Linux 101"):
    cdir = Path(root) / cid
    (cdir / "data").mkdir(parents=True, exist_ok=True)
    (cdir / "course-meta.json").write_text(json.dumps({"id": cid, "title": title}), encoding="utf-8")
    (cdir / "pack.json").write_text(json.dumps({
        "title": title,
        "chunks": [{"id": "c1", "title": "Permissions", "text": "Use chmod 600 for secret files."}],
        "cards": [{"question": "What does chmod 600 do?", "answer": "Owner read/write only."}],
        "exercises": [{"id": "e1", "title": "Fix perms", "task": "Set mode 0600 on key.txt", "answer": "chmod 600 key.txt"}],
        "objectives": ["Manage file permissions"],
    }), encoding="utf-8")
    return cdir


class FakeTelegram:
    def __init__(self, fail_with=None):
        self.calls = []
        self.fail_with = fail_with

    def __call__(self, token, method, params, timeout=20):
        self.calls.append((method, dict(params)))
        if self.fail_with:
            raise RuntimeError(f"Telegram {method}: {self.fail_with} {token}")
        if method == "getMe":
            return {"ok": True, "result": {"id": 123456789, "username": "study_test_bot"}}
        if method == "getUpdates":
            return {"ok": True, "result": [
                {"message": {"chat": {"id": 555666777, "type": "private", "first_name": "Alex"}}},
                {"message": {"chat": {"id": -1009876543210, "type": "supergroup", "title": "Study Topics", "is_forum": True}}},
            ]}
        if method == "createForumTopic":
            return {"ok": True, "result": {"message_thread_id": 42, "name": params["name"]}}
        if method == "sendMessage":
            return {"ok": True, "result": {"message_id": 100 + len(self.calls)}}
        raise AssertionError(f"Unexpected method: {method}")


class TestTelegramCfg(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.cfg_dir = self.base / ".telegram"
        self.courses_dir = self.base / "courses"
        self.progress_dir = self.base / "progress"
        self.courses_dir.mkdir()
        self.progress_dir.mkdir()
        _make_course(self.courses_dir, "linux101", "Linux 101")
        self.tg = FakeTelegram()

    def tearDown(self):
        self.tmp.cleanup()

    def _add_bot(self, default_chat="555666777"):
        res = telegram_cfg.act(
            self.cfg_dir,
            {"action": "save_bot", "label": "My Study Bot", "token": FAKE_TOKEN, "defaultChatId": default_chat},
            courses_dir=self.courses_dir,
            progress_dir=self.progress_dir,
            tg_fn=self.tg,
        )
        return res["botId"]

    def test_active_course_does_not_reload_retired_batch(self):
        target = self.courses_dir/"linux101"
        extra = target/".materials"
        extra.mkdir()
        (extra/"batch-1-0a.json").write_text(json.dumps(dict(status="published",
            cards=[dict(question="retired",answer="old")],
            exercises=[dict(title="retired",task="old",answer="old")])))
        active = json.loads((target/"pack.json").read_text())
        previous = telegram_cfg.catalog.load_course(target)
        self.assertEqual(len(previous["recall"]),2)
        current = telegram_cfg.catalog.load_course(target,active_pack=active)
        self.assertEqual(len(current["recall"]),1)
        self.assertEqual(len(current["exercises"]),1)

    def test_save_bot_masks_token_and_uses_0600(self):
        bot_id = self._add_bot()
        st = telegram_cfg.status(self.cfg_dir, self.courses_dir)
        self.assertEqual(len(st["bots"]), 1)
        bot = st["bots"][0]
        self.assertEqual(bot["id"], bot_id)
        self.assertEqual(bot["username"], "study_test_bot")
        self.assertTrue(bot["hasToken"])
        self.assertTrue(bot["tokenHint"].startswith("••••"))
        self.assertNotIn(FAKE_TOKEN, json.dumps(st))

        cfg_file = self.cfg_dir / "config.json"
        mode = stat.S_IMODE(cfg_file.lstat().st_mode)
        self.assertEqual(mode, 0o600)

    def test_rejects_invalid_inputs(self):
        with self.assertRaises(telegram_cfg.TelegramError) as cm:
            telegram_cfg.act(self.cfg_dir, {"action": "save_bot", "token": "bad"}, tg_fn=self.tg)
        self.assertEqual(str(cm.exception), "token")

        bot_id = self._add_bot()
        for bad in (
            {"action":"save_course","courseId":"linux101","botId":bot_id,"schedule":{"enabled":True,"days":[]}},
            {"action":"save_course","courseId":"linux101","botId":bot_id,"schedule":{"enabled":True,"times":[]}},
            {"action":"save_course","courseId":"linux101","botId":bot_id,"schedule":{"enabled":True},"resources":{}},
            {"action": "save_course", "courseId": "../etc", "botId": bot_id},
            {"action": "save_course", "courseId": "linux101", "botId": bot_id, "chatId": "abc"},
            {"action": "save_course", "courseId": "linux101", "botId": bot_id, "mode": "topic", "threadId": -5},
            {"action": "save_course", "courseId": "linux101", "botId": bot_id, "schedule": {"times": ["25:99"]}},
            {"action": "save_course", "courseId": "linux101", "botId": bot_id, "schedule": {"timezone": "Mars/Phobos"}},
        ):
            with self.assertRaises(telegram_cfg.TelegramError):
                telegram_cfg.act(self.cfg_dir, bad, courses_dir=self.courses_dir, tg_fn=self.tg)

    def test_detect_chats_and_create_topic(self):
        bot_id = self._add_bot()
        found = telegram_cfg.act(self.cfg_dir, {"action": "detect_chats", "botId": bot_id}, tg_fn=self.tg)
        ids = {c["chatId"] for c in found["chats"]}
        self.assertEqual(ids, {"555666777", "-1009876543210"})
        forum = [c for c in found["chats"] if c["isForum"]][0]
        self.assertEqual(forum["chatId"], "-1009876543210")

        res = telegram_cfg.act(
            self.cfg_dir,
            {"action": "create_topic", "botId": bot_id, "chatId": "-1009876543210", "name": "Linux 101", "courseId": "linux101"},
            courses_dir=self.courses_dir,
            tg_fn=self.tg,
        )
        self.assertEqual(res["threadId"], 42)
        self.assertEqual(res["topicName"], "Linux 101")
        self.assertNotIn("linux101", res["bindings"])

    def test_on_demand_sends_all_kinds_with_thread_id(self):
        bot_id = self._add_bot()
        telegram_cfg.act(
            self.cfg_dir,
            {
                "action": "save_course",
                "courseId": "linux101",
                "botId": bot_id,
                "mode": "topic",
                "chatId": "-1009876543210",
                "threadId": "42",
                "lang": "es",
                "resources": {"pills": True, "quiz": True, "challenge": True, "pending": True},
                "schedule": {"enabled": False, "times": ["09:00"], "days": [0, 1, 2, 3, 4], "timezone": "UTC"},
            },
            courses_dir=self.courses_dir,
            progress_dir=self.progress_dir,
            tg_fn=self.tg,
        )
        for kind, extra in (("pill", {}), ("quiz", {}), ("challenge", {}), ("pending", {}), ("note", {"text": "Repasar chmod"})):
            res = telegram_cfg.act(
                self.cfg_dir,
                {"action": "send", "courseId": "linux101", "kind": kind, **extra},
                courses_dir=self.courses_dir,
                progress_dir=self.progress_dir,
                tg_fn=self.tg,
            )
            self.assertTrue(res["ok"])
            self.assertEqual(res["kind"], kind)

        sent = [params for method, params in self.tg.calls if method == "sendMessage"]
        self.assertEqual(len(sent), 5)
        for params in sent:
            self.assertEqual(params["chat_id"], "-1009876543210")
            self.assertEqual(params["message_thread_id"], 42)
        self.assertIn("tg-spoiler", sent[1]["text"])
        self.assertIn("Repasar chmod", sent[4]["text"])

    def test_scheduler_tick_respects_slot_quiet_hours_and_rotates(self):
        bot_id = self._add_bot()
        telegram_cfg.act(
            self.cfg_dir,
            {
                "action": "save_course",
                "courseId": "linux101",
                "botId": bot_id,
                "mode": "direct",
                "lang": "es",
                "resources": {"pills": True, "quiz": True, "challenge": False, "pending": False},
                "schedule": {
                    "enabled": True,
                    "times": ["09:00", "23:00"],
                    "days": [0],  # Monday only
                    "timezone": "UTC",
                    "quietStart": "22:00",
                    "quietEnd": "08:00",
                },
            },
            courses_dir=self.courses_dir,
            progress_dir=self.progress_dir,
            tg_fn=self.tg,
        )
        # Tuesday 09:00 UTC -> skipped
        tue = dt.datetime(2026, 12, 29, 9, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=tue), 0)
        # Monday 23:00 UTC -> quiet hours -> skipped
        mon_quiet = dt.datetime(2026, 12, 28, 23, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=mon_quiet), 0)
        # Monday 09:00 UTC -> sends pill
        mon = dt.datetime(2026, 12, 28, 9, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=mon), 1)
        # Same minute again -> deduplicated
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=mon), 0)
        st = telegram_cfg.status(self.cfg_dir, self.courses_dir)
        self.assertEqual(st["bindings"]["linux101"]["lastKind"], "pill")

        # Next Monday 09:00 UTC -> rotates to quiz
        next_mon = dt.datetime(2027, 1, 4, 9, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=next_mon), 1)
        st = telegram_cfg.status(self.cfg_dir, self.courses_dir)
        self.assertEqual(st["bindings"]["linux101"]["lastKind"], "quiz")

        # The settings change while the message is on its way: it is not sent again in the same minute.
        def edited(*args, **kwargs):
            cfg = telegram_cfg._read_config(self.cfg_dir)
            cfg["courses"]["linux101"]["lang"] = "en"
            telegram_cfg._write_config(self.cfg_dir, cfg)
            return self.tg(*args, **kwargs)
        later = dt.datetime(2027, 1, 11, 9, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=edited, now=later), 1)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=later), 0)

        # The chat changes while the message is on its way: the new chat still gets its own.
        def moved(*args, **kwargs):
            cfg = telegram_cfg._read_config(self.cfg_dir)
            cfg["courses"]["linux101"]["chatId"] = "-100777"
            telegram_cfg._write_config(self.cfg_dir, cfg)
            return self.tg(*args, **kwargs)
        again = dt.datetime(2027, 1, 18, 9, 0, tzinfo=dt.timezone.utc)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=moved, now=again), 1)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=again), 1)
        self.assertEqual(telegram_cfg.tick(self.cfg_dir, self.courses_dir, self.progress_dir, tg_fn=self.tg, now=again), 0)

    def test_error_redacts_token(self):
        bad_tg = FakeTelegram(fail_with="HTTP 401 Unauthorized")
        with self.assertRaises(telegram_cfg.TelegramError) as cm:
            telegram_cfg.act(self.cfg_dir, {"action": "save_bot", "token": FAKE_TOKEN}, tg_fn=bad_tg)
        self.assertNotIn(FAKE_TOKEN, str(cm.exception))

    def test_delete_bot_unbinds_courses(self):
        bot_id = self._add_bot()
        telegram_cfg.act(
            self.cfg_dir,
            {"action": "save_course", "courseId": "linux101", "botId": bot_id},
            courses_dir=self.courses_dir,
            tg_fn=self.tg,
        )
        res = telegram_cfg.act(self.cfg_dir, {"action": "delete_bot", "botId": bot_id}, courses_dir=self.courses_dir, tg_fn=self.tg)
        self.assertEqual(res["bots"], [])
        self.assertEqual(res["bindings"], {})

    def test_send_telegram_passes_thread_id(self):
        with mock.patch.object(R, "telegram", return_value={"result": {"message_id": 7}}) as m:
            mid = R.send_telegram(FAKE_TOKEN, "-100123", "<b>hi</b>", thread_id=99)
        self.assertEqual(mid, 7)
        self.assertEqual(m.call_args.args[2]["message_thread_id"], 99)


if __name__ == "__main__":
    unittest.main()
