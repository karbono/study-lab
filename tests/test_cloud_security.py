"""Cloud and security examples: both languages, the same exercises, chapters in range."""
import json
import re
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core" / "ai")]
import build
import labs
import synthesis

NAMES = ("cloud", "security")
WORD = re.compile(r"[A-Za-zÁÉÍÓÚÜÑáéíóúüñ0-9']+")


def headings(notes):
    return [line[2:].strip() for line in notes.splitlines() if line.startswith("# ") and not line.startswith("##")]


def chapter_words(notes):
    counts = []
    for part in re.split(r"(?m)^(?=# )", notes):
        if not part.startswith("# "):
            continue
        _title, _, body = part.partition("\n")
        prose = re.sub(r"```.*?```", " ", body, flags=re.S)
        counts.append((len(WORD.findall(body)), len(WORD.findall(prose))))
    return counts


def shape(lab):
    checks = []
    for item in lab["checks"]:
        checks.append((item["type"], item.get("on"), item.get("command"), item.get("path"), item.get("text"),
                       item.get("absent"), item.get("mode"), item.get("name"), item.get("value"), item.get("shell"),
                       item.get("member"), item.get("owner"), item.get("group")))
    setup = [(step["type"], step.get("path"), step.get("name"), step.get("state"), step.get("mode")) for step in lab.get("setup", [])]
    return (lab["id"], lab["kind"], lab["level"], checks, setup)


class CloudAndSecurity(unittest.TestCase):
    def test_courses_build_in_both_languages(self):
        for name in NAMES:
            shapes = []
            for lang in ("en", "es"):
                folder = ROOT / "examples" / f"{name}-{lang}"
                data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
                notes = (folder / "notes" / f"{name}.md").read_text(encoding="utf-8")
                self.assertEqual(data["lang"], lang)
                self.assertEqual(data["objectives"], headings(notes))
                self.assertTrue(8 <= len(data["labs"]) <= 10)
                self.assertEqual(sum(item["kind"] == "incident" for item in data["labs"]), 2)
                self.assertEqual(sum(item["kind"] == "project" for item in data["labs"]), 1)
                for total, prose in chapter_words(notes):
                    self.assertTrue(350 <= prose <= 700, (name, lang, prose))
                    self.assertTrue(350 <= total <= 700, (name, lang, total))
                for item in data["labs"]:
                    labs.validate(dict(item, unit=""))
                    self.assertEqual(item["unit"], data["objectives"][data["labs"].index(item)])
                made = build.draft(folder)
                units, _built = synthesis.synthesize(made["synthesis"])
                self.assertEqual([unit["title"] for unit in units], data["objectives"])
                self.assertNotRegex(json.dumps(data) + notes, r"(?i)password\s*[:=]")
                shapes.append([shape(item) for item in data["labs"]])
            self.assertEqual(shapes[0], shapes[1], name)
