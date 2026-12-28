"""Bounded local diagnostics. Only fixed vocabulary crosses the automatic boundary."""
import hashlib
import http.client
import json
import os
from pathlib import Path
import platform
import re
import secrets
import sys
import threading
import time
from urllib.parse import urlsplit

import update

URL = "https://app.karbono.es/study-lab/avisos"
ROOT = Path(os.getenv("STUDY_PROGRESS_DIR") or update.BASE/"progress")/".reports"
# What arrives from other computers. core/mailbox.py writes it, and here it is only read.
INBOX = Path(os.getenv("STUDY_REPORTS_INBOX") or ROOT)
LOCK = threading.RLock()
LIMIT = 16384
VIEWS = """academy plan path lessons scenarios practice recall mock find notes weak sessions
reference settings help create labs target coverage practise exams credits ai backup updates
reports inbox home drills exam progress route search overview today chapters mocks howto sander ex200 lab import machines study server thread unknown""".split()
MESSAGES = {
    "Error":"Script failed", "TypeError":"Invalid type", "SyntaxError":"Invalid syntax",
    "ReferenceError":"Unknown reference", "RangeError":"Invalid range",
    "Promise":"Unhandled rejection", "Network":"Incomplete response", "API":"Server error",
    "Blank":"Empty screen", "Grade":"Disputed grade", "Exception":"Operation failed",
    **{x:"Operation failed" for x in "OSError ValueError KeyError IndexError RuntimeError PermissionError AttributeError TimeoutError FileNotFoundError AssertionError".split()}
}
FILES = set("""app.js report.js academy.js coach.js flow.js living.js grade.js session.js survey.js
logic.js study-features.js finder.js machines.js backup.js ai.js updates.js modules.js places.js
pwa.js appearance.js takeaway.js server.py reports.py catalog.py provider.py backup.py machines.py
devices.py proxmox.py engine.py importer.py update.py downloads.py labctl.py academy.py labs.py""".split())
ID = r"[0-9a-f]{32}"


def endpoint():
    try:
        u = urlsplit(os.getenv("STUDY_REPORTS_URL",URL))
        if (u.scheme=="https" and u.hostname and u.username is None and not u.fragment
                and not u.query and u.port!=0 and u.path.isascii() and " " not in u.path):
            return u.geturl()
    except ValueError:
        pass
    return ""


def receiving():
    return bool(os.getenv("STUDY_REPORTS_INBOX"))


def check(ok):
    if not ok:
        raise ValueError("Invalid report")


def valid(row):
    check(type(row) is dict)
    grade = row.get("type")=="Grade"
    fields = set("version system browser screen language theme view type message stack count date".split())
    check(row.keys()==(fields | ({"question","reference","answer"} if grade else set())))
    check(all(type(x) is str for k,x in row.items() if k not in ("count","date","stack")))
    check(re.fullmatch(r"[0-9]{1,4}(?:\.[0-9]{1,4}){2}",row["version"]))
    check(row["system"] in ("Windows","Linux","macOS","Android","iOS","Other"))
    check(re.fullmatch(r"(?:(?:Chrome|Firefox|Safari|Edge) [0-9]{1,4}|Other|Server)",row["browser"]))
    check(re.fullmatch(r"[0-9]{1,5}x[0-9]{1,5}",row["screen"]))
    check(row["language"] in ("es","en","-") and row["theme"] in ("light","dark","-"))
    check(row["view"] in VIEWS and MESSAGES.get(row["type"])==row["message"])
    check(type(row["count"]) is int and 1<=row["count"]<=99999)
    check(type(row["date"]) is int and 0<row["date"]<10**11)
    check(type(row["stack"]) is list and len(row["stack"])<=5)
    for frame in row["stack"]:
        check(type(frame) is str and re.fullmatch(r"[a-z.-]+:[0-9]{1,6}",frame)
              and frame.split(":")[0] in FILES)
    if grade:
        for key in ("question","reference","answer"):
            check(len(row[key].encode())<=3500 and not re.search(r"[<>\x00-\x08\x0b-\x1f]",row[key]))


def encode(data):
    return json.dumps(data,ensure_ascii=False,separators=(",",":")).encode()


def read(name="local"):
    root = INBOX if name=="inbox" else ROOT
    path = root/name
    check(not root.is_symlink() and not path.is_symlink())
    try:
        return json.loads(path.read_bytes())
    except FileNotFoundError:
        return {}
    except ValueError:  # cut by a power failure
        if name=="inbox":
            raise
        return {}


def write(data,name="local"):
    raw = encode(data)
    root = INBOX if name=="inbox" else ROOT
    check(len(raw)<=4_000_000 and not root.is_symlink())
    root.mkdir(mode=0o700,parents=True,exist_ok=True)
    # One writer under LOCK. A crash can leave at most one temporary file.
    tmp = root/(name+".tmp")
    tmp.unlink(missing_ok=True)
    try:
        with tmp.open("xb") as f:
            os.fchmod(f.fileno(),0o600)
            f.write(raw)
        os.replace(tmp,root/name)
    finally:
        tmp.unlink(missing_ok=True)


def signature(row):
    return hashlib.sha256(encode([row.get(k) for k in ("type","view","stack","question","reference","answer")])).hexdigest()[:24]


def state():
    data = read()
    dest = hashlib.sha256(endpoint().encode()).hexdigest()
    if data.get("dest")!=dest:
        data = dict(dest=dest,rows=data.get("rows",[]),seen=data.get("seen",[]),queue=[])
    return data


def remember(row,event=None,share=None):
    valid(row)
    with LOCK:
        data = state()
        if event is not None:
            check(re.fullmatch(ID,event))
            if event in data["seen"]:
                return
            data["seen"] = data["seen"][-199:]+[event]
        key = signature(row)
        rows = data["rows"]
        old = next((r for r in rows if signature(r)==key),None)
        if old:
            rows.remove(old)
        rows.append(dict(row,count=min(99999,row["count"]+(old or {}).get("count",0))))
        del rows[:-80]
        # Never backfill. A delayed manual report must match the consent at the click.
        permitted = share==data.get("grant") if row["type"]=="Grade" else row["date"]>=data.get("since",0)
        if endpoint() and data.get("installation") and permitted:
            packet = dict(installation=data["installation"],event=secrets.token_hex(16),report=row)
            check(len(encode(packet))<=LIMIT)
            # Keep the head immutable during transport and after a lost reply.
            for queued in reversed(data["queue"][1:]):
                earlier = queued["report"]
                if signature(earlier)==key and earlier["version"]==row["version"] and earlier["system"]==row["system"]:
                    queued["report"] = dict(row,count=min(99999,earlier["count"]+row["count"]))
                    break
            else:
                data["queue"].append(packet)
                if len(data["queue"])>80:
                    data["queue"].pop(1)
        write(data)


def failure(action,error=None):
    try:
        exc = error if error is not None else sys.exc_info()[1]
        kind = type(exc).__name__
        if kind not in MESSAGES or not kind.endswith("Error"):
            kind = "Exception"
        frames = []
        tb = getattr(exc,"__traceback__",None)
        while tb:
            file = Path(tb.tb_frame.f_code.co_filename)
            if file.name in FILES and file.resolve().is_relative_to(update.CODE):
                frames.append(f"{file.name}:{tb.tb_lineno}")
            tb = tb.tb_next
        remember(dict(version=update.version(),system={"Darwin":"macOS","Linux":"Linux","Windows":"Windows"}.get(platform.system(),"Other"),
                      browser="Server",screen="0x0",language="-",theme="-",view=action if action in VIEWS else "server",
                      type=kind,message=MESSAGES[kind],stack=frames[-5:],count=1,date=int(time.time())))
    except Exception:
        pass


def settings(body,auth):
    with LOCK:
        data = state()
        action = body.get("action")
        if action=="record":
            row = body["report"]
            row["version"] = update.version()
            check(type(body["event"]) is str)
            remember(row,body["event"],body.get("grant"))
            return {}
        if action=="choose":
            check(endpoint() and type(body["yes"]) is bool)
            data = dict(dest=data["dest"],rows=data["rows"],seen=data["seen"],queue=[],asked=True)
            if body["yes"]:
                data.update(installation=secrets.token_hex(16),grant=secrets.token_hex(16),since=int(time.time()))
            write(data)
        elif action=="clear":
            data.update(rows=[],queue=[])
            write(data)
        else:
            check(action in ("status","list"))
        return dict(version=update.version(),configured=bool(endpoint()),asked=bool(data.get("asked")),grant=data.get("grant",""),
                    inbox=auth and receiving(),rows=data["rows"] if action=="list" else [])


def send(url,packet):
    dest = urlsplit(url)
    connection = http.client.HTTPSConnection(dest.hostname,dest.port,timeout=4)
    try:
        connection.request("POST",dest.path or "/",encode(packet),{"Content-Type":"application/json","User-Agent":"StudyLab"})
        return connection.getresponse().status
    finally:
        connection.close()


def deliver():
    with LOCK:
        if not endpoint():
            return False
        data = state()
        if not data.get("installation") or not data["queue"] or data.get("next",0)>time.time():
            return False
        packet = data["queue"][0]
        url = endpoint()
    try:
        valid(packet["report"])
    except Exception:
        status = 400
    else:
        try:
            status = send(url,packet)
        except Exception:
            status = 0  # the line, or a certificate: it is tried again
    # What will never be accepted must not hold back what came after it.
    ok = status in (204,400,413)
    with LOCK:
        data = state()
        if data["queue"] and data["queue"][0]==packet:
            if ok:
                data["queue"].pop(0)
            delay = 0 if ok else min(3600,max(30,data.get("delay",0)*2))
            data.update(delay=delay,next=int(time.time())+delay)
            write(data)
    return status==204


def start():
    previous = threading.excepthook
    def hook(args):
        failure("thread",args.exc_value)
        previous(args)
    threading.excepthook = hook
    def loop():
        while True:
            time.sleep(5)
            try:
                deliver()
            except Exception:
                pass
    if endpoint():
        try:
            threading.Thread(target=loop,daemon=True).start()
        except RuntimeError:
            pass


# The proxy must also enforce limits before accepting a connection.
_salt = secrets.token_bytes(32)
_hits = {}
_window = 0


def allowed(origin):
    global _window
    key = hashlib.sha256(_salt+origin.encode()).digest()
    with LOCK:
        now = int(time.monotonic()//60)
        if now!=_window:
            _hits.clear()
            _window = now
        if _hits.get(key,0)>=20 or sum(_hits.values())>=120:
            return False
        _hits[key] = _hits.get(key,0)+1
        return True


def accept(raw):
    check(len(raw)<=LIMIT)
    def unique(pairs):
        obj = dict(pairs)
        check(len(obj)==len(pairs))
        return obj
    packet = json.loads(raw.decode(),object_pairs_hook=unique)
    check(type(packet) is dict and packet.keys()=={"installation","event","report"})
    for key in ("installation","event"):
        check(re.fullmatch(ID,packet[key]))
    valid(packet["report"])
    with LOCK:
        box = read("inbox")
        key = packet["installation"]+packet["event"]
        if key in box:
            return
        box[key] = dict(packet,received=time.time_ns())
        while len(box)>200:
            del box[next(iter(box))]
        write(box,"inbox")


def inbox(body):
    with LOCK:
        box,done = read("inbox"),read("resolved")
        if body.get("action")=="resolve":
            check(re.fullmatch(r"[0-9a-f]{24}",body["key"]))
            # Up to the last one there is. One that comes later opens it again.
            done[body["key"]] = max([e["received"] for e in box.values() if signature(e["report"])==body["key"]],default=0)
            keep = {signature(e["report"]) for e in box.values()}
            write({k:v for k,v in done.items() if k in keep},"resolved")
        else:
            check(body.get("action")=="list")
        rows = [dict(e,key=signature(e["report"])) for e in box.values()]
        return [dict(e,received=e["received"]//10**9,resolved=e["received"]<=done.get(e["key"],0)) for e in rows]
