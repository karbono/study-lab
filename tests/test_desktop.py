"""The desktop workflow: macOS runs Python and Node. Windows runs Node and checks study.cmd."""
import os
from pathlib import Path
import subprocess
import tempfile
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
        self.assertIn("docker compose up -d", cmd)

    @unittest.skipIf(os.name == "nt", "study.cmd has its own check")
    def test_study_says_what_is_missing(self):
        """A stand-in for docker: stopped, without the app, and with it."""
        def run(docker, *args):
            with tempfile.TemporaryDirectory() as folder:
                fake = Path(folder) / "docker"
                fake.write_text("#!/bin/sh\n" + docker + "\n")
                fake.chmod(0o755)
                return subprocess.run(["sh", str(ROOT / "study"), *args], stdin=subprocess.DEVNULL, capture_output=True, text=True, timeout=20, env=dict(os.environ, PATH=folder + ":" + os.environ["PATH"]))
        off, stopped, on = "exit 1", 'exit 0', 'case "$*" in info) ;; *ps*) echo abc;; *) echo "$@"; exit 3;; esac'
        self.assertEqual((run(off).returncode, run(off, "--help").returncode), (1, 0))
        self.assertIn("Start Docker", run(off).stderr)
        self.assertEqual((run(stopped, "list").returncode, run(stopped, "--help").returncode), (1, 0))
        self.assertIn("docker compose up -d", run(stopped, "list").stderr)
        r = run(on, "create", "my web")
        self.assertEqual((r.returncode, r.stdout.strip()), (3, "compose exec -T study python core/lab.py create my web"))


if __name__ == "__main__":
    unittest.main()
