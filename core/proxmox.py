"""Practice VMs made from the web on the learner's own Proxmox.

vm/proxmox.sh runs once on Proxmox: it leaves a template, a pool and a token that can only
touch that pool, and prints one line to paste here. The app keeps the token in a private file
and only ever changes VMs it made itself, which carry a mark of this installation.
"""
import base64
import hashlib
import hmac
import http.client
import json
import logging
import re
import secrets
import ssl
import threading
import time
from pathlib import Path
from urllib.parse import quote, urlencode

import machines

KEYS = {"host":machines._HOST,"node":re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}"),"pool":re.compile(r"[A-Za-z0-9][\w-]{0,40}"),
        "token":re.compile(r"[\w.-]{1,60}@(?:pam|pve)![\w.-]{1,60}"),"secret":re.compile(r"[0-9a-fA-F-]{36}"),
        "fingerprint":re.compile(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}")}
MAX = 6
SNAPSHOT = "clean"
PAUSE = 3
TOOLS = r'''cloud-init status --wait >/dev/null 2>&1
if command -v dnf >/dev/null; then
  dnf -y -q install firewalld lvm2 cronie policycoreutils-python-utils curl tar nano bash-completion man-db git python3 >/dev/null 2>&1 && systemctl enable --now -q firewalld crond && echo "@@M tools"
else
  apt-get -qq update >/dev/null 2>&1; DEBIAN_FRONTEND=noninteractive apt-get -y -qq install firewalld lvm2 cron acl curl nano bash-completion man-db git python3 >/dev/null 2>&1 && echo "@@M tools"
fi
sync
'''
lock = threading.Lock()
job = {}  # what is being done now, or how the last one ended


class ProxmoxError(machines.MachineError):
    """Codes for the page: line, unreachable, changed, login, denied, template, full, unknown, busy, failed, silent, tools, reset."""


def _file(folder):
    return Path(folder)/"proxmox.json"


def load(folder):
    try:
        data = json.loads(_file(folder).read_text())
        return data if isinstance(data,dict) and isinstance(data.get("vms"),dict) else None
    except (OSError,ValueError):
        return None


def _save(folder,data):
    machines._write(_file(machines._folder(folder)),json.dumps(data,indent=1)+"\n")  # mode 0600


def _edit(folder,change):
    with lock:
        data = load(folder)
        if not data:
            raise ProxmoxError("unknown")
        change(data)
        _save(folder,data)
    return data


def call(c,method,path,body=None,timeout=30):
    """One API request. The token only leaves once the certificate turned out to be the pinned one."""
    plain = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    plain.check_hostname,plain.verify_mode = False,ssl.CERT_NONE  # replaced by the exact fingerprint below
    link = http.client.HTTPSConnection(c["host"],c["port"],timeout=timeout,context=plain)
    try:
        link.connect()
        seen = hashlib.sha256(link.sock.getpeercert(True)).hexdigest()
        if not hmac.compare_digest(seen,c["fingerprint"].replace(":","").lower()):
            raise ProxmoxError("changed")
        head = {"Authorization":f'PVEAPIToken={c["token"]}={c["secret"]}'}
        data = None
        if method=="POST":
            data = urlencode(body or {})
            head["Content-Type"] = "application/x-www-form-urlencoded"
        link.request(method,"/api2/json"+path,data,head)
        answer = link.getresponse()
        raw = answer.read(5_000_000)
    except (OSError,http.client.HTTPException):
        raise ProxmoxError("unreachable") from None
    finally:
        link.close()
    if answer.status in (401,403):
        raise ProxmoxError("login" if answer.status==401 else "denied")
    if answer.status!=200:
        logging.warning("Proxmox %s %s: %s %s",method,path,answer.status,answer.reason)
        raise ProxmoxError("failed")
    try:
        return json.loads(raw).get("data")
    except (ValueError,AttributeError):
        raise ProxmoxError("failed") from None


def _vm(c,vmid,rest=""):
    return f'/nodes/{c["node"]}/qemu/{int(vmid)}{rest}'


def _wait(c,task,limit=600):
    """Proxmox answers with a task. Follow it to the end."""
    if not isinstance(task,str) or not task.startswith("UPID:"):
        return
    end = time.monotonic()+limit
    while time.monotonic()<end:
        state = call(c,"GET",f'/nodes/{c["node"]}/tasks/{quote(task,safe="")}/status') or {}
        if state.get("status")=="stopped":
            if not str(state.get("exitstatus","")).startswith(("OK","WARNINGS")):
                logging.warning("Proxmox task failed: %s",str(state.get("exitstatus"))[:200])
                raise ProxmoxError("failed")
            return
        time.sleep(PAUSE)
    raise ProxmoxError("silent")


def _do(c,vmid,rest,body=None,limit=600):
    _wait(c,call(c,"POST",_vm(c,vmid,rest),body),limit)


# ---- the connection ----
def connect(folder,line):
    """`line` is what vm/proxmox.sh printed: base64 of the settings."""
    try:
        got = json.loads(base64.b64decode("".join(line.split()),validate=True)) if isinstance(line,str) and len(line)<4000 else None
        c = {k:got[k] for k in (*KEYS,"port","template")}
        if not all(isinstance(c[k],str) and rule.fullmatch(c[k]) for k,rule in KEYS.items()):
            raise ValueError
        if type(c["port"]) is not int or not 1<=c["port"]<=65535 or type(c["template"]) is not int or not 100<=c["template"]<=999_999_999:
            raise ValueError
    except (ValueError,KeyError,TypeError):
        raise ProxmoxError("line") from None
    if str((call(c,"GET",_vm(c,c["template"],"/config"),timeout=12) or {}).get("template",""))!="1":
        raise ProxmoxError("template")
    with lock:
        old = load(folder) or {}
        if old.get("vms") and (old["host"],old["node"])!=(c["host"],c["node"]):
            raise ProxmoxError("full")  # its VMs would be left without an owner
        _save(folder,dict(c,mark=old.get("mark") or secrets.token_hex(8),vms=old.get("vms",{})))


def disconnect(folder):
    with lock:
        if (load(folder) or {}).get("vms"):
            raise ProxmoxError("full")
        _file(folder).unlink(missing_ok=True)


# ---- the VMs ----
def _present(c):
    """{number: state} of the VMs the token can see."""
    return {int(x["vmid"]):x.get("status","") for x in call(c,"GET",f'/nodes/{c["node"]}/qemu',timeout=12) or []}


def _mine(c,vmid):
    """Never act on a VM the app did not make, even if someone reused its number."""
    if str(vmid) not in c["vms"]:
        raise ProxmoxError("unknown")
    if f'study-lab {c["mark"]}' not in str((call(c,"GET",_vm(c,vmid,"/config")) or {}).get("description","")):
        raise ProxmoxError("changed")


def _address(c,vmid,limit=240):
    """The guest agent says which address the VM got."""
    end = time.monotonic()+limit
    while time.monotonic()<end:
        try:
            cards = (call(c,"GET",_vm(c,vmid,"/agent/network-get-interfaces")) or {}).get("result") or []
            found = [a["ip-address"] for x in cards if x.get("name")!="lo" for a in x.get("ip-addresses",[]) if a.get("ip-address-type")=="ipv4"]
            good = next((x for x in found if not x.startswith(("127.","169.254."))),None)
            if good:
                return good
        except ProxmoxError as e:
            if str(e) not in ("failed","unreachable"):  # it is still starting
                raise
        except (TypeError,KeyError,AttributeError):
            pass
        time.sleep(PAUSE)
    raise ProxmoxError("silent")


def _join(folder,c,vmid):
    """Wait for SSH and connect the machine. Its address may have changed since the last time."""
    host,name = _address(c,vmid),c["vms"][str(vmid)]["name"]
    end = time.monotonic()+180
    while True:
        known = next((m for m in machines.rows(folder) if m.get("vm")==int(vmid)),None)
        try:
            if known:
                if known["host"]!=host:
                    machines.update(folder,known["id"],{"host":host})
                return machines.test(folder,known["id"])
            key = machines.scan(host,22)["hostkey"]
            return machines.add(folder,dict(name=name,host=host,port=22,user="study",hostkey=key),"proxmox",vm=int(vmid))
        except machines.MachineError as e:
            if time.monotonic()>end or str(e) in ("full","changed"):
                raise
            time.sleep(PAUSE)


def _create(folder,name,memory,cores):
    c = load(folder)
    job["step"] = "clone"
    vmid = int(call(c,"GET","/cluster/nextid"))
    if str(vmid) in c["vms"]:
        raise ProxmoxError("unknown")
    job["vm"] = vmid
    # Written down first: a restart halfway must not leave a VM nobody knows about.
    c = _edit(folder,lambda d:d["vms"].update({str(vmid):{"name":name,"ready":False}}))
    host = re.sub(r"[^a-z0-9]+","-",name.lower()).strip("-")[:40].strip("-") or "lab"
    order = dict(newid=vmid,name=host,pool=c["pool"],description=f'study-lab {c["mark"]}')
    try:
        try:
            _do(c,c["template"],"/clone",dict(order,full=0))
        except ProxmoxError as e:
            if str(e)!="failed" or vmid in _present(c):
                raise
            _do(c,c["template"],"/clone",dict(order,full=1),1800)  # storage without linked clones
    except ProxmoxError as e:
        # A copy that is still running may appear later: it stays in the list, where it can be deleted.
        if str(e)!="silent" and vmid not in _present(c):
            _edit(folder,lambda d:d["vms"].pop(str(vmid),None))
        raise
    job["step"] = "configure"
    base = call(c,"GET",_vm(c,vmid,"/config")) or {}
    storage = str(base.get("scsi0") or base.get("virtio0") or "").split(":")[0]
    values = dict(cores=cores,memory=memory,ciuser="study",ipconfig0="ip=dhcp",agent=1,onboot=0,
                  sshkeys=quote(machines.public_key(folder)+" study-lab",safe=""))
    if storage and "scsi1" not in base:
        values["scsi1"] = storage+":5"  # a second disk to practise partitions and LVM
    _do(c,vmid,"/config",values)
    job["step"] = "start"
    _do(c,vmid,"/status/start")
    job["step"] = "connect"
    m = _join(folder,c,vmid)
    job["step"] = "tools"
    if "@@M tools" not in machines.remote(folder,m,TOOLS,900,True):
        raise ProxmoxError("tools")
    job["step"] = "snapshot"
    # Switched off, so the clean state is a complete one.
    _do(c,vmid,"/status/shutdown",dict(timeout=90,forceStop=1))
    _do(c,vmid,"/snapshot",dict(snapname=SNAPSHOT,description="Study Lab"))
    _edit(folder,lambda d:d["vms"][str(vmid)].update(ready=True))
    _do(c,vmid,"/status/start")
    job["step"] = "connect"
    _join(folder,c,vmid)


def _start(folder,vmid):
    c = load(folder)
    _mine(c,vmid)
    job["step"] = "start"
    if _present(c).get(vmid)!="running":
        _do(c,vmid,"/status/start")
    job["step"] = "connect"
    _join(folder,c,vmid)


def _stop(folder,vmid):
    c = load(folder)
    _mine(c,vmid)
    job["step"] = "stop"
    _do(c,vmid,"/status/shutdown",dict(timeout=90,forceStop=1))


def _reset(folder,vmid):
    c = load(folder)
    _mine(c,vmid)
    if not c["vms"][str(vmid)].get("ready"):
        raise ProxmoxError("reset")
    job["step"] = "clean"
    if _present(c).get(vmid)!="stopped":
        _do(c,vmid,"/status/stop")
    _do(c,vmid,f"/snapshot/{SNAPSHOT}/rollback")
    _start(folder,vmid)


def _delete(folder,vmid):
    c = load(folder)
    job["step"] = "delete"
    live = _present(c)
    if vmid in live:
        _mine(c,vmid)
        if live[vmid]!="stopped":
            _do(c,vmid,"/status/stop")
        _wait(c,call(c,"DELETE",_vm(c,vmid)))
    for m in machines.rows(folder):
        if m.get("vm")==vmid:
            machines.remove(folder,m["id"])
    _edit(folder,lambda d:d["vms"].pop(str(vmid),None))


WORK = {"start":_start,"stop":_stop,"reset":_reset,"delete":_delete}


# ---- what the page does ----
def _run(work,args):
    error = ""
    try:
        work(*args)
    except machines.MachineError as e:
        error = str(e)
    except Exception:
        logging.exception("Proxmox")
        error = "failed"
    with lock:
        job.update(state="failed" if error else "done",error=error)


def _begin(kind,work,*args,vm=None):
    """One thing at a time, in the background: making a VM takes minutes."""
    with lock:
        if job.get("state")=="running":
            raise ProxmoxError("busy")
        job.clear()
        job.update(state="running",kind=kind,step="",error="",vm=vm)
    threading.Thread(target=_run,args=(work,args),daemon=True).start()


def status(folder):
    c = load(folder)
    if not c:
        return {"connected":False,"job":dict(job)}
    rows,live,error = {m.get("vm"):m["id"] for m in machines.rows(folder)},{},""
    try:
        live = _present(c)
    except (ProxmoxError,KeyError,ValueError,TypeError) as e:
        error = str(e) if isinstance(e,ProxmoxError) else "failed"
    return {"connected":True,"host":c["host"],"node":c["node"],"error":error,"job":dict(job),"max":MAX,
            "vms":[dict(id=int(k),name=v["name"],ready=bool(v.get("ready")),machine=rows.get(int(k)),
                        state=live.get(int(k),"" if error else "gone")) for k,v in c["vms"].items()]}


def act(folder,body):
    action,vm = body.get("action"),body.get("vm")
    if action=="connect":
        connect(folder,body.get("line"))
    elif action=="disconnect":
        disconnect(folder)
    elif action=="create":
        name,memory,cores,c = body.get("name"),body.get("memory",1536),body.get("cores",1),load(folder)
        if not c or not isinstance(name,str) or not machines._NAME.fullmatch(name.strip()) or not name.strip() or memory not in (1024,1536,2048,4096) or cores not in (1,2,4):
            raise ProxmoxError("host")
        if len(c["vms"])>=MAX:
            raise ProxmoxError("full")
        _begin("create",_create,folder,name.strip(),memory,cores)
    elif type(vm) is int and isinstance(action,str) and action in WORK and str(vm) in (load(folder) or {"vms":{}})["vms"]:
        # What cannot be undone names its VM twice.
        if action in ("reset","delete") and body.get("confirm")!=vm:
            raise ProxmoxError("unknown")
        _begin(action,WORK[action],folder,vm,vm=vm)
    else:
        raise ProxmoxError("unknown")
    return status(folder)
