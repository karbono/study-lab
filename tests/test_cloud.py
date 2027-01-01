"""Tests for portable ZIP backup and WebDAV sync (core/cloud.py)."""
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
import base64
import json
import os
import sys
import tempfile
import time
import threading
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core/ai"), str(ROOT / "core/importer")]
import catalog
import cloud

PICTURE = "progress/.covers/linux/main-0123456789abcdef.webp"


class FakeWebDAV:
    def __init__(self, user="u", password="secret"):
        self.user = user
        self.password = password
        self.files = {}
        self.collections = set()
        self.auth_header = "Basic " + base64.b64encode(f"{user}:{password}".encode()).decode("ascii")
        self.redirect_to = None
        parent = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, fmt, *args):
                pass

            def _check_auth(self):
                if self.headers.get("Authorization") != parent.auth_header:
                    self.send_response(401)
                    self.end_headers()
                    return False
                return True

            def do_PROPFIND(self):
                if parent.redirect_to:
                    self.send_response(302)
                    self.send_header("Location", parent.redirect_to)
                    self.end_headers()
                    return
                if not self._check_auth():
                    return
                if self.path in parent.collections:
                    self.send_response(207)
                    self.end_headers()
                else:
                    self.send_response(404)
                    self.end_headers()

            def do_MKCOL(self):
                if not self._check_auth():
                    return
                parent.collections.add(self.path)
                self.send_response(201)
                self.end_headers()

            def do_PUT(self):
                if not self._check_auth():
                    return
                length = int(self.headers.get("Content-Length") or 0)
                parent.files[self.path] = self.rfile.read(length)
                self.send_response(201)
                self.end_headers()

            def do_GET(self):
                if not self._check_auth():
                    return
                if self.path not in parent.files:
                    self.send_response(404)
                    self.end_headers()
                    return
                data = parent.files[self.path]
                self.send_response(200)
                self.send_header("Content-Type", "application/zip")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.server = HTTPServer(("127.0.0.1", 0), Handler)
        self.port = self.server.server_address[1]
        self.url = f"http://127.0.0.1:{self.port}/dav/study/"
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)

    def start(self):
        self.thread.start()

    def stop(self):
        self.server.shutdown()
        self.server.server_close()


class CloudTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.dav = FakeWebDAV()
        self.dav.start()
        self.addCleanup(self.dav.stop)

    def _house(self, name, full=True):
        at = self.base / name
        places = (at / "courses", at / "progress", at / "progress/.covers")
        for p in places:
            p.mkdir(parents=True)
        if full:
            (at / "courses/linux/data").mkdir(parents=True)
            (at / "courses/linux/pack.json").write_text('{"a":1}')
            (at / "courses/linux/data/x.json").write_text("[]")
            (at / "courses/linux/.publish.lock").touch()
            (at / "courses/linux/link.json").symlink_to("/etc/passwd")
            (at / "courses/linux/.materials").mkdir()
            (at / "courses/linux/.materials/batch-1-0a.json").write_text('{"more":1}')
            (at / "courses/linux/.materials/revision-2-0b.json").write_text('{"read":1}')
            (at / "courses/linux/.materials/other.json").write_text("SECRET")
            (at / "progress/linux.json").write_text('{"notes":"mine"}')
            (at / "progress/.covers/linux").mkdir()
            (at / PICTURE).write_bytes(b"\x00\xff")
            (at / "progress/.covers/linux/cover.json").write_text('{"focus":"50% 20%"}')
            (at / "progress/.covers/linux/tmpabc").write_text("SECRET")
            (at / "progress/.access-key").write_text("SECRET")
        return at / "progress/.backup", places

    def test_private_synced_folder_atomic_refresh(self):
        at,places = self._house("sync")
        folder = places[1]/".backup"
        dest = self.base/"private"
        dest.mkdir()
        target = dest/"study-lab.zip"
        with patch.dict(os.environ,STUDY_SYNC_DIR=str(dest)):
            state = cloud.act(folder,places,{"action":"sync-folder","on":True},None)
            self.assertTrue(state["sync"]["on"])
            self.assertFalse(state["connected"])
            with zipfile.ZipFile(target) as z:
                self.assertIn("courses/linux/.materials/revision-2-0b.json",z.namelist())
                self.assertNotIn("progress/.access-key",z.namelist())
            original = target.read_bytes()
            with patch.object(cloud,"MAX_MEMBER_BYTES",1),self.assertRaises(cloud.CloudError):
                cloud.sync_folder(folder,places,automatic=True)
            self.assertEqual(target.read_bytes(),original)
            # Nothing new: the same bytes stay, and the cloud has nothing to upload.
            with patch.object(cloud.time,"time",return_value=time.time()+5):
                cloud.sync_folder(folder,places,automatic=True)
            self.assertEqual(target.read_bytes(),original)
            # Half a copy of a killed process goes. A recent one may be in use.
            for name,age in ((".study-lab-copy-old",7200),(".study-lab-copy-new",0),(".study-notes",7200)):
                (dest/name).write_bytes(b"half")
                os.utime(dest/name,(time.time()-age,)*2)
            (places[1]/"linux.json").write_text('{"notes":"changed"}')
            cloud.sync_folder(folder,places,automatic=True)
            self.assertEqual(sorted(p.name for p in dest.glob(".study-*")),[".study-lab-copy-new",".study-notes"])
            with zipfile.ZipFile(target) as z:
                self.assertIn(b"changed",z.read("progress/linux.json"))
            target.write_bytes(b"copy from another device")
            with self.assertRaisesRegex(cloud.CloudError,"occupied"):
                cloud.sync_folder(folder,places,automatic=True)
            self.assertEqual(target.read_bytes(),b"copy from another device")
            cloud.sync_folder(folder,places,False)
            self.assertFalse(cloud.status(folder)["sync"]["on"])
            with self.assertRaisesRegex(cloud.CloudError,"occupied"):
                cloud.sync_folder(self.base/"other",places)
        with patch.dict(os.environ,STUDY_SYNC_DIR=str(places[0])):
            with self.assertRaisesRegex(cloud.CloudError,"invalid"):
                cloud.sync_folder(folder,places)

    def test_synced_folder_without_hard_links(self):
        at,places = self._house("nolinks")
        dest = self.base/"mount"
        dest.mkdir()
        with patch.dict(os.environ,STUDY_SYNC_DIR=str(dest)),patch.object(cloud.os,"link",side_effect=PermissionError):
            cloud.sync_folder(places[1]/".backup",places,True)
            self.assertTrue(zipfile.is_zipfile(dest/"study-lab.zip"))
            with self.assertRaises(FileExistsError):
                cloud._place_first(dest/"study-lab.zip",dest/"study-lab.zip")
            self.assertTrue(zipfile.is_zipfile(dest/"study-lab.zip"))
            with patch.object(cloud.shutil,"copyfileobj",side_effect=OSError),self.assertRaises(OSError):
                cloud._place_first(dest/"study-lab.zip",dest/"other.zip")
            self.assertFalse((dest/"other.zip").exists())

    def test_url_validation(self):
        self.assertEqual(
            cloud.parse_url("https://cloud.example.com/remote.php/dav/files/u/StudyLab"),
            "https://cloud.example.com/remote.php/dav/files/u/StudyLab/",
        )
        self.assertEqual(
            cloud.parse_url("http://127.0.0.1:8080/dav/study"),
            "http://127.0.0.1:8080/dav/study/",
        )
        for bad in (
            "http://cloud.example.com/dav/",
            "https://u:p@cloud.example.com/dav/",
            "ftp://cloud.example.com/dav/",
            "https://cloud.example.com/dav/../etc",
            "https://cloud.example.com/dav/?a=1",
            "",
        ):
            with self.assertRaises(cloud.CloudError):
                cloud.parse_url(bad)

    def test_build_and_restore_archive_filters_secrets_and_zipslip(self):
        _, src_places = self._house("src")
        archive_path, count, skipped = cloud.build_archive(src_places)
        self.addCleanup(lambda: archive_path.unlink(missing_ok=True))
        self.assertEqual((count, skipped), (7, []))
        with zipfile.ZipFile(archive_path, "r") as zf:
            names = sorted(zf.namelist())
            self.assertEqual(
                names,
                [
                    "README.md",
                    "courses/linux/.materials/batch-1-0a.json",
                    "courses/linux/.materials/revision-2-0b.json",
                    "courses/linux/data/x.json",
                    "courses/linux/pack.json",
                    "covers/linux/cover.json",
                    "covers/linux/main-0123456789abcdef.webp",
                    "progress/linux.json",
                    "study-lab.json",
                ],
            )
            for name in names:
                if name.endswith(".json") or name.endswith(".md"):
                    self.assertNotIn("SECRET", zf.read(name).decode("utf-8", errors="ignore"))

        # Inject a zip-slip entry and an unauthorized file
        evil = self.base / "evil.zip"
        with zipfile.ZipFile(archive_path, "r") as src, zipfile.ZipFile(evil, "w") as dst:
            for item in src.infolist():
                dst.writestr(item, src.read(item.filename))
            dst.writestr("courses/linux/../../escape.txt", "BAD")
            dst.writestr("progress/.access-key", "BAD")
            info = zipfile.ZipInfo("courses/linux/sym")
            info.external_attr = 0o120777 << 16
            dst.writestr(info, "/etc/passwd")

        _, dst_places = self._house("dst", full=False)
        welcomed = []
        brought, kept = cloud.restore_archive(evil, dst_places, welcomed.append)
        self.assertEqual((brought, kept, welcomed), (["linux"], [], ["linux"]))
        self.assertTrue((dst_places[0] / "linux/pack.json").is_file())
        self.assertTrue((dst_places[0] / "linux/.materials/batch-1-0a.json").is_file())
        self.assertTrue((dst_places[1] / "linux.json").is_file())
        self.assertTrue((dst_places[2] / "linux/cover.json").is_file())
        self.assertFalse((dst_places[0].parent / "escape.txt").exists())
        self.assertFalse((dst_places[1] / ".access-key").exists())
        self.assertFalse((dst_places[0] / "linux/sym").exists())

        # Restoring again keeps existing course and does not overwrite progress
        (dst_places[1] / "linux.json").write_text('{"notes":"updated"}')
        brought2, kept2 = cloud.restore_archive(archive_path, dst_places, welcomed.append)
        self.assertEqual((brought2, kept2), ([], ["linux"]))
        self.assertEqual(json.loads((dst_places[1] / "linux.json").read_text())["notes"], "updated")

    def test_webdav_connect_save_restore_toggle_forget(self):
        old_folder, old_places = self._house("old")
        st = cloud.act(old_folder, old_places, {
            "action": "connect",
            "url": self.dav.url,
            "user": "u",
            "password": "secret",
        }, None)
        self.assertTrue(st["connected"])
        self.assertTrue(st["hasPassword"])
        self.assertNotIn("password", st)
        self.assertNotIn("secret", json.dumps(st))

        saved = cloud.act(old_folder, old_places, {"action": "save"}, None)
        self.assertFalse(saved["on"])
        self.assertEqual(saved["error"], "")
        self.assertEqual(saved["files"], 7)
        self.assertIn("/dav/study/" + cloud.ARCHIVE_NAME, self.dav.files)

        # Toggle off and back on without resending password
        paused = cloud.act(old_folder, old_places, {"action": "toggle", "on": False}, None)
        self.assertFalse(paused["on"])

        # Restore into a fresh installation
        new_folder, new_places = self._house("new", full=False)
        cloud.act(new_folder, new_places, {
            "action": "connect",
            "url": self.dav.url,
            "user": "u",
            "password": "secret",
        }, None)
        restored = cloud.act(new_folder, new_places, {"action": "restore"}, None)
        self.assertEqual(restored["brought"], ["linux"])
        self.assertTrue((new_places[0] / "linux/pack.json").is_file())
        self.assertTrue((new_places[1] / "linux.json").is_file())

        # Forget removes config
        gone = cloud.act(new_folder, new_places, {"action": "forget"}, None)
        self.assertFalse(gone["connected"])

    def test_webdav_rejects_bad_password_and_redirect(self):
        folder, places = self._house("auth")
        with self.assertRaisesRegex(cloud.CloudError, "login"):
            cloud.connect(folder, self.dav.url, "u", "wrong")

        self.dav.redirect_to = "https://evil.example/steal"
        with self.assertRaisesRegex(cloud.CloudError, "url"):
            cloud.connect(folder, self.dav.url, "u", "secret")


if __name__ == "__main__":
    unittest.main()
