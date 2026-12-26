"""Network equipment, firewalls, databases and Windows servers connected to this installation.

The app only sends the looks that core/platforms.py allows. A key is used where the equipment accepts
one. Where it does not, the password stays in a file of this server that only the app can read, and
no page, export or private copy ever carries it.
"""
import base64
import contextlib
import fcntl
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import secrets
import signal
import socket
import ssl
import subprocess
import tempfile
import threading
import time

import machines
import platforms
from machines import MachineError

MAX = 30
LIMIT = 200_000  # characters of one answer
_USER = re.compile(r"[A-Za-z_][A-Za-z0-9_.@\\-]{0,63}")
_CONTEXT = re.compile(r"[A-Za-z0-9][\w.-]{0,62}")
# What equipment of ten years ago still speaks. Only for the ones marked as old.
OLD = ["-oKexAlgorithms=+diffie-hellman-group14-sha1,diffie-hellman-group-exchange-sha1,diffie-hellman-group1-sha1","-oCiphers=+aes128-cbc,aes256-cbc,3des-cbc","-oMACs=+hmac-sha1","-oPubkeyAcceptedAlgorithms=+ssh-rsa"]


def _read(path,empty):
    try:
        data = json.loads(path.read_text())
        return data if isinstance(data,type(empty)) else empty
    except (OSError,ValueError):
        return empty


def _whole(path):
    """Before writing: a file that is there and cannot be read is not the same as none, and must not be replaced by an empty one."""
    secret = path.suffix==".secret"
    try:
        if not path.exists():
            return {} if secret else []
        held = json.loads(path.read_text())
        if not isinstance(held,dict if secret else list) or not secret and not all(map(_known_row,held)):
            raise ValueError
        return held
    except (OSError,ValueError):
        raise MachineError("store") from None


def _known_row(d):
    return isinstance(d,dict) and isinstance(d.get("platform"),str) and d["platform"] in platforms.PLATFORMS


def rows(folder):
    return [d for d in _read(Path(folder)/"devices.json",[]) if _known_row(d)]


def find(folder,ident):
    return next((d for d in rows(folder) if d["id"]==ident),None)


def _change(folder,edit):
    folder = machines._folder(folder)
    with machines._locked(folder):
        data,hidden = _whole(folder/"devices.json"),_whole(folder/"devices.secret")
        result = edit(data,hidden)
        new = {"devices.json":json.dumps(data,ensure_ascii=False,indent=1)+"\n",
               "devices.secret":json.dumps({k:v for k,v in hidden.items() if any(d["id"]==k for d in data)})+"\n",
               "known_devices":"".join(f'device-{d["id"]} {d["hostkey"]}\n' for d in data if d.get("hostkey"))}
        before = {name:(folder/name).read_text() if (folder/name).exists() else None for name in new}
        try:
            for name,text in new.items():
                machines._write(folder/name,text)
        except OSError:
            # The three go together: an address must not end up with the password of another.
            for name,text in before.items():
                try:
                    machines._write(folder/name,text) if text is not None else (folder/name).unlink(missing_ok=True)
                except OSError:
                    pass
            raise MachineError("store") from None
    return result


_SAME = ("platform","host","port","user","hostkey")


def _secret(folder,d):
    """Its password, if that name is still the same equipment: meanwhile it may have been removed, and another one added."""
    folder = Path(folder)
    if not folder.is_dir():
        return ""
    with machines._locked(folder):
        row,hidden = find(folder,d["id"]),_read(folder/"devices.secret",{})
    if row and any(row.get(k)!=d.get(k) for k in (*_SAME,"cert")):
        raise MachineError("unknown")
    return hidden.get(d["id"],"") if row else ""


# ---- our keys ----
def keys(folder):
    """{ed25519, rsa}: some equipment only accepts the second kind."""
    folder = machines._folder(folder)
    out = {"ed25519":machines.public_key(folder)}
    with machines._locked(folder):
        if not (folder/"id_rsa").exists():
            subprocess.run(["ssh-keygen","-q","-t","rsa","-b","3072","-N","","-C","study-lab","-f",str(folder/"id_rsa")],check=True,timeout=60,stdin=subprocess.DEVNULL)
    out["rsa"] = " ".join((folder/"id_rsa.pub").read_text().split()[:2])
    return out


def recipe(folder,platform,user=""):
    """What to paste on the equipment: an account that only looks, with our key or with a password of its own."""
    x = platforms.PLATFORMS.get(platform)
    if not x or x["reach"]=="tool":
        raise MachineError("unknown")
    user = user or ("study" if x["enrol"] else x["user"])
    if user and not _USER.fullmatch(user) or x["enrol"] and not re.fullmatch(r"[A-Za-z][A-Za-z0-9_-]{0,30}",user):
        raise MachineError("host")
    if not x["enrol"]:
        return {"user":user,"paste":"","secret":""}
    mine = keys(folder)
    rsa = mine["rsa"].split()[1]
    # Nobody has to remember it: every time the block is asked for, there is a new one. Letters and digits do not need quotes anywhere.
    secret = secrets.token_hex(3)+"-"+secrets.token_hex(3).upper()+"-Lab7"
    values = dict(user=user,secret=secret,ed25519=mine["ed25519"],rsa=mine["rsa"],ed25519_base64=mine["ed25519"].split()[1],
                  rsa_base64=base64.b64encode(mine["rsa"].encode()).decode(),rsa_lines="\n".join("   "+(mine["rsa"]+" study-lab")[n:n+200] for n in range(0,len(mine["rsa"])+10,200)))
    paste = re.sub(r"\{(\w+)\}",lambda m:values.get(m[1],m[0]),x["enrol"])
    return {"user":user,"paste":paste,"secret":secret if x["auth"]=="password" else ""}


# ---- by SSH ----
def _argv(folder,d,order,password):
    folder = Path(folder)
    x = platforms.PLATFORMS[d["platform"]]
    auth = (["-oPreferredAuthentications=password,keyboard-interactive","-oPubkeyAuthentication=no","-oNumberOfPasswordPrompts=1"] if password
            else ["-oBatchMode=yes","-oIdentitiesOnly=yes",f"-oIdentityFile={machines._option(folder/('id_rsa' if x['key']=='rsa' else 'id_ed25519'))}"])
    kind = d["hostkey"].split()[0]
    return ["ssh","-F","none","-T",*auth,*(OLD if d.get("old") else []),"-oStrictHostKeyChecking=yes",f"-oUserKnownHostsFile={machines._option(folder/'known_devices')}","-oGlobalKnownHostsFile=none",
            f'-oHostKeyAlias=device-{d["id"]}',f'-oHostKeyAlgorithms={machines.algorithms(d["hostkey"])}{",ssh-rsa" if d.get("old") and kind=="ssh-rsa" else ""}',"-oCheckHostIP=no","-oUpdateHostKeys=no","-oForwardAgent=no",
            "-oClearAllForwardings=yes","-oConnectTimeout=8","-p",str(d["port"]),"-l",d["user"],"--",d["host"],*([order] if order else [])]


def _ask(folder,d,password,order,run):
    """What the equipment answers to one order. Some only talk to a terminal: they get it as if it was typed."""
    x = platforms.PLATFORMS[d["platform"]]
    text = x["wrap"].format(order)
    if d["platform"]=="vyos":
        text = x["wrap"].format(" ".join(map(machines.shlex.quote,order.split())))
    if d["platform"]=="fortios" and d.get("context"):
        text = ("config global\n" if d["context"]=="global" else f'config vdom\nedit {d["context"]}\n')+text
    typed = f'{x["send"]}{text}\n{x["leave"]}\n' if x["send"] else None
    env = dict(os.environ)
    if password:
        helper = Path(folder)/"askpass"
        if not os.access(helper,os.X_OK):
            # Two at once may need it: it takes its name when it is ready.
            part = helper.with_name(f".askpass-{secrets.token_hex(4)}")
            machines._write(part,'#!/bin/sh\nprintf "%s\\n" "$STUDY_ONCE"\n')
            part.chmod(0o700)
            part.replace(helper)
        env.update(SSH_ASKPASS=str(helper),SSH_ASKPASS_REQUIRE="force",STUDY_ONCE=password)
    run = _held if run is subprocess.run else run
    try:
        done = run(_argv(folder,d,None if typed else text,password),input=typed or "",capture_output=True,text=True,errors="replace",timeout=40,env=env)
    except subprocess.TimeoutExpired as e:
        out = e.stdout or ""
        out = out if isinstance(out,str) else out.decode(errors="replace")
        if not out:
            raise MachineError("unreachable") from None
        return _screen(out)
    except OSError:
        raise MachineError("unreachable") from None
    if done.returncode==255 and not done.stdout.strip():
        raise MachineError("password" if password and machines._reason(done.stderr)=="login" else machines._reason(done.stderr))
    # Backspaces and colours are for a screen.
    return _screen(done.stdout or done.stderr)


def _held(argv,input="",timeout=40,env=None,**_):
    """Like subprocess.run, for equipment that may never stop talking: past the limit, it is cut."""
    with subprocess.Popen(argv,stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE,env=env,start_new_session=True) as child:
        def end():
            try:
                os.killpg(child.pid,signal.SIGKILL)
            except OSError:
                pass
        got,full = {1:bytearray(),2:bytearray()},threading.Event()
        def take(which,stream):
            while part := stream.read1(65536):
                got[which] += part[:max(0,4*LIMIT-len(got[which]))]
                if len(got[which])>=4*LIMIT:
                    full.set()
                    end()
                    return
        def give():
            try:
                child.stdin.write(input.encode()); child.stdin.close()
            except OSError:
                pass
        workers = [threading.Thread(target=take,args=x,daemon=True) for x in ((1,child.stdout),(2,child.stderr))]+[threading.Thread(target=give,daemon=True)]
        for w in workers:
            w.start()
        text = lambda:[bytes(got[n]).decode(errors="replace").replace("\r\n","\n") for n in (1,2)]
        try:
            child.wait(timeout)
        except subprocess.TimeoutExpired:
            end()
            for w in workers:
                w.join(2)
            raise subprocess.TimeoutExpired(argv,timeout,output=text()[0]) from None
        for w in workers:
            w.join(5)
        return subprocess.CompletedProcess(argv,0 if full.is_set() else child.returncode,*text())


def _screen(text):
    return re.sub(r"\x1b\[[0-9;?]*[A-Za-z]|[\x00-\x08\x0b\x0c\x0e-\x1f]","",text.replace("\r",""))[:LIMIT]


def scan(host,port,old=False,run=subprocess.run):
    """The identity of the equipment. Old ones need the algorithms of their time."""
    try:
        return machines.scan(host,port,run)
    except MachineError:
        if not old:
            raise
    with tempfile.TemporaryDirectory() as place:
        seen = Path(place)/"hosts"
        try:
            run(["ssh","-F","none","-T",*OLD,"-oHostKeyAlgorithms=+ssh-rsa","-oBatchMode=yes","-oStrictHostKeyChecking=accept-new","-oPreferredAuthentications=none","-oHashKnownHosts=no",
                 f"-oUserKnownHostsFile={machines._option(seen)}","-oGlobalKnownHostsFile=none","-oConnectTimeout=8","-p",str(port),"-l","study","--",host,"exit"],capture_output=True,text=True,timeout=20,stdin=subprocess.DEVNULL)
            m = machines._KEY.search(seen.read_text())
        except (OSError,subprocess.TimeoutExpired):
            m = None
    if not m:
        raise MachineError("unreachable")
    return {"hostkey":m[0],"fingerprint":machines.fingerprint(m[0])}


# ---- by the protocol of the database ----
class _Known(ssl.SSLContext):
    """Practice databases sign their own certificate, so nobody vouches for it. The one of the first time is remembered,
    like the identity of a machine, and another one is refused before the password is sent."""
    device = None

    def wrap_socket(self,*args,**kwargs):
        link = super().wrap_socket(*args,**kwargs)
        mark = hashlib.sha256(link.getpeercert(True) or b"").hexdigest()
        if self.device.get("cert") not in (None,"",mark):
            link.close()
            self.device["other"] = True
            raise ssl.SSLError("another certificate")
        self.device["cert"] = mark
        return link


def _tls(d):
    context = _Known(ssl.PROTOCOL_TLS_CLIENT)
    context.check_hostname,context.verify_mode = False,ssl.CERT_NONE
    context.device = d
    return context


def _near(host):
    """An address of that name, when all of them are of this computer, the home network or a private VPN such as Tailscale."""
    try:
        found = {x[4][0].split("%")[0] for x in socket.getaddrinfo(host,None,type=socket.SOCK_STREAM)}
    except OSError:
        raise MachineError("unreachable") from None
    return min(found) if all((ip:=ipaddress.ip_address(x)).is_private or ip.is_loopback or ip.is_link_local or ip.version==4 and ip in ipaddress.ip_network("100.64.0.0/10") for x in found) else ""


def _plain(d):
    """Without encryption only near, and never where it was encrypted before. The address that was looked at is the one to use."""
    if d.get("cert"):
        raise MachineError("changed")
    if not (near:=_near(d["host"])):
        raise MachineError("plain")
    return near


def _redis(d,password,order,database):
    """The few words of this protocol that a look needs."""
    def send(*words):
        link.sendall(b"*%d\r\n"%len(words)+b"".join(b"$%d\r\n%s\r\n"%(len(w.encode()),w.encode()) for w in words))
        return read()
    left = [2000,4*LIMIT]  # items and bytes of everything it answers
    def read(deep=0):
        line = stream.readline(65536).rstrip(b"\r\n")
        left[0] -= 1; left[1] -= len(line)
        if min(left)<0 or deep>8:
            raise MachineError("query")
        kind,rest = line[:1],line[1:].decode(errors="replace")
        if kind==b"-":
            raise MachineError("password" if re.match("NOAUTH|WRONGPASS|NOPERM",rest) else "query")
        if kind==b"$":
            size = int(rest)
            left[1] -= max(size,0)
            if size>LIMIT or left[1]<0:
                raise MachineError("query")
            return None if size<0 else stream.read(size+2)[:-2].decode(errors="replace")
        if kind==b"*":
            return [read(deep+1) for _ in range(max(int(rest),0))]
        if not kind:
            raise MachineError("unreachable")
        return rest
    near = "" if d.get("cert") else _near(d["host"])
    raw,far = socket.create_connection((near or d["host"],d["port"]),8),not near
    try:
        link = _tls(d).wrap_socket(raw) if far else raw
    except ssl.SSLError:
        raw.close()
        raise MachineError("changed" if d.pop("other",None) else "plain") from None
    with link, link.makefile("rb") as stream:
        link.settimeout(20)
        if password:
            send("AUTH",*([d["user"]] if d["user"] else []),password)
        if database:
            send("SELECT",database)
        found = send(*order.split())
    flat = lambda x:[z for y in x for z in flat(y)] if isinstance(x,list) else ["" if x is None else x]
    return [[x] for x in flat(found)] if isinstance(found,list) else [[line] for line in (found or "").splitlines()] or [[""]]


def _cell(value):
    return "" if value is None else ("true" if value else "false") if isinstance(value,bool) else value.decode(errors="replace") if isinstance(value,(bytes,bytearray)) else str(value)


def _portion(order):
    """The same question of PostgreSQL behind a cursor, or nothing when it is an order that has none, like «show»."""
    return "declare study_portion no scroll cursor for "+order if re.match(r"(?i)\s*(?:select|with|values|table)\b",order) else ""


def _sql(d,password,orders,database,write=False):
    """The rows of the last order. The drivers are only loaded when somebody connects a database of that kind."""
    kind,host,port,user = d["platform"],d["host"],d["port"],d["user"]
    link = None
    try:
        if kind=="postgresql":
            import pg8000.dbapi as driver
            base = dict(host=host,port=port,user=user,password=password,database=database or "postgres",timeout=20)
            try:
                link = driver.connect(**base,ssl_context=_tls(d))
            except driver.InterfaceError as error:
                if "SSL" not in str(error) or d.get("other"):
                    raise
                link = driver.connect(**dict(base,host=_plain(d)))
            cursor = link.cursor()
            if not write:
                cursor.execute("set transaction read only")
            cursor.execute("set local statement_timeout = 15000")
        elif kind=="mysql":
            import pymysql as driver
            base = dict(host=host,port=port,user=user,password=password,database=database or None,connect_timeout=8,read_timeout=20,write_timeout=20)
            class Sealed(driver.connections.Connection):
                """Before saying who we are: some versions of the driver go on in the clear when the server offers nothing else."""
                def _request_authentication(self):
                    if not self.server_capabilities & driver.constants.CLIENT.SSL:
                        raise driver.err.OperationalError(2026,"SSL is not offered")
                    super()._request_authentication()
            try:
                link = Sealed(**base,ssl=_tls(d))
            except driver.err.OperationalError as error:
                if "SSL" not in str(error) or d.get("other"):
                    raise
                link = driver.connect(**dict(base,host=_plain(d)))
            cursor = link.cursor()
            # Without it, a large table would come whole to memory before its first row is read.
            cursor.execute("set session sql_select_limit = 2000")
            cursor.execute("start transaction"+("" if write else " read only"))
        elif kind=="mssql":
            import pytds as driver
            link = driver.connect(dsn=_plain(d),port=port,user=user,password=password,database=database or "master",login_timeout=8,timeout=20,autocommit=False)
            cursor = link.cursor()
        else:
            import oracledb as driver
            host = _plain(d)
            link = driver.connect(user=user,password=password,dsn=f"{host}:{port}/{database or 'FREEPDB1'}",tcp_connect_timeout=8)
            link.call_timeout = 20_000
            cursor = link.cursor()
            cursor.execute("set transaction read only")
        # The first one that fails raises, and nothing after it is sent. A preparation begins with the one that checks (platforms.pointed).
        for order in orders:
            if kind=="postgresql" and not write and (asked := _portion(order)):
                # Its driver brings the whole answer before giving the first row. With a cursor the server only sends these.
                cursor.execute("close all")
                cursor.execute(asked)
                order = "fetch forward 2000 from study_portion"
            cursor.execute(order)
        found = [[_cell(x) for x in row] for row in cursor.fetchmany(2000)] if cursor.description else []
        if write:
            link.commit()
        else:
            link.rollback()
        return found
    except ImportError:
        raise MachineError("driver") from None
    except MachineError:
        raise
    except (OSError,TimeoutError):
        raise MachineError("changed" if d.pop("other",None) else "unreachable") from None
    except Exception as error:  # each driver has its own
        raise MachineError("changed" if d.pop("other",None) else _said(str(error))) from None
    finally:
        try:
            link and link.close()
        except Exception:
            pass


def _said(text):
    if re.search(r"(?i)password|authentication|access denied|login failed|ORA-01017|28P01|28000|not authorized|requires auth",text):
        return "password"
    if re.search(r"(?i)time(?:d )?out|refused|unreachable|can't connect|could not connect|can't create a connection|cannot connect|DPY-6005|name or service|getaddrinfo",text):
        return "unreachable"
    return "query"


def _mongo(d,password,order,database):
    try:
        import pymongo
    except ImportError:
        raise MachineError("driver") from None
    action,name,where = platforms.mongo(order)
    host = _plain(d)
    try:
        with pymongo.MongoClient(host,d["port"],username=d["user"] or None,password=password or None,serverSelectionTimeoutMS=8000,socketTimeoutMS=20000,directConnection=True) as link:
            base = link[database or "test"]
            if action=="version":
                return [[link.server_info()["version"]]]
            if action=="collections":
                return [[x] for x in base.list_collection_names()]
            if action=="count":
                return [[str(base[name].count_documents(where,maxTimeMS=15000))]]
            if action=="indexes":
                return [[x["name"],json.dumps(dict(x["key"])),"unique" if x.get("unique") else ""] for x in base[name].list_indexes()]
            return [[json.dumps(x,default=str,ensure_ascii=False)] for x in base[name].find(where,max_time_ms=15000).limit(50)]
    except pymongo.errors.PyMongoError as error:
        raise MachineError(_said(str(error))) from None


# ---- looks ----
def query(folder,d,order,database=""):
    order = platforms.command(d["platform"],order)
    password = _secret(folder,d)
    database = database or d.get("context","")
    platforms.own_base(d["platform"],database)
    if d["platform"]=="redis":
        try:
            return _redis(d,password,order,database)
        except MachineError:
            raise
        except (OSError,ValueError):
            raise MachineError("unreachable") from None
    return _mongo(d,password,order,database) if d["platform"]=="mongodb" else _sql(d,password,[order],database)


def look(folder,d,order,run=subprocess.run):
    order = platforms.command(d["platform"],order)
    return _ask(folder,d,_secret(folder,d),order,run)


_FILL = re.compile(r"study_lab(?:\.[a-z][a-z0-9_]{0,40})?")


def fill(folder,d,orders):
    """The starting point of an exercise with data. Only the study_lab space, and only from our own orders."""
    if d.get("platform") not in ("postgresql","mysql") or not isinstance(orders,list) or not orders:
        raise MachineError("query")
    for order in orders:
        made = re.search(r"drop table if exists study_lab\.([a-z][a-z0-9_]{0,40}); end \$\$$",order) if isinstance(order,str) and d["platform"]=="postgresql" else None
        if made and order==platforms.clear("postgresql",made[1]):
            continue
        asks = re.search(r"referenced_table_name='([a-z][a-z0-9_]{0,40})'",order) if isinstance(order,str) and d["platform"]=="mysql" else None
        if asks and order==platforms.pointed(asks[1]):
            continue
        one = order.strip().rstrip(";").strip() if isinstance(order,str) else ""
        # Our own values are plain texts, numbers and dates: nothing in them is asked of the database.
        bare = re.sub(r"'(?:[^']|'')*'","''",one)
        if "\\" in one:  # some databases escape with it, and some do not
            raise MachineError("query")
        if one.startswith("insert") and not re.fullmatch(r"insert into [\w.]+ values (?:[\s(),.\d+-]|''|true|false|e[+-]?\d)*",bare) or \
                one.startswith("create table") and not one.startswith("create table if not exists") and not re.fullmatch(r"create table [\w.]+ \((?:\w+ [a-z]+(?:\(\d+(?:,\d+)?\))?(?:, )?)+\)",one):
            raise MachineError("query")
        # Column types such as varchar(255) keep one pair of parentheses. Nothing else may.
        column = r"(?:[^()]|\([^()]*\)){1,2000}"
        if not one or re.search(r"[\x00\n;]",one) or not (
                one in ("create schema if not exists study_lab","create database if not exists study_lab")
                or re.fullmatch(r"drop table if exists study_lab\.[a-z][a-z0-9_]{0,60}",one)
                or re.fullmatch(rf"create table study_lab\.[a-z][a-z0-9_]{{0,60}} \({column}\)",one)
                or re.fullmatch(r"insert into study_lab\.[a-z][a-z0-9_]{0,60} values \(.+\)",one)
                or d["platform"]=="mysql" and (re.fullmatch(rf"create table if not exists study_lab\.([a-z][a-z0-9_]{{0,40}}) like study_lab\.{platforms.WORK}\1",one)
                                               or re.fullmatch(rf"rename table study_lab\.([a-z][a-z0-9_]{{0,40}}) to study_lab\.{platforms.PAST}\1, study_lab\.{platforms.WORK}\1 to study_lab\.\1",one))) or not _FILL.search(one):
            raise MachineError("query")
    _sql(d,_secret(folder,d),orders,d.get("context",""),True)


# ---- what the page does ----
@contextlib.contextmanager
def _turn(folder):
    """One at a time, from writing it down to knowing whether it answers: otherwise the one that fails would undo the one that works."""
    with open(machines._folder(folder)/".adding","a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX)
        yield


def add(folder,body,run=subprocess.run):
    with _turn(folder):
        return _add(folder,body,run)


def _add(folder,body,run):
    platform = body.get("platform")
    x = platforms.PLATFORMS.get(platform) if isinstance(platform,str) else None
    if not x or x["reach"]=="tool":
        raise MachineError("unknown")
    host,port,user,context,password = body.get("host"),body.get("port") or x["port"],body.get("user") or "",body.get("context") or "",body.get("password") or ""
    name = (body.get("name") or "").strip() if isinstance(body.get("name") or "",str) else ""
    name = name or f'{x["name"] or "Equipo"} · {host}'[:60]
    machines.address(host,port)
    if not isinstance(user,str) or user and not _USER.fullmatch(user) or not user and x["reach"]=="ssh" or not isinstance(context,str) or context and not _CONTEXT.fullmatch(context) or not machines._NAME.fullmatch(name):
        raise MachineError("host")
    try:
        platforms.own_base(platform,context)
    except ValueError:
        raise MachineError("host") from None
    if not isinstance(password,str) or len(password)>256 or re.search(r"[\x00\r\n]",password):
        raise MachineError("password")
    hostkey = body.get("hostkey") if x["reach"]=="ssh" else ""
    if x["reach"]=="ssh" and (not isinstance(hostkey,str) or not machines._KEY.fullmatch(hostkey)):
        raise MachineError("changed")
    if x["reach"]=="ssh":
        keys(folder)
    before = {}
    def edit(data,hidden):
        old = next((d for d in data if (d["platform"],d["host"],d["port"])==(platform,host,port)),None)
        if not old and len(data)>=MAX:
            raise MachineError("full")
        if old and hidden.get(old["id"]) and not password and (old.get("user")!=user or old.get("hostkey") and old["hostkey"]!=hostkey):
            raise MachineError("retype")  # the saved password only goes to the equipment, and with the user, it was typed for
        before.update(row=dict(old) if old else None,secret=hidden.get(old["id"]) if old else None)
        d = old or {"id":machines._ident(name,{y["id"] for y in data}),"os":"","seen":0}
        if password:
            d.pop("cert",None)  # typing the password again is accepting the identity it shows now; the saved one only goes to the known one
        d.update(name=name,platform=platform,host=host,port=port,user=user,context=context,hostkey=hostkey,old=bool(body.get("old")))
        if password or not old:
            hidden[d["id"]] = password
        if not old:
            data.append(d)
        return dict(d)
    d = _change(folder,edit)
    try:
        return test(folder,d["id"],run)
    except Exception:
        def undo(data,hidden):
            row = next((y for y in data if y["id"]==d["id"]),None)
            if row and before["row"] and before["row"].get("seen"):
                row.clear(); row.update(before["row"])
                hidden[d["id"]] = before["secret"] or ""
            elif row:
                data.remove(row)
        _change(folder,undo)
        raise


def test(folder,ident,run=subprocess.run):
    """Enter, ask for the version and remember it."""
    d = find(folder,ident)
    if not d:
        raise MachineError("unknown")
    order = platforms.PLATFORMS[d["platform"]]["version"]
    if d["platform"]=="redis":
        # Valkey also advertises a Redis compatibility version.
        info = query(folder,d,order)
        said = next((line for key in ("valkey_version:", "redis_version:")
                     for line, in info if line.startswith(key)), "")
    elif platforms.REACH[d["platform"]]=="sql":
        said = " ".join(next(iter(query(folder,d,order)),[""]))
    else:
        said = look(folder,d,order,run)
        if platforms.REJECTED.search(said) and d["platform"]!="network":
            raise MachineError("platform")
        lines = [x.strip() for x in said.splitlines() if x.strip()]
        said = next((x for x in lines if re.search(r"(?i)version|release|software|build",x)),lines[0] if lines else "")
    def edit(data,hidden):
        row = next((x for x in data if x["id"]==ident),None)
        # What answered is what was written down when it was asked, not what took its name meanwhile.
        if not row or any(row.get(k)!=d.get(k) for k in _SAME):
            raise MachineError("unknown")
        if d.get("cert"):
            row["cert"] = d["cert"]
        row.update(os=re.sub(r"[^\x20-\x7e]","",said)[:90].strip(),seen=int(time.time()))
        return dict(row)
    return _change(folder,edit)


def remove(folder,ident):
    def edit(data,hidden):
        if not any(d["id"]==ident for d in data):
            raise MachineError("unknown")
        data[:] = [d for d in data if d["id"]!=ident]
    _change(folder,edit)


def public(d):
    return {k:d.get(k) for k in ("id","name","platform","host","port","user","context","os","seen","old")}|({"fingerprint":machines.fingerprint(d["hostkey"])} if d.get("hostkey") else {})
