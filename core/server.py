"""Study Lab HTTP entry point. Native SSH and VM controls are opt-in."""
import base64
import contextlib
from contextvars import ContextVar
import errno
import hashlib
import hmac
import importlib.util
import json
import logging
import os
import fcntl
import gzip
from io import BytesIO
import re
import secrets
import shutil
import subprocess
import sys
import random
import stat
import threading
import time
import urllib.parse
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import tempfile
CORE = Path(__file__).resolve().parent
BASE = CORE.parent
sys.path[:0] = [str(p) for p in (CORE, CORE/"ai", CORE/"importer", BASE/"providers")]
import catalog
import academy
import covers
import pwa
import packages
import downloads
import reading
import shared_folder
if importlib.util.find_spec("exam"):
    import exam
else:  # the public edition does not carry the RHCSA course
    exam = None
import labctl
import labs
import backup
import cloud
import telegram_cfg
import provider
import devices
import hosts
import machines
import paths
import platforms
import proxmox
import software
import update
import reports

ROOT = catalog.ROOT/"rhcsa"
WEB = CORE/"web"
CONF = catalog.DATA/"private"/"lab.conf"
HOST = os.getenv("STUDY_BIND","127.0.0.1")
PROGRESS = Path(os.getenv("STUDY_PROGRESS_DIR",catalog.DATA/"progress"))
MEDIA = Path(os.getenv("STUDY_MEDIA_DIR",catalog.DATA/"media"))
MOUNTS = {"course":MEDIA/"rhcsa", "subs":catalog.SUBS/"rhcsa"}
SSH_OPTS = ["-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", "StrictHostKeyChecking=yes"]
if os.environ.get("RHCSA_SSH_KEY"):
    SSH_OPTS += ["-i", os.environ["RHCSA_SSH_KEY"], "-o", "IdentitiesOnly=yes"]
RUN_TIMEOUT = 90  # seconds per command
SETUP_TIMEOUT = 600  # scenario setup can pull a container image
STEP_TIMEOUT = 25  # seconds per scenario check step (on the VM)
MARKER_DIR = "/var/lib/rhcsa-scenarios"  # on the VM: one file per prepared scenario
MAX_PROGRESS = 5 * 1024 * 1024  # bytes; real progress is a few KB
_progress_lock = catalog.progress_lock
AUTH_COOKIE = "study_lab_auth"
AUTH_MAX_AGE = 180 * 24 * 3600  # seconds; change the token to log every browser out
MIN_TOKEN = 16


# ---- API login ----
def load_token(env=os.environ):
    """The shared API token from STUDY_API_TOKEN or STUDY_API_TOKEN_FILE.
    Returns (token or None, problem or None). A too short token counts as none."""
    token, src = env.get("STUDY_API_TOKEN"), "STUDY_API_TOKEN"
    path = env.get("STUDY_API_TOKEN_FILE")
    if not token and path:
        src = path
        try:
            token = Path(path).read_text(encoding="utf-8").strip()
            if os.stat(path).st_mode & (stat.S_IRWXG | stat.S_IRWXO):
                print(f"warning: {path} is readable by others, chmod 600 it", file=sys.stderr, flush=True)
        except OSError as e:
            return None, f"cannot read {path}: {e.strerror}"
    if not token:
        return None, "Empty token file" if path else None
    if len(token) < MIN_TOKEN:
        return None, f"the token in {src} is shorter than {MIN_TOKEN} characters"
    return token, None


def own_key(folder, env=os.environ):
    """With STUDY_AUTO_KEY=1 and no token, the first start makes a key and keeps it next to the progress."""
    if env.get("STUDY_AUTO_KEY") != "1" or env.get("STUDY_API_TOKEN") or env.get("STUDY_API_TOKEN_FILE"):
        return None
    path = Path(folder)/".access-key"
    if path.exists() and not path.stat().st_size:
        path.unlink(missing_ok=True)
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile("w", dir=path.parent, prefix=".access-key-") as f:  # mode 0600
            f.write(secrets.token_urlsafe(24)+"\n")
            f.flush()
            try:
                os.link(f.name, path)  # whole or not at all, and the first one wins
            except FileExistsError:
                pass
            except OSError:  # a disk without hard links
                path.write_text(Path(f.name).read_text())
                path.chmod(0o600)
    return path


def is_loopback(host):
    return host in ("localhost", "::1", "127.0.0.1")


def api_mode(host, token, problem=None, open_flag=False):
    """Private by default, even behind a local proxy. Only direct tests may opt out."""
    if token:
        return "auth"
    if problem:
        return "off"
    return "open" if is_loopback(host) and open_flag else "off"


def open_flag(env=os.environ):
    return (env.get("STUDY_API_OPEN") or "").strip() == "1"


def session_value(token):
    """What the cookie holds: derived from the token, never the token itself."""
    return hmac.new(token.encode(), b"study lab browser session", hashlib.sha256).hexdigest()


KEY_FILE = own_key(PROGRESS)
TOKEN, TOKEN_PROBLEM = load_token(dict(os.environ,STUDY_API_TOKEN_FILE=str(KEY_FILE)) if KEY_FILE else os.environ)
API_MODE = api_mode(HOST, TOKEN, TOKEN_PROBLEM, open_flag())


def read_conf():
    conf = {}
    try:
        for line in CONF.read_text(encoding="utf-8").splitlines():
            m = re.match(r'^\s*([A-Z0-9_]+)\s*=\s*"?([^"#]*)"?', line)
            if m:
                conf[m.group(1)] = m.group(2).strip()
    except OSError:
        pass
    for key in ("SERVER1_HOST", "SSH_USER", "VM_HOSTS"):
        if os.environ.get("RHCSA_" + key):
            conf[key] = os.environ["RHCSA_" + key]
    return conf


# ---- progress file ----
def read_progress(path):
    """Returns (state or None, hash or None)."""
    try:
        raw = path.read_bytes() if not path.is_symlink() else None
        if raw is None: return None,None
    except FileNotFoundError:
        return None, None
    try:
        state = json.loads(raw)
    except ValueError:
        state = None  # broken file (bad merge?): the hash still lets a client overwrite it
    return state, hashlib.sha256(raw).hexdigest()


def valid_state(state):
    return (isinstance(state, dict) and state.get("version") in (1, 2)
            and isinstance(state.get("videos", {}), dict))


def progress_writable(ident):
    """A course set aside stays aside. An offline browser must not create it again."""
    return bool(ident) and ident in catalog.metadata and not catalog.is_retired(ident)


def connector_notice(missing):
    """Both languages: whoever installed it may read the log in either."""
    if not missing:
        return ""
    return "Missing connector / Falta el conector: " + ", ".join(missing)


class CourseGone(Exception):
    pass


@contextlib.contextmanager
def _still(there):
    if there and not there():
        raise CourseGone
    yield


def write_progress(path,state, base, there=None):
    """Save state if nobody changed the file since the client loaded `base`.
    `there` is asked again with the lock held: the course may have just been deleted.
    Returns (saved, state, hash)."""
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with _progress_lock, _still(there), open(path.with_name(path.name+".lock"),"a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        cur_state, cur_hash = read_progress(path)
        if base != cur_hash:
            return False, cur_state, cur_hash
        # Sorted, indented JSON keeps git diffs small and readable.
        raw = (json.dumps(state, indent=1, sort_keys=True, ensure_ascii=False) + "\n").encode()
        if cur_hash and cur_state is None:
            # What cannot be read may still be mended by hand. It is set aside once, before writing over it.
            aside = path.with_name(f"{path.name}.damaged-{cur_hash[:12]}")
            if not aside.exists():
                with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
                    try:
                        with open(path,"rb") as damaged:
                            shutil.copyfileobj(damaged,tmp)
                        tmp.close()
                        os.replace(tmp.name,aside)
                    except BaseException:
                        Path(tmp.name).unlink(missing_ok=True)
                        raise
                logging.warning("Damaged progress kept as %s",aside.name)
        with tempfile.NamedTemporaryFile(dir=path.parent,delete=False) as tmp:
            try:
                tmp.write(raw)
                tmp.close()
                os.replace(tmp.name,path)
            except BaseException:
                Path(tmp.name).unlink(missing_ok=True)  # a full disk must not fill up with halves
                raise
        return True, state, hashlib.sha256(raw).hexdigest()


def target():
    if rhcsa_machines():
        return vm_label(vm_dest(EXAM_VM))
    c = read_conf()
    return f"{c.get('SSH_USER') or 'root'}@{c.get('SERVER1_HOST') or 'server1.example.com'}"


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


def find_command(kind, item_id, field="verify"):
    """Look up a command in the data files. Returns None if not found."""
    if kind == "challenge":
        items = load("challenges.json")
    elif kind == "ticket":
        items = load("tickets.json")
    elif kind == "mock":
        items = [t for m in load("mocks.json") for t in m["tasks"]]
    elif kind == "lab":
        items, field = load("labs.json"), "check" if field == "verify" else field
    else:
        return None
    for it in items:
        if it.get("id") == item_id:
            return it.get(field)
    return None


def run_remote(script, dest=None, timeout=RUN_TIMEOUT):
    """Run a bash script on the target over SSH. Returns a result dict."""
    if dest is None:
        dest = vm_dest(EXAM_VM) if rhcsa_machines() else target()
    if not isinstance(dest,str):
        return run_on_machine(script,dest,timeout)
    try:
        p = subprocess.run(["ssh", *SSH_OPTS, dest, "bash -s"], input=script,
                           capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"ok": False, "exit": None, "output": f"Timed out after {timeout}s", "target": dest, "raw": "", "reason":"timeout"}
    out = (p.stdout + p.stderr).strip()
    last = p.stdout.strip().splitlines()[-1] if p.stdout.strip() else ""
    if p.returncode==255:  # the connection broke, maybe halfway: this is not a wrong answer
        return {"ok":False,"exit":255,"reason":machines._reason(p.stderr),"output":out[-4000:],"target":dest,"raw":p.stdout}
    return {"ok": p.returncode == 0 and last == "OK", "exit": p.returncode, "output": out[-4000:], "target": dest,
            "raw": p.stdout}


# ---- the machines of RHCSA, chosen in the page among the connected ones ----
# lab.conf goes first. Without it, the learner says which machine is which, and the checks enter with the key of the app.
def rhcsa_can_choose():
    return API_MODE=="auth" and not LAB_ENABLED and os.getenv("STUDY_ENABLE_CHECKS")!="0" and not read_conf().get("VM_HOSTS")


_request_machines = ContextVar("request_machines",default=None)


def rhcsa_machines():
    """{VM of the course: connected machine}. Empty when none was chosen, or the work machine is gone."""
    pinned = _request_machines.get()
    if pinned is not None:
        return pinned
    if not rhcsa_can_choose():
        return {}
    try:
        picked = json.loads((machine_folder()/"rhcsa.json").read_text())
        found = {vm:machines.find(machine_folder(),picked[vm]) for vm in (EXAM_VM,HELPER_VM) if isinstance(picked.get(vm),str)}
    except (OSError,ValueError,AttributeError):
        return {}
    found = {vm:m for vm,m in found.items() if m and rhcsa_fits(m)}
    return found if EXAM_VM in found else {}


def rhcsa_fits(m):
    return not m.get("inside") and bool(m.get("seen")) and {"root","systemd"}<=set(m.get("caps") or [])


def rhcsa_blocked():
    """Why the chosen work machine cannot be used now: its user may have changed since it was chosen."""
    if not rhcsa_can_choose():
        return None
    try:
        ident = json.loads((machine_folder()/"rhcsa.json").read_text()).get(EXAM_VM)
    except (OSError,ValueError,AttributeError):
        return None
    m = machines.find(machine_folder(),ident) if isinstance(ident,str) else None
    if not m or rhcsa_fits(m):
        return None
    caps = m.get("caps") or []
    return {"reason":"inside" if m.get("inside") else "unseen" if not m.get("seen") else "root" if "root" not in caps else "systemd","machine":m["name"],"user":m.get("user") or ""}


def rhcsa_choose(body):
    rows = {m["id"]:m for m in machines.rows(machine_folder())}
    picked = {vm:body.get(key) for vm,key in ((EXAM_VM,"exam"),(HELPER_VM,"helper")) if body.get(key)}
    if not rhcsa_can_choose() or any(not isinstance(x,str) or x not in rows or not rhcsa_fits(rows[x]) for x in picked.values()) or len(set(picked.values()))<len(picked) or picked and EXAM_VM not in picked:
        return 409,{"error":"Choose a connected machine with administrator rights"}
    machines._write(machines._folder(machine_folder())/"rhcsa.json",json.dumps(picked)+"\n")
    return 200,{"ok":True}


def rhcsa_choices(chosen=None):
    """What the page offers when this server has no lab of its own."""
    if not rhcsa_can_choose():
        return {}
    now = {vm:m["id"] for vm,m in (rhcsa_machines() if chosen is None else chosen).items()}
    return {"machines":[dict(id=m["id"],name=m["name"],os=m.get("os") or "",fits=rhcsa_fits(m)) for m in machine_list()],
            "exam":now.get(EXAM_VM,""),"helper":now.get(HELPER_VM,""),"blocked":None if now else rhcsa_blocked()}


def vm_label(dest):
    return dest if isinstance(dest,str) else f'{dest["user"]}@{dest["host"]}' if dest else ""


def run_on_machine(script,m,timeout):
    if not m:
        return {"ok":False,"exit":255,"output":"Choose the helper machine in Lab VMs.","target":"","raw":""}
    try:
        raw, code = machines.remote(machine_folder(),m,f"export HOME=/root\ncd /root || exit 1\n{script}",timeout,root=True,with_status=True)
    except machines.MachineError as error:
        return {"ok":False,"exit":255,"reason":str(error),"output":f"The machine does not answer ({error}). Test it in Machines.","target":vm_label(m),"raw":""}
    last = raw.strip().splitlines()[-1] if raw.strip() else ""
    if code is None:
        return {"ok":False,"exit":None,"output":f"Timed out after {timeout}s","target":vm_label(m),"raw":"","reason":"timeout"}
    if code == 255:
        return {"ok":False,"exit":255,"output":raw.strip()[-4000:],"target":vm_label(m),"raw":raw,"reason":"unreachable"}
    return {"ok":code == 0 and last=="OK","exit":code,"output":raw.strip()[-4000:],"target":vm_label(m),"raw":raw}


def rhcsa_power():
    """{number: state} of the machines Study Lab made in its Proxmox."""
    return {x["id"]:x for x in proxmox.status(machine_folder()).get("vms",[])}


def endpoint(row):
    fields = ("id","host","port","user","hostkey","jump","inside","context")
    target = {k:row.get(k) for k in fields}
    if row.get("jump"):
        via = machines.find(machine_folder(),row["jump"])
        target["via"] = {k:via.get(k) for k in fields} if via else None
    return target


def rhcsa_target(m):
    # The ID survives edits. A tab that confirmed the old endpoint must refresh.
    return hashlib.sha256(json.dumps(endpoint(m),sort_keys=True).encode()).hexdigest()


def rhcsa_status():
    chosen = rhcsa_machines()
    power = rhcsa_power() if any(m.get("vm") for m in chosen.values()) else {}
    def one(item):
        name,m = item
        v = power.get(m.get("vm"))
        state = ("unknown" if v["state"] in ("","gone") else v["state"]) if v else ""
        row = dict(name=name,machine=m["id"],selection=rhcsa_target(m),vmid=m.get("vm") or "",label=m["name"],host=m["host"],port=m["port"],user=m["user"],console=v["console"] if v else "",snapshots=[{"name":"clean"}] if v and v["ready"] else [],clean=bool(v and v["ready"]),
                   actions=["start","shutdown","rollback"] if v else [])
        if m.get("jump"):
            try:
                via = machines.jump_host(machine_folder(),m["jump"])
                row["jump"] = {k:via[k] for k in ("user","host","port")}
            except machines.MachineError:
                row["jump"] = {}
        row["ssh"] = False
        if state in ("running",""):
            check = run_on_machine("echo OK\n",m,12)
            row["ssh"] = check["ok"]
            if check.get("reason"):
                row["reason"] = check["reason"]
        return dict(row,status=state or ("running" if row["ssh"] else "unknown"))
    with ThreadPoolExecutor(max_workers=2) as pool:
        rows = list(pool.map(one,chosen.items()))
    return {"configured":True,"chosen":True,"snapshot":"clean","vms":rows,"roles":{EXAM_VM:"exam",HELPER_VM:"helper"},"choices":rhcsa_choices(chosen)}


def rhcsa_action(name,action,machine=None):
    """Switch on, off and back to clean: only what Study Lab made. It waits, like the lab of the server."""
    m = rhcsa_machines().get(name) if isinstance(name,str) else None
    kind = {"start":"start","shutdown":"stop","rollback":"reset"}.get(action) if isinstance(action,str) else None
    if not m or not kind or not m.get("vm"):
        return 400,{"error":"unknown action"}
    if machine!=m["id"]:
        return 409,{"error":"The selected machine changed. Refresh Lab VMs."}
    try:
        job = proxmox.act(machine_folder(),{"action":kind,"vm":m["vm"],"confirm":m["vm"]},track=True)
    except machines.MachineError as error:
        return 200,{"ok":False,"detail":str(error)}
    end = time.monotonic()+240
    while job.get("state")=="running" and time.monotonic()<end:
        time.sleep(0.5)
    done = dict(job)
    ok = done.get("state")=="done"
    return 200,{"ok":ok,"detail":"" if ok else done.get("error") or "still running"}


# ---- scenarios (data/scenarios.json, built by tools/build_scenarios.py) ----
def find_scenario(item_id):
    try:
        items = load("scenarios.json")
    except OSError:
        return None
    for it in items:
        if it.get("id") == item_id:
            return it
    return None


def scenario_target(sc):
    """user@host for the VM a scenario runs on. VM_HOSTS in lab.conf maps the
    VM names to addresses ("vm1:192.0.2.10 vm2:192.0.2.11")."""
    if rhcsa_machines():
        return vm_dest(sc.get("vm") or EXAM_VM)
    c = read_conf()
    hosts = dict(pair.split(":", 1) for pair in (c.get("VM_HOSTS") or "").split() if ":" in pair)
    vm = sc.get("vm") or "rhel2"
    return f"{c.get('SSH_USER') or 'root'}@{hosts.get(vm, vm)}"


def b64(text):
    return base64.b64encode(text.encode()).decode()


def marker(sc):
    return f"{MARKER_DIR}/{sc['id']}"


def setup_script(sc):
    """The scenario setup, then a marker file so the checks know it ran."""
    return (f"echo {b64(sc['setup'])} | base64 -d | bash || {{ echo 'Setup failed'; exit 1; }}\n"
            f"mkdir -p {MARKER_DIR} && date +%s > {marker(sc)}\necho OK\n")


def check_steps(sc):
    """All steps of a scenario: the built-in "was it prepared" step first."""
    first = {"label": "The scenario was prepared on this VM (Prepare button)",
             "cmd": f"[ -f {marker(sc)} ]"}
    return [first, *sc["checks"]]


def check_script(sc):
    return steps_script(check_steps(sc))


def steps_script(steps):
    """One bash script that runs every step by itself and prints, per step,
    '@@STEP <n> <exit code>' followed by the step output and '@@END'.
    Commands travel base64-encoded so no quoting can break them."""
    lines = []
    for i, step in enumerate(steps):
        lines.append(f"out=$(timeout {STEP_TIMEOUT} bash -c \"$(echo {b64(step['cmd'])} | base64 -d)\" 2>&1 </dev/null); "
                     f"rc=$?; printf '@@STEP %d %d\\n%s\\n@@END\\n' {i} \"$rc\" \"$out\"")
    return "\n".join(lines) + "\n"


def parse_steps(sc, stdout):
    return parse_step_results(check_steps(sc), stdout)


def parse_step_results(all_steps, stdout):
    """Turn the output of steps_script into [{label, ok, output}]. A step that
    printed nothing (SSH died half way) counts as failed."""
    found = {}
    for m in re.finditer(r"^@@STEP (\d+) (\d+)\n(.*?)\n?@@END$", stdout, re.S | re.M):
        found[int(m.group(1))] = (m.group(2) == "0", m.group(3).strip()[-600:])
    steps = []
    for i, step in enumerate(all_steps):
        ok, out = found.get(i, (False, "not run"))
        steps.append({"label": step["label"], "ok": ok, "output": "" if ok else out})
    return steps


def grading_error(result):
    if result["exit"] == 255 and result["output"].strip() in ("", "OK"):
        return "SSH failed. Test the connection in Machines and retry."
    return result["output"][-300:] or "Check interrupted. Please retry."


def run_scenario(sc, action):
    dest = scenario_target(sc)
    if action == "setup":
        r = run_remote(setup_script(sc), dest, SETUP_TIMEOUT)
        return {"ok": r["ok"], "output": r["output"], "target": vm_label(dest)}
    r = run_remote(check_script(sc), dest, RUN_TIMEOUT + STEP_TIMEOUT * len(sc["checks"]))
    if r["exit"] != 0:
        return {"ok":False, "steps":[], "target":vm_label(dest), "error":grading_error(r)}
    steps = parse_steps(sc, r.pop("raw", ""))
    res = {"ok": all(s["ok"] for s in steps), "steps": steps, "target": vm_label(dest)}
    return res


# ---- lab VMs (tools/labctl.py) ----
_lab = None
_lab_guard = threading.Lock()


def lab():
    global _lab
    with _lab_guard:
        if _lab is None:
            _lab = labctl.Lab(read_conf())
        return _lab


def vm_dest(name):
    """Where a VM of the course is: user@host of lab.conf, or the connected machine that was chosen for it."""
    if (chosen := rhcsa_machines()):
        return chosen.get(name) or {}
    c = read_conf()
    hosts = labctl.parse_pairs(c.get("VM_HOSTS"))
    return f"{c.get('SSH_USER') or 'root'}@{hosts.get(name, name)}"


def ssh_ready(dest, timeout=8):
    try:
        return subprocess.run(["ssh", *SSH_OPTS, dest, "true"], capture_output=True, timeout=timeout).returncode == 0
    except subprocess.TimeoutExpired:
        return False


def lab_status():
    st = lab().status()
    running = [vm for vm in st["vms"] if vm.get("status") == "running"]
    with ThreadPoolExecutor(max_workers=4) as pool:
        for vm, ok in zip(running, pool.map(lambda v: ssh_ready(vm_dest(v["name"])), running)):
            vm["ssh"] = ok
    st["roles"] = {EXAM_VM: "exam", HELPER_VM: "helper"}
    return st


# ---- exam simulator (tools/exam.py) ----
EXAM_VM = "rhel2"  # where the tasks are done
HELPER_VM = "rhel1"  # NFS and time server for some tasks


def exam_consts():
    if (chosen := rhcsa_machines()):
        return {"helper_ip":chosen.get(HELPER_VM,{}).get("host",HELPER_VM),"server_ip":chosen[EXAM_VM]["host"]}
    hosts = labctl.parse_pairs(read_conf().get("VM_HOSTS"))
    return {"helper_ip": hosts.get(HELPER_VM, HELPER_VM), "server_ip": hosts.get(EXAM_VM, EXAM_VM)}


def exam_objectives():
    return {o["id"] for g in load("ex200-objectives.json")["groups"] for o in g["objectives"]}


def run_exam(body):
    """Returns (status, json). The exam is rebuilt from seed, size, focus and
    console every time: no command ever comes from the browser."""
    action = body.get("action")
    if action not in ("new", "setup", "grade", "review"):
        return 400, {"error": "action must be new, setup, grade or review"}
    if exam is None:
        return 503, {"error": "no exam bank on this server"}
    try:
        bank = exam.load_bank(ROOT/"data"/"exam-bank.json")
    except (OSError, ValueError):
        return 503, {"error": "no exam bank on this server"}
    seed = body.get("seed")
    if action == "new" and seed is None:
        seed = random.SystemRandom().randrange(1, exam.MAX_SEED)
    size, focus, console = body.get("size"), body.get("focus") or [], body.get("console", False)
    if not exam.valid_request(bank, exam_objectives(), seed, size, focus, console):
        return 400, {"error": "bad exam request"}
    tasks = exam.generate(bank, seed, size, focus, console, exam_consts())
    pub = exam.public(bank, tasks, seed, size, focus, console)
    if action == "new":
        return 200, {**pub, "vm": EXAM_VM, "helperVm": HELPER_VM}
    if body.get("bank") != pub["bank"]:
        return 409, {"error": "The exam bank changed since this exam was built. Start a new exam."}
    dest = vm_dest(EXAM_VM)
    if action == "review":
        return 200, {"solutions": exam.solutions(tasks)}
    if action == "setup":
        helper = exam.helper_script(tasks)
        if helper:
            r = run_remote(helper, vm_dest(HELPER_VM), SETUP_TIMEOUT)
            if not r["ok"]:
                return 200, {"ok": False, "output": r["output"], "target": r["target"],
                             "where": "helper"}
        r = run_remote(exam.setup_script(bank, tasks, seed), dest, SETUP_TIMEOUT)
        return 200, {"ok": r["ok"], "output": r["output"], "target": vm_label(dest), "where": "exam"}
    steps = exam.grade_steps(tasks, seed)
    r = run_remote(steps_script(steps), dest, RUN_TIMEOUT + STEP_TIMEOUT * len(steps))
    if r["exit"] != 0:
        return 200, {"prepared":False, "target":vm_label(dest), "error":grading_error(r)}
    res = exam.score(tasks, steps, parse_step_results(steps, r.pop("raw", "")))
    res["target"] = vm_label(dest)
    return 200, res


CHECKS_ENABLED = API_MODE=="auth" and os.getenv("STUDY_ENABLE_CHECKS")=="1"
LAB_ENABLED = API_MODE=="auth" and os.getenv("STUDY_ENABLE_RHCSA_LABS")=="1"
IMPORT = {"/api/import/"+x for x in ("video","draft","publish","review","fill","proposal","brief","revise","confirm","reload","drafts","open","discard","scan","plan","job","example","aside","restore","delete","library",*catalog.FIND)}
# Both interfaces use one stylesheet and one icon set. The alias keeps them inside the offline scope.
SHARED = {"/portable/report.js":["report.js"],"/portable/shell.css":["style.css"],"/portable/living.css":["living.css"],"/portable/session.css":["session.css"],"/portable/icons.js":["icons.js"],"/portable/academy.js":["academy.js"],"/portable/survey.js":["survey.js"],
          "/portable/photos.js":["photos.js"],"/portable/finder.js":["finder.js"],"/portable/grade.js":["grade.js"],"/portable/coach.js":["coach.js"],"/portable/flow.js":["flow.js"],"/portable/living.js":["living.js"],"/portable/session.js":["session.js"]}
# The app travels compressed, and the address of each file says which one it is. The browser keeps it until it changes.
SHELL = {".js":"text/javascript; charset=utf-8",".css":"text/css; charset=utf-8",".html":"text/html; charset=utf-8",".json":"application/json"}
_shell,_shell_lock,SHELL_MAX = {},threading.Lock(),32_000_000


def shell_file(path):
    """(mark of its content, bytes, compressed) of a file of the page or of the data of a course."""
    info = os.stat(path)
    stamp = info.st_mtime_ns,info.st_ctime_ns,info.st_ino,info.st_size
    with _shell_lock:
        kept = _shell.pop(path,None)
        if kept and kept[0]==stamp:
            _shell[path] = kept  # the last one used goes last
            return kept[1]
    raw = Path(path).read_bytes()  # outside the lock: a large course does not hold up the rest
    kept = (stamp,(hashlib.sha256(raw).hexdigest()[:16],raw,gzip.compress(raw,6,mtime=0)))
    with _shell_lock:
        _shell[path] = kept
        room = SHELL_MAX-sum(len(raw)+len(small) for _,(_,raw,small) in _shell.values())
        while room<0:  # the oldest leave when there is no room
            _,(_,raw,small) = _shell.pop(next(iter(_shell)))
            room += len(raw)+len(small)
    return kept[1]


_REF = re.compile(r'(<(?:script|link)\b[^>]*?\b(?:src|href)=")([\w/-]+\.(?:js|css))(")')
# Free photos and fonts of the app. The login page needs them too.
ASSET = re.compile(r"/portable/(photos/[a-z]+(-s)?\.webp|fonts/[a-z]+\.woff2)")
COVER = re.compile(r"/portable/covers/([a-z0-9][a-z0-9_-]{0,62})/([a-z0-9-]+\.[a-z]+)")
LIMITS = {"/api/import/udemy":8_000_000,"/api/telegram":64_000,"/api/import/video":710_000,"/api/study":64_000,"/api/progress":MAX_PROGRESS,"/api/import/draft":22_000_000,"/api/import/reload":22_000_000,"/api/import/proposal":4_000_000,
          "/api/import/fill":2_500_000,"/api/import/review":64_000,"/api/import/seek":64_000,"/api/import/page":900_000,"/api/import/bring":64_000,
          "/api/labs":100_000,"/api/cover":2_100_000,"/api/import/library":16_000}
ALLOWED = {"localhost","127.0.0.1","[::1]"} | set(os.getenv("STUDY_HOSTS","").split(","))


def shelf():
    return PROGRESS/".covers"


def places():
    """What the private copy holds: courses, progress and covers."""
    return catalog.ROOT,PROGRESS,shelf()


def machine_folder():
    return PROGRESS/".machines"


_discovered = [0.0]
_discovering = threading.Lock()


def machine_list(wait=False):
    """Connected machines. The one that comes with the installation joins by itself."""
    link = os.getenv("STUDY_LINK_DIR")
    if link and (wait or time.monotonic()-_discovered[0]>10) and _discovering.acquire(blocking=wait):
        try:
            machines.discover(machine_folder(),link)
            _discovered[0] = time.monotonic()
        finally:
            _discovering.release()
    return machines.rows(machine_folder())


def machine_api(body=None):
    """Returns (status, json). Errors are short codes that the page explains."""
    folder = machine_folder()
    if body is None:
        return 200,{"machines":[machines.public(m) for m in machine_list()],"key":machines.authorized_line(folder),
                    "command":machines.enroll_command(folder),"bundled":bool(os.getenv("STUDY_LINK_DIR")),
                    "plan":[dict(x,what=x["what"]["software"]) for x in software.plan(folder)],"catalogue":software.catalogue(),"platforms":hosts.catalogue(),"guides":hosts.GUIDES}
    action,ident = body.get("action"),body.get("id")
    if os.getenv("STUDY_ENABLE_CHECKS")=="0" and (action in ("add","edit","rediscover","test","inside","enter","reset") or (action=="scan" and body.get("jump"))):
        return 403,{"error":"off"}
    try:
        if action=="scan":
            return 200,machines.scan(body.get("host"),body.get("port",22),folder=folder,jump=body.get("jump"))
        if action=="rediscover" and os.getenv("STUDY_LINK_DIR"):
            machines._write(machines._folder(folder)/"ignored-lab","")
            machine_list(wait=True)
            return 200,{"ok":True}
        if action=="plan":
            software.want(folder,body)
            return 200,{"ok":True}
        if action=="unplan":
            software.forget(folder,body.get("name"))
            return 200,{"ok":True}
        if action=="add":
            return 200,{"machine":machines.public(machines.add(folder,body))}
        if not isinstance(ident,str):
            raise machines.MachineError("unknown")
        if action=="edit":
            return 200,{"machine":machines.public(machines.edit_connection(folder,ident,body))}
        if action=="test":
            return 200,{"machine":machines.public(machines.test(folder,ident))}
        if action in ("inside","enter"):
            if action=="inside":
                return 200,{"inside":machines.look_inside(folder,ident)}
            if type(body.get("sudo")) is not bool or not isinstance(body.get("cluster"),str):
                raise machines.MachineError("unknown")
            return 200,{"machine":machines.public(machines.add_inside(folder,ident,body.get("kind"),body.get("name"),sudo=body["sudo"],cluster=body["cluster"]))}
        if action=="remove":
            machines.remove(folder,ident)
            return 200,{"ok":True}
        if action=="reset":
            if body.get("confirm")!=ident:
                raise machines.MachineError("unknown")
            return 200,{"machine":machines.public(machines.reset(folder,ident))}
    except machines.MachineError as error:
        return 409,{"error":str(error)}
    return 400,{"error":"action"}


def device_api(body=None):
    """Same gate as the machines: login, and nothing runs when checks are switched off."""
    if os.getenv("STUDY_ENABLE_CHECKS")=="0":
        return 403,{"error":"off"}
    folder = machine_folder()
    if body is None:
        return 200,{"devices":[devices.public(d) for d in devices.rows(folder)],"catalogue":platforms.catalogue()}
    action = body.get("action")
    try:
        if action=="recipe":
            return 200,devices.recipe(folder,body.get("platform"),body.get("user") or "")
        if action=="scan":
            return 200,devices.scan(body.get("host"),body.get("port") or 22,bool(body.get("old")))
        if action=="add":
            return 200,{"device":devices.public(devices.add(folder,body))}
        if action=="test":
            if not isinstance(body.get("id"),str):
                raise machines.MachineError("unknown")
            return 200,{"device":devices.public(devices.test(folder,body["id"]))}
        if action=="remove":
            if not isinstance(body.get("id"),str):
                raise machines.MachineError("unknown")
            devices.remove(folder,body["id"])
            return 200,{"ok":True}
    except machines.MachineError as error:
        return 409,{"error":str(error)}
    return 400,{"error":"action"}


def lost_devices(config):
    """Platforms whose device, chosen for this course, is no longer connected. Another one never takes its place by itself."""
    if API_MODE!="auth" or os.getenv("STUDY_ENABLE_CHECKS")=="0":
        return []
    here = {(d["platform"],d["id"]) for d in devices.rows(machine_folder()) if d.get("seen")}
    return [k for k,v in ((config or {}).get("devices") or {}).items() if (k,v) not in here]


def picked_devices(config):
    """One connected device per platform: the one this course chose, or the last one that answered when it chose none."""
    if API_MODE!="auth" or os.getenv("STUDY_ENABLE_CHECKS")=="0":
        return {}
    groups = {}
    for d in devices.rows(machine_folder()):
        if d.get("seen"):
            groups.setdefault(d["platform"],[]).append(d)
    chosen = (config or {}).get("devices") or {}
    gear = {}
    for platform,group in groups.items():
        want = chosen.get(platform)
        d = next((d for d in group if d["id"]==want),None) if want else max(group,key=lambda d:d.get("seen") or 0)
        if d:
            gear[platform] = d
    return gear


def _with_gear(config):
    gear,lost = picked_devices(config),lost_devices(config)
    if not gear and not lost:
        return config
    caps = [c for c in config.get("caps") or [] if c not in lost]
    mapping = {k:v for k,v in (config.get("devices") or {}).items() if k not in lost}
    for platform,d in gear.items():
        mapping[platform] = d["id"]
        if platform not in caps:
            caps.append(platform)
    config = dict(config,caps=caps,devices=mapping)
    if config.get("mode")=="theory" and gear:
        config["configured"] = True
    return config


def look_for_update():
    try:
        update.check()
    except Exception:
        logging.exception("Updates")


def restart():
    """core/start.py is waiting for this code. The page gets its answer first."""
    time.sleep(1.5)
    logging.shutdown()
    os._exit(update.RESTART)


_changing = threading.Lock()


def change_version(action):
    if action=="check":
        update.check(True)
        return update.status()
    # Two windows at once: the second one finds the step of the first.
    with _changing:
        return _change_version(action)


def _change_version(action):
    if action in ("install","back"):
        # What takes minutes on another machine would be cut in half.
        if proxmox.current(machine_folder()).get("state")=="running" or (catalog.job or {}).get("state")=="working":
            raise update.UpdateError("busy")
        if update.status()["step"]:
            raise update.UpdateError("busy")
        # Neither a copy that is being made nor one that would begin now. The restart lets it go.
        if not backup.lock.acquire(blocking=False):
            raise update.UpdateError("busy")
        def work():
            try:
                restart() if action=="back" else update.install(restart)
            except update.UpdateError:
                pass
            finally:
                backup.lock.release()
        try:
            if action=="back":
                update.back()
            else:
                update.allowed()
                update._step("download")
            threading.Thread(target=work,daemon=True).start()
        except BaseException:
            backup.lock.release()
            raise
    else:
        raise update.UpdateError("action")
    return update.status()


def lab_target(ident):
    """The environment of a course. While nothing was chosen, the first connected machine that can do its exercises."""
    folder,provider = PROGRESS/".labs",catalog.metadata[ident]["labProvider"]
    config = labs.load(folder,ident,provider)
    saved_devices = config.get("devices")
    chosen = (folder/(ident+".json")).is_file()
    if API_MODE!="auth" or (chosen and config["mode"]!="machine"):
        return _with_gear(config),None
    known = [m for m in machine_list() if m["seen"]]
    m = next((x for x in known if x["id"]==config.get("machine")),None) if chosen else max(known,key=lambda x:len(x["caps"]),default=None)
    if not m:
        config = config if not chosen else dict(config,configured=False,caps=[])
        return _with_gear(config),None
    # An empty list is what the page sends for "whatever that machine can do".
    caps = [c for c in m["caps"] if not (chosen and config["caps"]) or c in config["caps"]]
    merged = dict(mode="machine",machine=m["id"],caps=caps,configured=True)
    if saved_devices:
        merged["devices"] = saved_devices
    return _with_gear(merged),m


_spoken = {}
_lab_config_lock = threading.Lock()


def course_labs(ident,body=None):
    """Target settings and state checks for generic courses. Returns (status, json)."""
    course = catalog.courses[ident]
    rows = catalog.visible_labs(course)
    with _lab_config_lock:
        if body is not None and body.get("action")=="configure":
            if body.get("previous") != lab_target(ident)[0]:
                return 409,{"error":"machine-selection"}
            labs.save(PROGRESS/".labs",ident,body.get("config"))
        config,machine = lab_target(ident)
        lost = lost_devices(labs.load(PROGRESS/".labs",ident,catalog.metadata[ident]["labProvider"]))
        gear = {k:d for k,d in picked_devices(config).items() if k not in lost}
    # Bind confirmation to the destinations shown in this tab, including automatic picks.
    def selection(lab):
        # Ignore equipment for other exercises, but retain the privilege level
        # and anything that changes where the setup or checks would run.
        checks,setup = lab["checks"],lab.get("setup",[])
        used = {c["on"] for c in checks if labs._elsewhere(c,gear)}
        used.update(c["on"] for c in setup if c["type"]=="table" and c["on"] in gear)
        target = None
        if any(labs._linux_setup(c,gear) for c in setup) or any(
                labs._on_linux(c) and not labs._elsewhere(c,gear) for c in checks):
            target = {k:config.get(k) for k in ("mode","guest","hostname","context","container")}
            target["root"] = "root" in config.get("caps",[])
            target["machine"] = endpoint(machine) if machine else None
        # The open tab confirmed these steps. A later edit of the course must
        # not reuse that confirmation to prepare or grade a different definition.
        bound = {"where":[ident,lab["id"],target,{k:endpoint(gear[k]) for k in used}],
                 "setup":setup,"checks":checks}
        return hashlib.sha256(json.dumps(bound,sort_keys=True).encode()).hexdigest()
    # Connecting a machine, or a piece of equipment, is the permission to use it.
    # STUDY_ENABLE_CHECKS=0 forbids it on this server.
    direct = CHECKS_ENABLED or ((machine is not None or bool(gear)) and os.getenv("STUDY_ENABLE_CHECKS")!="0")
    if body is not None and body.get("action")!="configure":
        lab = next((x for x in rows if x["id"]==body.get("lab")),None)
        if not lab:
            return 404,{"error":"unknown lab"}
        if body.get("action")=="script":
            return 200,{"script":labs.script(lab),"orders":labs.orders(lab)}
        if body.get("action")=="grade":
            return 200,labs.grade(lab,body.get("output"))
        if body.get("action") in ("run","prepare"):
            if not direct:
                return 403,{"error":"Direct checks are disabled on this server"}
            if body.get("confirm")!=f"{ident}:{lab['id']}":
                return 400,{"error":"Confirmation required"}
            if body.get("selection")!=selection(lab):
                return 409,{"error":"machine-selection"}
            if config["mode"]=="machine" and not machine:
                return 409,{"error":"machine-unknown"}
            remote = (lambda script,timeout,root: machines.remote(machine_folder(),machine,script,timeout,root)) if machine else None
            try:
                result = labs.execute(lab,config,remote=remote,gear=gear,folder=machine_folder()) if body["action"]=="run" else labs.prepare(lab,config,remote,gear=gear,folder=machine_folder())
                return 200,result
            except machines.MachineError as error:
                return 409,{"error":"machine-"+str(error)}
        raise ValueError("action")
    suggested = []
    path_sw = paths.software_for(catalog.metadata[ident].get("path"))
    if _spoken.get(ident,(None,))[0] is not course:  # the same course says the same: it is read once
        _spoken[ident] = course,software.suggest(course)
    for sid in [*path_sw,*_spoken[ident][1]]:
        if sid in suggested or sid not in software.SOFTWARE:
            continue
        rival = software.SOFTWARE[sid].get("rival")
        if rival and rival in suggested:
            continue
        suggested.append(sid)
    return 200,{"selection":{l["id"]:selection(l) for l in rows},"config":config,"caps":labs.CAPS,"machineCaps":labs.machine_caps(),"remedy":{c:labs.remedy(c) for c in labs.CAPS},"defaults":labs.DEFAULT_CAPS,"direct":direct,
                "suggest":suggested,"machine":machines.public(machine) if machine else None,"canConnect":API_MODE=="auth",
                "devices":{k:devices.public(d) for k,d in gear.items()},"lost":lost,
                "labs":{x["id"]:labs.availability(x,config) for x in rows}}


def front_machine(ident):
    """The machine this course practises on, by name. The front page works without it."""
    if catalog.metadata[ident].get("native") or ident not in catalog.courses:
        return None
    try:
        machine = lab_target(ident)[1]
    except (OSError,ValueError,KeyError,TypeError):
        return None
    return {k:machine.get(k) for k in ("name","source")} if machine else None


class Handler(SimpleHTTPRequestHandler):
    requested_course = None
    asked_mark = None
    kept = False  # whether the browser may keep this answer
    timeout = 20

    def __init__(self,*args,**kwargs):
        super().__init__(*args,directory=str(WEB),**kwargs)

    def parse_request(self):
        if not super().parse_request():
            return False
        hosts = self.headers.get_all("Host",[])
        if len(hosts)!=1 or re.sub(r":\d+$","",hosts[0].lower()) not in ALLOWED:
            self.send_error(403)
            return False
        path,_,query = self.path.partition("?")
        default = "rhcsa" if catalog.metadata.get("rhcsa",{}).get("native") else None
        ids = urllib.parse.parse_qs(query,keep_blank_values=True).get("course",[default])
        self.path = path
        # A course set aside still has its page, so it can be brought back. Its files do not.
        retired = len(ids)==1 and ids[0] is not None and catalog.is_retired(ids[0])
        # A page left open on a course that is gone is told so, and keeps to itself what it had.
        gone = path=="/api/progress" and len(ids)==1 and catalog.ID.fullmatch(ids[0] or "")
        if len(ids)!=1 or (ids[0] is not None and ids[0] not in catalog.metadata and not retired and not gone) or (ids[0] is None and path=="/api/progress"):
            self.send_error(404)
            return False
        self.asked_mark,self.kept = urllib.parse.parse_qs(query).get("v",[None])[0],False
        self.requested_course = ids[0] if "course" in urllib.parse.parse_qs(query,keep_blank_values=True) else None
        self.course = ids[0] or ""
        self.today = urllib.parse.parse_qs(query).get("today",[None])[0]
        self.native = catalog.metadata.get(self.course,{}).get("native",False)
        self.progress = PROGRESS/(self.course+".json")
        return True

    def do_HEAD(self):
        if self.path in pwa.PATHS and self.path != pwa.OFFLINE:
            return pwa.serve(self,self.requested_course)
        if self.path.startswith("/api/"):
            return self.send_error(405)
        return super().do_HEAD()

    def log_message(self, fmt, *args):
        if getattr(self,"path","").startswith("/api/reports"):
            return
        # Keep the terminal quiet for video chunks; log API calls and errors.
        if "/api/" in getattr(self,"path","") or (len(args)>1 and str(args[1])[:1] in "45"):
            super().log_message(fmt, *args)

    # ---- static files with Range support ----
    def translate_path(self, path):
        raw = urllib.parse.unquote(path)
        fields = SHARED.get(raw) or raw.lstrip("/").split("/")
        if raw=="/":
            fields=["index.html"]
        if any(f in ("",".","..") or f.startswith(".") or "\x00" in f or "\\" in f for f in fields):
            return ""
        first=fields[0]
        if first=="courses":
            if len(fields)<3 or fields[1] not in catalog.metadata:
                return ""
            base=catalog.ROOT/fields[1]
            fields=fields[2:]
            if fields!=["course-meta.json"] and fields[0] not in ("data","diagrams"):
                return ""
        elif first in ("data","diagrams"):
            base = catalog.ROOT/self.course
        elif first=="recordings":
            if (len(fields)!=2 or self.course not in catalog.metadata
                    or not catalog.recordings.MEDIA.fullmatch(fields[1])
                    or (catalog.ROOT/self.course).is_symlink()):
                return ""
            base = catalog.ROOT/self.course/".recordings"
            fields = fields[1:]
        elif first in MOUNTS:
            base = (MEDIA if first=="course" else catalog.SUBS)/self.course
            fields=fields[1:]
        else:
            base = WEB
        full=base.joinpath(*fields)
        if not full.resolve().is_relative_to(base.resolve()) or base.is_symlink() or any(base.joinpath(*fields[:i]).is_symlink() for i in range(1,len(fields)+1)):
            return ""
        if first in MOUNTS and full.suffix.lower() not in (".mp4",".webm",".vtt",".mp3",".srt",".ogg"):
            return ""
        if first in ("courses","data","diagrams") and full.suffix.lower() not in (".json",".svg",".png"):
            return ""
        return str(full) if full.is_file() else ""

    def send_shell(self,path,kind):
        """A page, a script, a style or the data of a course. A page names each file with its mark, so an old one is never used."""
        mark,raw,small = shell_file(path)
        if kind==".html":
            def named(m):
                file = self.translate_path(urllib.parse.urljoin(self.path,m[2]))
                return m[1]+m[2]+("?v="+shell_file(file)[0] if file else "")+m[3]
            raw = _REF.sub(named,raw.decode()).encode()
            small = gzip.compress(raw,6,mtime=0)
        self.kept = kind in (".js",".css") and self.asked_mark==mark
        zipped = re.search(r"\bgzip\b(?!\s*;\s*q=0(?:\.0*)?\s*(?:,|$))",self.headers.get("Accept-Encoding") or "")
        body = small if zipped else raw
        self.send_response(200)
        self.send_header("Content-Type",SHELL[kind])
        self.send_header("Vary","Accept-Encoding")
        if zipped:
            self.send_header("Content-Encoding","gzip")
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        return BytesIO(body)

    def send_head(self):
        if self.path.startswith("/c/"):
            ident = self.path[3:]
            if ident not in catalog.metadata:
                self.send_error(404)
                return None
            self.send_response(302)
            self.send_header("Location",("/index.html" if self.authorized() else "/login.html")+"?course="+ident)
            self.send_header("Cache-Control","no-store")
            self.end_headers()
            return None
        if self.path in ("/portable/index.html","/index.html","/") and not self.authorized() and API_MODE=="auth":
            self.send_response(302)
            self.send_header("Location","/login.html"+("?course="+self.requested_course if self.requested_course else "?academy" if self.path=="/portable/index.html" else ""))
            self.end_headers()
            return None
        # The front door is the academy. RHCSA opens only when it is asked for by name.
        if self.path in ("/","/index.html") and not (self.native and self.requested_course):
            self.send_response(302)
            dest = "/portable/index.html"
            if self.requested_course:
                dest += "?course=" + urllib.parse.quote(self.course,safe="")
            self.send_header("Location", dest if self.authorized() else "/login.html")
            self.end_headers()
            return None
        if not self.authorized() and not ASSET.fullmatch(self.path) and self.path not in ("/","/index.html","/login.html","/style.css","/language.js","/language-default.js","/app.js","/logic.js","/grade.js","/study-features.js","/icons.js","/icon.svg","/favicon.ico","/portable/icon.svg","/portable/favicon.ico","/portable/touch-icon.png","/icon-192.png"):
            self.send_error(401)
            return None
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not path:
            self.send_error(404)
            return None
        if self.path=="/language-default.js":
            own = '/^es\\b/i.test(navigator.language) ? "es" : "en"' if catalog.AUTO else json.dumps(catalog.LANGUAGE)
            data = ("window.STUDY_DEFAULT_LANGUAGE = "+own+";\n").encode()
            self.send_response(200)
            self.send_header("Content-Type","text/javascript")
            self.send_header("Content-Length",str(len(data)))
            self.end_headers()
            return BytesIO(data)
        if not rng and (kind := os.path.splitext(path)[1]) in SHELL and (kind==".json" and os.path.getsize(path)<8_000_000 or Path(path).is_relative_to(WEB)):
            try:
                return self.send_shell(path,kind)
            except OSError:  # it went away between looking for it and reading it
                self.send_error(404)
                return None
        if not rng or not os.path.isfile(path):
            return super().send_head()
        m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
        size = os.path.getsize(path)
        if len(rng)>100 or not m or (m.group(1) == "" and m.group(2) == ""):
            return super().send_head()
        if m.group(1) == "":
            start, end = max(0, size - int(m.group(2))), size - 1
        else:
            start = int(m.group(1))
            end = int(m.group(2)) if m.group(2) else size - 1
        end = min(end, size - 1)
        if start > end or start >= size:
            self.send_response(HTTPStatus.REQUESTED_RANGE_NOT_SATISFIABLE)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(HTTPStatus.PARTIAL_CONTENT)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        self._range_left = end - start + 1
        return f

    def copyfile(self, source, outputfile):
        left = getattr(self, "_range_left", None)
        if left is None:
            return super().copyfile(source, outputfile)
        try:
            while left > 0:
                chunk = source.read(min(256 * 1024, left))
                if not chunk:
                    break
                outputfile.write(chunk)
                left -= len(chunk)
        except (BrokenPipeError, ConnectionResetError):
            pass  # the browser stopped this video request; that is normal
        finally:
            self._range_left = None

    def end_headers(self):
        self.send_header("X-Content-Type-Options","nosniff")
        self.send_header("Referrer-Policy","no-referrer")
        self.send_header("X-Frame-Options","DENY")
        if self.kept:
            self.send_header("Cache-Control","private, max-age=31536000, immutable")
        elif self.path.startswith(("/data/", "/courses/", "/api/")) or self.path.endswith((".js", ".css", ".html", "/")):
            self.send_header("Cache-Control", "no-store")
        elif ASSET.fullmatch(self.path):
            self.send_header("Cache-Control", "public, max-age=604800")
        super().end_headers()

    def recent(self):
        """Courses studied last go first."""
        def saved(ident):
            try:
                return (PROGRESS/(ident+".json")).stat().st_mtime
            except OSError:
                return 0
        return sorted(catalog.metadata,key=saved,reverse=True)

    # ---- API ----
    def send_json(self, obj, status=200):
        body = json.dumps(obj).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        if self.path=="/api/ai":
            self.send_header("Cache-Control","no-store")
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    # ---- API login ----
    def authorized(self):
        if API_MODE == "open":
            return not any(h.lower() in ("forwarded","x-real-ip") or h.lower().startswith("x-forwarded-")
                           for h in self.headers)
        if API_MODE == "off":
            return False
        auth = self.headers.get("Authorization") or ""
        if auth.startswith("Bearer ") and hmac.compare_digest(auth[7:].strip().encode(), TOKEN.encode()):
            return True
        cookies = SimpleCookie()
        try:
            cookies.load(self.headers.get("Cookie") or "")
        except CookieError:
            return False
        got = cookies.get(AUTH_COOKIE)
        return bool(got) and hmac.compare_digest(got.value.encode(), session_value(TOKEN).encode())

    def deny(self):
        if API_MODE == "off":
            return self.send_json({"error": "API disabled: no usable STUDY_API_TOKEN on this server "
                                            "(see README.md)"}, 503)
        return self.send_json({"error": "login required"}, 401)

    def send_cookie(self, value, max_age):
        # Secure when the browser came over https (the reverse proxy says so).
        secure = "; Secure" if (self.headers.get("X-Forwarded-Proto") or "").lower() == "https" else ""
        body = json.dumps({"ok": bool(value)}).encode()
        self.send_response(200)
        self.send_header("Set-Cookie", f"{AUTH_COOKIE}={value}; Path=/; Max-Age={max_age}; "
                                       f"HttpOnly; SameSite=Strict{secure}")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        try:
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def do_GET(self):
        if self.path in pwa.PATHS:
            return pwa.serve(self,self.requested_course)
        if self.path == "/api/auth":
            return self.send_json({"required": API_MODE == "auth", "ok": self.authorized(),
                                   "enabled": API_MODE != "off", "study": True})
        if self.path.startswith("/api/") and not self.authorized():
            return self.deny()
        if self.path == "/api/package":
            if not self.requested_course or self.native:
                return self.send_error(404)
            try:
                payload = packages.export(catalog.courses[self.course])
                raw = json.dumps(payload,ensure_ascii=False,separators=(",",":")).encode()
                if len(raw)>packages.MAX_BYTES:
                    raise ValueError("Package too large")
            except ValueError as exc:
                # Only expose known categories. Validation errors may contain private content.
                reason = str(exc)
                code = {
                    "Package too large": "size",
                    "Published course required": "unpublished",
                    "Remove sensitive or active content before sharing": "sensitive",
                    "Unresolved references": "references",
                }.get(reason, "invalid")
                if reason in ("Invalid source URL", "Private URL path or credentials", "Private URL", "Local URL", "Private address"):
                    code = "url"
                return self.send_json({"error":"Check sensitive content and size", "code":code},400)
            self.send_response(200)
            self.send_header("Content-Type","application/json")
            self.send_header("Content-Disposition",f'attachment; filename="{self.course}.study.json"')
            self.send_header("Content-Length",str(len(raw)))
            self.end_headers()
            return self.wfile.write(raw)
        if self.path == "/api/cover":
            return self.send_json(covers.options(shelf(),self.course)) if self.course else self.send_error(404)
        if m := COVER.fullmatch(self.path):
            file = covers.path(shelf(),*m.groups()) if self.authorized() else None
            if not file:
                return self.send_error(404)
            raw = file.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type",covers.TYPES[file.suffix[1:]])
            self.send_header("Content-Length",str(len(raw)))
            # The name changes with the content.
            self.send_header("Cache-Control","private, max-age=31536000, immutable")
            self.end_headers()
            return self.wfile.write(raw)
        if self.path == "/api/courses":
            return self.send_json({"courses":[dict(m,cover=covers.load(shelf(),k)) for k,m in list(catalog.metadata.items())],"aside":catalog.retired_rows(),"lang":catalog.LANGUAGE,"autoLang":catalog.AUTO,
                "downloaders":downloads.enabled(),"downloaderStatus":downloads.adapter_status(),"queuedProviders":downloads.queued_providers(),"transcribe":importlib.util.find_spec("faster_whisper") is not None,
                "defaultLab":lab if (lab:=os.getenv("STUDY_DEFAULT_LAB")) in catalog.library.PROVIDERS else "theory",
                "brand":os.getenv("STUDY_NAME","Study Lab")[:60],
                "updates":API_MODE == "auth",
                "ai":provider.mode()})
        if self.path == "/api/downloaders":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            data = downloads.info()
            data["queue"] = downloads.queue_summary(PROGRESS/".queue")
            return self.send_json(data)
        if self.path.startswith("/api/import/jobs/"):
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            job = self.path.rsplit("/",1)[1]
            record = downloads.read_job(PROGRESS/".queue", job)
            if record is not None:
                name = record.get("provider","") if isinstance(record.get("provider"), str) else ""
                ready = record.get("browser") is True or bool(downloads.adapter_status().get(name, False))
                return self.send_json({"status":record["status"],"provider":name,"adapterReady":ready})
            return self.send_json({"error":"Unknown job"},404)
        if self.path == "/api/update":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            if update.enabled():
                threading.Thread(target=look_for_update,daemon=True).start()
            return self.send_json(update.status())
        if self.path == "/api/labs":
            if not self.course or self.native:
                return self.send_json({"error":"No configurable labs"},404)
            return self.send_json(course_labs(self.course)[1])
        if self.path == "/api/machines":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            return self.send_json(dict(machine_api()[1],proxmox=proxmox.status(machine_folder())))
        if self.path == "/api/devices":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            status,result = device_api()
            return self.send_json(result,status)
        if self.path == "/api/ai":
            if API_MODE != "auth":
                return self.send_json({"error":"signin"},403)
            try:
                result = provider.status()
                result["machines"] = [dict(id=m["id"],name=m.get("name")) for m in machines.rows(machine_folder())]
                return self.send_json(result)
            except provider.Problem as error:
                return self.send_json({"error":str(error)},400)
            except OSError:
                reports.failure("ai")
                return self.send_json({"error":"storage"},500)
            except (TypeError,AttributeError,ValueError,KeyError):
                return self.send_json({"error":"invalid"},400)
        if self.path == "/api/backup":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            return self.send_json(backup.status(PROGRESS/".backup"))
        if self.path == "/api/backup/export":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            tmp = None
            started = False
            try:
                tmp, _, skipped = cloud.build_archive(places())
                if skipped:
                    raise cloud.CloudError("large")
                with tmp.open("rb") as archive:
                    size = os.fstat(archive.fileno()).st_size
                    name = time.strftime("study-lab-backup-%Y%m%d-%H%M.zip")
                    started = True
                    self.send_response(200)
                    self.send_header("Content-Type","application/zip")
                    self.send_header("Content-Disposition",f'attachment; filename="{name}"')
                    self.send_header("Content-Length",str(size))
                    self.send_header("Cache-Control","no-store")
                    self.end_headers()
                    shutil.copyfileobj(archive,self.wfile,256 * 1024)
            except cloud.CloudError as error:
                return self.send_json({"error":str(error)},409)
            except OSError:
                reports.failure("backup")
                logging.exception("Backup export")
                if started:
                    self.close_connection = True
                    return
                return self.send_json({"error":"failed"},500)
            finally:
                if tmp is not None:
                    tmp.unlink(missing_ok=True)
            return
        if self.path == "/api/telegram":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            return self.send_json(telegram_cfg.status(PROGRESS/".telegram",catalog.ROOT))
        if self.path == "/api/cloud":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            return self.send_json(cloud.status(PROGRESS/".backup"))
        if self.path == "/api/import/inbox":
            return self.send_json({"folders":catalog._inbox(),"free":catalog.brought(),"examples":catalog.samples()})
        if self.path == "/api/import/library":
            return self.send_json(catalog.library_status())
        if self.path == "/api/import/paths":
            return self.send_json(paths.catalogue(catalog.EXAMPLES,catalog.metadata))
        if self.path == "/api/study":
            return catalog.api(self,catalog.courses.copy(),lang=catalog.LANGUAGE)
        if self.path in ("/api/status","/api/lab") and self.native and (chosen := rhcsa_machines()):
            if self.path=="/api/lab":
                return self.send_json(rhcsa_status())
            seen = run_remote("echo OK\n",chosen[EXAM_VM],timeout=15)
            return self.send_json({"target":seen["target"],"ssh":seen["ok"],"error":"" if seen["ok"] else seen["output"][-300:],"proxmoxSet":False})
        if self.path in ("/api/status","/api/lab") and (not LAB_ENABLED or not self.native):
            return self.send_json({"configured":False,"choices":rhcsa_choices() if self.native and self.path=="/api/lab" else {},"ssh":False,"target":"","vms":[],
                                   "provider":catalog.metadata.get(self.course,{}).get("labProvider","theory")})
        if self.path == "/api/status":
            c = read_conf()
            p = subprocess.run(["ssh", *SSH_OPTS, target(), "true"],
                               capture_output=True, text=True, timeout=15)
            return self.send_json({
                "target": target(),
                "ssh": p.returncode == 0,
                "error": p.stderr.strip()[-300:],
                "proxmoxSet": bool(c.get("PROXMOX_HOST")),
            })
        if self.path == "/api/academy":
            day,rows = academy.today(self.today),[]
            for ident in list(catalog.metadata):
                file = PROGRESS/(ident+".json")
                state,saved = read_progress(file)
                rows.append(dict(academy.glance(ident,state,day,file.stat().st_mtime if saved else None),cover=covers.load(shelf(),ident),machine=front_machine(ident)))
            return self.send_json({"courses":rows,"today":day.isoformat()})
        if self.path == "/api/progress":
            if not progress_writable(self.course):
                msg = "This course was set aside" if catalog.is_retired(self.course) else "This course no longer exists"
                return self.send_json({"error":msg},410)
            state, h = read_progress(self.progress)
            return self.send_json({"state": state, "hash": h})
        if self.path == "/api/lab":
            try:
                return self.send_json(lab_status())
            except labctl.LabError as e:
                return self.send_json({"error": str(e)}, e.status)
        return super().do_GET()

    def handle_one_request(self):
        try:
            super().handle_one_request()
        except Exception as error:
            path = getattr(self,"path","")
            # A page closed halfway is not a failure.
            if not isinstance(error,(BrokenPipeError,ConnectionResetError,ConnectionAbortedError)) and not path.startswith("/api/reports"):
                action = path.split("/")[2] if path.startswith("/api/") and self.authorized() else "server"
                reports.failure(action)
            raise

    def do_POST(self):
        origin = self.headers.get("Origin")
        # Same host over http, or https behind a reverse proxy (X-Forwarded-Proto).
        host = self.headers.get("Host")
        own = {f"http://{host}", f"https://{host}"}
        if origin and origin not in own:
            return self.send_json({"error": "bad origin"}, 403)
        if not (self.headers.get_content_type() == "application/json"):
            return self.send_json({"error": "JSON only"}, 415)
        try:
            n = int(self.headers.get("Content-Length") or 0)
            if n < 0 or n > (LIMITS.get(self.path,16384)):
                return self.send_json({"error": "too big"}, 413)
            body = json.loads(self.rfile.read(n) or b"{}")
        except (ValueError,RecursionError):
            return self.send_json({"error": "bad JSON"}, 400)

        if not isinstance(body, dict):
            return self.send_json({"error": "bad JSON"}, 400)

        if self.path == "/api/login":
            if API_MODE != "auth":
                return self.deny() if API_MODE == "off" else self.send_json({"ok": True})
            given = body.get("token")
            if not isinstance(given, str) or not hmac.compare_digest(given.strip().encode(), TOKEN.encode()):
                return self.send_json({"error": "wrong token"}, 401)
            return self.send_cookie(session_value(TOKEN), AUTH_MAX_AGE)
        if self.path == "/api/logout":
            return self.send_cookie("", 0)
        if not self.authorized():
            return self.deny()

        if self.path.startswith("/api/import/reading/"):
            if API_MODE != "auth":
                return self.deny()
            try:
                if self.path in ("/api/import/reading/browse","/api/import/reading/import"):
                    return self.send_json(shared_folder.handle(self.path.rsplit("/",1)[1],body,PROGRESS))
                return self.send_json(reading.handle(self.path.rsplit("/",1)[1],body,PROGRESS))
            except (ValueError,OSError,RecursionError):
                return self.send_json({"error":"Library unavailable or invalid request"},400)
        if self.path == "/api/import/udemy":
            if (API_MODE != "auth" or not origin or
                    not re.fullmatch(r"(?:127\.0\.0\.1|localhost)(?::[0-9]+)?",host or "")):
                return self.deny()
            try:
                return self.send_json(downloads.browser(PROGRESS,body),202)
            except (ValueError,OSError):
                return self.send_json({"error":"No downloadable resources or download busy"},400)
        if self.path in ("/api/reports","/api/reports/inbox"):
            try:
                if self.path.endswith("/inbox"):
                    if API_MODE!="auth" or not reports.receiving():
                        return self.send_json({},404)
                    result = reports.inbox(body)
                else:
                    result = reports.settings(body,API_MODE=="auth")
            except OSError:
                return self.send_json({},503)
            except Exception:
                return self.send_json({},400)
            return self.send_json(result)
        if self.path == "/api/study":
            return catalog.api(self,catalog.courses.copy(),body)
        if self.path.startswith("/api/import/jobs/") and self.path.endswith("/cancel"):
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            parts = self.path.split("/")
            job = parts[4] if len(parts) == 6 else ""
            if not downloads.JOB.fullmatch(job):
                return self.send_json({"error":"Unknown job"},404)
            ok = downloads.cancel(PROGRESS/".queue", job)
            return self.send_json({"cancelled":ok}, 200 if ok else 404)
        if self.path == "/api/import/download":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                name = downloads.provider(body.get("url"))
                if not downloads.adapter_status().get(name, False):
                    return self.send_json({"error":"missing_adapter","provider":name},409)
                return self.send_json(downloads.submit(PROGRESS/".queue",body.get("url")),202)
            except (ValueError,OSError):
                return self.send_json({"error":"Unsupported URL or unavailable adapter"},400)
        if self.path == "/api/ai":
            if API_MODE != "auth":
                return self.send_json({"error":"signin"},403)
            try:
                result = provider.act(body)
                return self.send_json(result)
            except provider.Problem as error:
                return self.send_json({"error":str(error)},400)
            except OSError:
                reports.failure("ai")
                return self.send_json({"error":"storage"},500)
            except (TypeError,AttributeError,ValueError,KeyError):
                return self.send_json({"error":"invalid"},400)
        if self.path == "/api/backup":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                return self.send_json(backup.act(PROGRESS/".backup",places(),body,lambda ident:catalog.register(catalog.ROOT/ident)))
            except machines.MachineError as error:
                return self.send_json({"error":str(error)},409)
            except (OSError,ValueError,KeyError):
                reports.failure("backup")
                logging.exception("Backup")
                return self.send_json({"error":"failed"},500)
        if self.path == "/api/telegram":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                public_url = os.getenv("STUDY_PUBLIC_URL","").strip()
                return self.send_json(telegram_cfg.act(PROGRESS/".telegram",body,catalog.ROOT,PROGRESS,public_url=public_url))
            except telegram_cfg.TelegramError as error:
                return self.send_json({"error":str(error)},409)
            except (OSError,ValueError,KeyError):
                reports.failure("telegram")
                logging.exception("Telegram")
                return self.send_json({"error":"failed"},500)
        if self.path == "/api/cloud":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                return self.send_json(cloud.act(PROGRESS/".backup",places(),body,lambda ident:catalog.register(catalog.ROOT/ident)))
            except machines.MachineError as error:
                return self.send_json({"error":str(error)},409)
            except (OSError,ValueError,KeyError):
                reports.failure("cloud")
                logging.exception("Cloud backup")
                return self.send_json({"error":"failed"},500)
        if self.path == "/api/update":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                return self.send_json(change_version(body.get("action")))
            except update.UpdateError as error:
                return self.send_json({"error":str(error)},409)
        if self.path == "/api/hosts":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                if body.get("platform")=="hyperv" and os.getenv("STUDY_ENABLE_CHECKS")=="0":
                    return self.send_json({"error":"off"},403)
                return self.send_json(hosts.act(body))
            except machines.MachineError as error:
                return self.send_json({"error":str(error)},409)
        if self.path == "/api/proxmox":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                return self.send_json(proxmox.act(machine_folder(),body))
            except machines.MachineError as error:
                return self.send_json({"error":str(error)},409)
            except (OSError,ValueError,KeyError,subprocess.SubprocessError):
                reports.failure("machines")
                logging.exception("Proxmox")
                return self.send_json({"error":"failed"},500)
        if self.path == "/api/machines":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                status,result = machine_api(body)
            except (OSError,subprocess.SubprocessError):
                reports.failure("machines")
                status,result = 503,{"error":"unreachable"}
            return self.send_json(result,status)
        if self.path == "/api/devices":
            if API_MODE != "auth":
                return self.send_json({"error":"Login required"},403)
            try:
                status,result = device_api(body)
            except (OSError,subprocess.SubprocessError):
                reports.failure("machines")
                status,result = 503,{"error":"unreachable"}
            return self.send_json(result,status)
        if self.path == "/api/labs":
            if not self.course or self.native:
                return self.send_json({"error":"No configurable labs"},404)
            try:
                status,result = course_labs(self.course,body)
            except (ValueError,OSError) as error:
                return self.send_json({"error":str(error)[:200] if isinstance(error,ValueError) else "unavailable"},400)
            return self.send_json(result,status)
        if self.path == "/api/cover":
            if not self.requested_course:
                return self.send_json({"error":"unknown course"},404)
            try:
                return self.send_json(covers.save(shelf(),self.course,body))
            except ValueError as error:
                return self.send_json({"error":str(error)[:200]},400)
            except OSError:
                return self.send_json({"error":"unavailable"},503)
        if self.path in IMPORT:
            status,result = catalog.change(self.path.rsplit("/",1)[1],body)
            return self.send_json(result,status)
        if self.path == "/api/progress":
            if not progress_writable(self.course):
                msg = "This course was set aside" if catalog.is_retired(self.course) else "This course no longer exists"
                return self.send_json({"error":msg},410)
            if not isinstance(body.get("state"),dict) or (self.native and not valid_state(body["state"])) :
                return self.send_json({"error": "not a tracker state"}, 400)
            try:
                saved, state, h = write_progress(self.progress,body["state"], body.get("base"),lambda: progress_writable(self.course))
            except OSError as error:
                if error.errno in (errno.ENOSPC, errno.EDQUOT):
                    return self.send_json({"error":"storage full"},507)
                raise
            except CourseGone:
                return self.send_json({"error":"This course no longer exists"},410)
            return self.send_json({"state": state, "hash": h}, 200 if saved else 409)
        if self.native and self.path=="/api/lab" and body.get("action")=="choose":
            status,res = rhcsa_choose(body)
            return self.send_json(res,status)
        # A concurrent change of selection cannot redirect a preparation,
        # its helper script or a check to another machine (or to manual SSH).
        chosen = rhcsa_machines() if self.native else {}
        token = _request_machines.set(chosen)
        try:
            return self._lab_post(body,chosen)
        finally:
            _request_machines.reset(token)

    def _lab_post(self,body,chosen):
        if self.native and self.path=="/api/lab" and chosen:
            status,res = rhcsa_action(body.get("vm"),body.get("action"),body.get("machine"))
            return self.send_json(res,status)
        remote = self.path in ("/api/verify","/api/break","/api/scenario") or self.path=="/api/exam" and body.get("action") in ("setup","grade")
        if remote and self.native and not chosen and rhcsa_can_choose():
            return self.send_json({"error":"The practice machine is not ready. Open Lab VMs.","blocked":rhcsa_blocked() or {"reason":"choose"}},409)
        if remote and (chosen or body.get("targets")) and body.get("targets")!={k:rhcsa_target(v) for k,v in chosen.items()}:
            return self.send_json({"error":"The selected machine changed. Refresh Lab VMs."},409)
        if not self.native or not (LAB_ENABLED or chosen):
            if self.native and self.path=="/api/exam" and body.get("action") in ("new","review"):
                status,res=run_exam(body)
                return self.send_json(res,status)
            return self.send_json({"error":"Use the operator CLI or configure an authenticated RHCSA lab"},403)
        if self.path == "/api/verify":
            cmd = find_command(body.get("kind"), body.get("id"))
            if not cmd:
                return self.send_json({"error": "unknown item"}, 404)
            res = run_remote(cmd)
            res.pop("raw", None)
            return self.send_json(res)
        if self.path == "/api/break":
            # Only tickets have break scripts. Lab "prep" commands are never run from here.
            cmd = find_command("ticket", body.get("id"), "break")
            if not cmd:
                return self.send_json({"error": "unknown ticket"}, 404)
            res = run_remote(cmd + "\necho OK\n")
            res.pop("raw", None)
            return self.send_json(res)
        if self.path == "/api/scenario":
            sc = find_scenario(body.get("id"))
            if not sc:
                return self.send_json({"error": "unknown scenario"}, 404)
            if body.get("action") not in ("setup", "check"):
                return self.send_json({"error": "action must be setup or check"}, 400)
            return self.send_json(run_scenario(sc, body["action"]))
        if self.path == "/api/exam":
            status, res = run_exam(body)
            return self.send_json(res, status)
        if self.path == "/api/lab":
            try:
                return self.send_json(lab().action(body.get("vm"), body.get("action")))
            except labctl.LabError as e:
                return self.send_json({"error": str(e)}, e.status)
        return self.send_json({"error": "not found"}, 404)


class Server(ThreadingHTTPServer):
    # A page asks for its twenty files at once. The five places Python gives by default leave some of them outside.
    request_queue_size = 256


def main():
    reports.start()
    catalog.init(PROGRESS/".drafts",shelf(),PROGRESS/".free")
    port = int(sys.argv[1]) if len(sys.argv) > 1 else 8010
    if TOKEN_PROBLEM:
        print(f"API token: {TOKEN_PROBLEM}", file=sys.stderr, flush=True)
    if API_MODE == "off":
        print(f"API disabled: no usable STUDY_API_TOKEN while listening on {HOST}. Set STUDY_API_TOKEN or STUDY_API_TOKEN_FILE.",
              file=sys.stderr, flush=True)
    elif API_MODE == "auth":
        print("API login required (STUDY_API_TOKEN)", flush=True)
        if KEY_FILE:  # the place, never the key: logs travel
            print(f"The access key is in / La clave de acceso está en: {KEY_FILE}", flush=True)
    else:
        print(f"API open without login on {HOST} (STUDY_API_OPEN=1)", flush=True)
    if API_MODE == "auth":
        backup.watch(PROGRESS/".backup",places())
        telegram_cfg.watch(PROGRESS/".telegram",catalog.ROOT,PROGRESS,public_url=os.getenv("STUDY_PUBLIC_URL","").strip())
        cloud.watch(PROGRESS/".backup",places())
    missing = [name for name,mod in (("pg8000","pg8000"),("PyMySQL","pymysql"),("pymongo","pymongo"),("python-tds","pytds"),("oracledb","oracledb")) if importlib.util.find_spec(mod) is None]
    if notice := connector_notice(missing):
        print(notice, flush=True)
    srv = Server((HOST, port), Handler)
    downloads.interrupted(PROGRESS/".queue")
    print(f"Study Lab · http://{HOST}:{port}/ · {len(catalog.courses)} courses · labs enabled: {LAB_ENABLED}",
          flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print()


if __name__ == "__main__":
    main()
