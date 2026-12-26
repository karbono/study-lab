"""Every shipped example stays valid, in Spanish and in English.

Checks the engine already knows go through labs.validate. program, and look on
docker, git, helm, tofu or storage, are checked against the shared contract when
this clone does not implement them yet.
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]
import labs
import platforms

NEW = ("python", "sql", "containers", "monitoring", "storage")
PAIRS = tuple(f"{name}-{lang}" for name in ("linux", "networks", *NEW) for lang in ("es", "en"))
FRESH = tuple(f"{name}-{lang}" for name in NEW for lang in ("es", "en"))
LOOK_ON = {"docker", "git", "helm", "tofu", "storage"}
PROGRAM_LANG = {"python", "bash", "node", "go", "c", "java", "julia"}
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_PATH = re.compile(r"[\w@+-][\w.@+-]*(?:/[\w@+.-]+)*")
_LOOK = {
    "docker": re.compile(r"^(?:ps|images|inspect(?: \S+)?|network (?:ls|inspect)(?: \S+)?|volume (?:ls|inspect)(?: \S+)?|compose ls|port(?: \S+)?|top(?: \S+)?)$"),
    "git": re.compile(r"^(?:log|show|branch|tag|status|remote -v|diff|ls-files|rev-parse|cat-file)(?: (?:-[A-Za-z0-9-]+|[A-Za-z0-9_./:@+=-]+)){0,4}$"),
    "helm": re.compile(r"^(?:list|status|history)(?: \S+){0,3}$"),
    "tofu": re.compile(r"^(?:state list|state show|output|version)(?: \S+){0,3}$"),
    "storage": re.compile(
        r"^(?:lsblk|blkid|df|findmnt|exportfs -v|showmount -e localhost|iscsiadm -m session|lvs|vgs|pvs|swapon --show"
        r"|mdadm --detail(?: \S+)?|zpool (?:list|status|get)(?: \S+)?|zfs (?:list|get)(?: \S+)?)$"
    ),
}


def courses():
    found = {}
    for path in sorted((ROOT / "examples").glob("*/course.json")):
        found[path.parent.name] = json.loads(path.read_text(encoding="utf-8"))
    return found


def headings(folder):
    notes = "".join(path.read_text(encoding="utf-8") for path in sorted((folder / "notes").glob("*.md")))
    marks = list(re.finditer(r"(?m)^# (.+)\n", notes))
    bodies = []
    for index, mark in enumerate(marks):
        end = marks[index + 1].start() if index + 1 < len(marks) else len(notes)
        bodies.append((mark.group(1), notes[mark.end():end]))
    return notes, bodies


def words(text):
    return len(re.findall(r"\S+", text))


def _line(value, limit):
    if not isinstance(value, str) or not value.strip() or len(value) > limit or _CTRL.search(value):
        raise AssertionError("invalid text")
    return value


def admit_program(check):
    allowed = {"id", "type", "label", "hint", "lang", "path", "args", "stdin", "stdout"}
    if set(check) - allowed or check.get("type") != "program":
        raise AssertionError(f"program fields {sorted(set(check) - allowed)}")
    if not isinstance(check.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", check["id"]):
        raise AssertionError("program id")
    _line(check.get("label", ""), 200)
    if "hint" in check:
        _line(check["hint"], 600)
    if check.get("lang") not in PROGRAM_LANG:
        raise AssertionError("program lang")
    path = check.get("path")
    if not isinstance(path, str) or path.startswith("/") or not _PATH.fullmatch(path) or ".." in path.split("/"):
        raise AssertionError("program path")
    if "args" in check:
        args = check["args"]
        if not isinstance(args, list) or len(args) > 8 or any(not isinstance(a, str) or _CTRL.search(a) or len(a) > 200 for a in args):
            raise AssertionError("program args")
    if "stdin" in check and (not isinstance(check["stdin"], str) or len(check["stdin"]) > 4000 or _CTRL.search(check["stdin"])):
        raise AssertionError("program stdin")
    if not isinstance(check.get("stdout"), str) or len(check["stdout"]) > 4000 or _CTRL.search(check["stdout"]):
        raise AssertionError("program stdout")


def admit_look(check):
    allowed = {"id", "type", "label", "hint", "on", "command", "dir", "text", "absent", "line"}
    if set(check) - allowed or check.get("on") not in LOOK_ON:
        raise AssertionError("look fields")
    if not isinstance(check.get("id"), str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,62}", check["id"]):
        raise AssertionError("look id")
    _line(check.get("label", ""), 200)
    if "hint" in check:
        _line(check["hint"], 600)
    command = check.get("command")
    if not isinstance(command, str) or not _LOOK[check["on"]].fullmatch(command):
        raise AssertionError(f"look command {command!r}")
    if check["on"] in ("git", "tofu"):
        folder = check.get("dir")
        if not isinstance(folder, str) or folder.startswith("/") or not _PATH.fullmatch(folder) or ".." in folder.split("/"):
            raise AssertionError("look dir")
    elif "dir" in check:
        raise AssertionError("look dir")
    wants = [key for key in ("text", "absent", "line") if key in check]
    if len(wants) != 1:
        raise AssertionError("look expectation")
    if wants[0] == "line":
        if not isinstance(check["line"], list) or not 1 <= len(check["line"]) <= 8:
            raise AssertionError("look line")
        for item in check["line"]:
            _line(item, 200)
            if "\n" in item:
                raise AssertionError("look line")
    else:
        _line(check[wants[0]], 200)
        if "\n" in check[wants[0]]:
            raise AssertionError("look text")


def validate_lab(lab):
    """Validate what this clone understands. Admit contract checks it does not know yet."""
    unknown = []
    kept = []
    for check in lab.get("checks", []):
        fresh_program = check.get("type") == "program" and "program" not in labs.CHECKS
        fresh_look = check.get("type") == "look" and check.get("on") in LOOK_ON and check.get("on") not in platforms.PLATFORMS
        if fresh_program:
            admit_program(check)
            unknown.append(check)
        elif fresh_look:
            admit_look(check)
            unknown.append(check)
        else:
            kept.append(check)
    labs.validate(dict(lab, unit="", checks=kept))
    return unknown


def shown(text):
    return "\n".join(line.rstrip(" ") for line in text.splitlines())


class Examples(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data = courses()

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_invalid_answers_do_not_pass(self):
        for lang in ("es", "en"):
            def checks(course, lab_id):
                rows = self.data[f"{course}-{lang}"]["labs"]
                lab = next(row for row in rows if row["id"] == lab_id)
                return {c["id"]: c for c in lab["checks"]}

            def expect(check, good, bad):
                self.assertEqual(platforms.judge(check, good)[0], "0", check)
                self.assertNotEqual(platforms.judge(check, bad)[0], "0", check)

            def expect_file(check, good, bad):
                with tempfile.TemporaryDirectory() as folder:
                    path = Path(folder) / "answer"
                    script = labs.LOOK + "\n" + labs._probe(dict(check, path=str(path))) + '\nexit "$rc"'
                    for content, code in ((good, 0), (bad, 1)):
                        path.write_text(content, encoding="utf-8")
                        result = subprocess.run(["bash", "-c", script], timeout=5)
                        self.assertEqual(result.returncode, code, (check, content))

            bgp = checks("networks", "bgp-summary")
            expect(bgp["summary"], "BGP router identifier 192.0.2.1, local AS number 65001",
                   "BGP router identifier 192.0.2.1, local AS number 65002")
            expect(bgp["summary"], "BGP router identifier 192.0.2.1, local AS number 65001",
                   "% BGP instance not found")
            expect(bgp["peer"], "192.0.2.2 4 65002 Idle", "192.0.2.2 4 65001 Idle")
            price = checks("containers", "segundo-commit")
            expect(price["committed"], "12", "120")
            expect(price["same"], "", "diff --git a/precio.txt b/precio.txt")
            account = checks("security", "lock-old")
            expect_file(account["locked"], "studyold L 01/01/2026", "studyold P 01/01/2026")
            expect_file(account["expired"], "Account expires : Jan 02, 1970", "Account expires : never")
            ssh = checks("security", "ssh-dropin")
            expect_file(ssh["dropin"], "PasswordAuthentication no", "PasswordAuthentication yes")
            expect_file(ssh["root"], "PermitRootLogin no", "PermitRootLogin yes")
            cert = checks("security", "lab-cert")
            expect_file(cert["subject"], "subject=CN=study.lab", "subject=CN=otro.lab")
            expect_file(cert["expiry"], "notAfter=Jan 01 00:00:00 2027 GMT", "subject=CN=study.lab")
            expect(checks("storage", "montaje")["fstab"], "UUID=1234-abcd", "/dev/vgmnt/datos")
            local = "/srv/study-share 127.0.0.1(rw,sync,no_subtree_check)"
            nfs = checks("storage", "nfs-abierto")
            expect_file(nfs["report"], local, "")
            expect_file(nfs["world"], local, local + "\n/srv/study-share *(rw)")
            role = checks("automation", "auto-roles-structure")
            expect_file(role["defaults"], "team_name: default-team", "")
            expect_file(role["template"], "ansible.builtin.template:", "copy:")
            expect_file(role["role_task"], "src: banner.txt.j2", "")
            expect_file(checks("automation", "auto-inc-playbook")["variable"],
                        "{{ target_dir }}/app.env", "{{ target_dir_wrong }}/app.env")
            for lab_id in ("read-only", "small-service"):
                expect(checks("cloud", lab_id)["admin"], "ReadOnlyAccess", "ReadOnlyAccess AdministratorAccess")
            for lab_id in ("private-bucket", "small-service"):
                bucket = checks("cloud", lab_id)
                expect(bucket["read"], '"s3:GetObject"', '"s3:GetObjectAcl"')
                expect(bucket["broad"], '"s3:GetObject"', '["s3:GetObject","s3:*"]')
            expect(checks("cloud", "web-instance")["ports"], "1 tcp 443 443", "2 tcp 443 443")
            for lab_id in ("regla", "alerta-mal"):
                expect_file(checks("monitoring", lab_id)["delay"], "for: 2m", "for: 0s")
            expect_file(checks("monitoring", "regla")["team"], "equipo: guardia", "equipo: otro")
            route = checks("monitoring", "rutas")
            expect_file(route["group"], "group_by: [alertname]", "group_wait: 30s")
            expect_file(route["key"], "group_by: [alertname]", "group_by: [job]")
            expect_file(checks("monitoring", "puesto")["node"], "127.0.0.1:9100", "127.0.0.1:9093")
            for lab_id in ("k8s-service-dns", "k8s-inc-selector", "k8s-proj-app"):
                port = checks("kubernetes", lab_id)["ep_port"]
                self.assertIn("ports[*].port", port["command"])
                expect(port, "[80]", "[8080]")
            expect(checks("kubernetes", "k8s-inc-crash")["rollout"], "[2|2|2|2]", "[1|2|2|3]")
            for lab_id in ("web-instance", "admin-ssh", "small-service"):
                group = checks("cloud", lab_id)
                expect(group["sources"], "1 0 0 0", "1 1 0 0")
                expect(group["only"], "1 1", "1 2")
            for lab_id in ("private-bucket", "small-service"):
                expect(checks("cloud", lab_id)["wildcard"], '{"Principal":"user"}', '{"Principal":"*"}')
            scrape = checks("monitoring", "scrape")
            job = next(c for c in scrape.values() if "job_name" in c.get("text", ""))
            self.assertNotIn(job["text"], 'job_name: "academia-node"')
            for lab_id, bucket, key in (("private-bucket", "study-lab-notes", "readme.txt"),
                                        ("small-service", "study-final-notes", "notes.txt")):
                acl = checks("cloud", lab_id)["object"]
                self.assertEqual(acl["command"], f"s3api get-object-acl --bucket {bucket} --key {key} "
                                 "--query 'length(Grants[?Grantee.URI])' --output text")
                expect(acl, "0", "1")

    def test_check_messages_are_for_learners(self):
        for name, course in self.data.items():
            if not name.endswith(("-en", "-es")):
                continue
            for lab in course["labs"]:
                for check in lab["checks"]:
                    with self.subTest(course=name, lab=lab["id"], check=check["id"]):
                        raw = {str(check.get(k, "")).strip().casefold().rstrip(".")
                               for k in ("path", "command", "text", "absent", "sql", "value", "stdout")}
                        raw.add(" ".join(check.get("line", [])).casefold())
                        for field in ("label", "hint"):
                            message = check[field].strip().casefold().rstrip(".")
                            self.assertNotIn(message, raw)
                            self.assertGreaterEqual(sum(any(ch.isalnum() for ch in word)
                                                        for word in message.split()), 2, message)
                        if check["type"] == "absent":
                            self.assertNotIn(check["text"], ("#", ";", "//", "/*"))

    def test_preparation_preserves_directories_and_shell_blocks_parse(self):
        for name, course in self.data.items():
            if not name.endswith(("-en", "-es")):
                continue
            for lab in course["labs"]:
                for step in lab.get("setup", []):
                    if step["type"] == "remove":
                        files = {c["path"] for c in lab["checks"] if "path" in c and c.get("kind") != "dir"}
                        self.assertIn(step["path"], files, (name, lab["id"], step))
                for field in ("solution", "rollback"):
                    if not lab.get(field) or name.startswith("python-"):
                        continue
                    result = subprocess.run(["bash", "-n"], input=lab[field], capture_output=True,
                                            text=True, timeout=5)
                    self.assertEqual((result.returncode, result.stderr), (0, ""), (name, lab["id"]))

    def test_every_example_validates_and_pairs_match(self):
        self.assertTrue(set(PAIRS) <= set(self.data))
        readme = (ROOT / "examples" / "README.md").read_text(encoding="utf-8")
        for name in FRESH:
            self.assertIn(name, readme)
        for name, data in self.data.items():
            self.assertIn(data.get("lang"), ("es", "en"))
            objectives = data.get("objectives")
            self.assertIsInstance(objectives, list)
            self.assertTrue(objectives)
            for lab in data["labs"]:
                if lab.get("unit"):
                    self.assertIn(lab["unit"], objectives, name)
                validate_lab(lab)
            folder = ROOT / "examples" / name
            if (folder / "notes").is_dir():
                _notes, bodies = headings(folder)
                found = [title for title, _body in bodies]
                for title in objectives:
                    self.assertIn(title, found, name)
        for base in ("linux", "networks", *NEW):
            es, en = self.data[base + "-es"], self.data[base + "-en"]
            self.assertEqual([lab["id"] for lab in es["labs"]], [lab["id"] for lab in en["labs"]])
            for left, right in zip(es["labs"], en["labs"]):
                self.assertEqual(left["kind"], right["kind"])
                self.assertEqual(left["level"], right["level"])
                self.assertEqual([c["id"] for c in left["checks"]], [c["id"] for c in right["checks"]])
                self.assertEqual([c["type"] for c in left["checks"]], [c["type"] for c in right["checks"]])

    def test_new_courses_are_complete_chapters(self):
        for name in FRESH:
            data = self.data[name]
            self.assertTrue(8 <= len(data["objectives"]) <= 10, name)
            self.assertTrue(8 <= len(data["labs"]) <= 10, name)
            kinds = [lab["kind"] for lab in data["labs"]]
            self.assertEqual(kinds.count("incident"), 2, name)
            self.assertEqual(kinds.count("project"), 1, name)
            levels = [lab["level"] for lab in data["labs"]]
            self.assertEqual(levels, sorted(levels), name)
            self.assertTrue(all(lab.get("solution", "").strip() for lab in data["labs"]))
            _notes, bodies = headings(ROOT / "examples" / name)
            self.assertEqual([title for title, _ in bodies], data["objectives"])
            for title, body in bodies:
                count = words(body)
                self.assertTrue(350 <= count <= 700, f"{name} {title} {count}")

    def test_python_and_sql_solutions_meet_their_checks(self):
        for name in ("python-es", "python-en"):
            for lab in self.data[name]["labs"]:
                self.assertTrue(any(c["type"] == "program" for c in lab["checks"]))
                source = re.search(r"<<'PY'\n(.*)\nPY\n?$", lab["solution"], re.S)
                self.assertIsNotNone(source, lab["id"])
                with tempfile.TemporaryDirectory() as tmp:
                    home = Path(tmp)
                    root = home / "study-lab"
                    root.mkdir()
                    for step in lab.get("setup", []):
                        if step["type"] != "file":
                            continue
                        path = root / step["path"]
                        path.parent.mkdir(parents=True, exist_ok=True)
                        path.write_text(step["text"], encoding="utf-8")
                    program = root / lab["checks"][0]["path"]
                    program.write_text(source.group(1) + "\n", encoding="utf-8")
                    for check in lab["checks"]:
                        done = subprocess.run(
                            [sys.executable, str(program), *check.get("args", [])],
                            input=check.get("stdin", ""),
                            text=True,
                            capture_output=True,
                            cwd=root,
                            env={"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(home)},
                            timeout=20,
                            check=False,
                        )
                        self.assertEqual(done.returncode, 0, (lab["id"], done.stderr))
                        self.assertEqual(shown(done.stdout), shown(check["stdout"]), lab["id"])
        for name in ("sql-es", "sql-en"):
            for lab in self.data[name]["labs"]:
                self.assertTrue(all(c["type"] == "query" and c["on"] == "postgresql" for c in lab["checks"]))
                source = re.search(r"<<'SQL'\n(.*)\nSQL\n?$", lab["solution"], re.S)
                self.assertIsNotNone(source, lab["id"])
                db = sqlite3.connect(":memory:")
                for step in lab["setup"]:
                    self.assertEqual(step["type"], "table")
                    columns = ", ".join(name for name, _kind in step["columns"])
                    db.execute(f"create table {step['name']} ({columns})")
                    if step.get("rows"):
                        marks = ", ".join("?" for _ in step["columns"])
                        db.executemany(f"insert into {step['name']} values ({marks})", step["rows"])
                script = source.group(1).replace("study_lab.", "")
                script = re.sub(r"\bctid\b", "rowid", script)
                db.executescript(script)
                if lab["id"] == "sobran":
                    db.executescript(script)
                try:
                    for check in lab["checks"]:
                        query = check["sql"].replace("study_lab.", "")
                        row = db.execute(query).fetchone()
                        self.assertIsNotNone(row, lab["id"])
                        self.assertTrue(platforms.same(str(row[0]), check["value"]), (lab["id"], row[0], check["value"]))
                finally:
                    db.close()

    def test_file_and_git_solutions_meet_their_checks(self):
        for name in FRESH:
            for lab in self.data[name]["labs"]:
                # A filename such as tabla.sfdisk is not the sfdisk command.
                if re.search(r"(?<![\w.-])(?:sudo|docker|sfdisk|targetcli)(?![\w.-])", lab["solution"]):
                    continue
                if not any(c["type"] in ("path", "contains", "absent", "look") for c in lab["checks"]):
                    continue
                with tempfile.TemporaryDirectory() as tmp:
                    home = Path(tmp)
                    env = {"PATH": os.environ["PATH"], "LANG": "C.UTF-8", "HOME": str(home), "GIT_CONFIG_COUNT": "0"}
                    done = subprocess.run(["bash", "-s"], input=lab["solution"], text=True, capture_output=True, env=env, cwd=tmp, timeout=30, check=False)
                    self.assertEqual(done.returncode, 0, (name, lab["id"], done.stderr[-400:], done.stdout[-400:]))
                    root = home / "study-lab"
                    for check in lab["checks"]:
                        if check["type"] in ("path", "contains", "absent"):
                            path = Path(check["path"]) if check["path"].startswith("/") else root / check["path"]
                            if check["type"] == "path":
                                self.assertTrue(path.is_file() if check["kind"] == "file" else path.is_dir(), (lab["id"], path))
                            elif check["type"] == "contains":
                                self.assertIn(check["text"], path.read_text(encoding="utf-8"), lab["id"])
                            else:
                                self.assertNotIn(check["text"], path.read_text(encoding="utf-8"), lab["id"])
                        elif check["type"] == "look" and check["on"] == "git":
                            folder = root / check["dir"]
                            seen = subprocess.run(["git", "-C", str(folder), *check["command"].split()], text=True, capture_output=True, env=env, timeout=20, check=False)
                            self.assertEqual(seen.returncode, 0, (lab["id"], seen.stderr))
                            flat = seen.stdout.casefold()
                            self.assertEqual(platforms.judge(check, seen.stdout)[0], "0", check)
                            if "text" in check:
                                self.assertIn(check["text"].casefold(), flat, lab["id"])
                            if "absent" in check:
                                self.assertNotIn(check["absent"].casefold(), flat, lab["id"])


if __name__ == "__main__":
    unittest.main()
