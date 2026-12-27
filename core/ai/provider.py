"""Private chat settings and a single, metered transport for all study activities."""
import base64
import datetime
import functools
import http.client
import ipaddress
import json
import os
from pathlib import Path
import re
import socket
import tempfile
import threading
import time
from urllib.parse import urlsplit

PRESETS = {
    "OpenAI": "https://api.openai.com/v1",
    "Anthropic": "https://api.anthropic.com/v1",
    "Google Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "Mistral": "https://api.mistral.ai/v1",
    "Groq": "https://api.groq.com/openai/v1",
    "OpenRouter": "https://openrouter.ai/api/v1",
    "Ollama": "http://localhost:11434/v1",
    "LM Studio": "http://localhost:1234/v1",
}
PRIVATE = tuple(map(ipaddress.ip_network, ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16","fc00::/7")))
LOCK = threading.RLock()
TIMEOUT = 60
SLOW = 110  # a model at home, without a graphics card, needs longer
MAX = 1024 * 1024


class Problem(ValueError):
    """Only fixed error identifiers may cross the UI boundary."""


def root():
    base = Path(os.getenv("STUDY_BASE") or Path(__file__).resolve().parents[2])
    return Path(os.getenv("STUDY_PROGRESS_DIR") or base/"progress")


def _write(name, data):
    folder = root()/".ai"
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    if folder.is_symlink():
        raise Problem("storage")
    folder.chmod(0o700)
    with tempfile.NamedTemporaryFile("w",dir=folder,delete=False) as f:
        json.dump(data,f)
    os.replace(f.name,folder/name)


def _read(name, default):
    try:
        return json.loads((root()/".ai"/name).read_text())
    except FileNotFoundError:
        return default
    except (OSError,ValueError):
        raise Problem("storage") from None


def small():
    return Path(os.getenv("STUDY_GGUF","")).name if os.getenv("STUDY_LLAMA") else ""


def current():
    saved = _read("provider.json",None)
    if saved is not None:
        return saved
    url = os.getenv("STUDY_AI_URL","").rstrip("/")
    model = os.getenv("STUDY_AI_MODEL","")
    if small():
        return dict(kind="small",model=small(),limit=1000)  # it costs nothing
    if url and model:
        # Whoever writes the settings of the server chose the address: a private one is allowed.
        try:
            lan = os.getenv("STUDY_AI_LAN")=="1"
            _address(url,lan)
        except Problem:
            try:
                _address(url,lan := True)
            except Problem:
                return dict(kind="off",limit=100,warning="address")
        key = os.getenv("STUDY_AI_KEY","")
        if key and (key in url or key in model):
            return dict(kind="off",limit=100,warning="key")
        return dict(kind="api",url=url,model=model,key=key,lan=lan,limit=100)
    return dict(kind="off",limit=100)


def _usage():
    day = datetime.date.today().isoformat()
    value = _read("usage.json",{})
    return dict(day=day,used=value.get("used",0) if value.get("day")==day else 0)


def status():
    conf = current()
    key = conf.get("key","")
    return {k:v for k,v in conf.items() if k!="key"} | dict(
        saved=bool(key),suffix=key[-4:] if len(key)>4 else "",used=_usage()["used"],
        presets=PRESETS,small=small())


def remaining(conf):
    return conf["limit"]-_usage()["used"]


def secret():
    try:
        return current().get("key","")
    except Problem:
        return ""


def _charge(conf,saved=False):
    with LOCK:
        if saved and current()!=conf:  # disconnected or changed in the middle: nothing more goes to the one before
            raise Problem("off")
        usage = _usage()
        if usage["used"] >= min(conf["limit"],current()["limit"]):
            raise Problem("daily")
        usage["used"] += 1
        _write("usage.json",usage)


def _local(ip):
    return not (ip.version==6 and ip.ipv4_mapped) and (ip.is_loopback or any(ip in net for net in PRIVATE))


def _address(url,lan=False):
    """The parts of an address, and whether it stays at home. A private one needs to have been chosen as such."""
    try:
        u = urlsplit(url)
        host = u.hostname
        if (not host or u.scheme not in ("http","https") or u.username is not None
                or u.query or u.fragment or u.port==0 or not re.fullmatch(r"[a-zA-Z0-9.:-]+",host)
                or not re.fullmatch(r"[!-~]+",url) or "\\" in url):
            raise ValueError()
        try:
            ip = ipaddress.ip_address(host)
        except ValueError:
            ip = None
        here = host in ("localhost","host.docker.internal") or ip and _local(ip) and ip.is_loopback
        # A name of the own network is checked when connecting: it may only lead to private addresses.
        local = here or lan and (ip is None or _local(ip))
        if not local and (u.scheme!="https" or ip and not _public(ip)):
            raise ValueError()
        return u, bool(local)
    except ValueError:
        raise Problem("address") from None


def _public(ip):
    return ip.is_global and not (ip.is_multicast or ip.is_reserved or
        ip.version==6 and (ip.ipv4_mapped or ip.sixtofour or ip.teredo))


def _connect(lan,address,timeout,*args,**kwargs):
    # Connect to the checked sockaddr once. Keep the original host for TLS and SNI.
    host,port = address
    _, local = _address("https://"+("["+host+"]" if ":" in host else host),lan)
    rows = socket.getaddrinfo(host,port,type=socket.SOCK_STREAM)
    for _,_,_,_,addr in rows:
        ip = ipaddress.ip_address(addr[0])
        if not (_local(ip) if local else _public(ip)) or host=="localhost" and not ip.is_loopback:
            raise Problem("address")
    deadline = time.monotonic()+timeout
    for family,kind,proto,_,addr in rows:
        sock = socket.socket(family,kind,proto)
        try:
            sock.settimeout(max(.01,deadline-time.monotonic()))
            sock.connect(addr)
            if sock.getpeername()[0]!=addr[0]:
                sock.close()
                raise Problem("address")
            return sock
        except TimeoutError:
            sock.close()
            raise
        except OSError:
            sock.close()
    raise Problem("network")


def request(conf, payload=None):
    lan = conf.get("lan") is True
    u,_ = _address(conf["url"],lan)
    wait = SLOW if lan else TIMEOUT
    cls = http.client.HTTPSConnection if u.scheme=="https" else http.client.HTTPConnection
    conn = cls(u.hostname,u.port or cls.default_port,timeout=wait)
    conn._create_connection = functools.partial(_connect,lan)
    headers = {"Content-Type":"application/json"}
    key = conf.get("key")
    if key:
        headers["Authorization"] = "Bearer "+key
        if u.hostname=="api.anthropic.com" and payload is None:  # its list of models has its own way
            headers = {"x-api-key":key,"anthropic-version":"2023-06-01"}
    timer = None
    try:
        conn.connect()
        def expire(sock):
            try:
                sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        deadline = time.monotonic()+wait
        timer = threading.Timer(wait,expire,args=(conn.sock,))
        timer.daemon = True
        timer.start()
        if payload is None:
            conn.request("GET",u.path+"/models",headers=headers)
        else:
            conn.request("POST",u.path+"/chat/completions",json.dumps(payload),headers)
        with conn.getresponse() as res:
            if res.status!=200:
                raise Problem({401:"key",403:"key",402:"quota",429:"quota",404:"model",
                               408:"timeout",504:"timeout",400:"params",422:"params"}.get(
                                   res.status,"address" if 300<=res.status<400 else "network"))
            if res.length is not None and res.length>MAX:
                raise Problem("invalid")
            raw = res.read(MAX+1)
            if len(raw)>MAX or res.length:
                raise Problem("invalid")
            body = json.loads(raw)
            if payload is None:
                ids = [m["id"] for m in body["data"] if isinstance(m.get("id"),str) and len(m["id"])<=200]
                if not ids or key and any(key in name for name in ids):
                    raise Problem("model")
                return ids[:2000]
            text = body["choices"][0]["message"]["content"]
            if not isinstance(text,str) or not text.strip() or key and key in text:
                raise Problem("invalid")
            return text.strip()[:6000]
    except Problem:
        raise
    except TimeoutError:
        raise Problem("timeout") from None
    except (http.client.HTTPException,OSError):
        if timer and time.monotonic() >= deadline:
            raise Problem("timeout") from None
        raise Problem("network") from None
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError):
        raise Problem("invalid") from None
    finally:
        if timer:
            timer.cancel()
        conn.close()


COMMANDS = {
    "codex": "codex exec --sandbox read-only --disable shell_tool --disable unified_exec --no-subagents --ephemeral --ignore-user-config --ignore-rules --skip-git-repo-check -",
    "claude": 'claude -p --restricted --tools "" --strict-mcp-config --setting-sources "" --no-session-persistence',
}


def script(kind,messages):
    # Only base64 enters the shell script. The prompt never appears in argv.
    encoded = base64.b64encode(json.dumps(messages).encode()).decode()
    return f"""export PATH="$HOME/.local/bin:$HOME/.npm-global/bin:$PATH"
command -v {kind} >/dev/null || {{ echo missing; exit; }}
dir=$(mktemp -d) || exit 1
trap 'rmdir "$dir" 2>/dev/null' EXIT
cd "$dir" || exit 1
unset OPENAI_API_KEY ANTHROPIC_API_KEY
base64 -d <<'DATA' | timeout 55 {COMMANDS[kind]} 2>/dev/null | head -c 24000
{encoded}
DATA
printf '\\nSTATUS:%s\\n' "${{PIPESTATUS[1]}}"
"""


def _machine(conf,messages):
    import machines
    folder = root()/".machines"
    machine = machines.find(folder,conf["machine"])
    if not machine:
        raise Problem("machine")
    try:
        out = machines.remote(folder,machine,script(conf["kind"],messages),timeout=60)
    except machines.MachineError:
        raise Problem("network") from None
    if out.strip()=="missing":
        raise Problem("missing-"+conf["kind"])
    text,sep,rc = out.rpartition("\nSTATUS:")
    if not sep or rc.strip()=="124":
        raise Problem("timeout")
    if rc.strip()!="0" or not text.strip():
        raise Problem("login-"+conf["kind"])
    return text.strip()[:6000]


def complete(conf,goal,data,lang,system,saved=False):
    kind = conf["kind"]
    if kind=="off":
        raise Problem("off")
    try:
        _charge(conf,saved)
        if kind=="small":
            from local_model import complete as local
            return local(goal,data,lang)
        messages = [dict(role="system",content=system),dict(role="user",content=json.dumps(data,ensure_ascii=False))]
        if kind in COMMANDS:
            return _machine(conf,messages)
        payload = dict(model=conf["model"],messages=messages)
        size = 3500 if goal=="fill" else 900  # a whole chapter needs more than an answer
        try:
            return request(conf,dict(payload,temperature=0.2,max_tokens=size))
        except Problem as e:
            if str(e)!="params":
                raise
            _charge(conf,saved)
            return request(conf,dict(payload,max_completion_tokens=size))
    except Problem:
        raise
    except OSError:
        raise Problem("storage") from None
    except ValueError as e:
        raise Problem("busy" if str(e)=="busy" else "invalid") from None


def candidate(body):
    old = current()
    kind = body.get("kind")
    limit = body.get("limit",old["limit"])
    if type(limit)!=int or not 1<=limit<=10000:
        raise Problem("limit")
    conf = dict(kind=kind,limit=limit)
    if kind=="api":
        url = body.get("url","").strip().rstrip("/")
        lan = body.get("lan") is True
        _address(url,lan)
        model = body.get("model","").strip()
        if (not model and body.get("action")!="models") or len(model)>200:
            raise Problem("model")
        key = body.get("key","").strip()
        if not key and url==old.get("url") and lan==bool(old.get("lan")) and body.get("reuse") is True:
            key = old.get("key","")
        if not re.fullmatch(r"[!-~]{0,4096}",key) or key and (key in model or key in url):
            raise Problem("key")
        conf.update(url=url,key=key,model=model,lan=lan)
    elif kind in COMMANDS:
        import machines
        if not machines.find(root()/".machines",body.get("machine")):
            raise Problem("machine")
        conf.update(machine=body["machine"],model=kind.capitalize())
    elif kind=="small" and small():
        conf.update(model=small())
    elif kind!="off":
        raise Problem("off")
    return conf


def act(body):
    action = body.get("action")
    if action=="disconnect":
        body = dict(kind="off")
    conf = candidate(body)
    if action in ("save","disconnect"):
        with LOCK:
            _write("provider.json",conf)
        return status()
    if action=="models" and conf["kind"]=="api":
        return dict(models=request(conf))
    if action=="test":
        start = time.monotonic()
        question = "What is 2 + 2?"
        answer = complete(conf,"Answer briefly.",[dict(id="question",text=question)],
                          body.get("lang","es"),"Answer only with the number.")
        from engine import _mask
        return dict(answer=_mask(answer),model=conf["model"],seconds=round(time.monotonic()-start,2),used=_usage()["used"])
    raise Problem("invalid")


def mode():
    try:
        return {"small":"local","off":"offline"}.get(current()["kind"],"api")
    except Problem:
        return "offline"
