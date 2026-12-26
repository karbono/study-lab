"""Validation tests for Part D example courses: kubernetes-{es,en} and automation-{es,en}."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core/ai"), str(ROOT / "core/importer")]

import catalog  # noqa: E402
import engine  # noqa: E402
import importer  # noqa: E402
import labs  # noqa: E402
import platforms  # noqa: E402
import synthesis  # noqa: E402

TOFU_COMMAND = re.compile(r"^(?:state list|state show [A-Za-z0-9_.\[\]\"-]+|output [A-Za-z0-9_-]+|version)$")
TOFU_DIR = re.compile(r"^automation/[a-z0-9_-]+(?:/[a-z0-9_-]+)*$")


def split_chapters(markdown: str) -> list[tuple[str, str]]:
    """Fence-aware split by level-1 headings, matching engine.py markdown handling."""
    chapters: list[tuple[str, str]] = []
    title = ""
    buf: list[str] = []
    fence = ""
    for line in markdown.splitlines():
        if line.startswith(("```", "~~~")):
            fence = "" if fence and line.startswith(fence) else (fence or line[:3])
        if not fence and line.startswith("# "):
            if title:
                chapters.append((title, "\n".join(buf)))
            title = line[2:].strip()
            buf = []
        else:
            buf.append(line)
    if title:
        chapters.append((title, "\n".join(buf)))
    return chapters


class PartDExamplesTests(unittest.TestCase):
    def _load(self, folder: str):
        base = ROOT / "examples" / folder
        raw_course = (base / "course.json").read_text(encoding="utf-8")
        course = json.loads(raw_course)
        md_file = next((base / "notes").glob("*.md"))
        raw_md = md_file.read_text(encoding="utf-8")
        return base, raw_course, course, raw_md

    def _check_structure(self, folder: str, expected_lang: str, expected_lab: str):
        _, raw_course, course, raw_md = self._load(folder)
        self.assertEqual(course["lang"], expected_lang)
        self.assertEqual(course["lab"], expected_lab)
        self.assertIsNone(engine.SECRET.search(raw_course), f"SECRET hit in {folder}/course.json")
        self.assertIsNone(engine.SECRET.search(raw_md), f"SECRET hit in {folder}/notes")

        objectives = course["objectives"]
        chapters = split_chapters(raw_md)
        self.assertEqual(len(objectives), 9)
        self.assertEqual([t for t, _ in chapters], objectives)
        for title, body in chapters:
            words = len(re.findall(r"\S+", body))
            self.assertTrue(350 <= words <= 700, f"{folder} / {title}: {words} words")
            self.assertIn("```", body, f"{folder} / {title}: missing fenced code example")

        lab_rows = course["labs"]
        self.assertEqual(len(lab_rows), 9)
        self.assertEqual(sum(1 for x in lab_rows if x["kind"] == "incident"), 2)
        self.assertEqual(sum(1 for x in lab_rows if x["kind"] == "project"), 1)
        self.assertEqual({x["level"] for x in lab_rows}, {1, 2, 3})
        self.assertEqual([x["unit"] for x in lab_rows], objectives)
        return course

    def _parity(self, es_course: dict, en_course: dict):
        self.assertEqual(len(es_course["objectives"]), len(en_course["objectives"]))
        es_shape = [
            (
                x["id"],
                x["kind"],
                x["level"],
                x["minutes"],
                [s["type"] for s in x.get("setup", [])],
                [(c["id"], c["type"], c.get("on", "")) for c in x["checks"]],
            )
            for x in es_course["labs"]
        ]
        en_shape = [
            (
                x["id"],
                x["kind"],
                x["level"],
                x["minutes"],
                [s["type"] for s in x.get("setup", [])],
                [(c["id"], c["type"], c.get("on", "")) for c in x["checks"]],
            )
            for x in en_course["labs"]
        ]
        self.assertEqual(es_shape, en_shape)

    def test_kubernetes_examples_valid_and_publishable(self):
        es = self._check_structure("kubernetes-es", "es", "kubernetes")
        en = self._check_structure("kubernetes-en", "en", "kubernetes")
        self._parity(es, en)

        for folder, course in (("kubernetes-es", es), ("kubernetes-en", en)):
            for row in course["labs"]:
                validated = labs.validate(dict(row, unit=synthesis._slug(row["unit"])))
                self.assertTrue(validated["checks"])
            pack = importer.draft(ROOT / "examples", {"folder": folder, "id": folder})
            units, synthesized_labs = synthesis.synthesize(pack["synthesis"], course["lang"])
            self.assertEqual([u["title"] for u in units], course["objectives"])
            self.assertEqual(synthesis.blockers(units), [], f"Unexpected blockers in {folder}")
            self.assertGreaterEqual(len([x for x in synthesized_labs if x["origin"] != "source"]), 9)

        with tempfile.TemporaryDirectory() as tmp:
            orig = (catalog.ROOT, catalog.courses.copy(), catalog.metadata.copy(), catalog.shelf)
            try:
                catalog.ROOT = Path(tmp) / "courses"
                catalog.ROOT.mkdir()
                catalog.shelf = None
                catalog.courses.clear()
                catalog.metadata.clear()
                st, res = catalog.change("example", {"folder": "kubernetes-es"})
                self.assertEqual(st, 201, res)
                st2, res2 = catalog.change("example", {"folder": "kubernetes-en"})
                self.assertEqual(st2, 201, res2)
            finally:
                catalog.ROOT, old_c, old_m, catalog.shelf = orig
                catalog.courses.clear()
                catalog.courses.update(old_c)
                catalog.metadata.clear()
                catalog.metadata.update(old_m)

    def test_automation_examples_valid_and_tofu_contract(self):
        es = self._check_structure("automation-es", "es", "ssh")
        en = self._check_structure("automation-en", "en", "ssh")
        self._parity(es, en)

        has_tofu = "tofu" in platforms.PLATFORMS
        for folder, course in (("automation-es", es), ("automation-en", en)):
            for row in course["labs"]:
                if has_tofu:
                    labs.validate(dict(row, unit=synthesis._slug(row["unit"])))
                    continue
                regular_checks = []
                for chk in row["checks"]:
                    if chk.get("type") == "look" and chk.get("on") == "tofu":
                        self.assertEqual(
                            set(chk) - {"id", "type", "label", "hint", "on", "dir", "command", "text", "absent", "line"},
                            set(),
                        )
                        self.assertRegex(chk["dir"], TOFU_DIR)
                        self.assertRegex(chk["command"], TOFU_COMMAND)
                        wants = [k for k in ("text", "absent", "line") if k in chk]
                        self.assertEqual(len(wants), 1)
                    else:
                        regular_checks.append(chk)
                labs.validate(dict(row, unit=synthesis._slug(row["unit"]), checks=regular_checks))

            # Verify markdown synthesizes cleanly against all 9 objectives with zero blockers.
            with tempfile.TemporaryDirectory() as tmp:
                stage = Path(tmp) / folder
                (stage / "notes").mkdir(parents=True)
                notes_src = ROOT / "examples" / folder / "notes" / "automation.md"
                (stage / "notes" / "automation.md").write_text(notes_src.read_text(encoding="utf-8"), encoding="utf-8")
                no_tofu_labs = []
                for row in course["labs"]:
                    if has_tofu:
                        no_tofu_labs.append(row)
                    else:
                        cleaned = [c for c in row["checks"] if not (c.get("type") == "look" and c.get("on") == "tofu")]
                        no_tofu_labs.append(dict(row, checks=cleaned))
                (stage / "course.json").write_text(json.dumps(dict(course, labs=no_tofu_labs)), encoding="utf-8")
                pack = importer.draft(Path(tmp), {"folder": folder, "id": folder})
                units, _ = synthesis.synthesize(pack["synthesis"], course["lang"])
                self.assertEqual([u["title"] for u in units], course["objectives"])
                self.assertEqual(synthesis.blockers(units), [], f"Unexpected blockers in {folder}")


if __name__ == "__main__":
    unittest.main()
