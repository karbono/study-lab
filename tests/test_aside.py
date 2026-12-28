"""Setting a course aside keeps it, and an offline copy cannot bring it back."""
import errno
import json
import os
import shutil
import threading
import urllib.error
import urllib.request
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer"), str(ROOT / "core")]
import catalog  # noqa: E402
import server  # noqa: E402

DEMO = next(p for p in (ROOT / "tests/courses/linux-demo", ROOT / "courses/linux-demo") if p.is_dir())


def _retitle(folder, ident):
    meta_path, pack_path = folder / "course-meta.json", folder / "pack.json"
    meta, pack = json.loads(meta_path.read_text()), json.loads(pack_path.read_text())
    meta["id"] = ident
    meta["tracks"] = [ident]
    pack["id"] = ident
    pack.setdefault("meta", {})["id"] = ident
    meta_path.write_text(json.dumps(meta))
    pack_path.write_text(json.dumps(pack))


class Aside(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.base = Path(self.tmp.name)
        self.courses = self.base / "courses"
        self.progress = self.base / "progress"
        self.covers = self.base / "covers"
        self.inbox = self.base / "inbox" / "bandeja"
        self.aside = self.courses / ".aside"
        self.courses.mkdir()
        self.progress.mkdir()
        self.inbox.mkdir(parents=True)
        self.note = self.inbox / "nota.md"
        self.note.write_text("material original", encoding="utf-8")
        self.before = self.note.read_bytes()
        shutil.copytree(DEMO, self.courses / "masa")
        shutil.copytree(DEMO, self.courses / "linux-demo")
        _retitle(self.courses / "masa", "masa")
        _retitle(self.courses / "linux-demo", "linux-demo")
        (self.progress / "masa.json").write_text(
            json.dumps({"version": 1, "notes": "cuaderno de la masa"}), encoding="utf-8")
        (self.covers / "masa").mkdir(parents=True)
        (self.covers / "masa" / "cover.json").write_text("{}")
        self.env = patch.dict(os.environ, {"STUDY_ASIDE_DIR": "", "STUDY_PROGRESS_DIR": str(self.progress)})
        self.patches = [self.env, patch.object(catalog, "ROOT", self.courses),
                        patch.dict(catalog.courses, clear=True), patch.dict(catalog.metadata, clear=True),
                        patch.dict(catalog.drafts, clear=True)]
        for item in self.patches:
            item.start()
            self.addCleanup(item.stop)
        catalog.init(self.base / "drafts", self.covers, self.base / "free")

    def test_aside_keeps_the_course_and_the_built_in_one_stays(self):
        catalog.metadata["linux-demo"]["native"] = True
        refused, why = catalog.change("aside", {"id": "linux-demo"})
        self.assertEqual(refused, 404, why)
        self.assertTrue((self.courses / "linux-demo" / "pack.json").is_file())
        code, moved = catalog.change("aside", {"id": "masa"})
        self.assertEqual(code, 200, moved)
        self.assertEqual(moved["title"], "Linux · Primeros pasos / First steps")
        self.assertNotIn("masa", catalog.metadata)
        self.assertFalse((self.courses / "masa").exists())
        self.assertTrue((self.aside / "masa" / "course" / "course-meta.json").is_file())
        self.assertIn("cuaderno de la masa", (self.aside / "masa" / "progress.json").read_text(encoding="utf-8"))
        self.assertTrue((self.aside / "masa" / "cover" / "cover.json").is_file())
        self.assertEqual(self.note.read_bytes(), self.before)
        # The other browser still has the course and posts its progress. That must not bring it back.
        shutil.copytree(self.aside / "masa" / "course", self.courses / "masa")
        (self.progress / "masa.json").write_text(json.dumps({"version": 1, "notes": "desde el otro navegador"}), encoding="utf-8")
        self.assertFalse(server.progress_writable("masa"))
        catalog.init(self.base / "drafts", self.covers, self.base / "free")
        self.assertNotIn("masa", catalog.metadata)
        self.assertIn("cuaderno de la masa", (self.aside / "masa" / "progress.json").read_text(encoding="utf-8"))
        self.assertFalse((self.courses / "masa").exists())  # the copy left behind goes, the one that waits is whole
        self.assertFalse((self.progress / "masa.json").exists())  # it is kept apart, and the return does not find it
        code, back = catalog.change("restore", {"id": "masa"})
        self.assertEqual(code, 200, back)
        self.assertIn("masa", catalog.metadata)
        self.assertIn("cuaderno de la masa", (self.progress / "masa.json").read_text(encoding="utf-8"))
        self.assertFalse(catalog.is_retired("masa"))
        self.assertTrue(server.progress_writable("masa"))
        self.assertEqual(self.note.read_bytes(), self.before)

    def test_a_move_that_fails_leaves_everything_where_it_was(self):
        real, notes = catalog._move, (self.progress / "masa.json").read_bytes()
        def broken(name):
            def move(src, dst):
                if src is not None and src.exists() and dst.name == name:
                    raise OSError("disk full")
                return real(src, dst)
            return move
        with patch.object(catalog, "_move", broken("cover")):
            self.assertNotEqual(catalog.change("aside", {"id": "masa"})[0], 200)
        self.assertEqual((self.progress / "masa.json").read_bytes(), notes)
        self.assertTrue((self.courses / "masa").is_dir() and (self.covers / "masa").is_dir())
        self.assertFalse(catalog.is_retired("masa"))
        self.assertEqual(catalog.change("aside", {"id": "masa"})[0], 200)
        # The way back, with something saved meanwhile by a page left open.
        (self.progress / "masa.json").write_text("{}")
        with patch.object(catalog, "_move", broken("masa.json")):
            self.assertNotEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertTrue(catalog.is_retired("masa") and (self.aside / "masa" / "course").is_dir())
        self.assertFalse((self.courses / "masa").exists())
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertEqual((self.progress / "masa.json").read_bytes(), notes)
        self.assertTrue((self.covers / "masa" / "cover.json").is_file())

    def test_a_cut_after_the_course_moved_is_finished(self):
        catalog._save_retired([{"id": "masa", "title": "masa"}])
        real = catalog._move
        real(self.courses / "masa", self.aside / "masa" / "course")
        catalog.heal_aside()
        self.assertTrue((self.aside / "masa" / "progress.json").is_file() and (self.aside / "masa" / "cover").is_dir())

    def test_it_lives_with_the_courses_and_its_name_stays_taken(self):
        # Only that folder survives when the container is made again.
        self.assertEqual(catalog._aside_root(), self.courses / ".aside")
        catalog.change("aside", {"id": "masa"})
        code, why = catalog.change("draft", {"id": "masa", "title": "Masa", "lang": "es", "lab": "theory", "notes": "# Masa\n\nHarina y agua."})
        self.assertEqual(code, 409, why)
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertFalse((self.aside / "masa").exists())

    def test_another_disk_keeps_everything(self):
        real = os.rename
        def rename(a, b):
            if Path(a).parent != Path(b).parent:
                raise OSError(errno.EXDEV, "another disk")
            return real(a, b)
        with patch.object(catalog.os, "rename", rename):
            self.assertEqual(catalog.change("aside", {"id": "masa"})[0], 200)
            self.assertFalse((self.progress / "masa.json").exists())
            self.assertFalse((self.courses / "masa").exists())
            self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertIn("cuaderno de la masa", (self.progress / "masa.json").read_text(encoding="utf-8"))
        self.assertTrue((self.courses / "masa" / "pack.json").is_file())
        self.assertTrue((self.covers / "masa" / "cover.json").is_file())
        self.assertEqual([x.name for x in self.courses.iterdir() if x.name.endswith((".gone", ".part"))], [])

    def test_a_cut_between_two_disks_is_finished(self):
        import shutil
        catalog.change("aside", {"id": "masa"})
        shutil.copytree(self.aside / "masa" / "course", self.courses / "masa")
        catalog.heal_aside()
        self.assertFalse((self.courses / "masa").exists())
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertTrue((self.courses / "masa" / "pack.json").is_file())

    def test_two_different_copies_are_both_kept(self):
        import shutil
        catalog.change("aside", {"id": "masa"})
        shutil.copytree(self.aside / "masa" / "course", self.courses / "masa")
        (self.courses / "masa" / "extra.md").write_text("nuevo", encoding="utf-8")
        catalog.heal_aside()
        self.assertEqual([p.read_text(encoding="utf-8") for p in (self.aside / ".kept").glob("masa-*/extra.md")], ["nuevo"])
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)

    def test_what_another_page_saved_is_kept(self):
        catalog.change("aside", {"id": "masa"})
        (self.progress / "masa.json").write_text('{"notes": "de otra pagina"}', encoding="utf-8")
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
        self.assertIn("cuaderno de la masa", (self.progress / "masa.json").read_text(encoding="utf-8"))
        self.assertEqual([p.read_text(encoding="utf-8") for p in (self.aside / ".kept").glob("masa-*.json")], ['{"notes": "de otra pagina"}'])

    def test_progress_cut_between_two_disks_is_finished(self):
        for text in (None, '{"notes": "otra"}'):
            with self.subTest(text=text):
                catalog.change("aside", {"id": "masa"})
                good = (self.aside / "masa" / "progress.json").read_text(encoding="utf-8")
                (self.progress / "masa.json").write_text(text or good, encoding="utf-8")
                catalog.heal_aside()
                self.assertFalse((self.progress / "masa.json").exists())
                self.assertEqual([p.read_text(encoding="utf-8") for p in (self.aside / ".kept").glob("masa-*.json")], [text] if text else [])
                self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
                self.assertEqual((self.progress / "masa.json").read_text(encoding="utf-8"), good)

    def test_covers_that_came_out_late_do_not_stop_the_return(self):
        shelf = Path(tempfile.mkdtemp()); self.addCleanup(__import__("shutil").rmtree, shelf)
        with patch.object(catalog, "shelf", shelf):
            (shelf / "masa").mkdir(); (shelf / "masa" / "a.jpg").write_text("buena")
            catalog.change("aside", {"id": "masa"})
            (shelf / "masa").mkdir(); (shelf / "masa" / "b.jpg").write_text("tarde")
            self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)
            self.assertEqual([p.name for p in (shelf / "masa").iterdir()], ["a.jpg"])
            self.assertEqual([p.read_text() for p in (self.aside / ".kept").glob("masa-*-cover/b.jpg")], ["tarde"])

    def test_a_broken_list_does_not_bring_courses_back(self):
        catalog.change("aside", {"id": "masa"})
        (self.aside / ".retired.json").write_text("{")
        self.assertTrue(catalog.is_retired("masa"))
        self.assertFalse(catalog.is_retired("otro"))

    def test_a_course_that_does_not_open_stays_aside(self):
        catalog.change("aside", {"id": "masa"})
        with patch.object(catalog, "register"), self.assertRaisesRegex(ValueError, "bring it back"):
            catalog.bring_back("masa")
        self.assertTrue(catalog.is_retired("masa"))
        (self.aside / ".retired.json").write_text("{")
        with self.assertRaises(OSError):
            catalog.set_aside("masa") if "masa" in catalog.metadata else catalog.bring_back("masa")
        self.assertEqual((self.aside / ".retired.json").read_text(), "{")

    def test_a_list_that_cannot_be_written_undoes_the_return(self):
        catalog.change("aside", {"id": "masa"})
        with patch.object(catalog, "_save_retired", side_effect=OSError("full")), self.assertRaises(OSError):
            catalog.bring_back("masa")
        self.assertTrue((self.aside / "masa" / "course" / "pack.json").is_file())
        self.assertFalse((self.courses / "masa").exists())
        self.assertEqual(catalog.change("restore", {"id": "masa"})[0], 200)

    def test_the_old_copy_that_stays_put_undoes_the_move(self):
        real = os.rename
        def rename(a, b):
            if Path(a).parent != Path(b).parent:
                raise OSError(errno.EXDEV, "another disk")
            if str(b).endswith(".gone"):
                raise OSError(errno.EACCES, "stays")
            return real(a, b)
        with patch.object(catalog.os, "rename", rename), self.assertRaises(OSError):
            catalog._move(self.courses / "masa", self.base / "there")
        self.assertTrue((self.courses / "masa" / "pack.json").is_file())
        self.assertFalse((self.base / "there").exists())

    def test_the_page_of_a_set_aside_course_still_opens(self):
        code, _ = catalog.change("aside", {"id": "masa"})
        self.assertEqual(code, 200)
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(httpd.server_close)
        base = f"http://127.0.0.1:{port}"
        with patch.object(server, "API_MODE", "open"):
            with urllib.request.urlopen(base + "/portable/index.html?course=masa&view=notes", timeout=10) as resp:
                body = resp.read().decode("utf-8", "replace")
                self.assertEqual(resp.status, 200)
            self.assertIn("places.js", body)
            for path in ("masa/course-meta.json", ".aside/masa/course/course-meta.json", ".aside/.retired.json"):
                with self.assertRaises(urllib.error.HTTPError) as caught:
                    urllib.request.urlopen(base + "/courses/" + path, timeout=5)
                self.assertEqual(caught.exception.code, 404, path)

    def test_delete_live_course_removes_all_artifacts_and_frees_id(self):
        import time
        (self.progress / "masa.json.lock").write_text("")
        (self.progress / "masa.json.damaged-abc123").write_text("{broken")
        (self.progress / ".labs").mkdir(parents=True, exist_ok=True)
        (self.progress / ".labs" / "masa.json").write_text('{"mode":"ssh"}')
        catalog.drafts["upd-masa"] = {"pack": {"id": "masa"}, "update": True, "until": time.time() + 3600}
        catalog.drafts["upd-other"] = {"pack": {"id": "linux-demo"}, "update": True, "until": time.time() + 3600}

        self.assertEqual(catalog.change("delete", {"id": "masa"})[0], 400)
        self.assertEqual(catalog.change("delete", {"id": "masa", "confirm": "wrong"})[0], 400)
        self.assertTrue((self.courses / "masa").is_dir())

        catalog.metadata["linux-demo"]["native"] = True
        self.assertEqual(catalog.change("delete", {"id": "linux-demo", "confirm": "linux-demo"})[0], 403)
        self.assertTrue((self.courses / "linux-demo").is_dir())
        self.assertEqual(catalog.change("delete", {"id": "noexiste", "confirm": "noexiste"})[0], 404)

        code, res = catalog.change("delete", {"id": "masa", "confirm": "masa"})
        self.assertEqual(code, 200, res)
        self.assertTrue(res["deleted"])
        self.assertFalse((self.courses / "masa").exists())
        self.assertFalse((self.progress / "masa.json").exists())
        self.assertFalse((self.progress / "masa.json.lock").exists())
        self.assertFalse((self.progress / "masa.json.damaged-abc123").exists())
        self.assertFalse((self.progress / ".labs" / "masa.json").exists())
        self.assertFalse((self.covers / "masa").exists())
        self.assertNotIn("masa", catalog.metadata)
        self.assertNotIn("masa", catalog.courses)
        self.assertNotIn("upd-masa", catalog.drafts)
        self.assertIn("upd-other", catalog.drafts)
        self.assertFalse(catalog.is_retired("masa"))
        self.assertFalse(server.progress_writable("masa"))
        self.assertEqual(self.note.read_bytes(), self.before)

        code_new, draft_new = catalog.change("draft", {"id": "masa", "title": "Masa 2", "lang": "es", "lab": "theory", "notes": "# Masa\n\nHarina y agua."})
        self.assertEqual(code_new, 200, draft_new)

        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        threading.Thread(target=httpd.serve_forever, daemon=True).start()
        self.addCleanup(httpd.shutdown)
        self.addCleanup(httpd.server_close)
        with patch.object(server, "API_MODE", "open"):
            with self.assertRaises(urllib.error.HTTPError) as caught:
                urllib.request.urlopen(f"http://127.0.0.1:{port}/api/progress?course=masa", timeout=5)
            self.assertEqual((caught.exception.code, json.loads(caught.exception.read())["error"]), (410, "This course no longer exists"))

    def test_delete_set_aside_course_removes_only_exact_kept_entries(self):
        kept = self.aside / ".kept"
        (kept / "masa-12345").mkdir(parents=True)
        (kept / "masa-12345" / "extra.md").write_text("x")
        (kept / "masa-67890.json").write_text("{}")
        (kept / "masa-99999-cover").mkdir()
        (kept / "masa-extra-12345").mkdir()
        (kept / "masa-extra-67890.json").write_text("{}")

        self.assertEqual(catalog.change("aside", {"id": "masa"})[0], 200)
        self.assertTrue(catalog.is_retired("masa"))
        code, res = catalog.change("delete", {"id": "masa", "confirm": "masa"})
        self.assertEqual(code, 200, res)
        self.assertFalse((self.aside / "masa").exists())
        self.assertFalse(catalog.is_retired("masa"))
        self.assertEqual(catalog.retired_rows(), [])
        self.assertFalse((kept / "masa-12345").exists())
        self.assertFalse((kept / "masa-67890.json").exists())
        self.assertFalse((kept / "masa-99999-cover").exists())
        self.assertTrue((kept / "masa-extra-12345").is_dir())
        self.assertTrue((kept / "masa-extra-67890.json").is_file())

        code_new, draft_new = catalog.change("draft", {"id": "masa", "title": "Masa", "lang": "es", "lab": "theory", "notes": "# Masa\n\nHarina y agua."})
        self.assertEqual(code_new, 200, draft_new)

    def test_changed_deletion_list_keeps_new_markers(self):
        import backup
        marker = {"masa":False}
        catalog._save_gone(marker)
        version = catalog.deletion_version()
        def changed(*places):
            catalog._save_gone({"masa":True})
            catalog._save_gone(marker)
            return {}
        with patch.object(backup,"_gather",changed), self.assertRaisesRegex(backup.BackupError,"busy"):
            backup._upload(self.base,{},())
        catalog.forget_gone({"masa"},version)
        self.assertEqual(catalog.erased(),marker)
        with patch.object(backup,"_gather",return_value={}), patch.object(backup,"_head",return_value="head"), \
                patch.object(backup,"_git",return_value="courses/masa/pack.json"), self.assertRaisesRegex(backup.BackupError,"nothing"):
            backup._upload(self.base,{"files":1},())

    def test_a_delete_cut_halfway_ends_at_the_next_start(self):
        real, calls = catalog._discard, []
        def cut(path):
            calls.append(path)
            if len(calls) > 1:
                raise OSError("cut")
            real(path)
        with patch.object(catalog, "_discard", cut):
            self.assertEqual(catalog.change("delete", {"id": "masa", "confirm": "masa"})[0], 200)
        self.assertEqual(catalog.erased(), {"masa": True})
        self.assertEqual(catalog.change("draft", {"id": "masa", "title": "Otra", "lang": "es", "lab": "theory", "notes": "# A\n\nB."})[0], 409)
        catalog.init(None, self.covers)
        self.assertEqual(catalog.erased(), {"masa": False})
        self.assertFalse((self.covers / "masa").exists() or (self.progress / "masa.json").exists())

    def test_nobody_saves_progress_while_it_is_deleted(self):
        path, erase, said = catalog._progress_root()/"masa.json", catalog._erase, []

        def slow(ident):
            erase(ident)
            try:
                server.write_progress(path, {"version": 2}, None, lambda: server.progress_writable(ident))
            except server.CourseGone:
                said.append(ident)
        with patch.object(catalog, "_erase", slow):
            self.assertEqual(catalog.delete_course("masa", "masa")[0], 200)
        self.assertEqual((said, path.exists()), (["masa"], False))

    def test_a_delete_that_cannot_start_leaves_the_course_whole(self):
        with patch.object(catalog, "_discard", side_effect=OSError("read only")):
            with self.assertRaises(OSError):
                catalog.delete_course("masa", "masa")
        self.assertEqual((catalog.erased(), "masa" in catalog.metadata), ({}, True))
        self.assertIn("cuaderno", (self.progress / "masa.json").read_text())

    def test_no_delete_while_its_material_is_read(self):
        with patch.object(catalog, "job", {"state": "working", "id": "masa", "key": "k"}):
            self.assertEqual(catalog.change("delete", {"id": "masa", "confirm": "masa"})[0], 409)
        self.assertTrue((self.courses / "masa").is_dir())


if __name__ == "__main__":
    unittest.main()
