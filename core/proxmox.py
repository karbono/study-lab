"""Practice VMs made from the web or the terminal on the learner's own Proxmox.

It is connected from the page, entering in Proxmox once, or with vm/proxmox.sh, which prints one
line to paste here. Both leave a pool and a token that can only make machines there. The app keeps
the token in a private file, and only ever changes VMs it made itself, which carry a mark of this
installation.

A system comes from the official image of its distribution, or from an installer ISO that answers
its own questions. Any other ISO is started for the learner to install by hand.
"""
import base64
import fcntl
import hashlib
import hmac
import http.client
import json
import logging
import os
import re
import secrets
import ssl
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import quote, unquote, urlencode, urlsplit

import machines
import seed
import software

KEYS = {"host":machines._HOST,"node":re.compile(r"[A-Za-z0-9][A-Za-z0-9-]{0,62}"),"pool":re.compile(r"[A-Za-z0-9][\w-]{0,40}"),
        "token":re.compile(r"[\w.-]{1,60}@(?:pam|pve)![\w.-]{1,60}"),"secret":re.compile(r"[0-9a-fA-F-]{36}"),
        "fingerprint":re.compile(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}"),"storage":re.compile(r"[A-Za-z][\w.-]{0,60}"),"files":re.compile(r"[A-Za-z][\w.-]{0,60}"),
        "bridge":re.compile(r"[A-Za-z][\w.-]{0,14}")}
NUMBERS = {"port":(1,65535),"vlan":(0,4094),"cpu":(1,4)}
MAX = 8
MEMORY,CORES,DISK = (1024,1536,2048,3072,4096,6144,8192,12288,16384),(1,2,4,8),(16,32,64,128)
_ISO = re.compile(r"[A-Za-z][\w.-]{0,60}:iso/[\w.+-]{1,120}\.iso")
_URL = re.compile(r"https?://[A-Za-z0-9.-]+(?::\d{1,5})?/[\w.~%/+@=&?,-]{1,400}")
SNAPSHOTS = ("clean","clean2")  # they take turns: the old one goes when the new one is there
PAUSE = 3
TOOLS = r'''cloud-init status --wait >/dev/null 2>&1
[ ! -d /etc/cloud ] || touch /etc/cloud/cloud-init.disabled
if command -v dnf >/dev/null; then
  dnf -y -q install firewalld lvm2 cronie policycoreutils-python-utils curl tar nano bash-completion man-db git python3 >/dev/null 2>&1 && systemctl enable --now -q firewalld crond && echo "@@M tools"
else
  apt-get -qq update >/dev/null 2>&1; DEBIAN_FRONTEND=noninteractive apt-get -y -qq -o Dpkg::Options::=--force-unsafe-io install firewalld lvm2 cron acl curl nano bash-completion man-db git python3 >/dev/null 2>&1 && echo "@@M tools"
fi
[ -z "$1" ] || hostnamectl set-hostname "$1"
sync
'''
lock = threading.Lock()
configuration = threading.Lock()
job = {}  # what is being done now, or how the last one ended


class ProxmoxError(machines.MachineError):
    """Codes for the page: line, unreachable, changed, login, denied, cpu, image, full, unknown, busy, failed, silent, tools, install, reset.
    While connecting: address, wrong, code, badcode, nocode, admin, old, expired, storage, node, noaddress."""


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


def _token(c):
    return f'PVEAPIToken={c["token"]}={c["secret"]}'


def _open(c,timeout):
    """A connection whose certificate turned out to be the pinned one. Nothing is sent before that."""
    plain = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    plain.check_hostname,plain.verify_mode = False,ssl.CERT_NONE  # replaced by the exact fingerprint below
    link = http.client.HTTPSConnection(c["host"],c["port"],timeout=timeout,context=plain)
    try:
        link.connect()
        seen = hashlib.sha256(link.sock.getpeercert(True)).hexdigest()
        if not hmac.compare_digest(seen,c["fingerprint"].replace(":","").lower()):
            raise ProxmoxError("changed")
    except (OSError,http.client.HTTPException):
        link.close()
        raise ProxmoxError("unreachable") from None
    except ProxmoxError:
        link.close()
        raise
    return link


def _answer(link,method,path):
    answer = link.getresponse()
    raw = answer.read(5_000_000)
    if answer.status in (401,403):
        raise ProxmoxError("login" if answer.status==401 else "denied")
    if answer.status!=200:
        if not path.endswith("/agent/network-get-interfaces"):  # it fails until the system has started
            logging.warning("Proxmox %s %s: %s",method,path,answer.status)
        raise ProxmoxError("failed")
    try:
        return json.loads(raw).get("data")
    except (ValueError,AttributeError):
        raise ProxmoxError("failed") from None


def call(c,method,path,body=None,timeout=30,file=None):
    """One API request."""
    link = _open(c,timeout)
    try:
        head,data = dict(c["head"]) if "head" in c else {"Authorization":_token(c)},None
        if file:
            edge = secrets.token_hex(16)
            part = lambda extra,value: f'--{edge}\r\nContent-Disposition: form-data; {extra}\r\n\r\n'.encode()+value+b"\r\n"
            data = part('name="content"',b"iso")+part(f'name="filename"; filename="{file[0]}"',file[1])+f"--{edge}--\r\n".encode()
            head["Content-Type"] = "multipart/form-data; boundary="+edge
        elif method in ("POST","PUT"):
            data = urlencode(body or {})
            head["Content-Type"] = "application/x-www-form-urlencoded"
        link.request(method,"/api2/json"+path,data,head)
        return _answer(link,method,path)
    except (OSError,http.client.HTTPException):
        raise ProxmoxError("unreachable") from None
    finally:
        link.close()


def _vm(c,vmid,rest=""):
    return f'/nodes/{c["node"]}/qemu/{int(vmid)}{rest}'


def _patient(ask,times=20):
    """A question that is repeated while something long goes on: a server that is busy for a moment does not end it."""
    for left in range(times,-1,-1):
        try:
            return ask()
        except ProxmoxError as e:
            if str(e) not in ("unreachable","failed") or not left:
                raise
            time.sleep(PAUSE)


def _wait(c,task,limit=600):
    """Proxmox answers with a task. Follow it to the end."""
    if not isinstance(task,str) or not task.startswith("UPID:"):
        return
    end = time.monotonic()+limit
    while time.monotonic()<end:
        state = _patient(lambda: call(c,"GET",f'/nodes/{c["node"]}/tasks/{quote(task,safe="")}/status')) or {}
        if state.get("status")=="stopped":
            if not str(state.get("exitstatus","")).startswith(("OK","WARNINGS")):
                logging.warning("Proxmox task failed: %s",str(state.get("exitstatus"))[:200])
                raise ProxmoxError("failed")
            return
        time.sleep(PAUSE)
    raise ProxmoxError("silent")


def _do(c,vmid,rest,body=None,limit=600,method="POST"):
    _wait(c,call(c,method,_vm(c,vmid,rest),body),limit)


# ---- the connection ----
def connect(folder,line):
    """`line` is what vm/proxmox.sh printed: base64 of the settings."""
    try:
        got = json.loads(base64.b64decode("".join(line.split()),validate=True)) if isinstance(line,str) and len(line)<4000 else None
        c = {k:got[k] for k in (*KEYS,*NUMBERS)}
        if not all(isinstance(c[k],str) and rule.fullmatch(c[k]) for k,rule in KEYS.items()):
            raise ValueError
        if not all(type(c[k]) is int and low<=c[k]<=high for k,(low,high) in NUMBERS.items()):
            raise ValueError
    except (ValueError,KeyError,TypeError):
        raise ProxmoxError("line") from None
    with configuration:
        _adopt(folder,c)


def _adopt(folder,c):
    """Keep a connection that has been seen working."""
    if "import" not in str((call(c,"GET",f'/nodes/{c["node"]}/storage/{c["files"]}/status',timeout=12) or {}).get("content","")):
        raise ProxmoxError("denied")
    with lock:
        old = load(folder) or {}
        if old.get("vms") and (old["host"],old["node"])!=(c["host"],c["node"]):
            raise ProxmoxError("full")  # its VMs would be left without an owner
        pending = _pending_revokes(folder)
        if (old.get("host"),old.get("port"),old.get("token"))!=(c["host"],c["port"],c["token"]):
            _queue_revoke(folder,old)
        try:
            _save(folder,dict(c,mark=old.get("mark") or secrets.token_hex(8),vms=old.get("vms",{})))
        except OSError:
            _save_revokes(folder,pending)
            raise


# ---- the connection, from the page ----
# The administrator enters once. What that leaves is the same limited user as vm/proxmox.sh. The password is
# never kept, and the session only lives here, in memory, until it is used or its time is over.
WHO,POOL = "study-lab@pve","study-lab"
SESSION = 900
VMS = ("VM.Allocate VM.Audit VM.PowerMgmt VM.Snapshot VM.Snapshot.Rollback VM.Config.CPU VM.Config.Memory VM.Config.Disk VM.Config.CDROM "
       "VM.Config.Cloudinit VM.Config.Network VM.Config.Options VM.Config.HWType")
_USER = re.compile(r"[^\s:/!@]{1,60}@[A-Za-z][\w.-]{1,31}")
_TOKEN = re.compile(r"[^\s:/!@]{1,60}@[A-Za-z][\w.-]{1,31}![A-Za-z][\w.-]{1,60}")
_session = {}


def _where(body):
    """Address and port, also when the address of the Proxmox page is pasted whole."""
    host,port = body.get("host"),body.get("port") or 8006
    if not isinstance(host,str) or type(port) is not int:
        raise ProxmoxError("address")
    host = host.strip()
    if "://" in host:
        try:
            link = urlsplit(host)
            host,port = link.hostname or "",link.port or (443 if link.scheme=="https" else port)
        except ValueError:
            raise ProxmoxError("address") from None
    elif (pair := re.fullmatch(r"\[([a-fA-F0-9:]+)\]:(\d{1,5})",host) or re.fullmatch(r"([^:]+):(\d{1,5})",host)):
        host,port = pair[1],int(pair[2])
    if not machines._HOST.fullmatch(host) or not 1<=port<=65535:
        raise ProxmoxError("address")
    return host,port


def find(body):
    """Who answers there. Nothing is sent: the learner compares the identity first."""
    host,port = _where(body)
    plain = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    plain.check_hostname,plain.verify_mode = False,ssl.CERT_NONE
    link = http.client.HTTPSConnection(host,port,timeout=12,context=plain)
    try:
        link.connect()
        seen = hashlib.sha256(link.sock.getpeercert(True)).hexdigest().upper()
    except (OSError,http.client.HTTPException):
        raise ProxmoxError("unreachable") from None
    finally:
        link.close()
    return {"host":host,"port":port,"fingerprint":":".join(seen[i:i+2] for i in range(0,64,2))}


def _login(c,user,password,code):
    """The headers of a session of the administrator."""
    if _TOKEN.fullmatch(user):
        c["head"] = {"Authorization":f"PVEAPIToken={user}={password}"}
        return
    user = user if "@" in user else user+"@pam"
    if not _USER.fullmatch(user):
        raise ProxmoxError("wrong")
    def ticket(**fields):
        try:
            got = call(dict(c,head={}),"POST","/access/ticket",dict(username=user,**fields)) or {}
            return got if isinstance(got.get("ticket"),str) else {}
        except ProxmoxError as e:
            raise ProxmoxError("wrong" if str(e) in ("login","denied","failed") else str(e)) from None
    got = ticket(password=password)
    if got.get("NeedTFA"):
        if '"totp":true' not in unquote(got["ticket"]).replace(" ",""):
            raise ProxmoxError("nocode")  # a security key only works in the browser that has it: a token is the way
        if not code:
            raise ProxmoxError("code")
        try:
            got = ticket(**{"password":"totp:"+code,"tfa-challenge":got["ticket"]})
        except ProxmoxError as e:
            raise ProxmoxError("badcode" if str(e)=="wrong" else str(e)) from None
    if not got or got.get("NeedTFA") or not isinstance(got.get("CSRFPreventionToken"),str):
        raise ProxmoxError("wrong")
    c["head"] = {"Cookie":"PVEAuthCookie="+quote(got["ticket"],safe=""),"CSRFPreventionToken":got["CSRFPreventionToken"]}


def _admin(c,method,path,body=None):
    """What only an administrator can do."""
    try:
        return call(c,method,path,body)
    except ProxmoxError as e:
        raise ProxmoxError({"denied":"admin","login":"expired"}.get(str(e),str(e))) from None


def enter(body):
    """Enter once and say what there is: nodes, disks, networks and the machines that already exist."""
    host,port = _where(body)
    user,password,code,seen = (body.get(k) if isinstance(body.get(k),str) else "" for k in ("user","password","code","fingerprint"))
    user,code = user.strip() or "root@pam",re.sub(r"\s","",code)
    if not KEYS["fingerprint"].fullmatch(seen):
        raise ProxmoxError("changed")
    if not password or len(password)>1000 or not password.isprintable() or not re.fullmatch(r"\d{0,10}",code):
        raise ProxmoxError("wrong")
    c = dict(host=host,port=port,fingerprint=seen)
    _login(c,user,password,code)
    try:
        version = str((call(c,"GET","/version") or {}).get("version",""))
    except ProxmoxError as e:
        raise ProxmoxError("wrong" if str(e)=="login" else str(e)) from None
    number = tuple(int(x) for x in re.findall(r"\d+",version)[:2])
    if number<(8,4):
        raise ProxmoxError("old")
    nodes = []
    for x in _admin(c,"GET","/nodes") or []:
        name = str(x.get("node",""))
        if x.get("status")!="online" or not KEYS["node"].fullmatch(name):
            continue
        try:
            disks = [d for d in _admin(c,"GET",f"/nodes/{name}/storage?content=images&enabled=1") or [] if d.get("active") and KEYS["storage"].fullmatch(str(d.get("storage")))]
            nets = [str(n.get("iface")) for n in _admin(c,"GET",f"/nodes/{name}/network?type=any_local_bridge") or []]
        except ProxmoxError as error:
            if str(error)=="admin":
                continue  # a read-only account may still see its own VMs
            raise
        nodes.append(dict(name=name,storages=[dict(name=d["storage"],free=int(d.get("avail") or 0)) for d in sorted(disks,key=lambda d:-int(d.get("avail") or 0))],
                          bridges=sorted((n for n in nets if KEYS["bridge"].fullmatch(n)),key=lambda n:(n!="vmbr0",n))))
    others = [dict(id=int(x["vmid"]),name=str(x.get("name") or x["vmid"])[:60],node=x["node"],kind=x["type"],on=x.get("status")=="running")
              for x in _admin(c,"GET","/cluster/resources?type=vm") or [] if x.get("type") in ("qemu","lxc") and not x.get("template") and KEYS["node"].fullmatch(str(x.get("node")))]
    ident = secrets.token_urlsafe(24)
    with lock:
        if _session:
            _session["timer"].cancel()
        _session.clear()
        _session.update(id=ident,until=time.monotonic()+SESSION,c=c,version=number,nodes=nodes,others=others)
        expires = threading.Timer(SESSION,leave,args=({"session":ident},))
        expires.daemon = True
        _session["timer"] = expires
        expires.start()
    return {"session":ident,"nodes":nodes,"others":sorted(others,key=lambda x:(not x["on"],x["name"].lower()))}


def _inside(body):
    with lock:
        if _session and time.monotonic()>=_session["until"]:
            _session.clear()
        if not _session or not isinstance(body.get("session"),str) or not hmac.compare_digest(body["session"].encode(),_session["id"].encode()):
            raise ProxmoxError("expired")
        return dict(_session)


def leave(body=None):
    """Forget the session. Proxmox ends it by itself after two hours."""
    with lock:
        if _session and (body is None or body.get("session")==_session.get("id")):
            _session["timer"].cancel()
            _session.clear()


def address(body):
    """The address of a machine that already exists. It is only read."""
    s = _inside(body)
    vm = next((x for x in s["others"] if type(body.get("vm")) is int and x["id"]==body["vm"]),None)
    if not vm:
        raise ProxmoxError("unknown")
    found = []
    try:
        if vm["kind"]=="lxc":
            cards = call(s["c"],"GET",f'/nodes/{vm["node"]}/lxc/{vm["id"]}/interfaces') or []
            found = [x.get(k,"") for x in cards if x.get("name")!="lo" for k in ("inet","inet6")]
        else:
            cards = (call(s["c"],"GET",f'/nodes/{vm["node"]}/qemu/{vm["id"]}/agent/network-get-interfaces') or {}).get("result") or []
            found = [str(a.get("ip-address","")) for x in cards if x.get("name")!="lo" and not str(x.get("name")).startswith(("docker","br-","veth","virbr","cni","podman"))
                     for a in x.get("ip-addresses") or [] if a.get("ip-address-type") in ("ipv4","ipv6")]
    except ProxmoxError as e:
        if str(e) in ("unreachable","changed","login","denied"):
            raise ProxmoxError("expired" if str(e)=="login" else str(e)) from None
    except (TypeError,AttributeError):
        pass
    ips = machines.reachable(found)
    if not ips:
        raise ProxmoxError("noaddress")
    return {"host":ips[0],"name":vm["name"],"ips":ips}


def setup(folder,body):
    # Check the session inside the lock. A second request cannot reuse it
    # after the first request has saved the connection and called leave().
    if not configuration.acquire(blocking=False):
        raise ProxmoxError("busy")
    try:
        _setup(folder,body)
    finally:
        configuration.release()


_WEB_TOKEN = re.compile(re.escape(WHO)+r"!web-[a-f0-9]{16}")


def _revoke_file(folder):
    return Path(folder)/"proxmox-revoke.json"


def _pending_revokes(folder):
    try:
        data = json.loads(_revoke_file(folder).read_text())
    except (OSError,ValueError):
        return []
    if not isinstance(data,list):
        return []
    return [dict(host=x["host"],port=x["port"],id=x["id"]) for x in data
            if isinstance(x,dict) and isinstance(x.get("host"),str) and type(x.get("port")) is int
            and isinstance(x.get("id"),str) and re.fullmatch(r"web-[a-f0-9]{16}",x["id"])][-64:]


def _save_revokes(folder,items):
    path = _revoke_file(folder)
    if not items:
        path.unlink(missing_ok=True)
    else:
        machines._write(_revoke_file(machines._folder(folder)),json.dumps(items[-64:],indent=1)+"\n")


def _queue_revoke(folder,c):
    token = c.get("token","")
    if _WEB_TOKEN.fullmatch(token):
        entry = dict(host=c["host"],port=c["port"],id=token.split("!")[1])
        items = _pending_revokes(folder)
        if entry not in items:
            _save_revokes(folder,items+[entry])


def _setup(folder,body):
    """The same as vm/proxmox.sh, through the API: a pool, a user that can make machines there and nowhere else, and its token."""
    s = _inside(body)
    c,vlan = s["c"],body.get("vlan") or 0
    node = next((x for x in s["nodes"] if x["name"]==body.get("node")),None)
    if not node:
        raise ProxmoxError("node")
    storage,bridge = body.get("storage"),body.get("bridge")
    if storage not in [x["name"] for x in node["storages"]] or bridge not in node["bridges"] or type(vlan) is not int or not 0<=vlan<=4094:
        raise ProxmoxError("storage")
    old = load(folder) or {}
    if old.get("vms") and any(old.get(k)!=v for k,v in dict(host=c["host"],port=c["port"],node=node["name"],storage=storage,bridge=bridge).items()):
        raise ProxmoxError("resources")
    ask = lambda method,where,/,**fields: _admin(c,method,where,fields)
    at = f'/nodes/{node["name"]}'
    files = f'study-lab-{node["name"]}'
    drives = {x.get("storage"):x for x in ask("GET",at+"/storage") or []}
    configured = {x.get("storage"):x for x in ask("GET","/storage") or []}
    if files in drives or files in configured:
        cfg = configured.get(files) or drives.get(files) or {}
        raw_nodes = cfg.get("nodes")
        nodes = [str(x).strip() for x in (raw_nodes if isinstance(raw_nodes,list) else str(raw_nodes or "").replace(" ",",").split(",")) if str(x).strip()]
        if (files not in drives
            or cfg.get("type")!="dir"
            or str(cfg.get("path","")).rstrip("/")!="/var/lib/study-lab-files"
            or nodes!=[node["name"]]
            or not {"iso","import"}<=set(str(cfg.get("content","")).split(","))):
            raise ProxmoxError("storage")
    pools = {x["poolid"]:x for x in ask("GET","/pools") or []}
    roles = {x.get("roleid"):set(str(x.get("privs","")).replace(","," ").split()) for x in ask("GET","/access/roles") or []}
    # Asking the guest agent has another name since version 9.
    needed = {"StudyLab":VMS+(" VM.GuestAgent.Audit" if s["version"]>=(9,0) else " VM.Monitor"),
              "StudyLabFiles":"Datastore.Audit Datastore.AllocateTemplate","StudyLabRead":"Datastore.Audit"}
    if any(role in roles and roles[role]!=set(privs.split()) for role,privs in needed.items()):
        raise ProxmoxError("role")
    users = {u["userid"]:u for u in ask("GET","/access/users") or []}
    grants = [("/pool/"+POOL,"StudyLab"),("/storage/"+storage,"PVEDatastoreUser"),
              ("/storage/"+files,"StudyLabFiles"),("/sdn/zones/localnetwork/"+bridge,"PVESDNUser")]
    for name,x in drives.items():
        if name!=files and "iso" in str(x.get("content","")).split(",") and KEYS["files"].fullmatch(str(name)):
            grants.append(("/storage/"+name,"StudyLabRead"))
    flags = str(((ask("GET",at+"/status") or {}).get("cpuinfo") or {}).get("flags","")).split()
    prefix = f"/access/users/{quote(WHO,safe='@')}/token/"
    ident = "web-"+secrets.token_hex(8)
    token = WHO+"!"+ident

    def revoke(name):
        try:
            ask("DELETE",prefix+name)
            return True
        except ProxmoxError:
            logging.warning("Proxmox: could not revoke the unused Study Lab token %s",name)
            return False

    # A separated token receives only this selection, even if the user already
    # had access to other stores. Keep the previous credential until adoption.
    existing = {(a["path"],a["roleid"]) for a in ask("GET","/access/acl") or []
                if a.get("type")=="user" and a.get("ugid")==WHO}
    user_tokens = None
    if WHO in users:
        if users[WHO].get("comment")!="Study Lab":
            raise ProxmoxError("account")
        user_tokens = ask("GET",prefix.rstrip("/")) or []
        if set(grants)-existing and any(t.get("privsep") not in (1,"1") for t in user_tokens):
            raise ProxmoxError("account")
    if POOL in pools and pools[POOL].get("comment")!="Practice machines of Study Lab":
        raise ProxmoxError("account")
    created,added,token_made = [],[],False
    try:
        if files not in drives:
            ask("POST","/storage",storage=files,type="dir",path="/var/lib/study-lab-files",content="iso,import",nodes=node["name"])
            created.append("/storage/"+files)
        if POOL not in pools:
            ask("POST","/pools",poolid=POOL,comment="Practice machines of Study Lab")
            created.append("/pools/"+POOL)
        for role,privs in needed.items():
            if role not in roles:
                ask("POST","/access/roles",roleid=role,privs=privs)
                created.append("/access/roles/"+role)
        if WHO not in users:
            ask("POST","/access/users",userid=WHO,comment="Study Lab")
            created.append(f"/access/users/{quote(WHO,safe='@')}")
        result = ask("POST",prefix+ident,privsep=1) or {}
        token_made = True
        secret = str(result.get("value",""))
        if not KEYS["secret"].fullmatch(secret):
            raise ProxmoxError("failed")
        for path,role in grants:
            user = {} if (path,role) in existing else {"users":WHO}
            ask("PUT","/access/acl",path=path,tokens=token,roles=role,**user)
            if user:
                added.append((path,role))
        _adopt(folder,dict(host=c["host"],port=c["port"],node=node["name"],pool=POOL,token=token,secret=secret,fingerprint=c["fingerprint"],
                           storage=storage,files=files,bridge=bridge,vlan=vlan,cpu=3 if "avx2" in flags else 2))
    except Exception:
        if token_made and not revoke(ident):
            try:
                _queue_revoke(folder,dict(c,token=token))
            except OSError:
                logging.warning("Proxmox: could not record pending revocation of %s",ident)
        for path,role in reversed(added):
            try:
                ask("PUT","/access/acl",path=path,users=WHO,roles=role,delete=1)
            except ProxmoxError:
                logging.warning("Proxmox: could not undo the Study Lab grant on %s",path)
        for path in reversed(created):
            try:
                ask("DELETE",path)
            except ProxmoxError:
                logging.warning("Proxmox: could not undo the Study Lab resource %s",path)
        raise
    with lock:
        pending = _pending_revokes(folder)
    known_ids = {t.get("tokenid") for t in user_tokens} if user_tokens is not None else None
    keep = []
    for item in pending:
        if (item["host"],item["port"])==(c["host"],c["port"]) and item["id"]!=ident:
            if revoke(item["id"]) or (known_ids is not None and item["id"] not in known_ids):
                continue
        keep.append(item)
    with lock:
        _save_revokes(folder,keep)
    leave(body)


def disconnect(folder):
    with configuration,lock:
        old = load(folder) or {}
        if old.get("vms"):
            raise ProxmoxError("full")
        _queue_revoke(folder,old)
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


# ---- where a system comes from ----
def _files(c,storage,content):
    return {x["volid"]:x.get("size",0) for x in call(c,"GET",f'/nodes/{c["node"]}/storage/{storage}/content?content={content}') or []}


def isos(c):
    """Installers in the storages the token can read."""
    out = []
    for x in call(c,"GET",f'/nodes/{c["node"]}/storage?content=iso&enabled=1') or []:
        out += [v for v in _files(c,x["storage"],"iso") if _ISO.fullmatch(v) and "/study-lab-" not in v]
    return [dict(id=v,name=v.split("/")[-1],alone=bool(software.UNATTENDED.fullmatch(v.split("/")[-1]))) for v in sorted(out)]


def _send(c,file,url,check=None):
    """Bring an image and hand it to Proxmox as it arrives, without keeping it here. Proxmox checks its sum."""
    volume = f'{c["files"]}:import/{file}'
    if volume in _files(c,c["files"],"import"):
        return volume
    job["step"] = "download"
    link = None
    try:
        with urllib.request.urlopen(url,timeout=60) as source:
            size = int(source.headers.get("Content-Length") or 0)
            if not 0<size<30_000_000_000:
                raise ProxmoxError("image")
            edge = secrets.token_hex(16)
            fields = {"content":"import",**({"checksum-algorithm":check[0],"checksum":check[1]} if check else {})}
            head = "".join(f'--{edge}\r\nContent-Disposition: form-data; name="{k}"\r\n\r\n{v}\r\n' for k,v in fields.items())
            head = (head+f'--{edge}\r\nContent-Disposition: form-data; name="filename"; filename="{file}"\r\nContent-Type: application/octet-stream\r\n\r\n').encode()
            tail = f"\r\n--{edge}--\r\n".encode()
            link = _open(c,600)
            link.putrequest("POST",f'/api2/json/nodes/{c["node"]}/storage/{c["files"]}/upload')
            for k,v in (("Authorization",_token(c)),("Content-Type","multipart/form-data; boundary="+edge),("Content-Length",str(len(head)+size+len(tail)))):
                link.putheader(k,v)
            link.endheaders(head)
            sent = 0
            while block := source.read(1<<20):
                link.send(block)
                sent += len(block)
                job["item"] = f"{sent*100//size} %"
            link.send(tail)
            task = _answer(link,"POST","upload")
        _wait(c,task,1800)
    except (OSError,ValueError,http.client.HTTPException):
        raise ProxmoxError("image") from None
    except ProxmoxError as e:
        raise ProxmoxError("image" if str(e)=="failed" else str(e)) from None
    finally:
        job["item"] = ""
        if link:
            link.close()
    return volume


def _image(c,system):
    if system.startswith("http"):
        return _send(c,f"study-lab-{hashlib.sha256(system.encode()).hexdigest()[:12]}.qcow2",system)
    x = software.SYSTEMS[system]
    older = c["cpu"]<x["needs"]
    if older and not x["old"]:
        raise ProxmoxError("cpu")
    url,file = x["old"] if older else x["image"],f'study-lab-{system}{"-old" if older else ""}.qcow2'
    if f'{c["files"]}:import/{file}' in _files(c,c["files"],"import"):
        return f'{c["files"]}:import/{file}'
    base,name = url.rsplit("/",1)
    try:
        with urllib.request.urlopen(url+x["sums"] if x["sums"].startswith(".") else base+"/"+x["sums"],timeout=30) as answer:
            check = software.checksum(answer.read(1_000_000).decode(errors="replace"),name)
    except OSError:
        raise ProxmoxError("image") from None
    return _send(c,file,url,check)


def _seed(folder,c,kind):
    """The disc with the answers. The same one serves every machine of this installation."""
    key = machines.public_key(folder)+" study-lab"
    file = f'study-lab-{kind}-{hashlib.sha256((key+seed.KICKSTART+str(seed.TOOLS)).encode()).hexdigest()[:12]}.iso'
    volume = f'{c["files"]}:iso/{file}'
    if volume not in _files(c,c["files"],"iso"):
        data = seed.cloud(key) if kind=="cloud" else seed.kickstart(key)
        _wait(c,call(c,"POST",f'/nodes/{c["node"]}/storage/{c["files"]}/upload',file=(file,data)))
    return volume


def _off(c,vmid,limit):
    """The installer switches the VM off when it ends."""
    end = time.monotonic()+limit
    while _patient(lambda: _present(c)).get(vmid)=="running":
        if time.monotonic()>end:
            raise ProxmoxError("silent")
        time.sleep(PAUSE)


def _by_hand(spec):
    """An installer that asks questions."""
    return bool(_ISO.fullmatch(spec["system"])) and not (spec["alone"] and software.UNATTENDED.fullmatch(spec["system"].split("/")[-1]))


def _create(folder,spec):
    c,system = load(folder),spec["system"]
    iso = system if _ISO.fullmatch(system) else ""
    alone = not _by_hand(spec)
    disk = f'{c["storage"]}:{spec["disk"]}' if iso else f'{c["storage"]}:0,import-from={_image(c,system)}'
    discs = {"ide2":_seed(folder,c,"kickstart" if iso else "cloud")+",media=cdrom"} if alone else {}
    if iso:
        discs["ide0"] = iso+",media=cdrom"
    job["step"] = "make"
    vmid = int(call(c,"GET","/cluster/nextid"))
    if str(vmid) in c["vms"]:
        raise ProxmoxError("unknown")
    job["vm"] = vmid
    # Written down first: a restart halfway must not leave a VM nobody knows about.
    c = _edit(folder,lambda d:d["vms"].update({str(vmid):{"name":spec["name"],"ready":False,"system":system,"manual":not alone}}))
    host = re.sub(r"[^a-z0-9]+","-",spec["name"].lower()).strip("-")[:40].strip("-") or "lab"
    room = max(spec["memory"],3072) if iso else spec["memory"]  # the installers need more than the system
    net = f'virtio,bridge={c["bridge"]}'+(f',tag={c["vlan"]}' if c["vlan"] else "")
    values = dict(vmid=vmid,name=host,pool=c["pool"],description=f'study-lab {c["mark"]}',ostype="l26",cpu="host",cores=spec["cores"],memory=room,agent=1,onboot=0,
                  scsihw="virtio-scsi-single",net0=net,vga="std",scsi0=disk+",backup=0,discard=on",boot="order=scsi0"+(";ide0" if iso else ""),**discs)
    spare = dict(scsi1=c["storage"]+":5,backup=0,serial=RHCSALAB")  # a second disk to practise partitions and LVM
    if alone:
        values |= dict(serial0="socket",**({} if iso else spare))  # an installer only sees the disk it has to use
    try:
        _wait(c,call(c,"POST",f'/nodes/{c["node"]}/qemu',values),1800)
    except ProxmoxError as e:
        # A copy that is still running may appear later: it stays in the list, where it can be deleted.
        if str(e)!="silent" and vmid not in _present(c):
            _edit(folder,lambda d:d["vms"].pop(str(vmid),None))
        raise
    if not iso:
        _do(c,vmid,"/resize",dict(disk="scsi0",size=f'{spec["disk"]}G'),method="PUT")
    job["step"] = "start"
    _do(c,vmid,"/status/start")
    if not alone:
        return
    if iso:
        job["step"] = "install"
        _off(c,vmid,5400)
        _do(c,vmid,"/config",dict(spare,memory=spec["memory"],delete="ide2",boot="order=scsi0"))
        _do(c,vmid,"/status/start")
    job["step"] = "connect"
    m = _join(folder,c,vmid)
    job["step"] = "tools"
    if "@@M tools" not in machines.remote(folder,m,f"set -- {host}\n"+TOOLS,900,True):
        raise ProxmoxError("tools")
    _add(folder,m["id"],spec["what"])
    _keep(folder,vmid)


def _add(folder,ident,what):
    def progress(name):
        job.update(step="software",item=name)
    software.install(folder,ident,what,progress)


def _clean(c,vmid):
    """The snapshot with the clean state of a VM."""
    v = c["vms"][str(vmid)]
    return v.get("snapshot",SNAPSHOTS[0]) if v.get("ready") else ""


def _forget(c,vmid,current):
    """Delete our snapshots that are not the current one, such as those of an attempt that was cut short."""
    there = {x.get("name") for x in call(c,"GET",_vm(c,vmid,"/snapshot")) or []}
    for name in SNAPSHOTS:
        if name in there and name!=current:
            _do(c,vmid,"/snapshot/"+name,method="DELETE")


def _keep(folder,vmid):
    """What the machine is now becomes its clean state. Switched off, so that it is a complete one."""
    c = load(folder)
    _mine(c,vmid)
    job["step"] = "snapshot"
    _do(c,vmid,"/status/shutdown",dict(timeout=90,forceStop=1))
    if "ide2" in (call(c,"GET",_vm(c,vmid,"/config")) or {}):
        _do(c,vmid,"/config",dict(delete="ide2"))
    old = _clean(c,vmid)
    new = SNAPSHOTS[old==SNAPSHOTS[0]]
    try:
        _forget(c,vmid,old)
        _do(c,vmid,"/snapshot",dict(snapname=new,description="Study Lab"))
        kept = next((m.get("software") or [] for m in machines.rows(folder) if m.get("vm")==vmid),[])
        c = _edit(folder,lambda d:d["vms"][str(vmid)].update(ready=True,manual=False,software=kept,snapshot=new))
        _forget(c,vmid,new)
    finally:
        _do(c,vmid,"/status/start")
    job["step"] = "connect"
    _join(folder,c,vmid)


def _install(folder,ident,what,keep):
    m = machines.find(folder,ident)
    _add(folder,ident,what)
    if keep and m and m.get("vm"):
        _keep(folder,m["vm"])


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
    _forget(c,vmid,_clean(c,vmid))  # some storages only go back to the last one
    _do(c,vmid,f"/snapshot/{_clean(c,vmid)}/rollback")
    for m in machines.rows(folder):
        if m.get("vm")==vmid:
            machines.update(folder,m["id"],{"software":c["vms"][str(vmid)].get("software",[])})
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


WORK = {"start":_start,"stop":_stop,"reset":_reset,"keep":_keep,"delete":_delete}


# ---- what the page does ----
def _run(work,args,held):
    error = detail = ""
    try:
        work(*args)
    except machines.MachineError as e:
        error,detail = str(e),getattr(e,"detail","")
    except Exception:
        import reports
        reports.failure("machines")
        logging.exception("Proxmox")
        error = "failed"
    finally:
        held.close()
    with lock:
        job.update(state="failed" if error else "done",error=error,detail=detail)


def begin(folder,kind,work,*args,**about):
    """One thing at a time, in the background: making a machine takes minutes. The terminal waits for the same turn."""
    global job
    held = open(machines._folder(folder)/".job","a")
    with lock:
        try:
            if job.get("state")=="running":
                raise BlockingIOError
            for left in range(5,-1,-1):
                try:
                    fcntl.flock(held,fcntl.LOCK_EX|fcntl.LOCK_NB)
                    break
                except BlockingIOError:  # somebody could be only looking, which lasts an instant
                    if not left:
                        raise
                    time.sleep(0.05)
        except BlockingIOError:
            held.close()
            raise ProxmoxError("busy") from None
        job = started = dict(state="running",kind=kind,step="",item="",error="",detail="",vm=None,machine=None)
        started.update(about)
    threading.Thread(target=_run,args=(work,args,held),daemon=True).start()
    threading.Thread(target=_tell,args=(folder,),daemon=True).start()
    return started  # each caller can wait on its own result, even after another job starts


def _tell(folder):
    """While it lasts, leave how it goes in a file: the page shows what the terminal does, and the other way round."""
    path,last = machines._folder(folder)/"job.json",None
    while (now := dict(job)).get("state")=="running":
        if now!=last:
            try:
                machines._write(path,json.dumps(now))
            except OSError:
                return
            last = now
        time.sleep(1)


def current(folder):
    """What is being done now, here or in another process."""
    now = dict(job)
    if now.get("state")=="running":
        return now
    try:
        with open(Path(folder)/".job","a") as held:
            try:
                fcntl.flock(held,fcntl.LOCK_SH|fcntl.LOCK_NB)
            except BlockingIOError:
                other = json.loads((Path(folder)/"job.json").read_text())
                return other if isinstance(other,dict) and other.get("state")=="running" else now
    except (OSError,ValueError):
        pass
    return now


def status(folder):
    if os.getenv("STUDY_ENABLE_CHECKS")=="0":
        return {"connected":False,"error":"off","job":{}}
    c = load(folder)
    if not c:
        return {"connected":False,"job":current(folder)}
    rows,live,error = {m.get("vm"):m["id"] for m in machines.rows(folder)},{},""
    try:
        live = _present(c)
    except (ProxmoxError,KeyError,ValueError,TypeError) as e:
        error = str(e) if isinstance(e,ProxmoxError) else "failed"
    if "files" not in c:
        error = "line"  # connected with the first version of the script
    webhost = "["+c["host"]+"]" if ":" in c["host"] else c["host"]
    return {"connected":True,"host":c["host"],"port":c["port"],"node":c["node"],"error":error,"job":current(folder),"max":MAX,"cpu":c.get("cpu",3),
            "vms":[dict(id=int(k),name=v["name"],ready=bool(v.get("ready")),machine=rows.get(int(k)),manual=bool(v.get("manual")),
                        console=f'https://{webhost}:{c["port"]}/?console=kvm&novnc=1&node={c["node"]}&vmid={k}',
                        state=live.get(int(k),"" if error else "gone")) for k,v in c["vms"].items()]}


def wanted(c,body):
    """What to create, checked. Used by the page and by the terminal."""
    name,system = body.get("name"),body.get("system") or "almalinux-10"
    if not isinstance(name,str) or not machines._NAME.fullmatch(name.strip()) or not name.strip():
        raise ProxmoxError("host")
    if not isinstance(system,str) or system not in software.SYSTEMS and not _ISO.fullmatch(system) and not _URL.fullmatch(system):
        raise ProxmoxError("image")
    what = software.order(body)
    spec = dict(name=name.strip(),system=system,memory=body.get("memory") or next(x for x in MEMORY if x>=software.memory(what)),cores=body.get("cores") or 2,disk=body.get("disk") or 16,alone=body.get("alone") is not False,what=what)
    if any(type(spec[k]) is not int or spec[k] not in options for k,options in (("memory",MEMORY),("cores",CORES),("disk",DISK))):
        raise ProxmoxError("host")
    if _by_hand(spec) and any(what.values()):
        raise ProxmoxError("byhand")  # it is installed later, when the machine is connected
    if len(c["vms"])>=MAX:
        raise ProxmoxError("full")
    return spec


def act(folder,body,*,track=False):
    action,vm = body.get("action"),body.get("vm")
    if action not in ("leave","disconnect") and os.getenv("STUDY_ENABLE_CHECKS")=="0":
        raise ProxmoxError("off")  # this server runs nothing on other machines
    if action in ("find","enter","address"):
        return {"find":find,"enter":enter,"address":address}[action](body)
    if action=="connect":
        connect(folder,body.get("line"))
    elif action=="setup":
        setup(folder,body)
    elif action=="leave":
        leave(body)
    elif action=="disconnect":
        disconnect(folder)
    elif action=="install":
        # On any connected machine, wherever it runs.
        if not isinstance(body.get("id"),str) or not (m := machines.find(folder,body["id"])):
            raise ProxmoxError("unknown")
        begin(folder,"install",_install,folder,m["id"],software.order(body),body.get("keep") is True,machine=m["id"],vm=m.get("vm"))
    elif action in ("create","isos"):
        c = load(folder)
        if not c or "files" not in c:
            raise ProxmoxError("line")
        if action=="isos":
            return dict(status(folder),isos=isos(c))
        begin(folder,"create",_create,folder,wanted(c,body))
    elif type(vm) is int and isinstance(action,str) and action in WORK and str(vm) in (load(folder) or {"vms":{}})["vms"]:
        # What cannot be undone names its VM twice.
        if action in ("reset","delete","keep") and body.get("confirm")!=vm:
            raise ProxmoxError("unknown")
        started = begin(folder,action,WORK[action],folder,vm,vm=vm)
        if track:
            return started
    else:
        raise ProxmoxError("unknown")
    return status(folder)
