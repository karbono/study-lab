"""Unified multi-course lab adapters: theory, ssh, docker, kubernetes, openshift, proxmox.

No course input, generated shell commands, or arbitrary host paths are ever executed.
Supports owner-only profiles under ~/.config/study-lab/labs/<id>.json (0700/0600) and
read-only resolution from courses/<id>/course-meta.json and courses/<id>/pack.json.
"""
import argparse
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid

if __package__:
    from . import labctl
    from .labctl import LabError
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import labctl  # type: ignore[no-redef]
    from labctl import LabError  # type: ignore[no-redef]

REPO_ROOT = Path(__file__).resolve().parents[1]
PROFILES = Path(os.getenv("STUDY_LAB_PROFILES") or (Path.home() / ".config" / "study-lab" / "labs"))
COURSES_DIR = Path(os.getenv("STUDY_COURSES_DIR", REPO_ROOT / "courses"))
ACTIONS = ("plan", "preflight", "status", "prepare", "check", "cleanup")
FIELDS = {
    "theory": set(),
    "docker": {"context", "image"},
    "ssh": {"guest", "hostname"},
    "proxmox": {"monitor", "vmid", "guest", "hostname"},
    "kubernetes": {"context", "namespace"},
    "openshift": {"context", "namespace"},
}
_PVE_API_REQUIRED = {"provider", "mode", "vms"}
_PVE_API_OPTIONAL = {"hosts", "snapshot"}
_VM_NAME_RE = re.compile(r"[a-z0-9-]{1,30}")
_HOST_RE = re.compile(r"[a-z0-9.-]{1,63}")
_SNAP_RE = re.compile(r"[a-zA-Z0-9_-]{1,40}")


def require(condition, message, status=400):
    if not condition:
        raise LabError(message, status=status)


def lab_name(lab):
    require(
        isinstance(lab, str) and re.fullmatch(r"[a-z][a-z0-9-]{0,30}[a-z0-9]", lab),
        "Use a simple lowercase lab ID of 2 to 32 characters.",
    )
    return "study-" + lab


def _validate_pve_api(cfg):
    keys = set(cfg)
    require(_PVE_API_REQUIRED.issubset(keys), "Check required Proxmox API profile fields.")
    require(keys.issubset(_PVE_API_REQUIRED | _PVE_API_OPTIONAL), "Unexpected fields in Proxmox API profile.")
    vms = cfg["vms"]
    require(isinstance(vms, dict) and bool(vms), "Provide at least one VM mapping.")
    for name, vmid in vms.items():
        require(
            isinstance(name, str) and _VM_NAME_RE.fullmatch(name)
            and type(vmid) is int and 100 <= vmid <= 999999999,
            "Use valid VM names and numeric VM IDs (100..999999999).",
        )
    if "hosts" in cfg:
        hosts = cfg["hosts"]
        require(isinstance(hosts, dict), "Hosts must be a mapping.")
        for name, host in hosts.items():
            require(
                isinstance(name, str) and name in vms
                and isinstance(host, str) and _HOST_RE.fullmatch(host),
                "Hosts entries must match configured VMs and safe hostnames/IPs.",
            )
    if "snapshot" in cfg:
        require(
            isinstance(cfg["snapshot"], str) and _SNAP_RE.fullmatch(cfg["snapshot"]),
            "Use a simple snapshot name.",
        )
    return "proxmox"


def validate(lab, cfg):
    name = lab_name(lab)
    require(isinstance(cfg, dict), "Invalid profile.")
    provider = cfg.get("provider")
    require(isinstance(provider, str) and provider in FIELDS, "Unsupported provider.")
    if provider == "proxmox" and cfg.get("mode") == "api":
        return _validate_pve_api(cfg)
    require(set(cfg) == FIELDS[provider] | {"provider"}, "Check required profile fields.")
    for key in ("context", "guest", "monitor"):
        if key in cfg:
            require(
                isinstance(cfg[key], str)
                and re.fullmatch(r"study-[a-z0-9][a-z0-9.-]{0,60}", cfg[key]),
                "Configure dedicated study- aliases or contexts.",
            )
    if "guest" in cfg:
        require(
            cfg["guest"] == name
            and isinstance(cfg["hostname"], str)
            and re.fullmatch(r"[a-z0-9][a-z0-9.-]{0,62}", cfg["hostname"]),
            "Guest alias must match the lab name. Set its expected hostname.",
        )
    if "monitor" in cfg:
        require(
            cfg["guest"] != cfg["monitor"]
            and type(cfg["vmid"]) is int
            and 100 <= cfg["vmid"] <= 999999999,
            "Use a distinct monitor and a VM ID.",
        )
    if "namespace" in cfg:
        require(cfg["namespace"] == name, "Use a dedicated study-<lab> namespace.")
    if provider == "docker":
        require(
            isinstance(cfg["image"], str)
            and re.fullmatch(
                r"(?:[a-z0-9.-]+:[0-9]{1,5}/)?[a-z0-9][a-z0-9./_-]{0,190}@sha256:[a-f0-9]{64}",
                cfg["image"],
            ),
            "Use a local image pinned by digest.",
        )
    return provider


def _profiles_root(profiles_dir=None):
    return Path(profiles_dir) if profiles_dir is not None else PROFILES


def load(lab, profiles_dir=None):
    lab_name(lab)
    if lab == "theory":
        return {"provider": "theory"}
    root = _profiles_root(profiles_dir)
    info = root.lstat()
    require(
        stat.S_ISDIR(info.st_mode) and info.st_uid == os.getuid() and not (info.st_mode & 0o077),
        "Use a private profile directory (0700).",
    )
    fd = os.open(root / (lab + ".json"), os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as stream:
        info = os.fstat(fd)
        require(
            stat.S_ISREG(info.st_mode) and info.st_uid == os.getuid()
            and not (info.st_mode & 0o077) and info.st_size < 4096,
            "Use an owner-only regular JSON profile under 4 KiB.",
        )
        return json.load(stream)


def _read_json_nosymlink(path):
    p = Path(path)
    if p.is_symlink() or not p.is_file():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except (OSError, ValueError, UnicodeError):
        return None


def _profile_entry_exists(root, lab_id):
    p = Path(root) / f"{lab_id}.json"
    try:
        p.lstat()
        return True
    except OSError:
        return False


def _build_pve_api_profile(conf_path):
    conf = labctl.read_conf(conf_path)
    raw_vms = labctl.parse_pairs(conf.get("VMS"))
    vms = {}
    for name, vmid in raw_vms.items():
        if _VM_NAME_RE.fullmatch(name) and re.fullmatch(r"[1-9][0-9]{2,8}", vmid):
            vms[name] = int(vmid)
    if not vms:
        raise LabError("No valid VMS entries found in lab configuration.", 503)
    profile = {"provider": "proxmox", "mode": "api", "vms": vms}
    hosts = {k: v for k, v in labctl.parse_pairs(conf.get("VM_HOSTS")).items() if k in vms and _HOST_RE.fullmatch(v)}
    if hosts:
        profile["hosts"] = hosts
    return profile


def _read_course_info(courses_dir, target):
    cdir = Path(courses_dir) / target
    if cdir.is_symlink() or not cdir.is_dir():
        return None
    meta = _read_json_nosymlink(cdir / "course-meta.json") or {}
    pack = _read_json_nosymlink(cdir / "pack.json") or {}
    if not meta and not pack:
        return None
    lab_profile = meta.get("labProfile") or pack.get("lab") or ""
    lab_provider = meta.get("labProvider") or (pack.get("lab") if pack.get("lab") in FIELDS else "") or ""
    if not isinstance(lab_profile, str):
        lab_profile = ""
    if not isinstance(lab_provider, str):
        lab_provider = ""
    return {
        "id": target,
        "title": meta.get("title") or pack.get("title") or target,
        "lab_profile": lab_profile,
        "lab_provider": lab_provider,
    }


def resolve_target(target, *, courses_dir=None, profiles_dir=None, conf_path=None):
    """Resolve a course ID or lab profile name without executing external commands.

    Returns (lab_id, cfg, course_info).
    """
    lab_name(target)
    if target == "theory":
        return "theory", {"provider": "theory"}, None
    pdir = _profiles_root(profiles_dir)
    if _profile_entry_exists(pdir, target):
        cfg = load(target, pdir)
        validate(target, cfg)
        return target, cfg, None

    croot = Path(courses_dir) if courses_dir is not None else COURSES_DIR
    course = _read_course_info(croot, target)
    if course is not None:
        lab_profile = course["lab_profile"]
        lab_provider = course["lab_provider"]
        if lab_profile == "theory" or (not lab_profile and lab_provider == "theory"):
            return target, {"provider": "theory"}, course
        if lab_profile and re.fullmatch(r"[a-z][a-z0-9-]{0,30}[a-z0-9]", lab_profile):
            if _profile_entry_exists(pdir, lab_profile):
                cfg = load(lab_profile, pdir)
                validate(lab_profile, cfg)
                return lab_profile, cfg, course
        if lab_provider == "proxmox":
            cand = conf_path or os.getenv("STUDY_LAB_CONF") or os.getenv("RHCSA_LAB_CONF")
            if cand and Path(cand).is_file():
                cfg = _build_pve_api_profile(cand)
                validate(target, cfg)
                return target, cfg, course
        if lab_provider in FIELDS:
            return lab_profile or target, {"provider": lab_provider, "_unconfigured": True}, course

    # Fall back to load() so missing profile or invalid directory errors stay consistent.
    cfg = load(target, pdir)
    validate(target, cfg)
    return target, cfg, None


def command(*args, payload=None):
    """Fixed argv. Suppress tool output that may contain infrastructure details."""
    try:
        result = subprocess.run(
            args,
            input=payload or "",
            timeout=30,
            text=True,
            capture_output=True,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired, UnicodeError) as exc:
        raise LabError(f"{args[0]} unavailable, timed out or returned invalid text.") from exc
    require(result.returncode == 0, f"{args[0]} failed. Check target, permissions and lab state.")
    return result.stdout.strip()


def _docker_inspect(docker, name, image):
    fields = docker(
        "container",
        "inspect",
        "--format",
        '{{.Id}} {{index .Config.Labels "study.lab"}} {{.Config.Image}} {{.State.Running}}',
        name,
    ).split()
    require(
        len(fields) == 4 and fields[1:] == [name, image, "true"] and re.fullmatch(r"[a-f0-9]{64}", fields[0]),
        "Unexpected container identity.",
    )
    return fields


def container(cfg, name, action, run):
    def docker(*args):
        return run("docker", "--context", cfg["context"], *args)

    image = cfg["image"]
    # No implicit pull, mounts, privileged capabilities, network or host paths.
    require(docker("context", "show") == cfg["context"], "Unexpected Docker context.")
    volumes = docker("image", "inspect", "--format", "{{json .Config.Volumes}}", image)
    require(volumes in ("null", "{}"), "Lab images cannot declare volumes.")
    if action == "status":
        try:
            raw = docker(
                "container",
                "inspect",
                "--format",
                '{{.Id}} {{index .Config.Labels "study.lab"}} {{.Config.Image}} {{.State.Running}}',
                name,
            )
        except LabError:
            return {"running": False}
        fields = raw.split()
        if len(fields) != 4 or fields[1:3] != [name, image] or not re.fullmatch(r"[a-f0-9]{64}", fields[0]):
            raise LabError("Unexpected container identity.")
        return {"running": fields[3] == "true", "container_id": fields[0], "image": image}
    if action == "prepare":
        run_id = docker(
            "run", "-d", "--rm", "--pull=never", "--network=none",
            "--read-only", "--cap-drop=ALL", "--security-opt=no-new-privileges",
            "--pids-limit=64", "--memory=128m", "--cpus=0.5",
            "--tmpfs=/work:rw,noexec,nosuid,nodev,size=16m,mode=1777",
            "--user=65534:65534", "--name", name, "--label", "study.lab=" + name,
            "--entrypoint=/bin/sleep", image, "3600",
        )
        require(re.fullmatch(r"[a-f0-9]{64}", run_id), "Check the new container manually.")
        return {"container_id": run_id, "running": True}
    if action != "preflight":
        fields = _docker_inspect(docker, name, image)
        if action == "check":
            docker("exec", fields[0], "/bin/sh", "-c", "test ! -L /work/ready && test -f /work/ready")
        else:
            docker("stop", "--time=5", fields[0])
    return None


def guest(cfg, name, action, run):
    def ssh(alias, *args):
        return run(
            "ssh",
            "-oBatchMode=yes",
            "-oStrictHostKeyChecking=yes",
            "-oForwardAgent=no",
            "-oClearAllForwardings=yes",
            "-oConnectTimeout=8",
            alias,
            *args,
        )

    vm_status = None
    if cfg["provider"] == "proxmox":
        vmid = str(cfg["vmid"])
        # A forced-command monitor may expose just these two read-only requests.
        data = ssh(cfg["monitor"], "qm", "config", vmid)
        require("name: " + name in data.splitlines(), "VM name mismatch.")
        vm_status = ssh(cfg["monitor"], "qm", "status", vmid)
        if action == "status" and vm_status != "status: running":
            return {"vm_status": vm_status.replace("status:", "").strip(), "prepared": False, "ready": False}
        require(vm_status == "status: running", "Ask the operator to start the training VM.")

    path = "./." + name
    marker = path + "/.prepared"
    owned = f"test ! -L {path} && test ! -L {marker} && test -f {marker}"
    guard = f'test "$(hostname)" = "{cfg["hostname"]}" && test "$(id -u)" -ne 0'
    if action == "status":
        probe = (
            f'p=0; r=0; ({owned}) && p=1; '
            f'({owned} && test ! -L {path}/ready && test -f {path}/ready) && r=1; '
            f'printf "%s %s" "$p" "$r"'
        )
        out = ssh(cfg["guest"], guard + ' && cd "$HOME" && ' + probe).split()
        prepared = len(out) == 2 and out[0] == "1"
        ready = len(out) == 2 and out[1] == "1"
        details = {"prepared": prepared, "ready": ready}
        if vm_status is not None:
            details["vm_status"] = vm_status.replace("status:", "").strip()
        return details

    script = {
        "preflight": "true",
        "prepare": f"mkdir -m 700 -- {path} && touch {marker}",
        "check": f"{owned} && test ! -L {path}/ready && test -f {path}/ready",
        "cleanup": f"{owned} && mv -T -- {path} {path}.closed-{uuid.uuid4().hex}",
    }[action]
    ssh(cfg["guest"], guard + ' && cd "$HOME" && ' + script)
    return None


def proxmox_api(cfg, action, *, env=None, opener=None, sleep=None, vm=None, vm_action=None):
    conf = {
        "VMS": " ".join(f"{k}:{v}" for k, v in cfg["vms"].items()),
        "VM_HOSTS": " ".join(f"{k}:{v}" for k, v in (cfg.get("hosts") or {}).items()),
    }
    pve_env = dict(os.environ if env is None else env)
    if cfg.get("snapshot") and not pve_env.get("RHCSA_LAB_SNAPSHOT") and not pve_env.get("STUDY_LAB_SNAPSHOT"):
        pve_env["STUDY_LAB_SNAPSHOT"] = cfg["snapshot"]
    kwargs = {"env": pve_env, "opener": opener}
    if sleep is not None:
        kwargs["sleep"] = sleep
    lab = labctl.Lab(conf, **kwargs)
    if action in ("preflight", "status"):
        st = lab.status()
        if action == "preflight":
            require(st.get("configured"), "Proxmox API credentials are not configured.", 503)
            require(bool(st.get("vms")), "No VMs returned by Proxmox API.", 502)
            errors = [v.get("name") for v in st["vms"] if v.get("status") == "unknown"]
            require(not errors, f"Unable to inspect VM(s): {', '.join(str(x) for x in errors)}", 502)
        return st

    target_vm = vm if vm is not None else next(iter(lab.vms))
    if action == "check":
        st = lab.status()
        require(st.get("configured"), "Proxmox API credentials are not configured.", 503)
        info = next((v for v in st.get("vms") or [] if v.get("name") == target_vm), None)
        require(info is not None, "unknown VM", 404)
        require(info.get("status") == "running", f"VM {target_vm} is not running.", 502)
        return {"vm": info}

    chosen = vm_action or ("start" if action == "prepare" else "rollback")
    res = lab.action(target_vm, chosen)
    if not res.get("ok"):
        raise LabError(f"Proxmox action {chosen} on {target_vm} ended with: {res.get('detail') or 'error'}", 502)
    return res


def cluster(cfg, name, action, run):
    def client(*args, payload=None):
        binary = "oc" if cfg["provider"] == "openshift" else "kubectl"
        return run(
            binary, "--context", cfg["context"], "--namespace", name,
            "--request-timeout=12s", *args, payload=payload,
        )

    if action == "preflight":
        for verb in ("get", "create", "patch"):
            require(client("auth", "can-i", verb, "configmaps") == "yes", "Check namespace RBAC for ConfigMaps.")
    label = "study.lab"
    data = client("get", "configmap", name, "--ignore-not-found", "-o", "json")
    if not data:
        if action == "preflight":
            return None
        if action == "status":
            return {"exists": False, "phase": "absent"}
        require(action == "prepare", "Prepare the lab first.")
        item = {
            "apiVersion": "v1",
            "kind": "ConfigMap",
            "metadata": {"name": name, "namespace": name, "labels": {label: name}},
            "data": {"phase": "open", "answer": "pending"},
        }
        client("create", "-f", "-", payload=json.dumps(item))
        return {"exists": True, "phase": "open", "answer": "pending"}
    item = json.loads(data)
    meta = item["metadata"]
    require(
        meta.get("namespace") == meta.get("name") == name
        and meta.get("labels", {}).get(label) == name
        and meta.get("uid")
        and meta.get("resourceVersion"),
        "Refusing an unrelated ConfigMap.",
    )
    if action == "preflight":
        return None
    if action == "status":
        cm_data = item.get("data") or {}
        return {"exists": True, "phase": cm_data.get("phase", ""), "answer": cm_data.get("answer", "")}
    phase = item["data"]["phase"]
    require(phase == ("closed" if action == "prepare" else "open"), "Check the current lab phase.")
    if action == "check":
        require(item["data"].get("answer") == "ready", "Answer is not ready.")
        return None
    patch = [{"op": "test", "path": "/metadata/" + key, "value": meta[key]} for key in ("uid", "resourceVersion")]
    patch.append({"op": "replace", "path": "/data/phase", "value": "closed" if action == "cleanup" else "open"})
    if action == "prepare":
        patch.append({"op": "add", "path": "/data/answer", "value": "pending"})
    client("patch", "configmap", name, "--type=json", "-p", json.dumps(patch))
    return None


def execute(
    target,
    action,
    confirm=None,
    *,
    run=command,
    courses_dir=None,
    profiles_dir=None,
    conf_path=None,
    env=None,
    opener=None,
    sleep=None,
    vm=None,
    vm_action=None,
):
    require(action in ACTIONS, "Unknown action.")
    if action in ("prepare", "cleanup"):
        lab_name(target)
        require(confirm == f"{target}:{action}", f"Confirm with --confirm {target}:{action}")
    lab_id, cfg, course = resolve_target(
        target,
        courses_dir=courses_dir,
        profiles_dir=profiles_dir,
        conf_path=conf_path,
    )
    provider = cfg["provider"]
    unconfigured = bool(cfg.get("_unconfigured"))
    result = {
        "lab": lab_id,
        "target": target,
        "provider": provider,
        "action": action,
        "ok": True,
    }
    if course is not None:
        result["course"] = course["id"]
    if action == "plan":
        clean_cfg = {k: v for k, v in cfg.items() if not k.startswith("_")}
        return {
            **result,
            "configured": not unconfigured,
            "profile": clean_cfg,
            "resource": lab_name(lab_id),
        }
    if unconfigured:
        raise LabError(
            f"Lab provider '{provider}' for '{target}' is not configured. "
            f"Create an owner-only profile or supply lab.conf and API env vars.",
            503,
        )
    if provider == "theory":
        if action == "status":
            result["details"] = {"ready": True, "mode": "offline"}
        return result
    if provider == "proxmox" and cfg.get("mode") == "api":
        details = proxmox_api(cfg, action, env=env, opener=opener, sleep=sleep, vm=vm, vm_action=vm_action)
    else:
        adapter = {
            "ssh": guest,
            "proxmox": guest,
            "docker": container,
            "kubernetes": cluster,
            "openshift": cluster,
        }[provider]
        details = adapter(cfg, lab_name(lab_id), action, run)
    if details is not None:
        result["details"] = details
    return result


class Parser(argparse.ArgumentParser):
    def error(self, message):
        sys.stdout.write(json.dumps({"ok": False, "error": message}) + "\n")
        self.exit(2)


def main(argv=None):
    parser = Parser(description=__doc__)
    parser.add_argument("target", help="Course ID or private lab profile name")
    parser.add_argument("action", choices=ACTIONS)
    parser.add_argument("--confirm")
    parser.add_argument("--courses-dir", type=Path)
    parser.add_argument("--profiles-dir", type=Path)
    parser.add_argument("--conf", type=Path, help="Optional lab.conf for Proxmox API mode")
    parser.add_argument("--vm", help="Target VM name for Proxmox API actions")
    parser.add_argument("--vm-action", choices=labctl.ACTIONS, help="Override Proxmox API action")
    args = parser.parse_args(argv)
    try:
        out = execute(
            args.target,
            args.action,
            args.confirm,
            courses_dir=args.courses_dir,
            profiles_dir=args.profiles_dir,
            conf_path=args.conf,
            vm=args.vm,
            vm_action=args.vm_action,
        )
        print(json.dumps(out))
        return 0
    except LabError as exc:
        message = str(exc)
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        message = "Cannot read private profile or unexpected provider response."
    print(json.dumps({"ok": False, "error": message}))
    return 1


if __name__ == "__main__":
    sys.exit(main())
