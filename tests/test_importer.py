import json
import os
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]
os.environ.pop("STUDY_EMBED_MODEL", None)

import importer  # noqa: E402
if (Path(__file__).resolve().parents[1]/"core/ai/rhcsa.py").is_file():
    import rhcsa  # noqa: E402,F401  (must stay importable from core/ai)


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.inbox = base / "inbox"
        self.courses = base / "courses"
        (self.inbox / "linux basics" / "01 intro").mkdir(parents=True)
        (self.inbox / "linux basics" / "01 intro" / "files.md").write_text(
            "# Files\n\nUse `ls -l` to list files and chmod to change permissions.\n", encoding="utf-8")
        (self.inbox / ".hidden").mkdir()
        (self.inbox / "notes.txt").write_text("x")
        outside = base / "outside"
        outside.mkdir()
        (outside / "a.md").write_text("outside content")
        os.symlink(outside, self.inbox / "linked")

    def tearDown(self):
        self.tmp.cleanup()

    def body(self, **kw):
        return dict(dict(folder="linux basics", id="linux", title="Linux", lang="en",
                         lab="theory", ai=False, transcribe=False), **kw)

    def test_inbox_lists_only_real_dirs(self):
        self.assertEqual(importer.inbox(self.inbox), ["linux basics"])

    def test_draft_and_publish(self):
        pack = importer.draft(self.inbox, self.body())
        self.assertEqual(pack["id"], "linux")
        self.assertEqual(pack["meta"]["id"], "linux")
        self.assertEqual(pack["meta"]["labProvider"], "theory")
        self.assertTrue(pack["chunks"])
        self.assertFalse(self.courses.exists())
        importer.publish(pack, self.courses)
        out = self.courses / "linux"
        self.assertEqual(json.loads((out / "course-meta.json").read_text())["title"], "Linux")
        self.assertEqual(json.loads((out / "pack.json").read_text())["status"], "published")
        for key in importer.DATA:
            self.assertTrue((out / "data" / (key + ".json")).is_file())
        self.assertEqual([p.name for p in self.courses.iterdir() if p.name.startswith(".publish-")], [])

    def test_publish_never_overwrites(self):
        pack = importer.draft(self.inbox, self.body())
        (self.courses / "linux").mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            importer.publish(pack, self.courses)
        self.assertEqual(list((self.courses / "linux").iterdir()), [])

    def test_rejects_bad_bodies(self):
        bad = [self.body(folder="../outside"), self.body(folder="linked"), self.body(folder=".hidden"),
               self.body(folder="notes.txt"), self.body(id="../x"), self.body(id="Bad"),
               self.body(lang="fr"), self.body(lab="a/b"), self.body(ai="yes"),
               self.body(title="password=hunter22"), dict(self.body(), extra=1), "nope"]
        for body in bad:
            with self.subTest(body=body), self.assertRaises(ValueError):
                importer.draft(self.inbox, body)

    def test_publish_rejects_secrets_and_tampering(self):
        pack = importer.draft(self.inbox, self.body())
        cases = []
        leak = json.loads(json.dumps(pack))
        leak["chunks"][0]["text"] += " api_key=abcdef123456"
        cases.append(leak)
        traversal = json.loads(json.dumps(pack))
        traversal["id"] = "../evil"
        cases.append(traversal)
        orphan = json.loads(json.dumps(pack))
        orphan["cards"].append({"question": "q", "answer": "a", "source": "missing"})
        cases.append(orphan)
        mismatch = json.loads(json.dumps(pack))
        mismatch["meta"]["id"] = "other"
        cases.append(mismatch)
        for case in cases:
            with self.subTest(), self.assertRaises(ValueError):
                importer.publish(case, self.courses)
        self.assertFalse((self.courses / "linux").exists())
        self.assertFalse((self.courses / "evil").exists())
        self.assertFalse((self.courses.parent / "evil").exists())

    def test_concurrent_publish(self):
        from concurrent.futures import ThreadPoolExecutor
        pack = importer.draft(self.inbox, self.body())
        def attempt(_):
            try:
                importer.publish(pack, self.courses)
                return True
            except FileExistsError:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(attempt, range(2)), [True, False])
        self.assertTrue((self.courses/"linux"/"pack.json").is_file())

    def test_private_vectors(self):
        from unittest.mock import patch
        pack = importer.draft(self.inbox, self.body())
        with patch.dict(os.environ, STUDY_EMBED_MODEL="demo"):
            pack["embedding_model"] = "demo"
            for c in pack["chunks"]:
                c["vector"] = [3., 4.]
            importer.publish(pack, self.courses)
        root = self.courses / "linux"
        self.assertEqual(json.loads((root/"pack.json").read_text())["chunks"][0]["vector"], [0.6, 0.8])
        self.assertNotIn("vector", json.loads((root/"data/chunks.json").read_text())[0])

    def test_secret_in_manifest_excluded_before_preview(self):
        (self.inbox/"linux basics"/"course.json").write_text(json.dumps({"objectives":["api_key=example"]}))
        with self.assertRaises(ValueError):
            importer.draft(self.inbox, self.body())

    def test_extra_keys_are_dropped(self):
        pack = importer.draft(self.inbox, self.body())
        pack["evil"] = "x"
        pack["chunks"][0]["vector"] = [1.0]
        importer.publish(pack, self.courses)
        saved = json.loads((self.courses / "linux" / "pack.json").read_text())
        self.assertNotIn("evil", saved)
        self.assertNotIn("vector", saved["chunks"][0])




class MobileLibrary(unittest.TestCase):
    def test_epub(self):
        import io, zipfile, base64, library
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("text/01.xhtml","<p>Deploy a cloud resource</p>")
        pack = library.prepare(None, dict(id="cloud", files=[dict(name="book.epub",
            data=base64.b64encode(stream.getvalue()).decode())]))
        self.assertIn("cloud resource",pack["chunks"][0]["text"])

    def test_connector_contract(self):
        import downloads
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, STUDY_DOWNLOADERS="udemy"):
            base = Path(d)
            queue, inbox = base/"queue", base/"inbox"
            for bad in ("http://udemy.com/course","https://udemy.com.other.org/course",
                        "https://udemy.com@x.org/course","https://udemy.com/a?token=test"):
                with self.assertRaises(ValueError):
                    downloads.submit(queue,bad)
            result=downloads.submit(queue,"https://www.udemy.com/course/demo")
            (base/"udemy").write_text("adapter")
            def adapter(argv,**opts):
                self.assertEqual(argv[1],"https://www.udemy.com/course/demo")
                (Path(argv[2])/"lesson.md").write_text("Cloud and containers")
            with patch.object(downloads.subprocess,"run",side_effect=adapter):
                downloads.run(queue,inbox,base)
            self.assertTrue((inbox/result["folder"]/"lesson.md").is_file())
            self.assertNotIn("url",json.loads((queue/(result["job"]+".json")).read_text()))

    def test_bad_batch_does_not_hide_other_courses(self):
        import library
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)/"cloud"
            (folder/".materials").mkdir(parents=True)
            (folder/".materials"/"batch-1.json").write_text("{")
            with self.assertLogs(level="WARNING"):
                self.assertEqual(list(library.batches(folder)),[])


if __name__ == "__main__":
    unittest.main()
