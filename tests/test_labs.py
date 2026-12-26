"""State checks run for real against the local sandbox: a true 502 and a true rollback."""
import ast
from http.client import HTTPConnection
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import tokenize
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import labs
import machines
import platforms
import software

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

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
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

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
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


class Gear(unittest.TestCase):
    def test_an_old_linux_check_stays_a_linux_check(self):
        row = lab(type="container", name="web", state="running")
        script = labs.script(row)
        self.assertIn("docker info", script)
        self.assertNotIn("ask_frr", script)
        done = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
        self.assertEqual(done.returncode, 0)

    def test_the_equipment_answer_is_not_copied(self):
        row = lab(type="look", on="frr", command="show ip ospf neighbor", line=["Full"])
        script = labs.script(row)
        needle = 'ask_frr() { if command -v vtysh >/dev/null; then as root timeout 20 vtysh -c "$1"; else timeout 20 docker exec frr vtysh -c "$1"; fi; }'
        self.assertIn(needle, script)
        stub = script.replace(needle, 'ask_frr() { printf "%s\\n" "$STUB"; }', 1)
        for stub_text, state, seen in (("SECRET Full neighbor", "pass", ""), ("nothing useful", "fail", "not-there")):
            out = subprocess.run(["bash", "-s"], input=stub, text=True, capture_output=True, env=dict(os.environ, STUB=stub_text), timeout=20)
            graded = labs.grade(row, out.stdout)
            self.assertEqual((graded["steps"][0]["state"], graded["steps"][0]["seen"]), (state, seen))
            self.assertNotIn("SECRET", out.stdout)
            self.assertNotIn("useful", out.stdout)

    def test_a_pasted_screen_is_graded_and_a_sentence_is_not(self):
        row = lab(type="look", on="cisco-ios", command="show vlan brief", line=["default", "active"])
        screen = "R1#show vlan brief\n1    default    active\nR1#"
        self.assertEqual(labs.grade(row, screen)["result"], "passed")
        with self.assertRaisesRegex(ValueError, "another lab"):
            labs.grade(row, "Please type show vlan brief\n1 default active\n")
        query = labs.validate(dict(id="demo", kind="exercise", title="t", statement="s", checks=[
            dict(id="c", type="query", on="postgresql", sql="select destino from study_lab.rutas where destino = '10.8.0.0/16'", value="10.8.0.0/16", label="l")]))
        psql = "postgres=# select destino from study_lab.rutas where destino = '10.8.0.0/16'\n destino\n---------\n 10.8.0.0/16\n(1 row)\npostgres=#"
        mysql = "mysql> select destino from study_lab.rutas where destino = '10.8.0.0/16'\n+-------------+\n| destino     |\n+-------------+\n| 10.8.0.0/16 |\n+-------------+\nmysql>"
        self.assertEqual(labs.grade(query, psql)["result"], "passed")
        self.assertEqual(labs.grade(query, mysql)["result"], "passed")
        with self.assertRaisesRegex(ValueError, "Unexpected host"):
            labs.grade(query, "@@STUDY wrong-host\nmysql> select destino from study_lab.rutas where destino = '10.8.0.0/16'\n10.8.0.0/16\n")

    def test_only_accounts_made_by_a_preparation_are_removed(self):
        action = labs._action(dict(type="user", name="marta", state="absent"))
        with tempfile.TemporaryDirectory() as t:
            gone = Path(t)/"gone"
            def run(there, comment=""):
                gone.unlink(missing_ok=True)
                stubs = f'''why=; there={there}
getent() {{ [ $there = 1 ] && [ ! -e {gone} ] && echo "marta:x:1001:1001:{comment}:/home/marta:/bin/bash"; }}
userdel() {{ touch {gone}; }}
'''
                done = subprocess.run(["bash", "-c", stubs+f"{{ {action}; }} || echo stopped $why"], capture_output=True, text=True, timeout=20)
                self.assertEqual(done.stderr, "")
                return done.stdout.strip(), gone.exists()
            self.assertEqual(run(0), ("", False))
            self.assertEqual(run(1, "study-lab-practice"), ("", True))
            for comment in ("", "Marta", "study-lab"):
                self.assertEqual(run(1, comment), ("stopped taken", False), comment)

    def test_an_empty_row_is_a_row(self):
        for said, rows in (("true", 0), ("echo", 1), ("printf 'a\\n\\n'", 2), ("printf 'a\\nb\\n'", 2)):
            code = labs._gear_probe(dict(type="query", on="postgresql", sql="select 1", rows=rows, id="q"))
            code = code if isinstance(code, str) else "\n".join(code)
            done = subprocess.run(["bash", "-c", f"ask_postgresql() {{ {said}; }}\n{code}\necho rc=$rc"], capture_output=True, text=True, timeout=20)
            self.assertIn("rc=0", done.stdout, said)
        failed = subprocess.run(["bash", "-c", f"ask_postgresql() {{ echo x; return 1; }}\n{code}\necho rc=$rc"], capture_output=True, text=True, timeout=20)
        self.assertIn("rc=3", failed.stdout)

    def test_a_new_machine_says_that_the_folder_is_missing(self):
        with tempfile.TemporaryDirectory() as t:
            row = lab(type="path", path="a.txt", kind="file")
            graded = labs.grade(row, bash(row, Path(t)/"nothing"))
        self.assertEqual((graded["result"], graded["steps"][0]["seen"]), ("incomplete", "no-folder"))

    def test_the_same_order_in_two_places_proves_nothing(self):
        two = labs.validate(dict(id="x", kind="exercise", title="t", statement="s", checks=[
            dict(id=i, type="query", on="postgresql", database=i, sql="select 1", value="1", label="l") for i in ("uno", "dos")]))
        graded = labs.grade(two, "uno=# select 1\n ?column?\n----------\n 1\n(1 row)\nuno=#")
        self.assertEqual((graded["result"], {s["seen"] for s in graded["steps"]}), ("incomplete", {"two-places"}))

    def test_a_program_does_not_run_where_it_could_become_root(self):
        text = labs.script(lab(type="program", lang="python", path="a.py", stdout="1"))
        self.assertIn("if ! setpriv --no-new-privs true", text)
        self.assertIn('as "$who" "${hold[@]}" bash -c', text)
        self.assertIn("It also runs your program", text)
        self.assertNotIn("your program", labs.script(lab(type="path", path="a.py", kind="file")))

    def test_a_program_cannot_reach_the_rest_of_the_home(self):
        import shutil, subprocess
        base = 'as() { shift; "$@"; }\nid() { echo 1000; }\nstudent_name() { echo nobody; }\n'
        if not shutil.which("setpriv"):
            self.skipTest("no setpriv")
        for given in (True, False):
            with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory(dir=Path.home()) as out:
                other = subprocess.Popen(["sleep", "60"]); self.addCleanup(other.wait); self.addCleanup(other.kill)
                odd = "study-odd-"+Path(out).name
                self.addCleanup(Path("/tmp", odd).unlink, missing_ok=True); self.addCleanup(Path("/dev/shm", odd).unlink, missing_ok=True)
                key = Path(out)/"key"; key.write_text("k"); key.chmod(0o600)
                (Path(home)/"a.py").write_text(f"""import os, socket, subprocess, sys, tempfile
def can(do):
    try: do(); return 'yes'
    except OSError: return 'no'
print(can(lambda: open({out!r}+'/x', 'w')), can(lambda: open({str(key)!r})), can(lambda: socket.socket(socket.AF_UNIX)), can(lambda: socket.socket(socket.AF_INET)), can(lambda: os.chmod({str(key)!r}, 0o644)), can(lambda: os.kill(os.getpid(), 0)),
      can(lambda: open('/proc/{other.pid}/environ').read()), can(lambda: open('/proc/{other.pid}/cmdline').read()), 'STUDY_ODD' in os.environ, can(lambda: open('/tmp/{odd}', 'w')), can(lambda: open('/dev/shm/{odd}', 'w')), can(lambda: open('/dev/null', 'w')))
open('tmp', 'w').write(tempfile.mkdtemp())
open('here', 'w').write('x')
left = subprocess.Popen(['sleep', '77'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
open('pid', 'w').write(str(left.pid))
""")
                want = "no no no no no no no no False no no yes\n"
                code = labs._program_probe(dict(type="program", lang="python", path="a.py", stdout=want, id="c"), given)
                done = subprocess.run(["bash", "-c", f'{base}{code}\necho "$rc $seen"; [ -n "$held" ] || echo loose'], cwd=home, capture_output=True, text=True, timeout=60, env={**os.environ, "STUDY_ODD": "1"})
                if "loose" in done.stdout:
                    self.skipTest("this system cannot hold a program")
                self.assertEqual((done.stdout.strip(), (Path(home)/"here").exists(), (Path(out)/"x").exists()), ("0", True, False), done.stderr)
                self.assertFalse(Path((Path(home)/"tmp").read_text()).exists())
                # What it leaves in the background, even in another session, ends with it.
                self.assertFalse(Path("/proc", (Path(home)/"pid").read_text()).exists())

    def test_a_program_that_eats_the_disk_is_stopped(self):
        import subprocess, time
        if not shutil.which("setpriv"):
            self.skipTest("no setpriv")
        with tempfile.TemporaryDirectory() as home:
            (Path(home)/"a.py").write_text("import os, tempfile, time\nd = tempfile.gettempdir()\nfor n in range(40):\n f = open(f'{d}/{n}', 'w'); os.posix_fallocate(f.fileno(), 0, 60 << 20)\ntime.sleep(15)\nprint('ok')\n")
            code = labs._program_probe(dict(type="program", lang="python", path="a.py", stdout="ok\n", id="c"), True)
            start = time.monotonic()
            done = subprocess.run(["bash", "-c", f'as() {{ shift; "$@"; }}; student_name() {{ id -un; }}\n{code}\necho "$rc $seen"; [ -n "$held" ] || echo loose'], cwd=home, capture_output=True, text=True, timeout=60)
            if "loose" in done.stdout or "no-user" in done.stdout:
                self.skipTest("this system cannot hold a program")
            self.assertNotEqual(done.stdout[:1], "0", done.stderr)
            self.assertLess(time.monotonic()-start, 10)

    def test_code_of_the_exercise_needs_a_system_that_holds_it(self):
        import shutil, subprocess
        if not shutil.which("setpriv"):
            self.skipTest("no setpriv")
        check = dict(type="program", lang="python", path="a.py", stdout="1\n", id="c")
        for given, brought, seen in ((True, False, "3 given"), (False, False, "0"), (False, True, "3 given")):
            with tempfile.TemporaryDirectory() as home:
                if brought:  # by another exercise, before
                    (Path(home)/".study-lab-given").touch()
                (Path(home)/"a.py").write_text("print(1)\n")
                code = labs._program_probe(check, given).replace("version<1", "True")
                done = subprocess.run(["bash", "-c", f'as() {{ shift; "$@"; }}\nid() {{ echo 1000; }}\ngetent() {{ echo "x:x:1:1::{home}:"; }}\nstudent_name() {{ echo nobody; }}\n{code}\necho "$rc $seen"'], cwd=home, capture_output=True, text=True)
                self.assertEqual(done.stdout.strip(), seen, done.stderr)

    def test_an_empty_value_is_still_a_row(self):
        for body, n in (("\n", 1), (" x\n\n", 2), ("\n\n", 1), (" x\n\n\n", 2)):
            said = f"postgres=# select a from t;\n a \n---\n{body}({n} row{'s' if n > 1 else ''})\n\npostgres=#"
            self.assertEqual(labs.grade(lab(type="query", on="postgresql", sql="select a from t", rows=n), said)["result"], "passed", said)
            self.assertEqual(labs.grade(lab(type="query", on="postgresql", sql="select a from t", rows=0), said)["result"], "failed", said)

    def test_a_prompt_of_one_sign_is_a_prompt(self):
        self.assertEqual(labs._slice("$ git status\nOn branch main\nprecio$ 10\n$ ls\nx\n", "git status", True), "On branch main\nprecio$ 10")
        self.assertEqual(labs._slice("$ git status\nOn branch main\n$", "git status", True), "On branch main")
        self.assertEqual(labs._slice("$ git status\nOn branch main", "git status", True), "")
        with self.assertRaises(ValueError):
            labs._gear_check(dict(id="a", type="look", on=["git"], command="git status", label="l", expect="x"))

    def test_a_price_is_not_a_prompt(self):
        gone = lab(type="look", on="cisco-ios", command="show vlan brief", absent="ventas")
        self.assertEqual(labs.grade(gone, "SW1#show vlan brief\nprecio$ 10\n20 ventas active\nSW1#")["result"], "failed")

    def test_what_another_prompt_says_is_not_the_answer(self):
        version = lab(type="look", on="opnsense", command="uname -a", text="hidden-token")
        said = "study@fw:~$ uname -a\nFreeBSD fw 14\nroot@other:~# echo hidden-token\nhidden-token\nroot@other:~#"
        self.assertEqual(labs.grade(version, said)["result"], "failed")
        one = lab(type="query", on="postgresql", sql="select a from t", rows=1)
        self.assertEqual(labs.grade(one, "postgres=# select a from t;\n a\n---\n(0 rows)\n\nmysql> select 1;\n x\n---\n 1\n(1 row)\nmysql>")["result"], "failed")
        ports = lab(type="look", on="cisco-ios", command="show vlan brief", absent="ventas")
        self.assertEqual(labs.grade(ports, "SW1#show vlan brief\nEthernet0/1# up\n20 ventas active\nSW1#")["result"], "failed")

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_the_note_of_what_was_brought_is_out_of_reach(self):
        import subprocess
        with tempfile.TemporaryDirectory() as home:
            env = {**os.environ, "HOME": home, "STUDY_LAB_DIR": home}
            row = lambda *steps: labs.validate(dict(id="demo", kind="exercise", title="t", statement="s", setup=list(steps), checks=[dict(id="c", type="path", path="a.txt", kind="file", label="l")]))
            for steps, there in (([dict(type="dir", path="d")], False), ([dict(type="file", path="a.txt", text="x")], True), ([dict(type="remove", path="a.txt")], True)):
                subprocess.run(["bash", "-c", labs.setup_script(row(*steps))], cwd=home, env=env, capture_output=True, text=True, timeout=30)
                self.assertEqual((Path(home)/".study-lab-given").exists(), there, steps)
            with self.assertRaises(ValueError):
                row(dict(type="remove", path=".study-lab-given"))

    def test_any_file_of_the_exercise_may_be_code(self):
        for step, brings in ((dict(type="file", path="a.py", text="x = 1\n"), 1), (dict(type="file", path="notes.txt", text="x = 1\n"), 1), (dict(type="dir", path="web"), 0)):
            row = labs.validate(dict(id="demo", kind="exercise", title="t", statement="s", setup=[step],
                checks=[dict(id="c", type="program", lang="python", path="a.py", stdout="2\n", label="l")]))
            text = labs.script(row)
            self.assertEqual((text.count("code=given"), text.count("study-lab/.study-lab-given")), (1, 1-brings), step)

    def test_a_table_with_rows_missing_proves_nothing(self):
        two = lab(type="query", on="postgresql", sql="select a from t", rows=1)
        self.assertEqual(labs.grade(two, "postgres=# select a from t;\n a\n---\n x\n(2 rows)\n\npostgres=#")["result"], "incomplete")

    def test_a_cut_screen_does_not_prove_what_is_missing(self):
        gone = lab(type="look", on="cisco-ios", command="show vlan brief", absent="ventas")
        self.assertEqual(labs.grade(gone, "SW1#show vlan brief\n1 default active\n")["result"], "incomplete")
        self.assertEqual(labs.grade(gone, "SW1#show vlan brief\n1 default active\nSW1#")["result"], "passed")
        two = lab(type="query", on="postgresql", sql="select a from t", rows=1)
        self.assertEqual(labs.grade(two, "postgres=# select a from t;\n a\n---\n x\n")["result"], "incomplete")
        self.assertEqual(labs.grade(two, "postgres=# select a from t;\n a\n---\n x\n(1 row)\n")["result"], "passed")

    def test_a_pasted_screen_may_come_from_any_client(self):
        routes = lab(type="look", on="frr", command="show ip route", text="10.0.0.0/24")
        screen = "r1# show ip route\nCodes: C - connected\n\nC>* 192.0.2.0/24 is directly connected, eth0\nO>* 10.0.0.0/24 [110/20] via 192.0.2.2\nr1# "
        self.assertEqual(labs.grade(routes, screen)["result"], "passed")
        gone = lab(type="look", on="frr", command="show ip route", absent="10.0.0.0/24")
        # Cut right after the order: nothing was seen, so nothing is proven.
        self.assertEqual(labs.grade(gone, "r1# show ip route\n")["result"], "incomplete")
        self.assertEqual(labs.grade(gone, screen)["result"], "failed")
        self.assertEqual(labs.grade(gone, "r1# show ip route\nC>* 192.0.2.0/24 is directly connected, eth0\nr2# show run\n10.0.0.0/24\n")["result"], "passed")
        # An empty answer with another prompt under it is an answer.
        self.assertEqual(labs.grade(gone, "r1# show ip route\nr1#")["result"], "passed")
        for said in ("Access is denied.", "NOAUTH Authentication required.", "    + CategoryInfo : ObjectNotFound", "sh: vtysh: command not found"):
            self.assertEqual(labs.grade(gone, f"r1# show ip route\n{said}\nr1#")["result"], "incomplete", said)
        status = lab(type="look", on="fortios", command="get system status", text="FortiGate")
        self.assertEqual(labs.grade(status, "FGT (root) # get system status\nVersion: FortiGate-VM64 v7\nFGT (root) #")["result"], "passed")
        two = lab(type="query", on="postgresql", sql="select id, name from t", value="1")
        self.assertEqual(labs.grade(two, "postgres=# select id, name from t;\n id | name\n----+------\n  1 | ana\n(1 row)\n\npostgres=#")["result"], "passed")
        sql = "select destino from study_lab.rutas"
        value = lab(type="query", on="mysql", sql=sql, value="10.8.0.0/16")
        none = lab(type="query", on="mysql", sql=sql, rows=0)
        one = lab(type="query", on="mysql", sql=sql, rows=1)
        # Without rows, its header is not one.
        bare = "+-------------+\n| destino     |\n+-------------+\n+-------------+\n"
        self.assertEqual(labs._parse_rows(bare), [])
        # A dash is also a value: only its place says that a line draws the table.
        for text, rows in (
                ("+------+\n| sign |\n+------+\n| -    |\n| ---  |\n| +    |\n+------+\n3 rows in set (0.00 sec)\n", [["-"], ["---"], ["+"]]),
                (" sign \n------\n -\n ---\n a\n(3 rows)\n", [["-"], ["---"], ["a"]]),
                (" a | b \n---+---\n - | -\n(1 row)\n", [["-", "-"]]),
                ("-----\nsign\n-----\n-\n", [["-"]]),
                ("------+-----\n    1 | ana\n(1 row)\n", [["1", "ana"]]),
                ("------\n -\n(1 row)\n", [["-"]]),
                (" sign \n-------\n +---+\n a\n(2 rows)\n", [["+---+"], ["a"]]),
                ("-\n", [["-"]])):
            with self.subTest(text=text):
                self.assertEqual(labs._parse_rows(text), rows)
        table = "+-------------+\n| destino     |\n+-------------+\n| 10.8.0.0/16 |\n+-------------+\n1 row in set (0.00 sec)\n\n"
        for prompt in ("mysql> ", "MariaDB [(none)]> ", "MariaDB [study_lab]> "):
            with self.subTest(prompt=prompt):
                self.assertEqual(labs.grade(value, prompt+sql+";\n"+table+prompt)["result"], "passed")
                self.assertEqual(labs.grade(one, prompt+sql+";\n"+table+prompt)["result"], "passed")
                self.assertEqual(labs.grade(none, prompt+sql+";\nEmpty set (0.00 sec)\n\n"+prompt)["result"], "passed")
        pg = lab(type="query", on="postgresql", sql=sql, value="10.8.0.0/16")
        for prompt in ("study=> ", "study=# ", "ana@pc:~/study-lab$ "):
            with self.subTest(prompt=prompt):
                self.assertEqual(labs.grade(pg, prompt+sql+";\n destino\n---------\n 10.8.0.0/16\n(1 fila)\n\n"+prompt)["result"], "passed")

    def test_equipment_does_not_vouch_for_a_machine_nobody_set_up(self):
        config = dict(mode="ssh", guest="lab", hostname="", caps=["files", "python", "cisco-ios"], devices={"cisco-ios": "r1"}, configured=False)
        def run(*a, **k):
            raise AssertionError("nothing may be sent")
        with self.assertRaisesRegex(ValueError, "not configured"):
            labs.execute(lab(type="program", lang="python", path="hello.py", stdout="x"), config, run=run)
        self.assertEqual(labs._run_script(lab(type="look", on="git", command="status -s", text="x"), config, run, None), "")

    def test_silence_is_not_a_wrong_answer(self):
        row = lab(type="look", on="cisco-ios", command="show vlan brief", line=["default"])
        config = dict(mode="theory", caps=["cisco-ios"], devices={"cisco-ios": "r1"}, configured=True)
        gear = {"cisco-ios": {"id": "r1", "platform": "cisco-ios", "host": "192.0.2.10", "port": 22, "user": "study"}}
        with patch.object(labs.devices, "look", side_effect=machines.MachineError("unreachable")):
            result = labs.execute(row, config, gear=gear, folder="/tmp")
        self.assertEqual(result["result"], "incomplete")
        self.assertEqual((result["steps"][0]["state"], result["steps"][0]["seen"]), ("unverified", "no-answer"))
        with patch.object(labs.devices, "look", side_effect=machines.MachineError("driver")):
            with self.assertRaisesRegex(machines.MachineError, "driver"):
                labs.execute(row, config, gear=gear, folder="/tmp")

    def test_chosen_equipment_that_is_gone_is_not_replaced(self):
        row = lab(type="query", on="postgresql", sql="select 1", value="1")
        config = dict(mode="ssh", guest="lab", hostname="", caps=["postgresql"], devices={"postgresql": "db"}, configured=True)
        def run(*a, **k):
            raise AssertionError("nothing may be sent")
        step = labs.execute(row, config, run=run, gear={}, folder="/tmp")["steps"][0]
        self.assertEqual((step["state"], step["seen"]), ("unverified", "no-answer"))

    def test_a_private_value_is_not_shown(self):
        import subprocess
        for said, seen in (("12", "12"), ("hunter2", "other-value"), ("", "nothing")):
            check = lab(type="query", on="postgresql", sql="select a from study_lab.t", value="7")["checks"][0]
            self.assertEqual(labs.platforms.compare(check, [[said]])[1], seen)
            code = labs._gear_probe(check)
            out = subprocess.run(["bash", "-c", f"ask_postgresql() {{ echo '{said}'; }}\n{code}\necho \"$rc $seen\""], capture_output=True, text=True).stdout.strip()
            self.assertEqual(out, "1 "+seen)

    def test_a_connected_database_is_filled_and_orders_stay_secret_free(self):
        row = labs.validate(dict(id="demo", kind="exercise", title="t", statement="s",
            setup=[dict(type="table", on="mysql", name="rutas", columns=[["destino", "text"], ["metros", "number"]], rows=[["10.8.0.0/16", 16.0]])],
            checks=[dict(id="c", type="query", on="mysql", sql="select destino from study_lab.rutas", value="10.8.0.0/16", label="l")]))
        self.assertEqual(row["needs"], ["mysql"])
        self.assertEqual(labs.orders(row), [dict(id="c", on="mysql", command="select destino from study_lab.rutas")])
        self.assertNotIn("password", json.dumps(labs.orders(row)))
        seen = []
        config = dict(mode="theory", caps=["mysql"], devices={"mysql": "db"}, configured=True)
        gear = {"mysql": {"id": "db", "platform": "mysql"}}
        with patch.object(labs.devices, "fill", lambda folder, d, orders: seen.extend(orders)):
            self.assertEqual(labs.prepare(row, config, None, gear=gear, folder="/tmp"), {"ok": True})
        self.assertTrue(any("varchar(255)" in order and "decimal(12,2)" in order for order in seen))
        with self.assertRaisesRegex(ValueError, "Nothing to prepare"):
            labs.prepare(row, dict(mode="theory", caps=["mysql"], configured=True), None)
        mixed = dict(row, setup=[*row["setup"], *labs.validate(dict(id="demo", kind="exercise", title="t", statement="s", setup=[dict(type="dir", path="web")],
            checks=[dict(id="c", type="path", path="web/a", kind="file", label="l")]))["setup"]])
        seen.clear()
        for config in (dict(mode="theory", caps=["mysql", "files"], devices={"mysql": "db"}, configured=True), dict(mode="machine", caps=["mysql", "files"], devices={"mysql": "db"}, configured=False)):
            with self.subTest(mode=config["mode"]), patch.object(labs.devices, "fill", lambda folder, d, orders: seen.extend(orders)):
                with self.assertRaisesRegex(ValueError, "Nothing to prepare"):
                    labs.prepare(mixed, config, None, gear=gear, folder="/tmp")
        self.assertEqual(seen, [])
        with self.assertRaises(ValueError):
            lab(type="look", on="frr", command="configure terminal", text="no")


class Examples(unittest.TestCase):
    def test_the_network_courses_build(self):
        import build
        for name, heading in (("networks-es", "Vecinos OSPF con FRRouting"), ("networks-en", "OSPF neighbors with FRRouting")):
            folder = ROOT/"examples"/name
            data = json.loads((folder/"course.json").read_text())
            self.assertEqual(len(data["labs"]), 6)
            notes = "".join(p.read_text() for p in (folder/"notes").glob("*.md"))
            for title in data["objectives"]:
                self.assertIn("\n# "+title+"\n", "\n"+notes)
            for item in data["labs"]:
                labs.validate(dict(item, unit=""))
            made = build.draft(folder)
            ids = {x["id"] for x in made["synthesis"]["labs"]}
            self.assertTrue({"ospf-neighbors", "bgp-summary", "saved-routes", "net-notices", "fortigate-status", "cisco-vlans"} <= ids)
            self.assertIn(heading, notes)
            self.assertNotRegex(json.dumps(data)+notes, r"(?i)password\s*[:=]")


class Program(unittest.TestCase):
    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_a_program_runs_as_the_learner(self):
        row = lab(type="program", lang="python", path="hello.py", stdin="Ada", stdout="hello Ada")
        self.assertEqual(row["needs"], ["python"])
        self.assertEqual(lab(type="program", lang="bash", path="run.sh", stdout="ok")["needs"], ["files"])
        script = labs.script(row)
        self.assertIn("timeout 20", script)
        self.assertIn("student_name", script)
        self.assertIn("python3", script)
        checked = subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True)
        self.assertEqual(checked.returncode, 0, checked.stderr)
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"hello.py").write_text("import sys\nprint('hello ' + sys.stdin.read().strip() + '   ')\n")
            out = subprocess.run(["bash", "-s"], input=script, text=True, capture_output=True, env=dict(os.environ, STUDY_LAB_DIR=d), timeout=30)
            self.assertEqual(labs.grade(row, out.stdout)["steps"][0]["state"], "pass", out.stdout + out.stderr)
            (Path(d)/"hello.py").write_text("print('secret answer')\n")
            out = subprocess.run(["bash", "-s"], input=script, text=True, capture_output=True, env=dict(os.environ, STUDY_LAB_DIR=d), timeout=30)
            step = labs.grade(row, out.stdout)["steps"][0]
            self.assertEqual(step["state"], "fail")
            self.assertNotIn("secret", step["seen"])
            # Bash drops the empty bytes: with them it is another output.
            (Path(d)/"hello.py").write_text("print('hello' + chr(0) + ' Ada')\n")
            out = subprocess.run(["bash", "-s"], input=script, text=True, capture_output=True, env=dict(os.environ, STUDY_LAB_DIR=d), timeout=30)
            self.assertEqual(labs.grade(row, out.stdout)["steps"][0]["state"], "fail", out.stdout + out.stderr)
        with tempfile.TemporaryDirectory() as d:
            binary = Path(d)/"bin"
            binary.mkdir()
            (binary/"id").write_text('#!/bin/sh\ncase " $* " in *" -u "*) echo 0;; *" study "*) exit 1;; *) echo root;; esac\n')
            (binary/"stat").write_text("#!/bin/sh\necho root\n")
            (binary/"python3").write_text('#!/bin/sh\ntouch "$RAN"\n')
            for name in ("id", "stat", "python3"):
                (binary/name).chmod(0o755)
            mark = Path(d)/"ran"
            env = dict(os.environ, PATH=f"{binary}:/usr/bin:/bin", STUDY_LAB_DIR=d, RAN=str(mark))
            env.pop("SUDO_USER", None)
            out = subprocess.run(["bash", "-s"], input=script, text=True, capture_output=True, env=env, timeout=30)
            self.assertFalse(mark.exists(), out.stdout + out.stderr)
            self.assertEqual(labs.grade(row, out.stdout)["steps"][0]["state"], "unverified")
        for bad in (
            dict(type="program", lang="python", path="../hello.py", stdout="x"),
            dict(type="program", lang="python", path="/tmp/hello.py", stdout="x"),
            dict(type="program", lang="sh", path="hello.py", stdout="x"),
            dict(type="program", lang="c", path="hello.py", stdout="x"),
            dict(type="program", lang="java", path="1bad.java", stdout="x"),
            dict(type="program", lang="python", path="hello.py", stdout="x", cmd="id"),
            dict(type="look", on="git", command="log --output=/tmp/x", text="x"),
            dict(type="look", on="docker", command="ps --context other", text="x"),
            dict(type="look", on="helm", command="list --kubeconfig /tmp/k", text="x"),
            dict(type="look", on="tofu", command="apply", text="x"),
            dict(type="look", on="storage", command="swapon /dev/sda", text="x"),
            dict(type="look", on="git", command="status -s", dir="/tmp", text="x"),
            dict(type="look", on="docker", command="ps", dir="repo", text="x"),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab(**bad)

    def test_linux_capabilities_are_not_equipment(self):
        caps = labs.machine_caps()
        self.assertIn("network", caps)
        self.assertIn("python", caps)
        self.assertIn("git", caps)
        self.assertIn("docker", caps)
        for gear in ("fortios", "cisco-ios", "junos", "windows"):
            self.assertNotIn(gear, caps)
        self.assertEqual(labs.remedy("python"), {"do": "install", "software": "python"})
        self.assertEqual(labs.remedy("git"), {"do": "install", "software": "git"})
        self.assertEqual(labs.remedy("fortios"), {"do": "connect", "platform": "fortios"})
        self.assertEqual(labs.remedy("files"), {"do": "create"})
        self.assertEqual(labs.remedy("mssql"), {"do": "connect", "platform": "mssql"})
        self.assertTrue(set(labs._INSTALL.values()) <= set(software.SOFTWARE))
        row = lab(type="look", on="git", command="status -s", dir="repo", text="clean")
        self.assertEqual(row["needs"], ["git"])
        script = labs.script(row)
        self.assertIn("cd -- repo", script)
        self.assertIn("-c core.pager=cat", script)
        self.assertIn("student_name", script)
        self.assertEqual(subprocess.run(["bash", "-n"], input=script, text=True, capture_output=True).returncode, 0)


if __name__=="__main__":
    unittest.main()
