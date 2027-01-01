"""Machines connected from the web, against a real SSH server that runs as this user."""
from pathlib import Path
import getpass
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import labs
import machines

SSHD = shutil.which("sshd") or shutil.which("sshd",path="/usr/sbin:/sbin")


def lab(ident="demo",**fields):
    return labs.validate(dict(dict(id=ident,kind="exercise",title="t",statement="s"),**fields))

# These run the script of a Linux guest here, and it needs the GNU tools.
GUEST = unittest.skipUnless(sys.platform.startswith("linux"),"needs a Linux shell")


class Server:
    """sshd on a free port, with its own keys and a home of its own."""
    def __init__(self,base):
        self.base = Path(base)
        self.home = self.base/"home"
        self.home.mkdir()
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            self.port = s.getsockname()[1]
        self.keys = self.base/"authorized_keys"
        self.keys.touch(mode=0o600)
        self.new_identity()

    def new_identity(self):
        (self.base/"host").unlink(missing_ok=True)
        subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",str(self.base/"host")],check=True)
        (self.base/"conf").write_text(f"Port {self.port}\nListenAddress 127.0.0.1\nHostKey {self.base/'host'}\nPidFile none\nAuthorizedKeysFile {self.keys}\n"
                                      f"StrictModes no\nUsePAM no\nPasswordAuthentication no\nKbdInteractiveAuthentication no\nSetEnv HOME={self.home}\n")

    def start(self):
        self.process = subprocess.Popen([SSHD,"-D","-e","-f",str(self.base/"conf")],stderr=subprocess.DEVNULL)
        for _ in range(50):
            with socket.socket() as s:
                if not s.connect_ex(("127.0.0.1",self.port)):
                    return
            time.sleep(0.1)

    def stop(self):
        self.process.terminate()
        self.process.wait(10)


@unittest.skipUnless(SSHD,"needs sshd")
class Connected(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/"progress/.machines"
        self.ssh = Server(temp.name)
        self.ssh.start()
        self.addCleanup(self.ssh.stop)

    def join(self,**more):
        found = machines.scan("127.0.0.1",self.ssh.port)
        self.ssh.keys.write_text(machines.authorized_line(self.folder)+"\n")
        return machines.add(self.folder,dict(dict(name="My lab",host="127.0.0.1",port=self.ssh.port,user=getpass.getuser(),hostkey=found["hostkey"]),**more))

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_from_the_address_to_a_checked_exercise(self):
        found = machines.scan("127.0.0.1",self.ssh.port)
        seen = subprocess.run(["ssh-keygen","-lf",str(self.ssh.base/"host.pub")],capture_output=True,text=True).stdout
        self.assertIn(found["fingerprint"],seen)
        m = self.join()
        self.assertEqual((m["id"],m["hostname"]),("my-lab",socket.gethostname()))
        self.assertIn("files",m["caps"])
        self.assertEqual({p.stat().st_mode & 0o077 for p in self.folder.iterdir() if p.name!="id_ed25519.pub" and p.name!=".lock"},{0})
        row = lab(setup=[dict(type="file",path="web/app.conf",text="BIND=127.0.0.1\n",mode="640"),dict(type="link",path="web/now",target="web/app.conf")],
                  checks=[dict(id="a",type="contains",path="web/app.conf",text="0.0.0.0",label="l"),dict(id="b",type="mode",path="web/app.conf",mode="640",label="l")])
        config = dict(mode="machine",machine=m["id"],caps=m["caps"],configured=True)
        remote = lambda text,timeout,root: machines.remote(self.folder,m,text,timeout)
        self.assertEqual(labs.prepare(row,config,remote),{"ok":True})
        self.assertEqual([s["state"] for s in labs.execute(row,config,remote=remote)["steps"]],["fail","pass"])
        (self.ssh.home/"study-lab/web/app.conf").write_text("BIND=0.0.0.0\n")
        self.assertEqual(labs.execute(row,config,remote=remote)["result"],"passed")

    def test_one_time_private_keys_and_jump(self):
        m = self.join()
        for phrase in ("","phrase-test-only"):
            with self.subTest(encrypted=bool(phrase)):
                path = self.ssh.base/("once"+str(len(phrase)))
                subprocess.run(["ssh-keygen","-q","-t","ed25519","-N",phrase,"-f",str(path)],check=True)
                self.ssh.keys.write_text(path.with_suffix(".pub").read_text())
                private = path.read_text()
                done = machines.once(self.folder,m,"echo reached",None,private=private,phrase=phrase)
                self.assertEqual(done.stdout.strip(),"reached")
                self.assertNotIn(private," ".join(done.args))
                if phrase:
                    with self.assertRaisesRegex(machines.MachineError,"private"):
                        machines.once(self.folder,m,"true",None,private=private,phrase="wrong")
                for f in self.folder.iterdir():
                    self.assertNotIn(private.encode(),f.read_bytes())
                    self.assertNotIn(b"phrase-test-only",f.read_bytes())
        self.ssh.keys.write_text('restrict,port-forwarding,permitopen="127.0.0.1:%s" %s\n'%(self.ssh.port,machines.public_key(self.folder)))
        seen = machines.scan(m["host"],m["port"],folder=self.folder,jump=m["id"])
        self.assertEqual(seen["hostkey"],m["hostkey"])
        behind = machines.add(self.folder,dict(m,jump=m["id"],name="behind"))
        self.assertEqual(behind["hostname"],m["hostname"])
        self.assertNotEqual(behind["id"],m["id"])
        with self.assertRaisesRegex(machines.MachineError,"inuse"):
            machines.remove(self.folder,m["id"])
        with self.assertRaisesRegex(machines.MachineError,"jump"):
            machines.jump_host(self.folder,behind["id"])

    def test_another_identity_is_refused(self):
        m = self.join()
        self.ssh.stop()
        self.ssh.new_identity()
        self.ssh.start()
        with self.assertRaisesRegex(machines.MachineError,"changed"):
            machines.test(self.folder,m["id"])
        # Confirming the new identity connects the same machine again.
        self.assertEqual(self.join()["id"],m["id"])
        self.assertEqual(len(machines.rows(self.folder)),1)

    def test_without_our_key_it_says_so(self):
        found = machines.scan("127.0.0.1",self.ssh.port)
        with self.assertRaisesRegex(machines.MachineError,"login"):
            machines.add(self.folder,dict(name="x",host="127.0.0.1",port=self.ssh.port,user=getpass.getuser(),hostkey=found["hostkey"]))
        self.assertEqual(machines.rows(self.folder)[0]["seen"],0)

    def test_a_folder_with_spaces_and_a_failed_change(self):
        self.folder = self.folder.parent/"my %h folder"/".machines"
        m = self.join()
        self.assertTrue(m["seen"])
        # Trying another user that cannot enter leaves the working machine as it was.
        with self.assertRaisesRegex(machines.MachineError,"login"):
            machines.add(self.folder,dict(name="Other",host="127.0.0.1",port=self.ssh.port,user="nobody-here",hostkey=m["hostkey"]))
        self.assertEqual(machines.rows(self.folder),[m])
        self.assertTrue(machines.test(self.folder,m["id"])["seen"])

    def test_edit_pins_identity_and_preserves_previous_connection(self):
        old = self.join()
        body = dict(previous=machines.public(old),name="New",host="localhost",user=old["user"],port=old["port"])
        for change,reason in [({"port":0},"host"),({"user":""},"host"),({"user":"wrong-qa"},"login"),
                              ({"previous":{}},"selection"),({"port":True},"host")]:
            with self.assertRaisesRegex(machines.MachineError,reason):
                machines.edit_connection(self.folder,old["id"],body|change)
            self.assertEqual(machines.rows(self.folder),[old])
        box = dict(old,id="box",name="Box",inside={"kind":"docker","name":"web"})
        other = dict(box,id="other",host="192.0.2.77")
        machines._change(self.folder,lambda data:data.extend([box,other]))
        new = machines.edit_connection(self.folder,old["id"],body)
        # A container follows its server. One of another server does not move.
        self.assertEqual([(m["id"],m["host"]) for m in machines.rows(self.folder)][1:],[("box","localhost"),("other","192.0.2.77")])
        machines._change(self.folder,lambda data:data.__delitem__(slice(1,None)))
        self.assertEqual((new["id"],new["host"],new["name"]),("my-lab","localhost","New"))
        self.ssh.stop()
        self.ssh.new_identity()
        self.ssh.start()
        with self.assertRaisesRegex(machines.MachineError,"changed"):
            machines.edit_connection(self.folder,new["id"],body|dict(previous=machines.public(new)))
        self.assertEqual(machines.rows(self.folder),[new])

    def test_the_bundled_machine_joins_by_itself(self):
        link = Path(self.ssh.base)/"link"
        link.mkdir()
        machines.discover(self.folder,link)
        self.ssh.keys.write_text((link/"authorized_key").read_text())
        key = machines.scan("127.0.0.1",self.ssh.port)["hostkey"]
        (link/"broken.json").write_text("{")
        (link/"lab.json").write_text(json.dumps(dict(name="Practice machine",host="127.0.0.1",port=self.ssh.port,user=getpass.getuser(),hostkey=key)))
        for _ in range(2):
            machines.discover(self.folder,link)
        (m,) = machines.rows(self.folder)
        self.assertEqual((m["source"],bool(m["seen"])),("lab",True))
        machines.remove(self.folder,m["id"])
        machines.discover(self.folder,link)
        self.assertEqual(machines.rows(self.folder),[])

    def test_through_the_web(self):
        import http.client
        import server
        import catalog
        base = Path(self.ssh.base)
        course = {"id":"c","labs":[lab(checks=[dict(id="a",type="path",path="/etc/passwd",kind="file",label="l")])]}
        with patch.multiple(server,PROGRESS=base/"progress",API_MODE="auth",TOKEN="k"*20), patch.multiple(catalog,courses={"c":course},metadata={"c":{"labProvider":"theory"}}):
            web = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
            threading.Thread(target=web.serve_forever,daemon=True).start()
            self.addCleanup(web.server_close)
            self.addCleanup(web.shutdown)
            def call(path,body=None,key="k"*20):
                c = http.client.HTTPConnection("127.0.0.1",web.server_port,timeout=40)
                c.request("POST" if body else "GET",path,json.dumps(body) if body else None,{"Content-Type":"application/json","Authorization":"Bearer "+key})
                r = c.getresponse()
                return r.status,json.loads(r.read())
            self.assertEqual(call("/api/machines",key="no")[0],401)
            first = call("/api/machines")[1]
            self.assertEqual(first["machines"],[])
            self.assertIn("NOPASSWD",first["command"])
            self.assertEqual(call("/api/labs?course=c")[1]["config"]["mode"],"theory")
            self.ssh.keys.write_text(first["key"]+"\n")
            where = dict(host="127.0.0.1",port=self.ssh.port)
            found = call("/api/machines",dict(action="scan",**where))[1]
            status,made = call("/api/machines",dict(action="add",name="box",user=getpass.getuser(),hostkey=found["hostkey"],**where))
            self.assertEqual((status,made["machine"]["id"]),(200,"box"))
            self.assertNotIn("PRIVATE",json.dumps(call("/api/machines")[1]))
            env = call("/api/labs?course=c")[1]
            automatic = env["selection"]["demo"]
            self.assertEqual((env["config"]["mode"],env["direct"],env["machine"]["name"]),("machine",True,"box"),"a connected machine is used without more steps")
            self.assertEqual(call("/api/labs?course=c",dict(action="run",lab="demo"))[0],400)
            self.assertEqual(call("/api/labs?course=c",dict(action="run",lab="demo",confirm="c:demo",selection=env["selection"]["demo"]))[1]["result"],"passed")
            self.assertEqual(call("/api/machines",dict(action="shell",id="box",cmd="id"))[0],400)
            self.assertEqual(call("/api/labs?course=c",dict(action="configure",previous=env["config"],config=dict(mode="theory",caps=[])))[1]["config"]["mode"],"theory","paper stays paper")
            call("/api/labs?course=c",dict(action="configure",previous=call("/api/labs?course=c")[1]["config"],config=dict(mode="machine",machine="box",caps=[])))
            env = call("/api/labs?course=c")[1]
            self.assertEqual(env["selection"]["demo"],automatic)
            self.ssh.stop()
            self.assertEqual(call("/api/labs?course=c",dict(action="run",lab="demo",confirm="c:demo",selection=env["selection"]["demo"])),(409,{"error":"machine-unreachable"}))
            self.ssh.start()
            self.assertFalse(call("/api/machines")[1]["proxmox"]["connected"])
            self.assertEqual(call("/api/proxmox",dict(action="connect",line="x"),key="no")[0],401)
            self.assertEqual((call("/api/backup",key="no")[0],call("/api/backup")[1]["connected"]),(401,False))
            self.assertEqual(call("/api/backup",dict(action="connect",url="x")),(409,{"error":"url"}))
            self.assertEqual(call("/api/proxmox",dict(action="connect",line="x")),(409,{"error":"line"}))
            self.assertEqual(call("/api/machines",dict(action="remove",id="box"))[0],200)
            self.assertFalse(call("/api/labs?course=c")[1]["config"]["configured"])


class Rules(unittest.TestCase):
    def test_addresses_cannot_become_options(self):
        for host,port,user in (("-oProxyCommand=id",22,"a"),("a b",22,"a"),("h",0,"a"),("h","22","a"),("h",22,"-l"),("h",22,"a;id"),("h;id",22,"a"),(None,22,"a"),("h.",22,"a")):
            with self.subTest(host=host,user=user), self.assertRaises(machines.MachineError):
                machines.address(host,port,user)
        for host in ("192.0.2.10","lab.example.com","2001:db8::1","lab1"):
            machines.address(host,22,"study")

    def test_password_is_used_once_and_not_kept(self):
        with tempfile.TemporaryDirectory() as d:
            calls = []
            key = "ssh-ed25519 "+"A"*68
            def run(argv,**k):
                calls.append((argv,k))
                return subprocess.CompletedProcess(argv,0,"@@M ok\n@@M hostname h\n@@M cap files\n@@M end\n","")
            machines.add(d,dict(name="x",host="192.0.2.1",port=22,user="me",hostkey=key,password="s3cret'\"$(id)"),run=run)
            self.assertNotIn("s3cret"," ".join(calls[0][0]))
            self.assertEqual(calls[0][1]["env"]["STUDY_ONCE"],"s3cret'\"$(id)")
            self.assertTrue(all("STUDY_ONCE" not in (k.get("env") or {}) for _,k in calls[1:]))
            self.assertFalse([p for p in Path(d).iterdir() if b"s3cret" in p.read_bytes()])
            echoed = subprocess.run([str(Path(d)/"askpass")],env={"STUDY_ONCE":"a b$(id)","PATH":os.environ["PATH"]},capture_output=True,text=True).stdout
            self.assertEqual(echoed,"a b$(id)\n")
            # The last line of the file may lack its end: our key still gets a line of its own.
            home = Path(d)/"home"
            (home/".ssh").mkdir(parents=True)
            (home/".ssh/authorized_keys").write_text("ssh-ed25519 OTHER me")
            for _ in range(2):
                subprocess.run(["sh","-c",calls[0][0][-1]],env={"HOME":str(home),"PATH":os.environ["PATH"]},check=True,stdout=subprocess.DEVNULL)
            self.assertEqual((home/".ssh/authorized_keys").read_text().splitlines(),["ssh-ed25519 OTHER me",machines.authorized_line(d)])
            for bad in ("","a\nb",5,"x"*300):
                with self.subTest(bad=bad), self.assertRaises(machines.MachineError):
                    machines.install_key(d,machines.rows(d)[0],bad,run)

    def test_install_command_adds_the_key_once(self):
        with tempfile.TemporaryDirectory() as d:
            line = machines.authorized_line(d)
            command = machines.INSTALL.format(key=machines.shlex.quote(line.split()[2]),line=machines.shlex.quote(line))
            for _ in range(2):
                self.assertIn("@@M ok",subprocess.run(["sh","-c",command],env=dict(os.environ,HOME=d),capture_output=True,text=True).stdout)
            self.assertEqual((Path(d)/".ssh/authorized_keys").read_text(),line+"\n")


class Preparation(unittest.TestCase):
    def run_setup(self,home,*steps):
        row = lab(setup=list(steps))
        out = subprocess.run(["bash","-s"],input=labs.setup_script(row),env=dict(os.environ,HOME=str(home)),capture_output=True,text=True,timeout=30)
        return labs.prepared(row,out.stdout)

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_files_folders_and_links(self):
        with tempfile.TemporaryDirectory() as d:
            text = "a 'b' \"$(id)\" `id`\n\nlast\n"
            for _ in range(2):
                self.assertEqual(self.run_setup(d,dict(type="dir",path="a/b",mode="750"),dict(type="file",path="a/b/f",text=text,mode="600"),dict(type="link",path="a/l",target="a/b/f")),{"ok":True})
            at = Path(d)/"study-lab"
            self.assertEqual((at/"a/b/f").read_text(),text)
            self.assertEqual(((at/"a/b").stat().st_mode & 0o777,(at/"a/b/f").stat().st_mode & 0o777),(0o750,0o600))
            self.assertEqual(self.run_setup(d,dict(type="remove",path="a")),{"ok":True})
            self.assertFalse((at/"a").exists())

    def test_never_leaves_the_practice_folders(self):
        for bad in (dict(type="file",path="/etc/cron.d/x",text="x"),dict(type="file",path="/srv/../etc/x",text="x"),dict(type="dir",path="/srv"),dict(type="link",path="x",target="/etc"),
                    dict(type="remove",path="/"),dict(type="remove",path="/home/me"),dict(type="run",cmd="id"),dict(type="service",name="sshd",state="stopped"),
                    dict(type="service",name="ssh.service",state="disabled"),dict(type="user",name="root;id",state="present"),dict(type="package",name="-x"),dict(type="package",name="openssh-server-"),dict(type="service",name="poweroff.target",state="started"),dict(type="service",name="srv.mount",state="stopped"),dict(type="file",path="a",text="x",cmd="id")):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                lab(setup=[bad])
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory(dir=Path.home()) as private:
            (Path(d)/"study-lab").mkdir()
            (Path(d)/"study-lab/out").symlink_to(private)
            step = dict(type="file",path="out/f",text="x")
            got = self.run_setup(d,step)
            self.assertEqual((got["ok"],got["step"]["path"]),(False,"out/f"))
            self.assertEqual(os.listdir(private),[])


    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_what_was_already_there_is_not_touched(self):
        with tempfile.TemporaryDirectory() as home, tempfile.TemporaryDirectory(dir="/tmp") as d:
            at = Path(d)
            (at/"mine").mkdir()
            (at/"mine/data").write_text("precious")
            os.symlink(at/"mine",at/"link")
            for step in (dict(type="remove",path=f"{d}/mine"),dict(type="file",path=f"{d}/mine/data",text="x"),dict(type="dir",path=f"{d}/mine",mode="700"),dict(type="owner",path=f"{d}/mine",owner="root"),
                         dict(type="link",path=f"{d}/mine",target="/tmp/x"),dict(type="remove",path=f"{d}/link/data")):
                with self.subTest(step=step):
                    got = self.run_setup(home,step)
                    self.assertEqual((got["ok"],got["taken"],got["step"]),(False,True,step))
            self.assertEqual((at/"mine/data").read_text(),"precious")
            self.assertEqual(self.run_setup(home,dict(type="dir",path=f"{d}/mine")),{"ok":True},"an existing folder serves as it is")
            # What a preparation makes, or found free, belongs to the exercise from then on.
            again = (dict(type="remove",path=f"{d}/shop"),dict(type="remove",path=f"{d}/answer"),dict(type="file",path=f"{d}/shop/v1/index",text="1"),dict(type="file",path=f"{d}/mine/new",text="n"))
            self.assertEqual(self.run_setup(home,*again),{"ok":True})
            (at/"shop/v1/extra").touch()
            (at/"answer").mkdir()
            self.assertEqual(self.run_setup(home,*again),{"ok":True})
            self.assertEqual(sorted(str(p.relative_to(at)) for p in at.rglob("*")),["link","mine","mine/data","mine/new","shop","shop/v1","shop/v1/index"])


class NewChecks(unittest.TestCase):
    def state(self,folder,**check):
        row = lab(checks=[dict(dict(id="c",label="l"),**check)])
        out = subprocess.run(["bash","-s"],input=labs.script(row),env=dict(os.environ,STUDY_LAB_DIR=str(folder)),capture_output=True,text=True,timeout=60)
        self.assertEqual(out.stderr,"")
        return labs.grade(row,out.stdout)["steps"][0]["state"]

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_on_this_machine(self):
        import grp
        import pwd
        me = pwd.getpwuid(os.getuid())
        group = grp.getgrgid(me.pw_gid).gr_name
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"f").touch()
            os.chown(Path(d)/"f",-1,me.pw_gid)
            for want,check in (
                ("pass",dict(type="owner",path="f",owner=me.pw_name,group=group)),("fail",dict(type="owner",path="f",owner="nobody")),("fail",dict(type="owner",path="gone",owner="root")),
                ("pass",dict(type="user",name=me.pw_name,uid=me.pw_uid,member=group)),("fail",dict(type="user",name=me.pw_name,uid=me.pw_uid+1)),("fail",dict(type="user",name="nobody-here")),
                ("fail",dict(type="user",name=me.pw_name,shell="/bin/none")),("pass",dict(type="group",name=group,gid=me.pw_gid)),("fail",dict(type="group",name="no-such-group")),
                ("pass",dict(type="hostname",value=os.uname().nodename)),("fail",dict(type="hostname",value="other-name")),
                ("pass",dict(type="sysctl",name="kernel.ostype",value="Linux")),("fail",dict(type="sysctl",name="kernel.ostype",value="BSD")),("unverified",dict(type="sysctl",name="kernel.nothing-here",value="1")),
                ("pass",dict(type="mount",path="/proc",fstype="proc")),("fail",dict(type="mount",path="/proc",fstype="xfs")),("fail",dict(type="mount",path="/nowhere")),
                ("fail",dict(type="swap",min_mb=1_000_000)),("fail",dict(type="package",name="no-such-package")),
            ):
                with self.subTest(check=check):
                    self.assertEqual(self.state(d,**check),want)

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_administration_tools(self):
        """Stand-ins with the output of the real tools: this machine may have none of them."""
        tools = dict(getenforce="echo ${SE:-Enforcing}",crontab='echo "# 0 1 * * * old"; echo "30 2 * * * /srv/backup.sh"',lvs='echo "  512.00"',systemctl='[ "$1" = get-default ] && echo multi-user.target',
            **{"firewall-cmd":'case "$*" in --state) ;; *permanent*) echo ${BOOT:-yes};; *) echo yes;; esac'})
        with tempfile.TemporaryDirectory() as d:
            for name,body in tools.items():
                (Path(d)/name).write_text("#!/bin/sh\n"+body+"\n")
                (Path(d)/name).chmod(0o755)
            with patch.dict(os.environ,PATH=d+":"+os.environ["PATH"]):
                for want,check in (("pass",dict(type="selinux",state="Enforcing")),("fail",dict(type="selinux",state="Permissive")),
                                   ("pass",dict(type="cron",user="root",text="/srv/backup.sh")),("fail",dict(type="cron",user="root",text="old")),
                                   ("pass",dict(type="volume",group="vg",name="data",min_mb=500,max_mb=520)),("fail",dict(type="volume",group="vg",name="data",min_mb=600)),
                                   ("pass",dict(type="target",name="multi-user.target")),("fail",dict(type="target",name="graphical.target")),("pass",dict(type="firewall",value="8080/tcp"))):
                    with self.subTest(check=check):
                        self.assertEqual(self.state(d,**check),want)
                with patch.dict(os.environ,BOOT="no"):
                    self.assertEqual(self.state(d,type="firewall",value="http"),"fail","open now but lost after a reboot")


class Containers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.folder = self.base/".machines"
        self.host = dict(id="srv",name="Server",host="192.0.2.10",port=22,user="study",hostkey="ssh-ed25519 "+"A"*68,source="added",caps=["files"],os="",hostname="",reset=False,seen=1,software=[])
        machines._write(machines._folder(self.folder)/"machines.json",json.dumps([self.host]))

    def _bin(self,scripts):
        d = self.base/("bin-"+str(len(list(self.base.glob("bin-*")))))
        d.mkdir()
        for name,body in scripts.items():
            p = d/name
            p.write_text("#!/bin/bash\n"+body+"\n")
            p.chmod(0o755)
        for tool in ("timeout","awk","sed","head"):
            (d/tool).symlink_to(shutil.which(tool))
        return str(d)

    @GUEST
    def test_podman_skips_sudo_when_ssh_user_is_root(self):
        base_scripts = {
            "podman":"echo 'box|running|demo'",
            "sudo":'[ "$1" = -n ] && shift; exec "$@"',
        }
        path_root = self._bin(dict(base_scripts,id="echo 0"))
        done_root = subprocess.run([shutil.which("bash")],input=machines.INSIDE,capture_output=True,text=True,env={"PATH":path_root},timeout=20)
        self.assertEqual((done_root.stdout,done_root.stderr),("@@I|podman|box|running|user|demo\n@@I end\n",""))
        def run_ssh(argv,input="",**more):
            out = done_root.stdout if "@@I end" in input else "@@M bash\n@@M user root\n@@M home /root\n@@M hostname box\n@@M os Linux\n@@M cap files\n@@M end\n"
            return subprocess.CompletedProcess(argv,0,out,"")
        added = machines.add_inside(self.folder,"srv","podman","box",run_ssh)
        self.assertEqual((added["inside"]["kind"],added["inside"]["sudo"]),("podman",False))
        path_user = self._bin(dict(base_scripts,id="echo 1000"))
        done_user = subprocess.run([shutil.which("bash")],input=machines.INSIDE,capture_output=True,text=True,env={"PATH":path_user},timeout=20)
        self.assertEqual(done_user.stdout.splitlines(),["@@I|podman|box|running|user|demo","@@I|podman|box|running|root|demo","@@I end"])

    @GUEST
    def test_incus_and_lxc_parse_multiline_csv(self):
        csv_body = 'printf \'%s\\n\' \'web,RUNNING,CONTAINER,"10.0.0.1 (eth0)\' \'172.17.0.1"\' \'db,STOPPED,CONTAINER,\''
        csv_body += " 'guest,RUNNING,VIRTUAL-MACHINE,192.0.2.3'"
        path = self._bin(dict(incus=csv_body,lxc=csv_body,id="echo 0"))
        done = subprocess.run([shutil.which("bash")],input=machines.INSIDE,capture_output=True,text=True,env={"PATH":path},timeout=20)
        self.assertEqual(done.stderr,"")
        rows = machines.look_inside(self.folder,"srv",lambda argv,**k:subprocess.CompletedProcess(argv,0,done.stdout,""))
        self.assertEqual([x["host"] for x in rows if x["kind"]=="vm"],["192.0.2.3"])
        for kind in ("incus","lxc"):
            self.assertEqual([(x["name"],x["on"],x["about"]) for x in rows if x["kind"]==kind],[("web",True,"10.0.0.1"),("db",False,"")])

    @GUEST
    def test_container_root_preserves_default_user_home(self):
        for bad in ("relative","/tmp/a\nb"):
            with self.subTest(home=bad),self.assertRaisesRegex(machines.MachineError,"^host$"):
                machines.within(dict(kind="docker",name="web",sudo=False),root=True,home=bad)
        for kind in ("docker","podman"):
            with self.subTest(kind=kind):
                student_home = self.base/f"home-{kind}"
                student_home.mkdir()
                orders = []
                def run_ssh(argv,input="",**more):
                    cmd = argv[-1]
                    orders.append(cmd)
                    if "@@I end" in input:
                        out = f"@@I|{kind}|web|running|user|demo\n@@I end\n"
                    elif "@@M end" in input:
                        out = f"@@M bash\n@@M user student\n@@M home {student_home}\n@@M hostname web\n@@M os Linux\n@@M cap files\n@@M cap root\n@@M end\n"
                    elif 'echo "@@M bash"' in input:
                        out = "@@M bash\n"
                    else:
                        env = dict(PATH="/usr/bin:/bin",HOME=str(student_home))
                        if "-u 0" in cmd:
                            env["HOME"] = "/root"
                        m_home = cmd.split("-e HOME=",1)[1].split(" ",1)[0] if "-e HOME=" in cmd else ""
                        if m_home:
                            env["HOME"] = m_home
                        return subprocess.run(["bash","-s"],input=input,env=env,**more)
                    return subprocess.CompletedProcess(argv,0,out,"")
                m = machines.add_inside(self.folder,"srv",kind,"web",run_ssh)
                self.assertEqual((m["inside_user"],m["inside_home"]),("student",str(student_home)))
                self.assertEqual(machines.within(m["inside"],root=True,home=str(student_home)),f"{kind} exec -i -e HOME={student_home} -u 0 web bash -s")
                row = lab(setup=[dict(type="file",path="sample",text="ok\n",mode="644")],
                          checks=[dict(id="a",type="contains",path="sample",text="ok",label="sample")])
                cfg = dict(mode="machine",machine=m["id"],caps=["files","root"],configured=True)
                remote = lambda text,timeout,root: machines.remote(self.folder,m,text,timeout,root,run=run_ssh)
                self.assertEqual(labs.prepare(row,cfg,remote),{"ok":True})
                self.assertEqual(orders[-1],f"{kind} exec -i -e HOME={student_home} -u 0 web bash -s")
                self.assertEqual(labs.execute(row,dict(cfg,caps=["files"]),remote=remote)["result"],"passed")
                self.assertEqual(orders[-1],f"{kind} exec -i web bash -s")
                self.assertEqual((student_home/"study-lab/sample").read_text(),"ok\n")


if __name__=="__main__":
    unittest.main()
