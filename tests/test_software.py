"""The catalogue of systems and software, the disc with the answers and the terminal."""
from pathlib import Path
import base64
import contextlib
import io
import json
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import lab
import machines
import seed
import software

KEY = "ssh-ed25519 "+"A"*68+" study-lab"


def inner(script):
    return base64.b64decode(re.search(r"echo (\S+) \| base64",script)[1]).decode()


def files(raw):
    """Reads the root of an ISO 9660 image the way a system does."""
    volume = raw[16*2048:17*2048]
    assert volume[:6]==b"\1CD001" and raw[17*2048:17*2048+6]==b"\xffCD001"
    assert struct.unpack("<I",volume[80:84])[0]*2048==len(raw)
    sector,size = struct.unpack("<I",volume[158:162])[0],struct.unpack("<I",volume[166:170])[0]
    folder,at,out = raw[sector*2048:sector*2048+size],0,{}
    while folder[at]:
        row = folder[at:at+folder[at]]
        start,length,flags,name = struct.unpack("<I",row[2:6])[0],struct.unpack("<I",row[10:14])[0],row[25],row[33:33+row[32]]
        assert struct.unpack(">I",row[6:10])[0]==start
        if not flags&2:
            out[name.decode().split(";")[0].rstrip(".").lower()] = raw[start*2048:start*2048+length]
        at += folder[at]
    return volume[40:72].decode().strip(),out


class Discs(unittest.TestCase):
    def test_a_system_finds_its_answers(self):
        label,found = files(seed.cloud(KEY))
        self.assertEqual((label,sorted(found)),("CIDATA",["meta-data","user-data"]))
        head,body = found["user-data"].decode().split("\n",1)
        user, = json.loads(body)["users"]
        self.assertEqual((head,user["name"],user["ssh_authorized_keys"],user["lock_passwd"]),("#cloud-config","study",[KEY],True))
        label,found = files(seed.kickstart(KEY))
        text = found["ks.cfg"].decode()
        self.assertEqual(label,"OEMDRV")
        # Only the first disk is erased, nobody has a password and it switches itself off.
        for want in (f'sshkey --username=study "{KEY}"',"ignoredisk --only-use=sda","rootpw --lock","\npoweroff\n","\n%packages","\n%end"):
            self.assertIn(want,text)
        self.assertNotIn("%%",text)
        with self.assertRaises(ValueError):
            seed.iso("X",{f"file-{n}.txt":b"" for n in range(60)})


class Catalogue(unittest.TestCase):
    def test_every_system_and_program_is_complete(self):
        for ident,x in software.SYSTEMS.items():
            with self.subTest(ident):
                self.assertRegex(x["image"],r"^https://\S+\.(qcow2|img)$")
                self.assertRegex(x["box"]+" "+x["libvirt"],r"^[\w-]+/[\w.-]+ [\w-]+/[\w.-]+$")
        what = software.order({"software":[x for x in software.SOFTWARE if x!="apache"],"packages":"htop, jq","image":"nginx:latest","port":80,"own":"echo 'hi'\r\nexit 0\r\n"})
        rows = software.steps(what,"study",{k:"secret" for k in software.SOFTWARE})
        self.assertEqual(len(rows),len(software.SOFTWARE)-1+3)
        for ident,name,script in rows:
            with self.subTest(ident):
                for text in (script,inner(script)):
                    done = subprocess.run(["bash","-n"],input=text,text=True,capture_output=True)
                    self.assertEqual((done.returncode,done.stderr),(0,""))
                self.assertNotIn("{id}",inner(script))
        for ident,x in software.SOFTWARE.items():
            self.assertIn(x["group"],software.GROUPS)
            re.compile(x["words"])

    def test_what_is_needed_comes_first_and_what_is_not_valid_is_refused(self):
        self.assertEqual(software.order({"software":["grafana"]})["software"],["docker","grafana"])
        self.assertEqual(software.order({"image":"ghcr.io/a/b:1"})["software"],["docker"])
        self.assertEqual(software.memory(software.order({"software":["gitlab"]})),8192)
        for bad in ({"software":["nope"]},{"software":"docker"},{"packages":"a;b"},{"packages":["-y"]},{"packages":"$(id)"},{"image":"x y"},{"image":"-v"},{"image":"nginx","port":70000},{"image":"nginx","port":True},{"own":"a\0b"},{"own":"x"*30000},{"own":["x"]}):
            with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError,"software"):
                software.order(bad)

    def test_two_for_the_same_port(self):
        with self.assertRaisesRegex(machines.MachineError,"rival"):
            software.order({"software":["nginx","apache"]})
        script = inner(software.steps(software.order({"software":["apache"]}),"study",{})[0][2])
        self.assertLess(script.index("port_free 80 apache2 httpd"),script.index("pkg apache2"))

    def test_the_published_sum_is_found(self):
        one,two = "a"*64,"b"*128
        self.assertEqual(software.checksum(f"{'c'*64}  other.img\n{one} *my.img\n","my.img"),("sha256",one))
        self.assertEqual(software.checksum(f"SHA512 (my.img) = {two}\n","my.img"),("sha512",two))
        for bad in ("",f"{one}  my.img.old\n","my.img"):
            with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError,"image"):
                software.checksum(bad,"my.img")

    def test_a_course_suggests_what_it_talks_about(self):
        text = "Docker images. docker run, docker ps, docker build and docker logs. "*4+"Git once."
        self.assertEqual(software.suggest({"title":"x","units":[{"text":text}]}),["docker"])
        self.assertEqual(software.suggest({"text":"nginx "*9+"apache "*8,"read":print}),["nginx"])
        self.assertEqual(software.suggest({"title":"History of Rome"}),[])

    def test_aws_moto_and_zfs_say_what_they_do(self):
        aws = inner(software.steps(software.order({"software": ["aws"]}), "study", {})[-1][2])
        self.assertIn("endpoint_url = http://127.0.0.1:5000", aws)
        self.assertIn("motoserver/moto:latest", aws)
        # Some versions of mv say yes and move nothing: what matters is that the file left.
        for name in ("config", "credentials"):
            self.assertIn(f'"$home/.aws/{name}" && [ ! -e "$t/{name}" ]; then', aws)
        self.assertIn("MOTO_IAM_LOAD_MANAGED_POLICIES=true", aws)
        self.assertIn("aws_access_key_id = testing", aws)
        self.assertIn("left untouched", aws)
        self.assertIn("127.0.0.1:5000:5000", aws)
        self.assertNotIn("AKIA", aws)
        self.assertIn("/opt/rust/cargo", software.SOFTWARE["rust"]["script"])
        self.assertIn("rm -f /usr/local/bin/rustc", software.SOFTWARE["rust"]["script"])
        self.assertNotIn(".cargo/bin", software.SOFTWARE["rust"]["script"])
        self.assertIn('-L "$home/.aws"', aws)
        zfs = inner(software.steps(software.order({"software": ["zfs"]}), "study", {})[-1][2])
        self.assertIn("Debian and Ubuntu", zfs)
        self.assertIn("mysql", software.SOFTWARE["mariadb"]["words"])
        for ident in ("azure", "gcloud", "loki", "alertmanager", "node_exporter", "uptime-kuma", "minio", "clickhouse", "kafka", "opensearch", "mdadm", "iscsi", "git", "rust", "dotnet", "php"):
            self.assertIn(ident, software.SOFTWARE)

    def test_installers_that_need_nobody(self):
        for name,alone in (("rhel-10.2-x86_64-dvd.iso",True),("Rocky-9.5-x86_64-dvd.iso",True),("rhel-10.2-x86_64-boot.iso",False),("Win11_dvd.iso",False),("debian-13-amd64-DVD-1.iso",False)):
            self.assertEqual(bool(software.UNATTENDED.fullmatch(name)),alone,name)


DOCKER = '''#!/bin/bash
echo "$*" >> "$STATE/log"
case "$*" in
  "container inspect -f {{index"*) cat "$STATE/label";;
  "container inspect -f {{.RestartCount}}"*) cat "$STATE/falls" 2>/dev/null || echo 0;;
  "container inspect -f {{.State.Restarting}}"*) echo false;;
  "container inspect"*) [ -e "$STATE/label" ];;
  "image inspect"*) cat "$STATE/ports" 2>/dev/null;;
  logs*) echo "bad setting";;
esac
'''


class Containers(unittest.TestCase):
    def run_app(self,command,**state):
        with tempfile.TemporaryDirectory() as d:
            for name,text in {"docker":DOCKER,"curl":'#!/bin/bash\n[ "$(cat "$STATE/tries" 2>/dev/null)" = xx ] || { printf x >> "$STATE/tries"; exit $(cat "$STATE/code" 2>/dev/null || echo 7); }\n',"sleep":"#!/bin/bash\n"}.items():
                (Path(d)/name).write_text(text)
                (Path(d)/name).chmod(0o755)
            for name,text in state.items():
                (Path(d)/name).write_text(text)
            script = software.HEAD%dict(user="study",password="x")+command+"\n"
            done = subprocess.run(["bash","-c",script],env=dict(PATH=d+":/usr/bin:/bin",STATE=d),capture_output=True,text=True,timeout=30)
            tries = Path(d)/"tries"
            return done.returncode,done.stdout,(Path(d)/"log").read_text(),tries.read_text() if tries.exists() else ""

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_it_waits_until_the_application_answers(self):
        code,_,log,tries = self.run_app("app gitea 3000 -p 2222:22 gitea/gitea:latest")
        self.assertEqual((code,tries),(0,"xx"))
        self.assertIn("run -d --name gitea --label study-lab=1 --restart unless-stopped -p 3000:3000 -p 2222:22 gitea/gitea:latest",log)
        for ports,want in (("80/tcp ","-p 8090:80 a/b"),("80/tcp 443/tcp ","-p 8090:8090 a/b"),("53/udp ","-p 8090:8090 a/b"),("","-p 8090:8090 a/b"),("8090/tcp ","-p 8090:8090 a/b")):
            with self.subTest(ports=ports):
                code,_,log,_ = self.run_app("any whoami 8090 a/b",ports=ports)
                self.assertEqual((code,want in log,log.count(" -p ")),(0,True,1),"the port is published once: "+log)
        code,_,log,tries = self.run_app("app busybox 0 busybox")
        self.assertEqual((code,tries," -p " in log),(0,"",False))

        # An empty answer has to go on, as Docker gives it too while the application starts.
        code,_,_,tries = self.run_app("app mongodb 27017 mongo:8",code="52",tries="xxx")
        self.assertEqual((code,tries),(0,"x"*13))

    def test_a_container_of_the_learner_is_not_replaced(self):
        code,out,log,_ = self.run_app("app gitea 3000 gitea/gitea",label="<no value>\n")
        self.assertEqual((code,"rm " in log,"run " in log),(1,False,False))
        self.assertIn("already a container called gitea",out)
        code,_,log,_ = self.run_app("app gitea 3000 gitea/gitea",label="1\n")
        self.assertEqual((code,"rm -f gitea" in log),(0,True))

    def test_one_that_keeps_falling_is_a_failure(self):
        code,out,log,_ = self.run_app("app gitea 3000 gitea/gitea",falls="6\n")
        self.assertEqual((code,"bad setting" in out,"rm -f gitea" in log),(1,True,True))


class Terminal(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        change = patch.object(lab,"FOLDER",Path(temp.name)/".machines")
        change.start()
        self.addCleanup(change.stop)

    def run_lab(self,*args):
        out = io.StringIO()
        with patch.object(sys,"argv",["study",*args]), contextlib.redirect_stdout(out):
            try:
                lab.main()
            except SystemExit as e:
                out.write(str(e.code))
        return out.getvalue()

    def test_what_is_looked_for_first_is_in_every_way_to_write_it(self):
        # software._traces reads optional groups, optional letters and any letter. Anything else would need it to learn more.
        for sid,x in software.SOFTWARE.items():
            self.assertNotRegex(x["words"],r"[\[\]*{}^$]|\\[sdSDW]|(?<!\\)\+|\((?![^)|]*\)\?)",sid)
            for way,hint in zip(x["words"].split("|"),software._HINTS[sid],strict=True):
                bare = re.sub(r"\([^)]*\)\?|(?<!\\).\?","",way).replace("\\","")
                self.assertTrue(len(hint)>1 and hint in bare,(sid,way,hint))

    def test_a_long_course_says_the_same_as_a_short_one(self):
        ways = dict(node="Node.js",postgresql="PostgreSQL",kubernetes="k8s",docker="Docker Compose",cpp="C++")
        for sid,word in ((k,w) for k,w in ways.items() if k in software.SOFTWARE):
            course = dict(title="Un curso",chunks=[dict(id=str(n),title="Tema",text=f"Aquí se usa {word} a diario.") for n in range(12)])
            short = software.suggest(course)
            self.assertIn(sid,short,word)
            course["chunks"] += [dict(id=f"x{n}",title="Tema",text="Nada que ver.") for n in range(300)]
            self.assertEqual(software.suggest(course),short,word)

    def test_lists(self):
        self.assertIn("debian-13",self.run_lab("systems"))
        self.assertIn("gitlab",self.run_lab("software"))
        self.assertEqual(self.run_lab("list"),"")
        self.assertIn("There is no machine with that name",self.run_lab("install","nope","--software","docker"))
        self.assertIn("Connect your Proxmox first",self.run_lab("create","lab1"))
        self.assertIn("Which one?",self.run_lab("start"))

    def test_the_list_for_this_computer(self):
        first, = json.loads(self.run_lab("plan"))
        self.assertEqual((first["name"],first["place"],first["box"]),("lab1",21,"bento/almalinux-10"))
        self.assertIn("vagrant up web",self.run_lab("create","web","--on","vagrant","--system","debian-13","--software","docker,nginx","--packages","jq"))
        row, = json.loads(self.run_lab("plan"))
        self.assertEqual((row["name"],row["place"],row["box"],row["libvirt"]),("web",24,"bento/debian-13","debian/trixie64"))
        self.assertIn("waiting for",self.run_lab("list"))
        # Its software is installed when Vagrant has connected it. One without a list has nothing to install.
        machines._write(machines._folder(lab.FOLDER)/"machines.json",json.dumps([dict(id=n,name=n,host=f"192.168.56.{k}",port=22,user="study",hostkey="ssh-ed25519 "+n,source="vagrant",caps=[],seen=1) for n,k in (("lab1",21),("web",24))]))
        self.assertEqual([(x["name"],x["place"]) for x in json.loads(self.run_lab("plan"))],[("lab1",21),("web",24)],"one that exists stays in the list")
        asked = []
        with patch.object(lab,"ident",lambda name:name), patch.object(lab.proxmox,"act",lambda folder,body:asked.append(body)), patch.object(lab,"follow",lambda:None), patch.object(lab,"show",lambda name:None):
            self.run_lab("install","lab1","--planned")
            self.assertEqual(asked,[])
            self.run_lab("install","web","--planned")
            self.run_lab("install","web","--planned")
        self.assertEqual(len(asked),1,"it is installed once, not every time it is switched on")
        self.assertEqual((asked[0]["software"],asked[0]["packages"]),(["docker","nginx"],["jq"]))
        for args,text in ((("Bad name",),"Check the name"),(("b","--system","nope"),"Check the name"),(("b","--software","nope"),"Check the names")):
            self.assertIn(text,self.run_lab("create",*args,"--on","vagrant"))
        for name in ("a","b"):
            self.run_lab("create",name,"--on","vagrant")
        self.assertIn("too many",self.run_lab("create","c","--on","vagrant"))
        software.forget(lab.FOLDER,"a")
        self.assertEqual([x["name"] for x in json.loads(self.run_lab("plan"))],["lab1","web","b"])

    @unittest.skipUnless((ROOT/"study").is_file(),"needs the launcher")
    def test_the_launcher(self):
        with tempfile.TemporaryDirectory() as d:
            shutil.copy(ROOT/"study",Path(d)/"study")
            (Path(d)/"docker").write_text('#!/bin/sh\npwd; for a; do echo "[$a]"; done\n')
            (Path(d)/"docker").chmod(0o755)
            done = subprocess.run(["sh",str(Path(d)/"study"),"create","a b"],cwd="/",env={"PATH":d+":/usr/bin:/bin"},stdin=subprocess.DEVNULL,capture_output=True,text=True)
            where,*orders = done.stdout.split("\n")[:-1]
            self.assertEqual([Path(where).resolve(),*orders],[Path(d).resolve(),"[compose]","[exec]","[-T]","[study]","[python]","[core/lab.py]","[create]","[a b]"],done.stderr)


if __name__=="__main__":
    unittest.main()
