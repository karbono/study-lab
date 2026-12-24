"""Tests for providers/ (labctl compatibility + all 6 lab providers + CLI). No real IO/network."""
import io
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import Mock, patch
import urllib.error
import urllib.parse

REPO_ROOT = Path(__file__).resolve().parents[1]
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

from providers import labctl, labs  # noqa: E402

EXAMPLES = REPO_ROOT / "providers" / "examples"
CONF = {"VMS": "vm1:310 vm2:311 vm3:312", "VM_HOSTS": "vm1:192.0.2.10 vm2:192.0.2.11"}
ENV = {
    "RHCSA_PVE_URL": "https://pve.test.invalid:8006/",
    "RHCSA_PVE_TOKEN": "rhcsa@pve!tracker=secret-value",
    "RHCSA_PVE_UI": "https://pve-ui.test.invalid",
}


class Resp(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


class FakePve:
    def __init__(self):
        self.calls = []
        self.state = {310: "running", 311: "running", 312: "stopped"}
        self.snaps = {310: ["clean"], 311: ["clean", "other"], 312: []}
        self.task_exit = "OK"
        self.task_polls = 0
        self.fail = None
        self.auth = None

    def open(self, req, timeout=None):
        path = req.full_url.split("/api2/json/nodes/proxmox", 1)[1]
        params = dict(urllib.parse.parse_qsl((req.data or b"").decode()))
        self.calls.append((req.get_method(), path, params))
        self.auth = req.get_header("Authorization")
        if self.fail:
            raise urllib.error.HTTPError(req.full_url, self.fail, "Permission check failed", {}, None)
        parts = path.strip("/").split("/")
        data = None
        if parts[0] == "tasks":
            self.task_polls += 1
            data = {"status": "stopped", "exitstatus": self.task_exit} if self.task_polls > 1 else {"status": "running"}
        else:
            vmid = int(parts[1])
            if parts[2:] == ["status", "current"]:
                data = {"status": self.state[vmid], "qmpstatus": self.state[vmid], "uptime": 42}
            elif parts[2:] == ["snapshot"]:
                data = [{"name": n, "snaptime": 1700000000, "description": "base\n"} for n in self.snaps[vmid]]
                data.append({"name": "current"})
            elif req.get_method() == "POST":
                self.task_polls = 0
                if parts[2] == "snapshot":
                    self.state[vmid] = "running"
                else:
                    self.state[vmid] = {"start": "running", "reboot": "running"}.get(parts[3], "stopped")
                data = f"UPID:proxmox:0001:{parts[-1]}:{vmid}:"
        return Resp(json.dumps({"data": data}).encode())


def make_lab(env=None, conf=None):
    pve = FakePve()
    slept = []
    lab = labctl.Lab(conf or CONF, env=ENV if env is None else env, opener=pve, sleep=slept.append)
    return lab, pve, slept


class LabctlCompatTests(unittest.TestCase):
    def test_standalone_import_labctl_compat(self):
        proc = subprocess.run(
            [
                sys.executable,
                "-c",
                "import sys; sys.path.insert(0, 'providers'); import labctl; "
                "assert hasattr(labctl, 'Lab') and hasattr(labctl, 'LabError'); "
                "assert labctl.parse_pairs('a:1 b:2') == {'a': '1', 'b': '2'}",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=10,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)

    def test_parse_pairs_and_read_conf(self):
        self.assertEqual(labctl.parse_pairs("a:1  b:2 junk"), {"a": "1", "b": "2"})
        self.assertEqual(labctl.parse_pairs(None), {})
        conf = labctl.read_conf(EXAMPLES / "lab.conf.example")
        self.assertEqual(conf["PROXMOX_HOST"], "pve.example.internal")
        self.assertEqual(labctl.parse_pairs(conf["VMS"]), {"vm1": "310", "vm2": "311", "vm3": "312"})
        with tempfile.TemporaryDirectory() as td:
            link = Path(td) / "link.conf"
            link.symlink_to(EXAMPLES / "lab.conf.example")
            with self.assertRaises(labctl.LabError):
                labctl.read_conf(link)

    def test_not_configured_without_url_or_token(self):
        for env in ({}, {"RHCSA_PVE_URL": "https://x.invalid"}, {"RHCSA_PVE_TOKEN": "t"}):
            lab, pve, _ = make_lab(env=env)
            self.assertFalse(lab.configured)
            self.assertEqual(lab.status(), {"configured": False, "vms": [], "snapshot": "clean"})
            with self.assertRaises(labctl.LabError) as ctx:
                lab.action("vm2", "start")
            self.assertEqual(ctx.exception.status, 503)
            self.assertEqual(pve.calls, [])

    def test_study_env_fallback(self):
        env = {
            "STUDY_PVE_URL": "https://pve.test.invalid:8006/",
            "STUDY_PVE_TOKEN": "study@pve!tok=secret-study",
            "STUDY_LAB_SNAPSHOT": "base",
        }
        lab, pve, _ = make_lab(env=env)
        pve.snaps[311] = ["base"]
        self.assertTrue(lab.configured)
        self.assertEqual(lab.snapshot, "base")
        res = lab.action("vm2", "rollback")
        self.assertTrue(res["ok"])
        self.assertEqual(pve.calls[0], ("POST", "/qemu/311/snapshot/base/rollback", {"start": "1"}))

    def test_bad_names_and_ids_dropped(self):
        lab, _, _ = make_lab(conf={"VMS": "vm2:311 ../x:312 vm3:abc big:1 UP:300 ok-1:9999"})
        self.assertEqual(lab.vms, {"vm2": 311, "ok-1": 9999})

    def test_status_console_and_error_redaction(self):
        lab, pve, _ = make_lab()
        st = lab.status()
        self.assertTrue(st["configured"])
        self.assertEqual([v["name"] for v in st["vms"]], ["vm1", "vm2", "vm3"])
        vm = st["vms"][1]
        self.assertEqual((vm["vmid"], vm["host"], vm["status"], vm["uptime"], vm["clean"]), (311, "192.0.2.11", "running", 42, True))
        self.assertEqual([s["name"] for s in vm["snapshots"]], ["clean", "other"])
        self.assertTrue(lab.console_url("vm2").startswith("https://pve-ui.test.invalid/?console=kvm&novnc=1&vmid=311&vmname=vm2&node=proxmox"))
        pve.fail = 403
        err_vm = lab.status()["vms"][0]
        self.assertEqual(err_vm["status"], "unknown")
        self.assertIn("403", err_vm["error"])
        self.assertNotIn("secret-value", json.dumps(err_vm))

    def test_actions_validation_lock_and_timeout(self):
        want = {
            "start": ("/qemu/311/status/start", {}),
            "stop": ("/qemu/311/status/stop", {}),
            "shutdown": ("/qemu/311/status/shutdown", {"timeout": "90"}),
            "reboot": ("/qemu/311/status/reboot", {"timeout": "90"}),
            "rollback": ("/qemu/311/snapshot/clean/rollback", {"start": "1"}),
        }
        self.assertEqual(set(want), set(labctl.ACTIONS))
        for action, (path, params) in want.items():
            lab, pve, slept = make_lab()
            r = lab.action("vm2", action)
            self.assertTrue(r["ok"], action)
            self.assertEqual(pve.calls[0], ("POST", path, params))
            self.assertEqual(slept, [1])

        lab, pve, _ = make_lab()
        for name, action, status in [
            ("vm9", "start", 404), ("100", "stop", 404), ("vm2", "delete", 400),
            ("vm2", None, 400), (None, "start", 404), (["vm2"], "start", 404),
        ]:
            with self.assertRaises(labctl.LabError) as ctx:
                lab.action(name, action)
            self.assertEqual(ctx.exception.status, status)
        self.assertEqual(pve.calls, [])

        # Per-VM concurrency lock
        lab, pve, _ = make_lab()
        gate, inside = threading.Event(), threading.Event()
        lab._sleep = lambda _: (inside.set(), gate.wait(5))
        t = threading.Thread(target=lab.action, args=("vm2", "reboot"))
        t.start()
        self.assertTrue(inside.wait(5))
        with self.assertRaises(labctl.LabError) as ctx:
            lab.action("vm2", "rollback")
        self.assertEqual(ctx.exception.status, 409)
        self.assertTrue(lab.vm_info("vm2")["busy"])
        self.assertTrue(lab.action("vm1", "reboot")["ok"])
        gate.set()
        t.join(5)
        self.assertFalse(lab.vm_info("vm2")["busy"])

        # Task timeout
        lab, pve, slept = make_lab()
        real_open = pve.open

        def never(req, timeout=None):
            res = real_open(req, timeout)
            if "/tasks/" in req.full_url:
                return Resp(json.dumps({"data": {"status": "running"}}).encode())
            return res

        pve.open = never
        r = lab.action("vm2", "shutdown")
        self.assertFalse(r["ok"])
        self.assertEqual(r["detail"], "still running")
        self.assertEqual(len(slept), labctl.TASK_TIMEOUT)

    def test_token_redacted_on_oserror(self):
        lab, pve, _ = make_lab()

        def boom(req, timeout=None):
            raise OSError(f"boom {ENV['RHCSA_PVE_TOKEN']}")

        pve.open = boom
        with self.assertRaises(labctl.LabError) as ctx:
            lab.call("GET", "/qemu/311/status/current")
        self.assertNotIn("secret-value", str(ctx.exception))
        self.assertIn("<redacted>", str(ctx.exception))


class UnifiedProvidersTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.profiles = self.root / "profiles"
        self.profiles.mkdir(mode=0o700)
        os.chmod(self.profiles, 0o700)
        self.courses = self.root / "courses"
        self.courses.mkdir()
        for example in EXAMPLES.glob("*.json"):
            dest = self.profiles / example.name
            dest.write_bytes(example.read_bytes())
            dest.chmod(0o600)
        block = patch("providers.labs.subprocess.run", side_effect=AssertionError("real subprocess forbidden"))
        block.start()
        self.addCleanup(block.stop)

    def test_examples_valid_and_plans_offline(self):
        seen = set()
        for example in EXAMPLES.glob("*.json"):
            profile = json.loads(example.read_text())
            plan = labs.execute(example.stem, "plan", profiles_dir=self.profiles, courses_dir=self.courses)
            self.assertTrue(plan["ok"])
            self.assertTrue(plan["configured"])
            self.assertEqual(plan["profile"], profile)
            seen.add(plan["provider"])
        self.assertEqual(seen, set(labs.FIELDS))
        for action in labs.ACTIONS:
            res = labs.execute("theory", action, f"theory:{action}", profiles_dir=self.profiles, courses_dir=self.courses)
            self.assertTrue(res["ok"])
        self.assertEqual(
            labs.execute("theory", "status", profiles_dir=self.profiles)["details"],
            {"ready": True, "mode": "offline"},
        )

    def test_course_resolution_from_meta_and_pack(self):
        demo = self.courses / "demo-course"
        demo.mkdir()
        (demo / "course-meta.json").write_text(json.dumps({"id": "demo-course", "title": "Demo", "labProvider": "openshift", "labProfile": "ocp"}))
        plan = labs.execute("demo-course", "plan", profiles_dir=self.profiles, courses_dir=self.courses)
        self.assertEqual(plan["provider"], "openshift")
        self.assertEqual(plan["lab"], "ocp")
        self.assertEqual(plan["course"], "demo-course")

        pack_only = self.courses / "light-pack"
        pack_only.mkdir()
        (pack_only / "pack.json").write_text(json.dumps({"title": "Light", "lab": "theory"}))
        plan2 = labs.execute("light-pack", "plan", profiles_dir=self.profiles, courses_dir=self.courses)
        self.assertEqual(plan2["provider"], "theory")
        self.assertTrue(plan2["configured"])

        unconf = self.courses / "unconf-ocp"
        unconf.mkdir()
        (unconf / "course-meta.json").write_text(json.dumps({"id": "unconf-ocp", "labProvider": "openshift"}))
        plan3 = labs.execute("unconf-ocp", "plan", profiles_dir=self.profiles, courses_dir=self.courses)
        self.assertFalse(plan3["configured"])
        with self.assertRaises(labs.LabError) as ctx:
            labs.execute("unconf-ocp", "status", profiles_dir=self.profiles, courses_dir=self.courses)
        self.assertEqual(ctx.exception.status, 503)

    def test_confirm_and_profile_security(self):
        for target in ("ocp", "linux", "containers", "linux-api"):
            for action in ("prepare", "cleanup"):
                with self.assertRaises(labs.LabError):
                    labs.execute(target, action, f"other:{action}", profiles_dir=self.profiles)
        for bad_target in ("../linux", "--help", "shell;echo", "a\n"):
            with self.assertRaises(labs.LabError):
                labs.execute(bad_target, "plan", profiles_dir=self.profiles)
        for lab_id, key, bad_val in [
            ("linux", "guest", "study-other"),
            ("linux", "hostname", "x;whoami"),
            ("shell", "cmd", "anything"),
            ("containers", "image", "latest"),
            ("kube", "namespace", "default"),
            ("ocp", "context", "production"),
            ("linux", "vmid", True),
            ("linux", "monitor", "study-linux"),
            ("linux-api", "vms", {"vm1": True}),
            ("linux-api", "snapshot", "bad;snap"),
        ]:
            with self.assertRaises(labs.LabError):
                labs.validate(lab_id, {**labs.load(lab_id, self.profiles), key: bad_val})

        (self.profiles / "alias.json").symlink_to(self.profiles / "shell.json")
        with self.assertRaises(OSError):
            labs.load("alias", self.profiles)
        (self.profiles / "shell.json").chmod(0o644)
        with self.assertRaises(labs.LabError):
            labs.load("shell", self.profiles)
        self.profiles.chmod(0o755)
        with self.assertRaises(labs.LabError):
            labs.load("linux", self.profiles)

    def test_ssh_and_proxmox_monitor_all_actions(self):
        for target in ("linux", "shell"):
            for action in labs.ACTIONS[1:]:
                if target == "linux":
                    resp = ["name: study-linux", "status: running", "1 1" if action == "status" else ""]
                else:
                    resp = ["1 0" if action == "status" else ""]
                run = Mock(side_effect=resp)
                res = labs.execute(target, action, f"{target}:{action}", run=run, profiles_dir=self.profiles)
                self.assertTrue(res["ok"])
                if action == "status":
                    self.assertTrue(res["details"]["prepared"])
                    self.assertEqual(res["details"]["ready"], target == "linux")
                self.assertIn("-oStrictHostKeyChecking=yes", run.call_args.args)
        # Stopped VM on status returns cleanly
        run = Mock(side_effect=["name: study-linux", "status: stopped"])
        res = labs.execute("linux", "status", run=run, profiles_dir=self.profiles)
        self.assertEqual(res["details"], {"vm_status": "stopped", "prepared": False, "ready": False})

    def test_proxmox_api_adapter_all_actions(self):
        pve = FakePve()
        for action in ("preflight", "status", "prepare", "check", "cleanup"):
            res = labs.execute(
                "linux-api",
                action,
                f"linux-api:{action}",
                profiles_dir=self.profiles,
                env=ENV,
                opener=pve,
                sleep=lambda _: None,
                vm="vm2",
            )
            self.assertTrue(res["ok"], action)
            self.assertIn("details", res)
        # Via course + lab.conf.example
        cdir = self.courses / "my-rhcsa"
        cdir.mkdir()
        (cdir / "course-meta.json").write_text(json.dumps({"id": "my-rhcsa", "labProvider": "proxmox"}))
        res = labs.execute(
            "my-rhcsa",
            "status",
            profiles_dir=self.profiles,
            courses_dir=self.courses,
            conf_path=EXAMPLES / "lab.conf.example",
            env=ENV,
            opener=pve,
            sleep=lambda _: None,
        )
        self.assertTrue(res["ok"])
        self.assertEqual(res["details"]["configured"], True)

    def test_docker_and_cluster_adapters(self):
        image = labs.load("containers", self.profiles)["image"]
        cid = "c" * 64
        inspect = f"{cid} study-containers {image} true"
        for action in labs.ACTIONS[1:]:
            run = Mock(side_effect=["study-local", "null", cid if action == "prepare" else inspect, ""])
            res = labs.execute("containers", action, f"containers:{action}", run=run, profiles_dir=self.profiles)
            self.assertTrue(res["ok"])
            if action == "status":
                self.assertTrue(res["details"]["running"])
            elif action == "prepare":
                for flag in ("--network=none", "--read-only", "--cap-drop=ALL", "--pull=never"):
                    self.assertIn(flag, run.call_args.args)
        # Absent container on status
        run = Mock(side_effect=["study-local", "null", labs.LabError("not found")])
        res = labs.execute("containers", "status", run=run, profiles_dir=self.profiles)
        self.assertEqual(res["details"], {"running": False})

        for target, cli in (("kube", "kubectl"), ("ocp", "oc")):
            name = "study-" + target
            res_st = labs.execute(target, "status", run=Mock(return_value=""), profiles_dir=self.profiles)
            self.assertEqual(res_st["details"], {"exists": False, "phase": "absent"})
            run = Mock(side_effect=["yes", "yes", "yes", ""])
            labs.execute(target, "preflight", run=run, profiles_dir=self.profiles)
            run = Mock(return_value="")
            labs.execute(target, "prepare", f"{target}:prepare", run=run, profiles_dir=self.profiles)
            self.assertEqual(run.call_args.args[:5], (cli, "--context", "study-training", "--namespace", name))
            item = json.loads(run.call_args.kwargs["payload"])
            item["metadata"].update(uid="uid-1", resourceVersion="1")
            res_st2 = labs.execute(target, "status", run=Mock(return_value=json.dumps(item)), profiles_dir=self.profiles)
            self.assertEqual(res_st2["details"]["phase"], "open")
            item["data"]["answer"] = "ready"
            labs.execute(target, "check", run=Mock(return_value=json.dumps(item)), profiles_dir=self.profiles)
            labs.execute(target, "cleanup", f"{target}:cleanup", run=Mock(return_value=json.dumps(item)), profiles_dir=self.profiles)

class ProvidersCliTests(unittest.TestCase):
    def test_cli_theory_and_rhcsa_plan(self):
        private = [["rhcsa", "plan"]] if (REPO_ROOT / "courses/rhcsa").is_dir() else []
        for cmd in (["theory", "plan"], ["theory", "status"], *private):
            proc = subprocess.run(
                [sys.executable, "-m", "providers", *cmd],
                cwd=str(REPO_ROOT),
                capture_output=True,
                text=True,
                timeout=15,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr or proc.stdout)
            data = json.loads(proc.stdout)
            self.assertTrue(data["ok"])
        bad = subprocess.run(
            [sys.executable, "-m", "providers", "theory", "bogus"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
            timeout=15,
        )
        self.assertEqual(bad.returncode, 2)
        self.assertFalse(json.loads(bad.stdout)["ok"])


if __name__ == "__main__":
    unittest.main()
