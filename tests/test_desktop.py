"""The desktop workflow: macOS runs Python and Node. Windows runs Node and checks study.cmd."""
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]


class DesktopWorkflow(unittest.TestCase):
    def test_windows_skips_python_and_study_cmd_explains_itself(self):
        place = next(p for p in (ROOT / ".github", ROOT / "distribution/github") if p.is_dir())
        text = (place / "workflows/portable.yml").read_text(encoding="utf-8")
        self.assertIn("\n  macos:", "\n" + text)
        self.assertIn("\n  windows:", "\n" + text)
        mac = text.split("\n  macos:", 1)[1].split("\n  windows:", 1)[0]
        win = text.split("\n  windows:", 1)[1]
        self.assertIn("unittest", mac)
        self.assertIn("node --test", mac)
        self.assertNotIn("unittest", win)
        self.assertNotIn("setup-python", win)
        self.assertNotIn("pip install", win)
        self.assertIn("node --test", win)
        self.assertIn("study.cmd", win)
        raw = (ROOT / "study.cmd").read_bytes()
        self.assertIn(b"\r\n", raw)
        cmd = raw.decode("utf-8")
        self.assertIn('if /I "%~1"=="--help"', cmd)
        self.assertLess(cmd.find("--help"), cmd.find("docker compose exec"))
        self.assertIn("Start Docker", cmd)


if __name__ == "__main__":
    unittest.main()
