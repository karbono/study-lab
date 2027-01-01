"""Tests for downloader status, missing-adapter handling, cancel endpoint, and guide/FAQ assets."""
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE / "core"))
sys.path.insert(0, str(BASE / "core" / "importer"))
import downloads
import server


class DownloaderEndpoints(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.progress = self.root / "progress"
        self.adapters = self.root / "adapters"
        self.progress.mkdir()
        self.adapters.mkdir()

    def serve(self):
        http = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        threading.Thread(target=http.serve_forever, daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        return f"http://127.0.0.1:{http.server_port}"

    def _req(self, url, method="GET", data=None):
        body = json.dumps(data).encode() if data is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        req = urllib.request.Request(url, data=body, headers=headers, method=method)
        return urllib.request.urlopen(req, timeout=5)

    def test_info_and_missing_adapter_status(self):
        udemy = self.adapters / "udemy"
        udemy.write_text("#!/bin/sh\nexit 0\n")
        os.chmod(udemy, 0o755)
        with patch.dict(os.environ, {"STUDY_DOWNLOADERS": "udemy,oreilly", "STUDY_DOWNLOADERS_DIR": str(self.adapters)}):
            info = downloads.info()
            self.assertEqual(info["enabled"], ["udemy", "oreilly"])
            by = {p["provider"]: p for p in info["providers"]}
            self.assertTrue(by["udemy"]["enabled"] and by["udemy"]["ready"])
            self.assertTrue(by["oreilly"]["enabled"] and not by["oreilly"]["ready"])
            self.assertFalse(by["youtube"]["enabled"])
            self.assertNotIn("dir", info)

    def test_corrupt_json_and_symlinks_are_safe(self):
        queue = self.progress / ".queue"
        queue.mkdir()
        (queue / ("1" * 24 + ".json")).write_text("[]")
        (queue / ("2" * 24 + ".json")).write_text(json.dumps({"status": []}))
        (queue / ("3" * 24 + ".json")).write_text(json.dumps({"status": "pending", "provider": "udemy"}))
        self.assertEqual(downloads.queue_summary(queue), {"pending": 1, "ready": 0, "failed": 0})
        self.assertIsNone(downloads.read_job(queue, "1" * 24))
        self.assertIsNone(downloads.read_job(queue, "2" * 24))

        # Symlink target inside queue must be rejected by read_job and cancel
        outside = self.root / "secret.json"
        outside.write_text(json.dumps({"status": "pending", "provider": "udemy"}))
        sym_id = "4" * 24
        (queue / (sym_id + ".json")).symlink_to(outside)
        self.assertIsNone(downloads.read_job(queue, sym_id))
        self.assertFalse(downloads.cancel(queue, sym_id))
        self.assertTrue(outside.exists())

        # Symlinked queue dir must be rejected
        sym_queue = self.root / "sym_queue"
        sym_queue.symlink_to(queue)
        self.assertIsNone(downloads.read_job(sym_queue, "3" * 24))
        self.assertFalse(downloads.cancel(sym_queue, "3" * 24))

    def test_concurrent_cancel_prevents_publish_and_recreate(self):
        queue = self.progress / ".queue"
        inbox = self.root / "inbox"
        queue.mkdir()
        inbox.mkdir()
        with patch.dict(os.environ, {"STUDY_DOWNLOADERS": "udemy", "STUDY_DOWNLOADERS_DIR": str(self.adapters)}):
            sub = downloads.submit(queue, "https://www.udemy.com/course/race/")
            job_id = sub["job"]
            adapter = self.adapters / "udemy"
            adapter.write_text(
                "#!/usr/bin/env python3\n"
                "import sys, pathlib\n"
                "out = pathlib.Path(sys.argv[2])\n"
                "(out / 'video.mp4').write_bytes(b'data')\n"
                f"pathlib.Path({str(queue / (job_id + '.cancel'))!r}).write_text('')\n"
                f"pathlib.Path({str(queue / (job_id + '.json'))!r}).unlink(missing_ok=True)\n"
            )
            os.chmod(adapter, 0o755)
            downloads.run(queue, inbox, self.adapters)
            self.assertFalse((inbox / sub["folder"]).exists())
            self.assertFalse((queue / (job_id + ".json")).exists())
            self.assertFalse((queue / (job_id + ".cancel")).exists())

    def test_open_mode_rejects_job_status(self):
        queue = self.progress / ".queue"
        with (
            patch.dict(os.environ, {"STUDY_DOWNLOADERS": "udemy", "STUDY_DOWNLOADERS_DIR": str(self.adapters)}),
            patch.multiple(server, PROGRESS=self.progress, API_MODE="open"),
        ):
            sub = downloads.submit(queue, "https://www.udemy.com/course/open/")
            base = self.serve()
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._req(base + f"/api/import/jobs/{sub['job']}")
            self.assertEqual(ctx.exception.code, 403)

    def test_external_queue_accepts_only_supported_enabled_providers(self):
        bridge = self.root / "receive.py"
        with (
            patch.dict(os.environ, {"STUDY_DOWNLOADERS": "udemy,oreilly,youtube", "STUDY_DOWNLOADERS_DIR": str(self.adapters)}),
            patch.object(downloads, "RECEIVER", bridge),
            patch.multiple(server, PROGRESS=self.progress, API_MODE="auth"),
            patch.object(server.Handler, "authorized", return_value=True),
        ):
            self.assertEqual(downloads.queued_providers(), [])
            bridge.touch()
            base = self.serve()
            with self._req(base + "/api/downloaders") as r:
                self.assertEqual({x["provider"] for x in json.load(r)["providers"] if x["ready"]}, {"udemy", "oreilly"})
            for link in ("www.udemy.com/course/demo/", "learning.oreilly.com/library/view/demo/123456/"):
                with self._req(base + "/api/import/download", "POST", {"url":"https://" + link}) as r:
                    self.assertEqual(r.status, 202)
                    job = json.load(r)["job"]
                with self._req(base + "/api/import/jobs/" + job) as r:
                    self.assertTrue(json.load(r)["adapterReady"])
            with patch.dict(os.environ, {"STUDY_DOWNLOADERS": "oreilly"}):
                self.assertEqual(downloads.queued_providers(), ["oreilly"])

    def test_api_downloaders_missing_409_and_cancel(self):
        with (
            patch.dict(os.environ, {"STUDY_DOWNLOADERS": "udemy,oreilly", "STUDY_DOWNLOADERS_DIR": str(self.adapters)}),
            patch.multiple(server, PROGRESS=self.progress, API_MODE="auth"),
            patch.object(server.Handler, "authorized", return_value=True),
        ):
            base = self.serve()
            with self._req(base + "/api/downloaders") as r:
                data = json.loads(r.read())
                self.assertEqual(data["enabled"], ["udemy", "oreilly"])
                self.assertEqual(data["queue"]["pending"], 0)

            # Submitting without an installed adapter must fail with 409 missing_adapter
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                self._req(base + "/api/import/download", "POST", {"url": "https://www.udemy.com/course/demo/"})
            self.assertEqual(ctx.exception.code, 409)
            err = json.loads(ctx.exception.read())
            self.assertEqual(err["error"], "missing_adapter")
            self.assertEqual(err["provider"], "udemy")

            # Existing pending job reports adapterReady=False and can be cancelled
            submitted = downloads.submit(self.progress / ".queue", "https://www.udemy.com/course/demo/")
            job_id = submitted["job"]
            with self._req(base + f"/api/import/jobs/{job_id}") as r:
                j = json.loads(r.read())
                self.assertEqual(j["status"], "pending")
                self.assertEqual(j["provider"], "udemy")
                self.assertFalse(j["adapterReady"])

            with self._req(base + f"/api/import/jobs/{job_id}/cancel", "POST", {}) as r:
                self.assertEqual(r.status, 200)
                self.assertTrue(json.loads(r.read())["cancelled"])

            with self.assertRaises(urllib.error.HTTPError) as ctx2:
                self._req(base + f"/api/import/jobs/{job_id}")
            self.assertEqual(ctx2.exception.code, 404)

    def test_guide_and_faq_served_over_http(self):
        with patch.multiple(server, PROGRESS=self.progress, API_MODE="open"):
            base = self.serve()
            with self._req(base + "/portable/guide.js") as r:
                self.assertEqual(r.status, 200)
                text = r.read().decode()
                self.assertIn("StudyGuide", text)
                self.assertIn("STUDY_DOWNLOADERS_DIR", text)
                self.assertIn("@studylabnewsbot", text)
                self.assertIn("Proxmox", text)
            with self._req(base + "/portable/index.html") as r:
                self.assertIn("guide.js", r.read().decode())


if __name__ == "__main__":
    unittest.main()
