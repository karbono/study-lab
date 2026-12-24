"""State checks run for real against the local sandbox: a true 502 and a true rollback."""
import ast
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
import tempfile
import threading
import tokenize
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import labs

DEMO = {x["id"]:labs.validate(dict(x,unit="")) for x in json.loads((ROOT/"examples/devops/course.json").read_text())["labs"]}


def lab(**check):
    return labs.validate(dict(id="demo",kind="exercise",title="t",statement="s",checks=[dict(dict(id="c",label="l",hint="h"),**check)]))


def bash(row,folder):
    env = dict(os.environ,STUDY_LAB_DIR=str(folder))
    return subprocess.run(["bash","-s"],input=labs.script(row),env=env,capture_output=True,text=True,timeout=60).stdout


class Checks(unittest.TestCase):
    def state(self,folder,**check):
        row = lab(**check)
        return labs.grade(row,bash(row,folder))["steps"][0]["state"]

    def test_file_probes(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d)/"a.conf"
            f.write_text("BIND=127.0.0.1\n")
            f.chmod(0o640)
            (Path(d)/"now").symlink_to("a.conf")
            (Path(d)/"full").symlink_to(f)
            for want,check in (
                ("pass",dict(type="mode",path="a.conf",mode="0640")),("fail",dict(type="mode",path="a.conf",mode="600")),
                ("pass",dict(type="contains",path="a.conf",text="BIND=127")),("fail",dict(type="contains",path="a.conf",text="$(id)")),
                ("pass",dict(type="absent",path="a.conf",text="0.0.0.0")),("fail",dict(type="absent",path="gone",text="x")),
                ("pass",dict(type="link",path="now",target="a.conf")),("fail",dict(type="link",path="a.conf",target="b")),
                ("pass",dict(type="link",path="full",target="a.conf")),("fail",dict(type="link",path="full",target="b.conf")),
                ("fail",dict(type="link",path="now",target="no/such/file")),
                ("pass",dict(type="path",path="a.conf",kind="file")),("fail",dict(type="path",path="a.conf",kind="dir")),
                ("unverified",dict(type="manual")),
            ):
                with self.subTest(check=check):
                    self.assertEqual(self.state(d,**check),want)
            self.assertEqual(self.state(Path(d)/"missing",type="path",path="a.conf",kind="file"),"unverified")

    def test_unreadable_is_not_evidence(self):
        with tempfile.TemporaryDirectory() as d:
            os.mkfifo(Path(d)/"pipe")
            (Path(d)/"big").write_bytes(b"x"*(labs.MAX_READ+1))
            closed = Path(d)/"closed"
            closed.mkdir()
            (closed/"f").touch()
            closed.chmod(0)
            try:
                checks = [dict(type="absent",path="pipe",text="x"),dict(type="absent",path="/dev/zero",text="x"),dict(type="contains",path="big",text="y")]
                if os.geteuid():
                    checks += [dict(type="path",path="closed/f",kind="file"),dict(type="absent",path="closed/sub/f",text="x")]
                for check in checks:
                    with self.subTest(check=check):
                        self.assertEqual(self.state(d,**check),"unverified")
                self.assertEqual(self.state(d,type="path",path="no/such/f",kind="file"),"fail")
            finally:
                closed.chmod(0o700)

    def test_http_probe(self):
        seen = []
        class Web(BaseHTTPRequestHandler):
            def do_GET(self):
                seen.append(self.path)
                self.send_response({"/off":302,"/err":500}.get(self.path,200))
                self.send_header("Location","/other")
                self.end_headers()
                self.wfile.write(b"" if self.path=="/empty" else b"tienda v2")
            def log_message(self,*a):
                pass
        with ThreadingHTTPServer(("127.0.0.1",0),Web) as web, tempfile.TemporaryDirectory() as home, socket.socket() as closed:
            closed.bind(("127.0.0.1",0))  # reserved, never listening
            threading.Thread(target=web.serve_forever,daemon=True).start()
            (Path(home)/".curlrc").write_text("location\n")
            url = f"http://127.0.0.1:{web.server_port}"
            with patch.dict(os.environ,HOME=home):
                for want,check in (("pass",dict(url=url+"/",status=200)),("pass",dict(url=url+"/",status=200,text="v2")),("fail",dict(url=url+"/",status=200,text="v3")),
                                   ("fail",dict(url=url+"/empty",status=200,text="200")),("pass",dict(url=url+"/off",status=302)),("fail",dict(url=url+"/err",status=200)),
                                   ("fail",dict(url=f"http://127.0.0.1:{closed.getsockname()[1]}/",status=200))):
                    with self.subTest(check=check):
                        self.assertEqual(self.state(home,type="http",**check),want)
            web.shutdown()
        self.assertNotIn("/other",seen,"no redirects")

    def test_missing_tool_is_not_a_failure(self):
        row = lab(type="container",name="tienda",state="running")
        self.assertIn("docker info",labs.script(row))
        text = labs.script(row).replace("docker info","no-such-docker info")
        out = subprocess.run(["bash","-s"],input=text,capture_output=True,text=True,timeout=60).stdout
        self.assertEqual(labs.grade(row,out)["result"],"incomplete")

    def test_container_and_port_probes(self):
        """A stand-in docker and ss: this machine may have neither."""
        box = dict(type="container",name="tienda",state="running")
        with tempfile.TemporaryDirectory() as d:
            for name,body in (("docker",'case "$*" in info) ;; *Mounts*) echo "logs pedidos ";; *) echo "${UP:-true}";; esac'),("ss","exit ${SS:-0}")):
                (Path(d)/name).write_text("#!/bin/sh\n"+body+"\n")
                (Path(d)/name).chmod(0o755)
            with patch.dict(os.environ,PATH=d+":"+os.environ["PATH"]):
                self.assertEqual(self.state(d,**box,volume="pedidos"),"pass")
                self.assertEqual(self.state(d,**box,volume="pedido"),"fail")
                self.assertEqual(self.state(d,type="port",port=80,scope="any"),"fail")
                with patch.dict(os.environ,UP="false",SS="1"):
                    self.assertEqual(self.state(d,**box,volume="pedidos"),"fail")
                (Path(d)/"docker").write_text('#!/bin/sh\n[ "$1" = info ] || exit 124\n')
                self.assertEqual(self.state(d,**box),"unverified","Docker stopped answering")
                with patch.dict(os.environ,SS="1"):
                    self.assertEqual(self.state(d,type="port",port=80,scope="any"),"unverified","ss failed, so nothing is known")

    def test_pasting_the_script_keeps_the_terminal_open(self):
        text = labs.script(lab(type="path",path="a",kind="file"),"another-host")
        out = subprocess.run(["bash","-s"],input=text+"echo still here\n",capture_output=True,text=True,timeout=60).stdout
        self.assertIn("still here",out)
        with self.assertRaises(ValueError):
            labs.validate(dict(id="demo",kind="exercise",title="t",statement="s",checks=[dict(id="lab",type="manual",label="l")]))

    def test_courses_cannot_carry_commands(self):
        for bad in (dict(type="shell",cmd="id"),dict(type="contains",path="../../etc/shadow",text="x"),dict(type="path",path="a;id",kind="file"),
                    dict(type="http",url="http://192.0.2.1/",status=200),dict(type="http",url="http://127.0.0.1/$(id)",status=200),
                    *(dict(type="http",url=u,status=200) for u in ("http://localhost:{1/,x}@evil.invalid","http://localhost@evil.invalid/","http://localhost:80@evil.invalid",
                      "http://localhost/{a,b}","http://127.0.0.[1-9]/","http://localhost:99999/","http://localhost.evil.invalid/","file:///etc/passwd","http://localhost\\@evil.invalid/")),
                    dict(type=["path"]),dict(type={"a":1}),
                    dict(type="service",name="-x",state="active"),dict(type="service",name="a b",state="active"),
                    dict(type="port",port="80",scope="any"),dict(type="mode",path="a",mode="999"),dict(type="manual",cmd="id")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab(**bad)

    def test_grade_reads_only_its_own_output(self):
        row = lab(type="path",path="/etc/hostname",kind="file")
        with self.assertRaises(ValueError):
            labs.grade(row,"@@STUDY lab other\n@@STUDY c 0 \n")
        with self.assertRaises(ValueError):
            labs.grade(row,"@@STUDY lab demo\n@@STUDY c 0 \n@@STUDY end\n@@STUDY wrong-host")
        self.assertEqual(labs.grade(row,"echo @@STUDY wrong-host; exit 9\n@@STUDY wrong-host\n@@STUDY lab demo\n@@STUDY c 0 \n")["result"],"passed")
        self.assertEqual(labs.grade(row,"@@STUDY lab demo\n@@STUDY c 1 no\n@@STUDY end\n@@STUDY lab other\n@@STUDY c 0 \n@@STUDY end")["result"],"failed")
        self.assertEqual(labs.grade(row,"@@STUDY lab demo\n@@STUDY c 1 no\n@@STUDY end\n@@STUDY lab demo\n@@STUDY c 0 \n@@STUDY end")["result"],"passed","last run counts")
        self.assertEqual(labs.grade(row,"$ bash x\n  @@STUDY lab demo\r\n@@STUDY c 0 ok\r\n")["result"],"passed")


class Targets(unittest.TestCase):
    def test_configuration_and_capabilities(self):
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)/"labs"
            self.assertEqual(labs.load(folder,"x","docker")["mode"],"container")
            self.assertFalse(labs.load(folder,"x","docker")["configured"])
            saved = labs.save(folder,"x",dict(mode="ssh",guest="study-x",hostname="vm1",caps=["files","http","systemd","root"]))
            self.assertEqual(labs.load(folder,"x","docker"),saved)
            self.assertEqual((folder.stat().st_mode&0o777,(folder/"x.json").stat().st_mode&0o777),(0o700,0o600))
            self.assertEqual(labs.availability(DEMO["servicio-systemd"],saved)["state"],"ready")
            self.assertTrue(labs.save(folder,"x",dict(mode="ssh",guest="study-x",hostname="Lab-PC"))["configured"])
            for damaged in ("[]","{","null"):
                (folder/"x.json").write_text(damaged)
                self.assertEqual(labs.load(folder,"x","docker"),labs.default("docker"))
        paper = labs.default("theory")
        self.assertEqual(labs.availability(DEMO["incidente-502"],paper),{"state":"variant","missing":["files","network","http"]})
        self.assertEqual(labs.availability(DEMO["pipeline-fallo"],paper)["state"],"ready")
        self.assertEqual(labs.availability(dict(DEMO["volumen"],variant=""),paper)["state"],"unavailable")
        for name in ("../x","/tmp/x","",None):
            with self.subTest(name=name), self.assertRaises(ValueError):
                labs.save(folder,name,dict(mode="theory"))
        for bad in (dict(mode="ssh",guest="root@host",hostname="x"),dict(mode="ssh",guest="study-x",hostname="x",key="k"),
                    dict(mode="theory",caps=["root"]),dict(mode="container",context="default",container="study-x"),dict(mode="x")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                labs.configure(bad)

    def test_direct_run_uses_fixed_arguments(self):
        calls = []
        def run(argv,**k):
            calls.append((argv,k["input"]))
            return subprocess.CompletedProcess(argv,0,"@@STUDY lab demo\n@@STUDY c 0 644\n","")
        row = lab(type="mode",path="/etc/hosts",mode="644")
        ssh = labs.configure(dict(mode="ssh",guest="study-x",hostname="vm1"))
        self.assertEqual(labs.execute(row,ssh,run)["result"],"passed")
        self.assertEqual(calls[0][0][-2:],["study-x","bash -s"])
        self.assertIn("StrictHostKeyChecking=yes"," ".join(calls[0][0]))
        self.assertIn("wrong-host",calls[0][1])
        box = labs.configure(dict(mode="container",context="study-x",container="study-x"))
        labs.execute(row,box,run)
        self.assertEqual(calls[1][0],["docker","--context","study-x","exec","-i","study-x","bash","-s"])
        def down(argv,**k):
            raise subprocess.TimeoutExpired(argv,1)
        self.assertEqual(labs.execute(row,ssh,down)["result"],"incomplete")
        def slow(argv,**k):
            raise subprocess.TimeoutExpired(argv,1,output=b"@@STUDY lab demo\n@@STUDY c 1 600\n")
        self.assertEqual(labs.execute(row,ssh,slow)["result"],"failed","what was checked in time still counts")
        with self.assertRaises(ValueError):
            labs.execute(row,labs.default("theory"),run)


class Sandbox(unittest.TestCase):
    def setUp(self):
        for port in (18081,18088):
            with socket.socket() as s:
                s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
                try:
                    s.bind(("127.0.0.1",port))
                except OSError:
                    self.skipTest(f"Port {port} in use")
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.addCleanup(self.halt)
        self.run_lab("init")

    def halt(self):
        if (Path(self.tmp.name)/"tienda/.study-lab-sandbox").is_file():
            self.run_lab("stop")

    def run_lab(self,*args,ok=True):
        p = subprocess.run([sys.executable,str(ROOT/"examples/sandbox/lab.py"),*args],env=dict(os.environ,STUDY_LAB_DIR=self.tmp.name),
                           capture_output=True,text=True,timeout=40)
        self.assertEqual(p.returncode==0,ok,p.stderr)
        return p.stdout

    def grade(self,name):
        return labs.grade(DEMO[name],bash(DEMO[name],self.tmp.name))

    def test_incident_then_project(self):
        shop = Path(self.tmp.name)/"tienda"
        broken = self.grade("incidente-502")
        self.assertEqual({s["id"]:s["state"] for s in broken["steps"]},{"escucha":"fail","web":"fail","datos":"pass"})
        self.assertEqual(next(s for s in broken["steps"] if s["id"]=="web")["seen"],"502")
        self.assertTrue(all(bool(s["hint"])==(s["state"]=="fail") for s in broken["steps"]))
        conf = shop/"app.conf"
        conf.write_text(conf.read_text().replace("127.0.0.1","0.0.0.0"))
        self.assertEqual(self.grade("incidente-502")["result"],"failed","Editing without a restart is not enough")
        self.run_lab("restart")
        self.assertEqual(self.grade("incidente-502")["result"],"passed")
        with socket.socket(socket.AF_INET,socket.SOCK_DGRAM) as s:
            try:
                s.connect(("192.0.2.1",9))  # sends nothing, only tells our own address
                mine = s.getsockname()[0]
            except OSError:
                mine = ""
        if mine and not mine.startswith("127."):  # 0.0.0.0 is the lesson; the network still gets nothing
            with self.assertRaises(OSError):
                c = HTTPConnection(mine,18081,timeout=3)
                c.request("GET","/")
                c.getresponse()
        self.assertEqual(self.grade("proyecto-rollback")["result"],"failed")
        self.assertIn("v2: active",self.run_lab("deploy","v2"))
        self.assertIn("HTTP 500, back to v2",self.run_lab("deploy","v3",ok=False))
        self.run_lab("deploy","../releases/v3",ok=False)
        self.assertEqual(self.grade("proyecto-rollback")["result"],"passed")
        self.run_lab("init",ok=False)
        self.run_lab("init","--force")
        self.assertEqual(self.grade("incidente-502")["result"],"failed")

    def test_taken_port_is_reported(self):
        self.run_lab("stop")
        with socket.socket() as s:
            s.setsockopt(socket.SOL_SOCKET,socket.SO_REUSEADDR,1)
            s.bind(("127.0.0.1",18081))
            s.listen()
            self.run_lab("restart",ok=False)
            with tempfile.TemporaryDirectory() as other:
                p = subprocess.run([sys.executable,str(ROOT/"examples/sandbox/lab.py"),"init"],env=dict(os.environ,STUDY_LAB_DIR=other),
                                   capture_output=True,text=True,timeout=40)
                self.assertIn("Port 18081 is used",p.stderr)
                self.assertEqual(os.listdir(other),[],"nothing half created")
        self.run_lab("restart")

    def test_sandbox_runs_on_older_python(self):
        """It runs on the practice machine, where Python may be 3.9. Nested equal quotes need 3.12."""
        path,open_ = ROOT/"examples/sandbox/lab.py",[]
        ast.parse(path.read_text(),feature_version=(3,9))
        with path.open("rb") as f:
            for t in tokenize.tokenize(f.readline):
                quote = t.string.lstrip("rRbBfFuU")[:1]
                if t.type in (tokenize.STRING,getattr(tokenize,"FSTRING_START",-1)):
                    self.assertNotIn(quote,open_,f"line {t.start[0]}")
                if t.type==getattr(tokenize,"FSTRING_START",-1):
                    open_.append(quote)
                elif t.type==getattr(tokenize,"FSTRING_END",-1):
                    open_.pop()

    def test_force_never_removes_foreign_folders(self):
        self.run_lab("stop")
        self.addCleanup((Path(self.tmp.name)/"tienda/.study-lab-sandbox").touch)
        (Path(self.tmp.name)/"tienda/.study-lab-sandbox").unlink()
        self.run_lab("init","--force",ok=False)
        self.assertTrue((Path(self.tmp.name)/"tienda/data/pedidos.txt").is_file())


if __name__=="__main__":
    unittest.main()
