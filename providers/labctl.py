"""Control lab VMs via the Proxmox API: power actions and clean-snapshot rollback.

It talks to the Proxmox API with an API token belonging to a minimal-privilege
user (VM.Audit, VM.PowerMgmt, VM.Snapshot.Rollback on the lab VMs only).

What the browser can ask for is strictly bounded:
  - a VM name, which must be one of VMS in lab.conf
  - an action, which must be one of ACTIONS
The snapshot name is never supplied by the browser: it is fixed server-side.

Environment (set in the container or service, never committed):
  RHCSA_PVE_URL / STUDY_PVE_URL           https://pve.example.internal:8006
  RHCSA_PVE_NODE / STUDY_PVE_NODE         Proxmox node name (default "proxmox")
  RHCSA_PVE_TOKEN / STUDY_PVE_TOKEN       user@realm!tokenid=secret
  RHCSA_PVE_CA / STUDY_PVE_CA             CA file for Proxmox cert verification
  RHCSA_PVE_UI / STUDY_PVE_UI             Base URL for noVNC console links
  RHCSA_LAB_SNAPSHOT / STUDY_LAB_SNAPSHOT Snapshot name for rollback ("clean")
"""
import json
import os
from pathlib import Path
import re
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

ACTIONS = ("start", "shutdown", "reboot", "stop", "rollback")
TASK_TIMEOUT = 150  # seconds we wait for a Proxmox task
SHUTDOWN_TIMEOUT = 90  # seconds Proxmox waits for the guest to power off
_CONF_LINE_RE = re.compile(r'^(?:export\s+)?([A-Z_][A-Z0-9_]*)=(.*)$')


class LabError(Exception):
    def __init__(self, message, status=502):
        super().__init__(message)
        self.status = status


def _redact(text, token):
    raw = str(text)
    return raw.replace(token, "<redacted>") if token else raw


def _env_get(env, primary, fallback, default=""):
    val = env.get(primary)
    if val:
        return val
    val = env.get(fallback)
    if val:
        return val
    return default


def parse_pairs(text):
    """'vm1:310 vm2:311' -> {'vm1': '310', 'vm2': '311'}"""
    return dict(p.split(":", 1) for p in (text or "").split() if ":" in p)


def read_conf(path):
    """Parse plain KEY="value" lines safely without evaluating shell syntax."""
    conf = {}
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        raise LabError("Lab configuration file is unavailable.", 503)
    for raw in p.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        match = _CONF_LINE_RE.match(line)
        if not match:
            continue
        key, val = match.group(1), match.group(2).strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
            val = val[1:-1]
        conf[key] = val
    return conf


class Lab:
    def __init__(self, conf, env=None, opener=None, sleep=time.sleep):
        env = os.environ if env is None else env
        self.url = _env_get(env, "RHCSA_PVE_URL", "STUDY_PVE_URL").rstrip("/")
        self.node = _env_get(env, "RHCSA_PVE_NODE", "STUDY_PVE_NODE", "proxmox")
        self.token = _env_get(env, "RHCSA_PVE_TOKEN", "STUDY_PVE_TOKEN")
        self.ui = _env_get(env, "RHCSA_PVE_UI", "STUDY_PVE_UI", self.url).rstrip("/")
        self.snapshot = _env_get(env, "RHCSA_LAB_SNAPSHOT", "STUDY_LAB_SNAPSHOT", "clean")
        self.vms = {}
        for name, vmid in parse_pairs((conf or {}).get("VMS")).items():
            if re.fullmatch(r"[a-z0-9-]{1,30}", name) and re.fullmatch(r"[1-9][0-9]{2,8}", vmid):
                self.vms[name] = int(vmid)
        self.hosts = parse_pairs((conf or {}).get("VM_HOSTS"))
        self._sleep = sleep
        self._locks = {name: threading.Lock() for name in self.vms}
        if opener is None and self.url:
            ca = _env_get(env, "RHCSA_PVE_CA", "STUDY_PVE_CA")
            try:
                ctx = ssl.create_default_context(cafile=ca or None)
            except OSError:
                raise LabError("Cannot load the Proxmox CA. Check the web service certificate mount.", 503) from None
            if ca:
                # Some Proxmox CAs omit keyUsage extensions rejected by Python 3.13 strict mode.
                ctx.verify_flags &= ~ssl.VERIFY_X509_STRICT
            opener = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ctx))
        self._opener = opener

    @property
    def configured(self):
        return bool(self.url and self.token and self.vms)

    # ---- Proxmox API ----
    def call(self, method, path, params=None):
        data = urllib.parse.urlencode(params or {}).encode() if method == "POST" else None
        req = urllib.request.Request(
            f"{self.url}/api2/json/nodes/{self.node}{path}",
            data=data,
            method=method,
            headers={"Authorization": "PVEAPIToken=" + self.token},
        )
        try:
            with self._opener.open(req, timeout=20) as r:
                return json.loads(r.read()).get("data")
        except urllib.error.HTTPError as e:
            raise LabError(f"Proxmox said {e.code}: {_redact(e.reason, self.token)}") from None
        except (OSError, ValueError) as e:
            raise LabError(f"Proxmox does not answer: {_redact(e, self.token)}") from None

    def wait_task(self, upid):
        """Wait until a Proxmox task ends. Returns its exit status ('OK' when fine)."""
        path = "/tasks/" + urllib.parse.quote(upid, safe="") + "/status"
        waited = 0
        while waited < TASK_TIMEOUT:
            st = self.call("GET", path) or {}
            if st.get("status") == "stopped":
                return st.get("exitstatus") or "unknown"
            self._sleep(1)
            waited += 1
        return "still running"

    # ---- tracker helpers ----
    def console_url(self, name):
        q = urllib.parse.urlencode({
            "console": "kvm",
            "novnc": 1,
            "vmid": self.vms[name],
            "vmname": name,
            "node": self.node,
            "resize": "off",
        })
        return f"{self.ui}/?{q}"

    def vm_info(self, name):
        vmid = self.vms[name]
        info = {
            "name": name,
            "vmid": vmid,
            "host": self.hosts.get(name, ""),
            "console": self.console_url(name),
        }
        try:
            cur = self.call("GET", f"/qemu/{vmid}/status/current") or {}
            snaps = self.call("GET", f"/qemu/{vmid}/snapshot") or []
        except LabError as e:
            return {**info, "status": "unknown", "error": _redact(e, self.token), "snapshots": [], "clean": False}
        names = [
            {
                "name": s["name"],
                "time": s.get("snaptime"),
                "description": (s.get("description") or "").strip(),
            }
            for s in snaps
            if s.get("name") != "current"
        ]
        return {
            **info,
            "status": cur.get("qmpstatus") or cur.get("status") or "unknown",
            "uptime": cur.get("uptime") or 0,
            "lock": cur.get("lock") or "",
            "busy": self._locks[name].locked(),
            "snapshots": names,
            "clean": any(s["name"] == self.snapshot for s in names),
        }

    def status(self):
        if not self.configured:
            return {"configured": False, "vms": [], "snapshot": self.snapshot}
        return {"configured": True, "snapshot": self.snapshot, "vms": [self.vm_info(n) for n in self.vms]}

    def action(self, name, action):
        """Run one action and wait for it. Returns {ok, detail, vm}."""
        if not self.configured:
            raise LabError("Lab control is not set up on this server", 503)
        if not isinstance(name, str) or name not in self.vms:
            raise LabError("unknown VM", 404)
        if action not in ACTIONS:
            raise LabError("unknown action", 400)
        vmid = self.vms[name]
        lock = self._locks[name]
        if not lock.acquire(blocking=False):
            raise LabError(f"{name} is busy with another action", 409)
        try:
            if action == "rollback":
                upid = self.call("POST", f"/qemu/{vmid}/snapshot/{self.snapshot}/rollback", {"start": 1})
            elif action == "shutdown":
                upid = self.call("POST", f"/qemu/{vmid}/status/shutdown", {"timeout": SHUTDOWN_TIMEOUT})
            elif action == "reboot":
                upid = self.call("POST", f"/qemu/{vmid}/status/reboot", {"timeout": SHUTDOWN_TIMEOUT})
            else:
                upid = self.call("POST", f"/qemu/{vmid}/status/{action}")
            exit_status = self.wait_task(upid) if upid else "unknown"
            ok = exit_status == "OK"
            return {"ok": ok, "detail": "" if ok else exit_status, "vm": self.vm_info(name)}
        finally:
            lock.release()
