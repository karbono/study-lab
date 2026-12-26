"""Practice machines of this installation: connected once from the web, then used by every course.

The app has its own SSH key. It never keeps passwords, and it only sends fixed scripts:
detection, the declared preparation of a lab and its read-only checks.
Command line, for the scripts that create machines:
  python core/machines.py key
  python core/machines.py add --name lab1 --host 192.0.2.10 --user study --hostkey "ssh-ed25519 AAAA…"
"""
import argparse
import base64
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import sys
import tempfile
import time

import platforms

_ID = re.compile(r"[a-z0-9][a-z0-9-]{0,30}")
_HOST = re.compile(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?|[0-9A-Fa-f:]{2,45}")
_USER = re.compile(r"[a-z_][a-z0-9_-]{0,31}")
_KEY = re.compile(r"(ssh-ed25519|ecdsa-sha2-nistp(?:256|384|521)|ssh-rsa) ([A-Za-z0-9+/]{40,1500}={0,2})")
_NAME = re.compile(r"[^\x00-\x1f\x7f<>]{1,60}")
KEY_ORDER = ("ssh-ed25519","ecdsa-sha2-nistp256","ecdsa-sha2-nistp384","ecdsa-sha2-nistp521","ssh-rsa")
SOURCES = ("added","lab","vagrant","proxmox")
MAX = 20
# What the machine offers. It prints names only and changes nothing.
DETECT = r'''echo "@@M hostname $(hostname)"
( . /etc/os-release 2>/dev/null; echo "@@M os $PRETTY_NAME" )
echo "@@M cap files"
command -v ss >/dev/null && echo "@@M cap network"
command -v curl >/dev/null && echo "@@M cap http"
[ -d /run/systemd/system ] && echo "@@M cap systemd"
if [ "$(id -u)" = 0 ] || sudo -n true 2>/dev/null; then echo "@@M cap root"; [ -d /run/systemd/system ] && echo "@@M cap reboot"; fi
timeout 5 docker info >/dev/null 2>&1 && echo "@@M cap docker"
timeout 5 kubectl version >/dev/null 2>&1 && echo "@@M cap kubernetes"
[ -x /usr/local/sbin/study-reset ] && echo "@@M reset yes"
'''+platforms.SHELL+"\n"+platforms.DETECT+r'''echo "@@M end"
'''
INSTALL = 'umask 077; mkdir -p ~/.ssh && touch ~/.ssh/authorized_keys && {{ [ -z "$(tail -c1 ~/.ssh/authorized_keys)" ] || echo >> ~/.ssh/authorized_keys; }} && {{ grep -qF {key} ~/.ssh/authorized_keys || echo {line} >> ~/.ssh/authorized_keys; }} && echo "@@M ok"'


class MachineError(ValueError):
    """Its text is a code the page translates: host, unreachable, changed, login, password, unknown, full, busy."""


# ---- stored data ----
def _folder(folder):
    folder = Path(folder)
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    return folder


def _write(path,text):
    with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False) as tmp:  # mode 0600
        tmp.write(text)
    os.replace(tmp.name,path)


@contextmanager
def _locked(folder):
    with open(folder/".lock","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield


def rows(folder):
    try:
        data = json.loads((Path(folder)/"machines.json").read_text())
    except (OSError,ValueError):
        return []
    return [m for m in data if isinstance(m,dict) and isinstance(m.get("id"),str) and _ID.fullmatch(m["id"])] if isinstance(data,list) else []


def find(folder,ident):
    return next((m for m in rows(folder) if m["id"]==ident),None)


def _change(folder,edit):
    """Edit the list under a lock and rewrite known_hosts from it."""
    folder = _folder(folder)
    with _locked(folder):
        data = rows(folder)
        result = edit(data)
        _write(folder/"machines.json",json.dumps(data,ensure_ascii=False,indent=1)+"\n")
        _write(folder/"known_hosts","".join(f'study-{m["id"]} {m["hostkey"]}\n' for m in data))
    return result


def public_key(folder):
    """The app's own key, made the first time it is needed."""
    folder = _folder(folder)
    path = folder/"id_ed25519"
    with _locked(folder):
        if not path.exists():
            subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-C","study-lab","-f",str(path)],check=True,timeout=20,stdin=subprocess.DEVNULL)
    return " ".join((folder/"id_ed25519.pub").read_text().split()[:2])


def authorized_line(folder):
    """What goes in authorized_keys: commands only, no tunnels or terminals."""
    return "restrict "+public_key(folder)+" study-lab"


def enroll_command(folder,user="study"):
    """One paste on the machine: a user for the app, its key and administrator rights."""
    if not _USER.fullmatch(user):
        raise MachineError("host")
    inner = (f'id {user} >/dev/null 2>&1 || useradd -m -s /bin/bash {user}; h=$(getent passwd {user} | cut -d: -f6); mkdir -p $h/.ssh; [ -z "$(tail -c1 $h/.ssh/authorized_keys 2>/dev/null)" ] || echo >> $h/.ssh/authorized_keys; '
             f'echo "{authorized_line(folder)}" >> $h/.ssh/authorized_keys; chown -R {user}: $h/.ssh; chmod 700 $h/.ssh; chmod 600 $h/.ssh/authorized_keys; '
             'command -v restorecon >/dev/null && restorecon -R $h/.ssh; '
             f'echo "{user} ALL=(ALL) NOPASSWD: ALL" > /etc/sudoers.d/study-lab; chmod 440 /etc/sudoers.d/study-lab; '
             'ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub')
    return "sudo sh -c "+shlex.quote(inner)


# ---- connection ----
def address(host,port,user=None):
    if not isinstance(host,str) or not _HOST.fullmatch(host) or type(port) is not int or not 1<=port<=65535:
        raise MachineError("host")
    if user is not None and (not isinstance(user,str) or not _USER.fullmatch(user)):
        raise MachineError("host")


def fingerprint(hostkey):
    return "SHA256:"+base64.b64encode(hashlib.sha256(base64.b64decode(hostkey.split()[1])).digest()).decode().rstrip("=")


def scan(host,port,run=subprocess.run):
    """The identity the machine shows right now. The learner confirms it."""
    address(host,port)
    try:
        out = run(["ssh-keyscan","-T","6","-p",str(port),"-t","ed25519,ecdsa,rsa","--",host],capture_output=True,text=True,timeout=25).stdout
    except (OSError,subprocess.TimeoutExpired):
        out = ""
    found = {}
    for line in out.splitlines():
        if m := _KEY.search(line):
            found[m[1]] = f"{m[1]} {m[2]}"
    best = next((found[k] for k in KEY_ORDER if k in found),None)
    if not best:
        raise MachineError("unreachable")
    return {"hostkey":best,"fingerprint":fingerprint(best)}


def argv(folder,m,command,password=False):
    folder = Path(folder)
    auth = (["-oPreferredAuthentications=password,keyboard-interactive","-oPubkeyAuthentication=no","-oNumberOfPasswordPrompts=1"] if password
            else ["-oBatchMode=yes","-oIdentitiesOnly=yes",f"-oIdentityFile={_option(folder/'id_ed25519')}"])
    return ["ssh","-F","none","-T",*auth,"-oStrictHostKeyChecking=yes",f"-oUserKnownHostsFile={_option(folder/'known_hosts')}","-oGlobalKnownHostsFile=none",
            f'-oHostKeyAlias=study-{m["id"]}',f'-oHostKeyAlgorithms={algorithms(m["hostkey"])}',"-oCheckHostIP=no","-oUpdateHostKeys=no","-oForwardAgent=no",
            "-oClearAllForwardings=yes","-oConnectTimeout=8","-oServerAliveInterval=15","-p",str(m["port"]),"-l",m["user"],"--",m["host"],command]


def _option(path):
    """ssh splits these values on spaces and expands %."""
    return '"'+str(path).replace("%","%%")+'"'


def algorithms(hostkey):
    kind = hostkey.split()[0]
    return "rsa-sha2-512,rsa-sha2-256" if kind=="ssh-rsa" else kind


def _reason(stderr):
    if "REMOTE HOST IDENTIFICATION" in stderr or "Host key verification failed" in stderr or "no matching host key" in stderr:
        return "changed"
    if "Permission denied" in stderr or "Too many authentication failures" in stderr:
        return "login"
    return "unreachable"


def remote(folder,m,script,timeout=60,root=False,run=subprocess.run):
    """Run one of our scripts. Returns its output, also when it stops halfway."""
    # HOME stays that of the learner, so the exercise folder is the same with and without root.
    command = """sh -c 'exec sudo -n env "HOME=$HOME" bash -s'""" if root and m["user"]!="root" else "bash -s"
    try:
        done = run(argv(folder,m,command),input=script,capture_output=True,text=True,errors="replace",timeout=timeout)
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
        return out if isinstance(out,str) else out.decode(errors="replace")
    except OSError:
        raise MachineError("unreachable") from None
    if done.returncode==255 and not done.stdout:
        raise MachineError(_reason(done.stderr))
    return done.stdout


def install_key(folder,m,password,run=subprocess.run):
    """Use a password once to leave our key there. It travels in the environment of ssh and is never written."""
    if not isinstance(password,str) or not 1<=len(password)<=256 or re.search(r"[\x00\r\n]",password):
        raise MachineError("password")
    folder = _folder(folder)
    helper = folder/"askpass"
    _write(helper,'#!/bin/sh\nprintf "%s\\n" "$STUDY_ONCE"\n')
    helper.chmod(0o700)
    line = authorized_line(folder)
    command = "sh -c "+shlex.quote(INSTALL.format(key=shlex.quote(public_key(folder).split()[1]),line=shlex.quote(line)))
    env = dict(os.environ,SSH_ASKPASS=str(helper),SSH_ASKPASS_REQUIRE="force",STUDY_ONCE=password)
    try:
        done = run(argv(folder,m,command,True),capture_output=True,text=True,errors="replace",timeout=30,env=env,stdin=subprocess.DEVNULL)
    except (OSError,subprocess.TimeoutExpired):
        raise MachineError("unreachable") from None
    if "@@M ok" not in done.stdout:
        reason = _reason(done.stderr)
        raise MachineError("password" if reason=="login" else reason)


def detect(folder,m,run=subprocess.run):
    out = remote(folder,m,DETECT,60,run=run)
    if "@@M end" not in out:
        raise MachineError("login")
    get = lambda key: [x[len("@@M "+key)+1:].strip()[:80] for x in out.splitlines() if x.startswith(f"@@M {key} ")]
    known = ("files","network","http","systemd","docker","kubernetes","root","reboot",*platforms.CAPS,*platforms.LANGS)
    return dict(hostname=(get("hostname") or [""])[0],os=(get("os") or [""])[0],caps=[c for c in known if c in get("cap")],
                reset=m.get("source")=="proxmox" or bool(get("reset")),seen=int(time.time()))


# ---- what the page does ----
def _ident(name,taken):
    base = re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")[:24] or "machine"
    return next(x for x in (base,*(f"{base}-{n}" for n in range(2,99))) if x not in taken)


def add(folder,body,source="added",run=subprocess.run,vm=None):
    """Save a machine whose identity was confirmed and check that the app can enter."""
    name,host,port,user = (body.get("name") or "").strip() or body.get("host"),body.get("host"),body.get("port",22),body.get("user")
    address(host,port,user or "")
    if not isinstance(name,str) or not _NAME.fullmatch(name) or source not in SOURCES:
        raise MachineError("host")
    hostkey = body.get("hostkey")
    if not isinstance(hostkey,str) or not _KEY.fullmatch(hostkey):
        raise MachineError("changed")
    public_key(folder)
    before = {}
    def edit(data):
        old = next((m for m in data if m.get("vm")==vm),None) if vm else next((m for m in data if (m["host"],m["port"])==(host,port) or m["name"]==name and m.get("source")==source!="added"),None)
        if not old and len(data)>=MAX:
            raise MachineError("full")
        before.update(old or {})
        m = old or {"id":_ident(name,{x["id"] for x in data})}
        if m.get("hostkey")!=hostkey:
            m["software"] = []  # another system, or the same one made again
        m.update(name=name,host=host,port=port,user=user,hostkey=hostkey,source=source,**({"vm":vm} if vm else {}))
        if not old:
            m.update(caps=[],os="",hostname="",reset=False,seen=0)
            data.append(m)
        return dict(m)
    m = _change(folder,edit)
    try:
        if body.get("password"):
            install_key(folder,m,body["password"],run)
        return test(folder,m["id"],run)
    except MachineError:
        # A machine that worked stays as it was. A new one is kept unconnected, to try again.
        if before.get("seen"):
            update(folder,m["id"],before)
        raise


def test(folder,ident,run=subprocess.run):
    m = find(folder,ident)
    if not m:
        raise MachineError("unknown")
    found = detect(folder,m,run)
    return update(folder,ident,found)


def update(folder,ident,values):
    def edit(data):
        m = next((x for x in data if x["id"]==ident),None)
        if not m:
            raise MachineError("unknown")
        m.update(values)
        return dict(m)
    return _change(folder,edit)


def remove(folder,ident):
    def edit(data):
        if not any(m["id"]==ident for m in data):
            raise MachineError("unknown")
        data[:] = [m for m in data if m["id"]!=ident]
    _change(folder,edit)


def reset(folder,ident,run=subprocess.run):
    """Back to the clean state, for machines that bring their own way to do it."""
    m = find(folder,ident)
    if not m:
        raise MachineError("unknown")
    if not m.get("reset") or m.get("vm"):  # those of Proxmox go back to a snapshot
        raise MachineError("reset")
    if "@@M clean" not in remote(folder,m,"/usr/local/sbin/study-reset && echo '@@M clean'\n",120,True,run):
        raise MachineError("reset")
    update(folder,ident,{"software":[]})
    return test(folder,ident,run)


def discover(folder,link):
    """Machines that come with the installation share a private volume: they read our key and leave their identity."""
    link = Path(link)
    if not link.is_dir():
        return
    key,line = link/"authorized_key",authorized_line(folder)+"\n"
    try:
        if not key.is_file() or key.read_text()!=line:
            _write(key,line)  # replaces the file, so a link left by the machine is not followed
            key.chmod(0o644)
        found = sorted(link.glob("*.json"))[:5]
    except OSError:
        return
    for path in found:
        try:
            data = json.loads(path.read_text()) if path.stat().st_size<4096 else {}
            known = next((m for m in rows(folder) if (m["host"],m["port"])==(data["host"],data["port"])),None)
            if not known or known["hostkey"]!=data["hostkey"] or not known["seen"]:
                add(folder,{k:data[k] for k in ("name","host","port","user","hostkey")},"lab")
        except (OSError,ValueError,KeyError,TypeError):
            continue  # still starting: it is tried again on the next visit


def public(m):
    return {k:m.get(k) for k in ("id","name","host","port","user","source","os","hostname","caps","reset","seen","vm","software")}|{"fingerprint":fingerprint(m["hostkey"])}


def main():
    cli = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action",choices=("key","command","add","list","remove"))
    for name in ("name","host","user","hostkey","id"):
        cli.add_argument("--"+name)
    cli.add_argument("--port",type=int,default=22)
    cli.add_argument("--source",choices=SOURCES,default="added")
    o = cli.parse_args()
    import update
    update.hop(__file__)
    folder = Path(os.getenv("STUDY_PROGRESS_DIR",update.BASE/"progress"))/".machines"
    try:
        if o.action=="key":
            print(authorized_line(folder))
        elif o.action=="command":
            print(enroll_command(folder,o.user or "study"))
        elif o.action=="list":
            for m in rows(folder):
                print(m["id"],f'{m["user"]}@{m["host"]}:{m["port"]}',m.get("os",""),sep="\t")
        elif o.action=="remove":
            remove(folder,o.id)
        else:
            hostkey = " ".join((o.hostkey or "").split()[:2]) or scan(o.host,o.port)["hostkey"]
            m = add(folder,dict(name=o.name,host=o.host,port=o.port,user=o.user or "study",hostkey=hostkey),o.source)
            print("OK",m["id"],m["os"],", ".join(m["caps"]))
    except MachineError as e:
        sys.exit(f"Could not connect: {e}")


if __name__=="__main__":
    main()
