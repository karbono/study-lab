"""Portable data round trips and rejects tampering before the review step."""
from pathlib import Path
import copy
import json
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"core"/"importer"))
import packages
import importer
import library


class Packages(unittest.TestCase):
    def setUp(self):
        self.course = json.loads((next(p for p in (ROOT/"courses/linux-demo",ROOT/"tests/courses/linux-demo") if p.is_dir())/"pack.json").read_text())

    def test_grading_data(self):
        item = self.course["cards"][0]
        item.update(ideas=[["directory","directorio"]],alt=["folder"])
        clean = importer._clean_pack(self.course)
        self.assertEqual(clean["cards"][0]["ideas"],item["ideas"])
        self.assertEqual(clean["cards"][0]["alt"],item["alt"])
        item["ideas"] = ["plain string"]
        with self.assertRaises(ValueError):
            importer._clean_pack(self.course)

    def test_practice_environments(self):
        self.course.update(lab="code", labProviders=["code", "docker"])
        data = packages.export(self.course)
        draft = packages.draft(data, "renamed")
        self.assertEqual(draft["meta"]["labProviders"], ["code", "docker"])
        self.assertEqual(draft["meta"]["labProvider"], "code")
        data["labProviders"].append("theory")
        with self.assertRaises(ValueError):
            packages.draft(data)

    def test_exercise_source_survives_export_and_cannot_dangle(self):
        ref = self.course["chunks"][0]["id"]
        self.course["exercises"][0]["source"] = ref
        data = packages.export(self.course)
        self.assertEqual(packages.draft(data,"another")["exercises"][0]["source"],ref)
        self.course["exercises"][0]["source"] = "missing"
        with self.assertRaises(ValueError):
            importer._clean_pack(self.course)

    def test_roundtrip(self):
        extra = library.prepare(None,dict(id=self.course["id"], notes="Practice directory permissions"))
        library.merge(self.course,extra)
        self.course.update(_latent=lambda: 0, progress={"notes":"private"},warnings=["private"])
        self.course["chunks"][0].update(source="/home/private/subs.vtt",vector=[0.6,0.8])
        self.course["lessons"][0]["module"]="private"
        self.course["exercises"][0]["setup"]="private"
        output=packages.export(self.course)
        self.assertNotIn("private",json.dumps(output))
        self.assertNotIn("vector",json.dumps(output))
        self.assertIn("Practice directory permissions",json.dumps(output))
        draft=packages.draft(json.loads(json.dumps(output)),"another")
        self.assertEqual(draft["status"],"draft")
        self.assertEqual(draft["meta"]["id"],"another")
        self.assertEqual(self.course["chunks"][0]["source"],"/home/private/subs.vtt")
        with tempfile.TemporaryDirectory() as root:
            self.assertFalse(list(Path(root).iterdir()))
            importer.publish(draft,root)
            self.assertEqual(json.loads((Path(root)/"another/pack.json").read_text())["status"],"published")

    def test_reject_unsafe_material(self):
        for text in ("password=demo","/home/student/.env","person@example.org","<script>alert(1)</script>",
                     "https://127.0.0.1/admin","http://localhost:x@docs.example.org/","http://localhost\\@docs.example.org/","https://example.org/a?token=demo","file:///etc/hosts",
                     "https://user@docs.example.org/page","https://docs.example.org/%68ome/student"):
            with self.subTest(text=text):
                self.course["chunks"][0]["text"]=text
                with self.assertRaises(ValueError):
                    packages.export(self.course)

    def test_shape_and_refs(self):
        original=packages.export(self.course)
        for modify in (
            lambda p: p.update(format="other"),
            lambda p: p.update(progress={}),
            lambda p: p.update(title="<img onerror=alert(1)>"),
            lambda p: p.update(title="javascript:confirm(1)"),
            lambda p: p.update(id="../escape"),
            lambda p: p.update(lab="custom"),
            lambda p: p["cards"][0].update(source="missing"),
            lambda p: p["lessons"][0].update(sources=["unknown"]),
            lambda p: p["chunks"].append(p["chunks"][0]),
            lambda p: p["chunks"][0].update(url="javascript:alert(1)"),
            lambda p: p["chunks"][0].update(seconds=-1),
            lambda p: p["exercises"][0].update(setup="run"),
        ):
            data=copy.deepcopy(original)
            modify(data)
            with self.assertRaises(ValueError):
                packages.draft(data)
        with patch.object(packages,"MAX_BYTES",32), self.assertRaises(ValueError):
            packages.draft(original)
        with self.assertRaises(ValueError):
            packages.draft(original,"../escape")


if __name__=="__main__":
    unittest.main()
