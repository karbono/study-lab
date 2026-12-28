"""The progress file: a damaged one is kept, and a full disk leaves no halves."""
import os
import errno
from io import BytesIO
from email.message import Message
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import server


class Progress(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name)/"redes.json"

    def names(self):
        return sorted(p.name.split("-")[0] for p in self.path.parent.iterdir())

    def test_damaged_progress_is_set_aside(self):
        self.path.write_text('{"version":2,\n<<<<<<< HEAD\n"notes":"three months"')
        state,known = server.read_progress(self.path)
        self.assertIsNone(state)
        with self.assertLogs(level="WARNING"):
            self.assertTrue(server.write_progress(self.path,{"version":2},known)[0])
        self.assertEqual(self.names(),["redes.json","redes.json.damaged","redes.json.lock"])
        self.assertIn("three months",next(self.path.parent.glob("*.damaged-*")).read_text())
        self.assertTrue(server.write_progress(self.path,{"version":2,"stats":{}},server.read_progress(self.path)[1])[0])
        self.assertEqual(len(self.names()),3)

    def test_full_disk_returns_a_response_instead_of_dropping_the_connection(self):
        body = b'{"state":{}}'
        request = Mock(path="/api/progress", course="test", native=False, progress=self.path,
                       headers=Message(), rfile=BytesIO(body))
        request.headers["Content-Type"] = "application/json"
        request.headers["Content-Length"] = str(len(body))
        with patch.object(server,"progress_writable",return_value=True), patch.object(
                server,"write_progress",side_effect=OSError(errno.ENOSPC,"private path")):
            server.Handler.do_POST(request)
        request.send_json.assert_called_once_with({"error":"storage full"},507)

    def test_a_full_disk_leaves_the_old_one_and_no_halves(self):
        server.write_progress(self.path,{"version":2,"notes":"mine"},None)
        with patch.object(server.os,"replace",side_effect=OSError(28,"No space left on device")),self.assertRaises(OSError):
            server.write_progress(self.path,{"version":2},server.read_progress(self.path)[1])
        self.assertEqual(self.names(),["redes.json","redes.json.lock"])
        self.assertEqual(server.read_progress(self.path)[0]["notes"],"mine")


if __name__=="__main__":
    unittest.main()
