import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "core" / "importer"))
import udemy_local as local


COURSE = "https://www.udemy.com/course/example/"
FILE = "https://mp4-c.udemycdn.com/lesson.mp4?signature=temporary"


def response(status=200, data=b"video", **headers):
    reply = MagicMock(status=status)
    reply.read = io.BytesIO(data).read
    reply.getheader = headers.get
    return reply


class LocalUdemy(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.out = self.folder / "result"
        self.out.mkdir()
        self.export = self.folder / "udemy-export.json"
        self.asset = {"asset_type":"Video", "download_urls":{"Video":[
            {"file":"https://mp4-c.udemycdn.com/low.mp4", "label":"480p"},
            {"file":FILE, "label":"1080p"}]}}
        self.item = {"asset":self.asset}
        self.save()
        mock = patch.object(local.pages, "_Pinned")
        self.connect = mock.start()
        self.addCleanup(mock.stop)
        self.conn = self.connect.return_value

    def save(self):
        course = {"info":{"url":"/course/example/"}, "items":[self.item]}
        self.export.write_text(json.dumps({"courses":[course]}))

    def test_select_download_and_attachment(self):
        self.item["supplementary_assets"] = [{"filename":"../../notes.pdf",
              "download_urls":{"File":[{"file":"https://files.udemycdn.com/file"}]}}]
        self.save()
        self.assertTrue(local.available(self.folder))
        self.conn.getresponse.side_effect = [response(302, Location="/actual.mp4"), response(), response(data=b"pdf")]
        local.download(COURSE, self.out, self.folder)
        self.assertEqual(self.conn.request.call_args_list[0].args, ("GET", "/lesson.mp4?signature=temporary"))
        self.assertEqual((self.out/"0001-00.mp4").read_bytes(), b"video")
        self.assertEqual((self.out/"0001-01.pdf").read_bytes(), b"pdf")

    def test_no_drm_streams_or_foreign_courses(self):
        for url in (COURSE+"other", COURSE.replace("udemy.com", "udemy.com.example"),
                    COURSE.replace("example", "other"), COURSE+"?token=x"):
            with self.assertRaises(ValueError):
                local.download(url, self.out, self.folder)
        for asset in (dict(self.asset, media_license_token="protected"), {"media_sources":[{"src":FILE}]},
                      dict(self.asset, is_downloadable=False)):
            self.item["asset"] = asset
            self.save()
            self.assertFalse(local.available(self.folder))
            with self.assertRaises(ValueError):
                local.download(COURSE, self.out, self.folder)
        self.connect.assert_not_called()

    def test_invalid_export_and_symlink(self):
        self.export.rename(self.folder/"hidden")
        self.export.symlink_to(self.folder/"hidden")
        (self.folder/"bad.json").write_text("bad")
        self.assertFalse(local.available(self.folder))

    def test_redirect_validation_and_size(self):
        for target in ("https://localhost/", "https://x.udemycdn.com.evil.test/", "http://x.udemycdn.com/",
                       "https://a@x.udemycdn.com/", "//127.0.0.1/test", "https://x.udemycdn.com:8000/path"):
            self.connect.reset_mock()
            self.conn.getresponse.return_value = response(302, Location=target)
            with self.assertRaises(ValueError):
                local.download(COURSE, self.out, self.folder)
            self.connect.assert_called_once()
        for reply in (response(403), response(**{"Content-Length":str(2**40)}),
                      response(**{"Content-Type":"text/html"})):
            self.conn.getresponse.return_value = reply
            with self.assertRaises(ValueError):
                local.download(COURSE, self.out, self.folder)
        self.assertEqual(list(self.out.iterdir()), [])

    def test_browser_interrupt_and_cancel(self):
        import downloads
        queue = self.folder/"queue"
        queue.mkdir()
        file = queue/("a"*24+".json")
        file.write_text(json.dumps(dict(browser=True,status="pending")))
        downloads.interrupted(queue)
        self.assertEqual(json.loads(file.read_text())["status"],"failed")
        self.assertFalse(local.valid_course(COURSE.rstrip("/")+"learn/lecture/123"))
        self.assertTrue(local.valid_course(COURSE+"learn/lecture/123"))
        self.conn.getresponse.return_value = response()
        with self.assertRaises(ValueError):
            local.transfer([self.item],self.out,MagicMock(side_effect=[True,True,False]))
        self.assertEqual(next(self.out.iterdir()).stat().st_size,0)
