"""Regression tests for Encargo 32 (empty uploads with filename)."""
import base64
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]
import catalog


class EmptyUploadTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.prev = (catalog.ROOT, catalog.INBOX, catalog.store, catalog.shelf, catalog.free,
                     dict(catalog.courses), dict(catalog.metadata), dict(catalog.drafts), catalog.job)
        catalog.ROOT = base / "courses"
        catalog.INBOX = base / "inbox"
        catalog.ROOT.mkdir()
        catalog.INBOX.mkdir()
        catalog.courses.clear()
        catalog.metadata.clear()
        catalog.drafts.clear()
        catalog.job = None
        catalog.init(base / "progress/.drafts", base / "progress/.covers", base / "progress/.free")

    def tearDown(self):
        (catalog.ROOT, catalog.INBOX, catalog.store, catalog.shelf, catalog.free,
         courses, metadata, drafts, catalog.job) = self.prev
        catalog.courses.clear()
        catalog.courses.update(courses)
        catalog.metadata.clear()
        catalog.metadata.update(metadata)
        catalog.drafts.clear()
        catalog.drafts.update(drafts)
        self.tmp.cleanup()

    def _draft(self, files, **extra):
        body = dict(id="vacio-test", title="Vacio", lang="es", lab="theory", files=files, **extra)
        return catalog.change("draft", body)

    def _enc(self, data):
        return base64.b64encode(data if isinstance(data, bytes) else data.encode("utf-8")).decode()

    def test_unreadable_pdf_reports_missing_text(self):
        st, res = self._draft([{"name": "broken.pdf", "data": self._enc(b"%PDF-1.4 x")}])
        self.assertEqual(st, 400)
        self.assertEqual(res["error"], "No usable content")

    def test_zero_byte_markdown_reports_filename(self):
        st, res = self._draft([{"name": "vacio.md", "data": self._enc("")}])
        self.assertEqual(st, 400)
        self.assertEqual(res["error"], "Empty file: vacio.md")

    def test_whitespace_only_text_reports_filename(self):
        st, res = self._draft([{"name": "espacios.txt", "data": self._enc("   \n\t  ")}])
        self.assertEqual(st, 400)
        self.assertEqual(res["error"], "Empty file: espacios.txt")

    def test_blank_html_reports_filename(self):
        st, res = self._draft([{"name": "vacio.html", "data": self._enc("<html><body>   </body></html>")}])
        self.assertEqual(st, 400)
        self.assertEqual(res["error"], "Empty file: vacio.html")

    def test_background_job_propagates_empty_filename(self):
        st, res = self._draft([{"name": "nota-vacia.md", "data": self._enc("")}], background=True)
        self.assertEqual(st, 202)
        key = res["job"]["key"]
        for _ in range(50):
            _, info = catalog.change("job", {})
            job = info["job"]
            if job and job["key"] == key and job["state"] != "working":
                self.assertEqual(job["state"], "failed")
                self.assertEqual(job["error"], "Empty file: nota-vacia.md")
                return
            time.sleep(0.05)
        self.fail("background job did not finish")

    def test_mixed_valid_and_empty_file_succeeds(self):
        valid = "# Docker\n\nDocker empaqueta aplicaciones en contenedores ligeros.\n"
        st, res = self._draft([
            {"name": "vacio.md", "data": self._enc("")},
            {"name": "docker.md", "data": self._enc(valid)},
        ])
        self.assertEqual(st, 200, res)
        self.assertTrue(res["draft"]["chunks"])


class OpenModeUpdatesTest(unittest.TestCase):
    def _req(self, port, path, method="GET", headers=None, body=None):
        import json, urllib.error, urllib.request
        r = urllib.request.Request(f"http://127.0.0.1:{port}{path}", data=body, headers=headers or {}, method=method)
        try:
            with urllib.request.urlopen(r, timeout=5) as resp:
                return resp.status, json.load(resp)
        except urllib.error.HTTPError as e:
            return e.code, json.load(e)

    def test_open_mode_advertises_updates_false_and_keeps_403(self):
        import threading
        from unittest.mock import patch
        import server
        with patch.object(server, "API_MODE", "open"):
            srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                st, data = self._req(srv.server_port, "/api/courses")
                self.assertEqual(st, 200)
                self.assertIs(data["updates"], False)
                st_get, _ = self._req(srv.server_port, "/api/update")
                self.assertEqual(st_get, 403)
                st_post, _ = self._req(srv.server_port, "/api/update", method="POST",
                                       headers={"Content-Type": "application/json"}, body=b'{"action":"check"}')
                self.assertEqual(st_post, 403)
            finally:
                srv.shutdown()
                srv.server_close()

    def test_auth_mode_advertises_updates_true(self):
        import threading
        from unittest.mock import patch
        import server
        with patch.object(server, "API_MODE", "auth"), patch.object(server, "TOKEN", "test-secret-token-1234"):
            srv = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=srv.serve_forever, daemon=True).start()
            try:
                st, data = self._req(srv.server_port, "/api/courses", headers={"Authorization": "Bearer test-secret-token-1234"})
                self.assertEqual(st, 200)
                self.assertIs(data["updates"], True)
            finally:
                srv.shutdown()
                srv.server_close()


if __name__ == "__main__":
    unittest.main()
