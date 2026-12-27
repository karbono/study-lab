"""Local practice lab: a shop, a reverse proxy and three releases. No root, Docker or VM.

The proxy reaches the app through 127.0.0.2, just as Docker reaches a container through
its own address. An app bound to 127.0.0.1 is alive but unreachable, so the proxy says 502.

  python3 lab.py init            create ~/study-lab/tienda and start it, already broken
  python3 lab.py restart         restart the app after editing tienda/app.conf
  python3 lab.py deploy v2       reference deployment with smoke test and rollback
  python3 lab.py status | stop
"""
from http.client import HTTPConnection, HTTPException
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import os
from pathlib import Path
import shutil
import signal
import subprocess
import sys
import time

BASE = Path(os.getenv("STUDY_LAB_DIR") or Path.home()/"study-lab")/"tienda"
MARK = BASE/".study-lab-sandbox"
APP_PORT, WEB_PORT = 18081, 18088
APP = '''import http.server, pathlib
base = pathlib.Path(__file__).resolve().parents[2]
conf = dict(l.split("=", 1) for l in (base/"app.conf").read_text().split() if "=" in l)
class H(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        body = b"tienda %(name)s\\n" + (base/"data/pedidos.txt").read_bytes()
        self.send_response(%(status)s); self.end_headers(); self.wfile.write(body)
    def log_message(self, *a): pass
class S(http.server.ThreadingHTTPServer):
    def verify_request(self, request, client):  # practice stays on this machine, even on 0.0.0.0
        return client[0].startswith("127.")
S((conf["BIND"], int(conf["PORT"])), H).serve_forever()
'''


class Proxy(BaseHTTPRequestHandler):
    def do_GET(self):
        try:
            c = HTTPConnection("127.0.0.2",APP_PORT,timeout=3)
            c.request("GET","/")
            r = c.getresponse()
            status,body = r.status,r.read()
        except OSError:
            status,body = 502,b"Bad Gateway\n"
        self.send_response(status)
        self.end_headers()
        self.wfile.write(body)

    def log_message(self,*args):
        pass


def running(name):
    """PID of our own process, or None. The command line guards against reused PIDs."""
    try:
        pid = int((BASE/(name+".pid")).read_text())
        line = Path(f"/proc/{pid}/cmdline").read_bytes().decode(errors="replace")
        return pid if str(BASE) in line else None
    except (OSError,ValueError):
        return None


def stop(name):
    for sig in (signal.SIGTERM,signal.SIGKILL):
        for turn in range(50):
            pid = running(name)
            if not pid:
                break
            if not turn:
                try:
                    os.kill(pid,sig)
                except ProcessLookupError:
                    break
            time.sleep(0.05)
    (BASE/(name+".pid")).unlink(missing_ok=True)


def spawn(name,*argv):
    stop(name)
    with (BASE/(name+".log")).open("a") as log:
        p = subprocess.Popen([sys.executable,*argv],stdout=log,stderr=log,stdin=subprocess.DEVNULL,start_new_session=True)
    (BASE/(name+".pid")).write_text(str(p.pid))
    # A process has no command line in its very first instant, and running() would take it for dead.
    for _ in range(100):
        if running(name) or p.poll() is not None:
            break
        time.sleep(0.01)


def get():
    try:
        c = HTTPConnection("127.0.0.1",WEB_PORT,timeout=4)
        c.request("GET","/")
        r = c.getresponse()
        return r.status,r.read().decode()
    except (OSError,HTTPException,ValueError):
        return 0,""


def listening(port=APP_PORT,host="127.0.0.1"):
    """Something took the port. A wrong address still counts: that is the incident, not a slow start."""
    c = HTTPConnection(host,port,timeout=2)
    try:
        c.connect()
        return True
    except OSError:
        return False
    finally:
        c.close()


def own(port):
    """Another program on the port would answer instead of the lab and make the checks lie."""
    if listening(port) or listening(port,"127.0.0.2"):
        raise SystemExit(f"Port {port} is used by another program. Stop it and try again.")


def restart():
    stop("app")
    own(APP_PORT)
    if not running("proxy"):
        own(WEB_PORT)
        spawn("proxy",str(Path(__file__).resolve()),"_proxy",str(BASE))
    spawn("app",str(BASE/"current"/"app.py"))
    # Slow machines need more than a moment. Giving up early would roll back a good release.
    for ready in (listening,lambda:get()[0]):
        for _ in range(150):
            if ready() or not running("app"):
                break
            time.sleep(0.1)


def switch(target):
    temp = BASE/".next"
    temp.unlink(missing_ok=True)
    temp.symlink_to(target)
    os.replace(temp,BASE/"current")


def init(force=False):
    if BASE.exists() or BASE.is_symlink():
        if not force:
            raise SystemExit(f"{BASE} already exists. Use init --force to start again.")
        if BASE.is_symlink() or not MARK.is_file():
            raise SystemExit(f"{BASE} was not created by this lab. Nothing was removed.")
        stop("app"); stop("proxy")
        shutil.rmtree(BASE)
    own(APP_PORT)
    own(WEB_PORT)
    for name,status in (("v1",200),("v2",200),("v3",500)):
        folder = BASE/"releases"/name
        folder.mkdir(parents=True)
        (folder/"app.py").write_text(APP % dict(name=name,status=status))
    MARK.touch()
    (BASE/"data").mkdir()
    (BASE/"data/pedidos.txt").write_text("pedido-1\npedido-2\n")
    (BASE/"app.conf").write_text(f"BIND=127.0.0.1\nPORT={APP_PORT}\n")
    (BASE/"deploy.log").touch()
    switch("releases/v1")
    restart()


def deploy(version):
    if version not in ("v1","v2","v3") or not (BASE/"releases"/version/"app.py").is_file():
        raise SystemExit("Unknown release")
    before = os.readlink(BASE/"current")
    good,status = False,0
    try:
        switch("releases/"+version)
        restart()
        status,body = get()
        good = status==200 and "tienda "+version in body
    finally:
        # Also after an error or Ctrl+C: never leave an unchecked release active.
        if not good:
            switch(before)
            restart()
    with (BASE/"deploy.log").open("a") as log:
        log.write(f"{'deployed' if good else 'rollback'} {version}\n")
    # No nested quotes: practice machines often have a Python older than 3.12.
    previous = before.rstrip("/").rsplit("/",1)[-1]
    print(version+": "+("active" if good else f"HTTP {status}, back to {previous}"))
    return good


if __name__=="__main__":
    action = sys.argv[1] if len(sys.argv)>1 else ""
    if action=="_proxy":
        ThreadingHTTPServer(("127.0.0.1",WEB_PORT),Proxy).serve_forever()
    elif action=="init":
        init("--force" in sys.argv)
    elif action in ("restart","deploy","stop","status") and not MARK.is_file():
        raise SystemExit("Run init first")
    elif action=="restart":
        restart()
    elif action=="deploy" and len(sys.argv)==3:
        sys.exit(0 if deploy(sys.argv[2]) else 1)  # a pipeline must see the failure
    elif action=="stop":
        stop("app"); stop("proxy")
    elif action!="status":
        raise SystemExit(__doc__)
    if action in ("init","restart","status"):
        print("HTTP",get()[0],"·",BASE)
