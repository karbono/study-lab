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
import ipaddress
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
echo "@@M user $(id -un 2>/dev/null)"
echo "@@M home $HOME"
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


# What runs inside a machine. Containers have no SSH: the app enters through the machine that holds them.
# It only looks: engine, name, state and addresses, one per line.
INSIDE = r'''export LC_ALL=C
say() { printf '@@I|%s|%s|%s|%s|%s\n' "$@"; }
for e in docker podman; do
  command -v $e >/dev/null 2>&1 || continue
  for s in "" "sudo -n"; do
    [ $e = docker ] && [ -n "$s" ] && [ -n "$seen" ] && break
    [ -n "$s" ] && [ "$(id -u 2>/dev/null)" = 0 ] && break
    l=$(timeout 8 $s $e ps -a --format '{{.Names}}|{{.State}}|{{.Image}}' 2>/dev/null) || continue
    seen=$e; w=user; [ -z "$s" ] || w=root
    printf '%s\n' "$l" | while IFS='|' read -r n t i; do [ -z "$n" ] || say $e "$n" "$t" "$w" "$i"; done
  done
  seen=
done
for e in incus lxc; do
  command -v $e >/dev/null 2>&1 || continue
  for s in "" "sudo -n"; do
    l=$(timeout 8 $s $e list -f csv -c nst4 2>/dev/null </dev/null) || continue
    w=user; [ -z "$s" ] || w=root
    printf '%s\n' "$l" | awk -v e="$e" -v w="$w" '
      function out(r,   i,c,q,f,n) {
        if (!r) return
        n=1; q=0; f[1]=f[2]=f[3]=f[4]=""
        for (i=1; i<=length(r); i++) {
          c=substr(r,i,1)
          if (c=="\"") { if (q && substr(r,i+1,1)=="\"") { f[n]=f[n] c; i++ } else q=!q }
          else if (c=="," && !q) f[++n]=""
          else f[n]=f[n] c
        }
        if (f[1]!="") { gsub(/[|\r\n]+/, " ", f[4]); sub(/^ +/, "", f[4]); printf "@@I|%s|%s|%s|%s|%s\n", (toupper(f[3])=="VIRTUAL-MACHINE" ? "vm" : e), f[1], f[2], w, f[4] }
      }
      { sub(/\r$/, ""); rec = (rec=="" ? $0 : rec " " $0); t=rec; if (gsub(/"/, "", t) % 2 == 0) { out(rec); rec="" } }
      END { out(rec) }
    '
    break
  done
done
if command -v pct >/dev/null 2>&1; then
  w=user; s=
  if [ "$(id -u)" != 0 ]; then w=root; s="sudo -n"; fi
  timeout 8 $s pct list 2>/dev/null | awk 'NR>1 {print $1, $2, $NF}' | while read -r n t i; do say pct "$n" "$t" "$w" "$i"; done
fi
for e in kubectl oc k3s; do
  command -v $e >/dev/null 2>&1 || continue
  cli=$e; [ "$e" != k3s ] || cli="k3s kubectl"
  scopeid=$(timeout 8 $cli config view --minify -o 'jsonpath={.current-context}/{.clusters[0].name}/{.clusters[0].cluster.server}' </dev/null 2>/dev/null) || continue
  [ -n "$scopeid" ] || continue
  cluster=$(printf %s "$scopeid" | sha256sum) || continue
  fields='custom-columns=N:.metadata.namespace,P:.metadata.name,C:.spec.containers[*].name,S:.status.phase'
  for scope in "-A" ""; do
    l=$(timeout 12 $cli get pods $scope --no-headers -o "$fields" 2>/dev/null </dev/null) || continue
    printf '%s\n' "$l" | while read -r n p cs t; do
      IFS=, read -ra boxes <<< "$cs"
      for c in "${boxes[@]}"; do say "$e" "$n/$p/$c" "$t" user "${cluster%% *}"; done
    done
    break
  done
done
vm_until=$((SECONDS+35))
for s in "" "sudo -n"; do
  command -v virsh >/dev/null 2>&1 || break
  l=$(timeout 8 $s virsh -c qemu:///system list --all --name 2>/dev/null) || continue
  printf '%s\n' "$l" | while read -r n; do
    [ -n "$n" ] || continue
    (( SECONDS < vm_until )) || break
    t=$(timeout 3 $s virsh -c qemu:///system domstate -- "$n" 2>/dev/null </dev/null | head -1); a=
    for f in agent lease arp; do (( SECONDS < vm_until )) || break; [ -n "$a" ] || a=$(timeout 3 $s virsh -c qemu:///system domifaddr --source $f -- "$n" 2>/dev/null </dev/null | awk '/ipv[46]/ && $1 != "lo" {sub("/.*","",$4); printf "%s ",$4}' ); done
    say vm "$n" "$t" "" "$a"
  done; break
done
command -v VBoxManage >/dev/null 2>&1 && VBoxManage list vms 2>/dev/null | sed -n 's/^"\(.*\)" {.*/\1/p' | while read -r n; do
  [[ "$n" == -* ]] && continue
  t=off; VBoxManage list runningvms </dev/null | grep -qF "\"$n\"" && t=running
  say vm "$n" "$t" "" "$(VBoxManage guestproperty get "$n" /VirtualBox/GuestInfo/Net/0/V4/IP </dev/null 2>/dev/null | sed -n 's/^Value: //p')"
done
if command -v vmrun >/dev/null 2>&1; then
  timeout 10 vmrun list 2>/dev/null | while IFS= read -r file; do
    [[ "$file" == /*.vmx ]] || continue
    n=${file##*/}
    a=$(timeout 5 vmrun getGuestIPAddress "$file" </dev/null 2>/dev/null) || a=
    say vm "${n%.vmx}" running "" "$a"
  done
fi
echo "@@I end"
'''
ENGINES = {"docker":("docker","exec"),"podman":("podman","exec"),"incus":("incus","exec"),"lxc":("lxc","exec"),"pct":("pct","exec"),"kubectl":("kubectl","exec"),"oc":("oc","exec"),"k3s":("k3s","kubectl","exec")}
PODS = ("kubectl","oc","k3s")
_INNER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,120}")
_POD = re.compile(r"[a-z0-9][a-z0-9.-]{0,62}/[a-z0-9][a-z0-9.-]{0,252}/[a-z0-9][a-z0-9-]{0,62}")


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


def jump_host(folder,ident):
    via = find(folder,ident) if isinstance(ident,str) else None
    if not via or via.get("inside") or via.get("jump") or not via.get("seen"):
        raise MachineError("jump")
    address(via["host"],via["port"],via["user"])
    return via


def scan(host,port,run=subprocess.run,*,folder=None,jump=None):
    """The identity the machine shows right now. The learner confirms it."""
    address(host,port)
    try:
        args = ["ssh-keyscan","-T","6","-p",str(port),"-t","ed25519,ecdsa,rsa","--",host]
        if jump:
            args = argv(folder,jump_host(folder,jump),shlex.join(args))
        out = run(args,capture_output=True,text=True,errors="replace",timeout=25).stdout
    except (OSError,subprocess.TimeoutExpired):
        out = ""
    found = {}
    for line in out.splitlines():
        if m := _KEY.search(line):
            found[m[1]] = f"{m[1]} {m[2]}"
    best = next((found[k] for k in KEY_ORDER if k in found),None)
    if not best:
        raise MachineError("jump" if jump else "unreachable")
    try:
        return {"hostkey":best,"fingerprint":fingerprint(best)}
    except ValueError:
        raise MachineError("changed") from None


def argv(folder,m,command,password=False,agent=False):
    folder = Path(folder)
    auth = (["-oPreferredAuthentications=password,keyboard-interactive","-oPubkeyAuthentication=no","-oNumberOfPasswordPrompts=1"] if password
            else ["-oBatchMode=yes","-oIdentitiesOnly=yes",f"-oIdentityFile={_option(folder/'id_ed25519')}"])
    if agent:
        auth = ["-oBatchMode=yes","-oIdentityFile=none","-oPreferredAuthentications=publickey"]
    if m.get("jump"):
        via = jump_host(folder,m["jump"])
        address(m["host"],m["port"])
        # The jump must explicitly allow forwarding. Keep both host keys pinned.
        route = argv(folder,via,"")[:-1]
        route[1:1] = ["-W",f'[{m["host"]}]:{m["port"]}']
        auth.append("-oProxyCommand="+shlex.join(route).replace("%","%%"))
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
    if "administratively prohibited" in stderr or "stdio forwarding failed" in stderr:
        return "jump"
    if "Permission denied" in stderr or "Too many authentication failures" in stderr:
        return "login"
    return "unreachable"


def _valid_inner(kind,name):
    if not isinstance(kind,str) or kind not in ENGINES or not isinstance(name,str):
        return False
    if kind=="pct":
        return bool(re.fullmatch(r"[1-9][0-9]{2,8}",name))
    return bool((_POD if kind in PODS else _INNER).fullmatch(name))


def _valid_home(home):
    return isinstance(home,str) and 1<=len(home)<=256 and home.startswith("/") and not re.search(r"[\x00-\x1f\x7f]",home)


def reachable(ips):
    good = []
    for value in ips:
        try:
            ip = ipaddress.ip_address(str(value).split("%")[0].split("/")[0])
        except ValueError:
            continue
        if not (ip.is_loopback or ip.is_link_local or ip.is_multicast or ip.is_unspecified or str(ip) in good):
            good.append(str(ip))
    return sorted(good,key=lambda x:":" in x)[:8]


def within(inside,root=False,home=""):
    """The order that enters in a container. Every piece was checked when it was saved, and is checked again."""
    kind,name = inside.get("kind"),inside.get("name")
    if not _valid_inner(kind,name):
        raise MachineError("host")
    if home and not _valid_home(home):
        raise MachineError("host")
    order = [*(["sudo","-n"] if inside.get("sudo") else []),*ENGINES[kind]]
    if kind in ("docker","podman"):
        order += ["-i",*(["-e",f"HOME={home}"] if root and home else []),*(["-u","0"] if root else []),name]
    elif kind in PODS:
        space,pod,box = name.split("/")
        order += ["-i","-n",space,pod,"-c",box,"--"]
    else:
        order += [name,"--"]
    if root and kind in PODS:
        order += ["sh","-c",'if [ "$(id -u)" = 0 ]; then exec bash -s; else exec sudo -n env "HOME=$HOME" bash -s; fi']
    else:
        order += ["bash","-s"]
    if kind in PODS:
        cluster = inside.get("cluster")
        if not isinstance(cluster,str) or not re.fullmatch("[a-f0-9]{64}",cluster) or inside.get("sudo"):
            raise MachineError("host")
        cli = shlex.join(ENGINES[kind][:-1])
        view = " config view --minify -o 'jsonpath={.current-context}/{.clusters[0].name}/{.clusters[0].cluster.server}'"
        check = 'scopeid=$('+cli+view+' </dev/null) && stamp=$(printf %s "$scopeid" | sha256sum) && [ "$' + '{stamp%% *}" = '+cluster+' ] || exit 78; '
        return check+shlex.join(order)
    return shlex.join(order)


def look_inside(folder,ident,run=subprocess.run):
    """Containers and virtual machines of a connected machine. It changes nothing."""
    m = find(folder,ident)
    if not m or m.get("inside"):
        raise MachineError("unknown")
    out = remote(folder,m,INSIDE,90,run=run)
    if "@@I end" not in out:
        raise MachineError("login")
    rows,seen = [],set()
    for line in out.splitlines():
        part = line.split("|",5)
        if len(part)!=6 or part[0]!="@@I" or (part[1],part[2],part[4]) in seen:
            continue
        _,kind,name,state,who,more = part
        if kind!="vm" and not _valid_inner(kind,name):
            continue
        if kind in PODS and (who!="user" or not re.fullmatch("[a-f0-9]{64}",more)):
            continue
        seen.add((kind,name,who))
        ips = reachable(more.split()) if kind=="vm" else []
        rows.append(dict(kind=kind,cluster=more if kind in PODS else "",name=name[:60] if kind=="vm" else name,on=state.strip().lower() in ("running","up"),sudo=who=="root",host=ips[0] if ips else "",ips=ips,about="" if kind in ("vm",*PODS,"pct") else more.split(" ")[0][:80]))
    return sorted(rows,key=lambda x:(not x["on"],x["kind"],x["name"].lower()))[:600]


def add_inside(folder,ident,kind,name,run=subprocess.run,*,sudo=None,cluster=None):
    """Connect a container of a connected machine. It must be in its list right now."""
    if not _valid_inner(kind,name):
        raise MachineError("unknown")
    holder = find(folder,ident)
    matches = [x for x in look_inside(folder,ident,run) if (x["kind"],x["name"])==(kind,name) and kind in ENGINES
               and (sudo is None or x["sudo"] is sudo) and (cluster is None or x["cluster"]==cluster)]
    row = matches[0] if len(matches)==1 else None
    if not row:
        raise MachineError("unknown")
    if not row["on"]:
        raise MachineError("stopped")
    m = find(folder,ident)
    if not m or m!=holder or m.get("inside"):
        raise MachineError("unknown")
    inside = dict(kind=kind,name=name,sudo=row["sudo"])
    if kind in PODS:
        inside["cluster"] = row["cluster"]
    trial = dict(m,inside=inside)
    if "@@M bash" not in remote(folder,trial,'echo "@@M bash"\n',20,run=run):
        raise MachineError("nobash")
    found = detect(folder,trial,run)
    def edit(data):
        if holder not in data:
            raise MachineError("changed")
        old = next((x for x in data if x.get("inside")==inside and (x["host"],x["port"],x.get("jump"),x["user"])==(m["host"],m["port"],m.get("jump"),m["user"])),None)
        if not old and len(data)>=MAX:
            raise MachineError("full")
        new = old or {"id":_ident(name.split("/")[-2] if kind in PODS else name,{x["id"] for x in data})}
        new.update({k:m[k] for k in ("host","port","user","hostkey","jump") if k in m},name=(name.split("/")[1] if kind in PODS else name)[:60],source="added",software=new.get("software",[]) if new.get("hostkey")==m["hostkey"] else [],inside=inside,**dict(found,reset=False))
        if not old:
            data.append(new)
        return dict(new)
    return _change(folder,edit)


def remote(folder,m,script,timeout=60,root=False,run=subprocess.run,*,with_status=False):
    """Return even partial output. With status, return (output, exit code), None on timeout."""
    # HOME stays that of the learner, so the exercise folder is the same with and without root.
    command = """sh -c 'exec sudo -n env "HOME=$HOME" bash -s'""" if root and m["user"]!="root" else "bash -s"
    if m.get("inside"):
        command = within(m["inside"],root,home=m.get("inside_home",""))
    try:
        done = run(argv(folder,m,command),input=script,capture_output=True,text=True,errors="replace",timeout=timeout)
    except subprocess.TimeoutExpired as e:
        if not e.stdout:
            raise MachineError("timeout") from None
        out = e.stdout or ""
        text = out if isinstance(out,str) else out.decode(errors="replace")
        return (text, None) if with_status else text
    except OSError:
        raise MachineError("unreachable") from None
    if m.get("inside") and done.returncode and not done.stdout:
        if done.returncode==78 and m["inside"]["kind"] in PODS:
            raise MachineError("cluster")
        if "not running" in done.stderr.lower():
            raise MachineError("stopped")
        if "forbidden" in done.stderr.lower() or "permission denied" in done.stderr.lower() and done.returncode!=255:
            raise MachineError("exec")
    if done.returncode==255 and not done.stdout:
        raise MachineError(_reason(done.stderr))
    if root and done.returncode and not done.stdout and "sudo:" in done.stderr:
        raise MachineError("sudo")
    return (done.stdout, done.returncode) if with_status else done.stdout


@contextmanager
def _identity(private,env):
    """Feed one key over stdin to a short-lived, isolated OpenSSH agent."""
    if not isinstance(private,str) or not 1<=len(private)<=32768 or "\0" in private:
        raise MachineError("private")
    with tempfile.TemporaryDirectory() as d:
        sock = str(Path(d)/"agent")
        with subprocess.Popen(["ssh-agent","-D","-a",sock],stdin=subprocess.DEVNULL,
                              stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL) as agent:
            try:
                for _ in range(100):
                    if Path(sock).exists() or agent.poll() is not None:
                        break
                    time.sleep(.02)
                # On a wrong passphrase ssh-add can ask indefinitely. Answer once.
                ask = Path(d)/"ask"
                ask.write_text('#!/bin/sh\nmkdir "$0.used" 2>/dev/null || exit 1\nprintf "%s\\n" "$STUDY_ONCE"\n')
                ask.chmod(0o700)
                env = dict(env,SSH_AUTH_SOCK=sock,SSH_ASKPASS=str(ask))
                added = subprocess.run(["ssh-add","-t","60","-"],input=private.strip().replace("\r","")+"\n",
                                       text=True,env=env,capture_output=True,timeout=12,errors="replace")
                if added.returncode:
                    raise MachineError("private")
                yield dict(os.environ,SSH_AUTH_SOCK=sock)
            finally:
                agent.terminate()


def once(folder,m,command,password,run=subprocess.run,private=None,phrase=""):
    """Password or private key for one SSH command. Only the public host key is written."""
    secret = phrase if private is not None else password
    if not isinstance(secret,str) or len(secret)>256 or re.search(r"[\x00\r\n]",secret) or (not secret and private is None):
        raise MachineError("password")
    helper = _folder(folder)/"askpass"
    _write(helper,'#!/bin/sh\nprintf "%s\\n" "$STUDY_ONCE"\n')
    helper.chmod(0o700)
    env = dict(os.environ,SSH_ASKPASS=str(helper),SSH_ASKPASS_REQUIRE="force",STUDY_ONCE=secret)
    def enter(auth):
        return run(argv(folder,m,command,private is None,private is not None),capture_output=True,text=True,
                   errors="replace",timeout=40,env=auth,stdin=subprocess.DEVNULL)
    try:
        if private is not None:
            with _identity(private,env) as auth:
                done = enter(auth)
        else:
            done = enter(env)
    except (OSError,subprocess.TimeoutExpired):
        raise MachineError("private" if private is not None else "unreachable") from None
    if done.returncode==255:
        reason = _reason(done.stderr)
        raise MachineError(("private" if private is not None else "password") if reason=="login" else reason)
    return done


def install_key(folder,m,password,run=subprocess.run,private=None,phrase=""):
    line = authorized_line(folder)
    command = "sh -c "+shlex.quote(INSTALL.format(key=shlex.quote(public_key(folder).split()[1]),line=shlex.quote(line)))
    done = once(folder,m,command,password,run,private,phrase)
    if "@@M ok" not in done.stdout:
        raise MachineError("login")


def detect(folder,m,run=subprocess.run):
    out = remote(folder,m,DETECT,60,run=run)
    if "@@M end" not in out:
        raise MachineError("login")
    get = lambda key: [x[len("@@M "+key)+1:].strip()[:80] for x in out.splitlines() if x.startswith(f"@@M {key} ")]
    known = ("files","network","http","systemd","docker","kubernetes","root","reboot",*platforms.CAPS,*platforms.LANGS)
    if m.get("inside"):
        known = [k for k in known if k not in ("systemd","reboot")]
    homes = [x[len("@@M home "):].strip() for x in out.splitlines() if x.startswith("@@M home ")]
    home = homes[0] if homes and _valid_home(homes[0]) else ""
    return dict(inside_user=(get("user") or [""])[0] if m.get("inside") else "",inside_home=home if m.get("inside") else "",hostname=(get("hostname") or [""])[0],os=(get("os") or [""])[0],caps=[c for c in known if c in get("cap")],
                reset=not m.get("inside") and (m.get("source")=="proxmox" or bool(get("reset"))),seen=int(time.time()))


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
    try:
        fingerprint(hostkey)
    except ValueError:
        raise MachineError("changed") from None
    jump = body.get("jump") or None
    if jump:
        jump_host(folder,jump)
    public_key(folder)
    before = {}
    def edit(data):
        old = next((m for m in data if m.get("vm")==vm),None) if vm else next((m for m in data if not m.get("inside") and not m.get("vm") and m.get("jump")==jump and ((m["host"],m["port"])==(host,port) or m["name"]==name and m.get("source")==source!="added")),None)
        if not old and len(data)>=MAX:
            raise MachineError("full")
        before.update(old or {})
        m = old or {"id":_ident(name,{x["id"] for x in data})}
        if m.get("hostkey")!=hostkey:
            m["software"] = []  # another system, or the same one made again
        m.update(name=name,host=host,port=port,user=user,hostkey=hostkey,source=source,**({"vm":vm} if vm else {}))
        if jump:
            m["jump"] = jump
        if not old:
            m.update(caps=[],os="",hostname="",reset=False,seen=0)
            data.append(m)
        return dict(m)
    m = _change(folder,edit)
    try:
        if body.get("password") or "private" in body:
            install_key(folder,m,body.get("password"),run,body.get("private"),body.get("phrase",""))
        return test(folder,m["id"],run)
    except MachineError:
        # A machine that worked stays as it was. A new one is kept unconnected, to try again.
        if before.get("seen"):
            update(folder,m["id"],before)
        raise


def edit_connection(folder,ident,body,run=subprocess.run):
    """Test with the existing pinned host key before replacing the saved connection."""
    old = find(folder,ident)
    if not old:
        raise MachineError("unknown")
    previous = body.get("previous")
    current = public(old)
    fields = ("id","name","host","port","user","fingerprint","jump","inside","source","vm")
    if not isinstance(previous,dict) or any(previous.get(k)!=current[k] for k in fields):
        raise MachineError("selection")
    name,host,port,user = (body.get(k) for k in ("name","host","port","user"))
    if not isinstance(name,str) or not _NAME.fullmatch(name.strip()) or not user:
        raise MachineError("host")
    address(host,port,user)
    trial = dict(old,name=name.strip(),host=host,port=port,user=user)
    def validate(data):
        if old not in data:
            raise MachineError("selection")
        if not old.get("inside") and any(x["id"]!=ident and not x.get("inside") and
                (x["host"].lower(),x["port"],x.get("jump"))==(host.lower(),port,old.get("jump")) for x in data):
            raise MachineError("duplicate")
    validate(rows(folder))
    if body.get("password") or "private" in body:
        install_key(folder,trial,body.get("password"),run,body.get("private"),body.get("phrase",""))
    trial.update(detect(folder,trial,run))
    def save(data):
        validate(data)
        data[data.index(old)] = trial
        if not old.get("inside"):
            # Its containers are reached through it, with the same address and user.
            way = lambda x:(x["host"],x["port"],x["user"],x.get("jump"))
            for x in data:
                if x.get("inside") and way(x)==way(old):
                    x.update(host=host,port=port,user=user)
        return trial
    return _change(folder,save)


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
        if any(m.get("jump")==ident for m in data):
            raise MachineError("inuse")
        removed = next(m for m in data if m["id"]==ident)
        if removed.get("source")=="lab":
            ignored = Path(folder)/"ignored-lab"
            keys = ignored.read_text().splitlines() if ignored.exists() else []
            _write(ignored,"\n".join([*keys,removed["hostkey"]]))
        data.remove(removed)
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
            ignored = Path(folder)/"ignored-lab"
            if ignored.exists() and data["hostkey"] in ignored.read_text().splitlines():
                continue
            known = next((m for m in rows(folder) if (m["host"],m["port"])==(data["host"],data["port"])
                          or m.get("source")=="lab" and m["hostkey"]==data["hostkey"]),None)
            if not known or known["hostkey"]!=data["hostkey"] or not known["seen"]:
                add(folder,{k:data[k] for k in ("name","host","port","user","hostkey")},"lab")
        except (OSError,ValueError,KeyError,TypeError):
            continue  # still starting: it is tried again on the next visit


def public(m):
    return {k:m.get(k) for k in ("id","name","host","port","user","source","os","hostname","caps","reset","seen","vm","software","inside","jump")}|{"fingerprint":fingerprint(m["hostkey"])}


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
