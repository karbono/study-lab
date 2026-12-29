"""VMs made from the web or the terminal, against a Proxmox API that only exists in this test."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64
import hashlib
import json
import os
import re
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, unquote

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import io
import machines
import proxmox
import software

SECRET = "12345678-1234-1234-1234-123456789abc"
HOSTKEY = "ssh-ed25519 "+"A"*68


class Fake(ThreadingHTTPServer):
    daemon_threads = True

    def __init__(self,base):
        super().__init__(("127.0.0.1",0),Handler)
        cert,key = str(base/"cert.pem"),str(base/"key.pem")
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1","-nodes","-keyout",key,"-out",cert,"-days","2","-subj","/CN=pve"],check=True,capture_output=True)
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert,key)
        self.socket = context.wrap_socket(self.socket,server_side=True)
        digest = hashlib.sha256(ssl.PEM_cert_to_DER_cert(Path(cert).read_text())).hexdigest().upper()
        self.fingerprint = ":".join(digest[i:i+2] for i in range(0,64,2))
        self.vms = {100:{"description":"somebody else's","state":"running"}}
        self.files = {"own:iso/rhel-10.2-x86_64-dvd.iso":b"","own:iso/windows.iso":b""}
        self.log,self.auth,self.works,self.full,self.busy,self.next,self.admin = [],[],True,False,0,101,None

    def handle_error(self,request,client):
        pass  # the client hangs up when the certificate is another one

    def line(self,**more):
        return base64.b64encode(json.dumps(dict(dict(host="127.0.0.1",port=self.server_port,node="pve",pool="study-lab",token="study-lab@pve!app",secret=SECRET,fingerprint=self.fingerprint,storage="fast",files="own",bridge="vmbr0",vlan=5,cpu=3),**more)).encode()).decode()


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data=None,status=200):
        body = json.dumps({"data":data}).encode()
        self.send_response(status)
        self.send_header("Content-Length",str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def handle_any(self):
        s = self.server
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        upload = "multipart" in self.headers.get("Content-Type","")
        body = {} if upload else {k:v[0] for k,v in parse_qs(raw.decode()).items()}
        path = self.path.removeprefix("/api2/json")
        s.auth.append(self.headers.get("Authorization"))
        if s.admin and (answer := s.admin(self.command,path,body,self.headers)) is not None:
            return self.reply(*answer)
        if not re.fullmatch(r"PVEAPIToken=study-lab@pve!(app|web-[0-9a-f]{16})="+SECRET,self.headers.get("Authorization") or ""):
            return self.reply(status=401)
        if self.command!="GET":
            s.log.append((self.command,path,body))
        if s.busy and s.vms.get(101) and (path=="/nodes/pve/qemu" or "/tasks/" in path):
            s.busy -= 1
            return self.reply(status=596)
        if path=="/cluster/nextid":
            return self.reply(str(s.next))
        if path in ("/nodes/pve/storage/own/status","/nodes/pve/storage/study-lab-pve/status"):
            return self.reply({"content":"iso,import"})
        if path.startswith("/nodes/pve/storage?"):
            return self.reply([{"storage":"own"}])
        if path.startswith("/nodes/pve/storage/own/content?content="):
            return self.reply([dict(volid=k,size=len(v)) for k,v in s.files.items() if k.startswith(f"own:{path.split('=')[1]}/")])
        if path=="/nodes/pve/storage/own/upload":
            edge = b"--"+self.headers["Content-Type"].split("boundary=")[1].encode()
            parts = {re.search(rb'name="([^"]+)"',x)[1].decode():x for x in raw.split(edge) if b"name=" in x}
            data = parts["filename"].split(b"\r\n\r\n",1)[1][:-2]
            text = lambda k: parts[k].split(b"\r\n\r\n",1)[1].strip().decode()
            if "checksum" in parts and hashlib.new(text("checksum-algorithm"),data).hexdigest()!=text("checksum"):
                return self.reply("UPID:bad")
            s.files[f'own:{text("content")}/'+re.search(rb'filename="([^"]+)"',parts["filename"])[1].decode()] = data
            return self.reply("UPID:pve:1")
        if path=="/nodes/pve/qemu" and self.command=="POST":
            if not s.works:
                return self.reply("UPID:bad")
            s.vms[int(body["vmid"])] = dict(body,state="stopped",boots=0)
            return self.reply("UPID:pve:1")
        if path=="/nodes/pve/qemu":
            return self.reply([dict(vmid=k,status=v["state"]) for k,v in s.vms.items()])
        if "/tasks/" in path:
            return self.reply(dict(status="stopped",exitstatus="no room left" if "bad" in path else "OK"))
        vmid,_,what = path.removeprefix("/nodes/pve/qemu/").partition("/")
        vm = s.vms.get(int(vmid))
        if not vm:
            return self.reply(status=500)
        if self.command=="DELETE" and what.startswith("snapshot/"):
            vm["all"].remove(what.split("/")[1])
        elif self.command=="DELETE":
            del s.vms[int(vmid)]
        elif what=="config":
            if self.command=="GET":
                return self.reply(vm)
            vm.update(body)
            vm.pop(body.get("delete",""),None)
        elif what=="resize":
            vm["size"] = body["size"]
        elif what=="snapshot" and self.command=="GET":
            return self.reply([{"name":"current"}]+[{"name":x} for x in vm.get("all",[])])
        elif what=="agent/network-get-interfaces":
            return self.reply({"result":[{"name":"lo","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"127.0.0.1"}]},{"name":"eth0","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"192.0.2.7"}]}]})
        elif what=="status/start":
            # An installer switches the VM off when it ends.
            vm["state"],vm["boots"] = "stopped" if "ide0" in vm and "ide2" in vm else "running",vm.get("boots",0)+1
        elif what in ("status/stop","status/shutdown"):
            vm["state"] = "stopped"
        elif what=="snapshot":
            if s.full:
                return self.reply("UPID:bad")
            vm["snapshot"] = body["snapname"]
            vm["all"] = [*vm.get("all",[]),body["snapname"]]
        elif not what.endswith("/rollback") or vm.get("snapshot")!=what.split("/")[1]:
            return self.reply(status=501)
        self.reply("UPID:pve:1")

    do_GET = do_POST = do_PUT = do_DELETE = handle_any


@unittest.skipUnless(shutil.which("openssl"),"needs openssl")
class Machines(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/".machines"
        self.pve = Fake(Path(temp.name))
        threading.Thread(target=self.pve.serve_forever,daemon=True).start()
        self.addCleanup(self.pve.server_close)
        self.addCleanup(self.pve.shutdown)
        found = dict(hostname="lab",os="AlmaLinux 10",caps=["files","root","systemd"],reset=True,seen=5)
        for p in (patch.object(proxmox,"PAUSE",0),patch.object(machines,"scan",lambda *a:{"hostkey":HOSTKEY}),patch.object(machines,"detect",lambda *a,**k:dict(found)),
                  patch.object(machines,"remote",self.remote),patch.object(proxmox.urllib.request,"urlopen",self.download)):
            p.start()
            self.addCleanup(p.stop)
        proxmox.job.clear()
        self.ran,self.broken,self.image = [],"",b"an image"

    def remote(self,folder,m,script,*a,**k):
        inner = "".join(base64.b64decode(x).decode() for x in re.findall(r"echo (\S+) \| base64",script))
        self.ran.append(inner or script)
        if self.broken and self.broken in script+inner:
            return "@@M failed\nno such package\n"
        return "@@M tools\n@@M done\n"

    def download(self,url,timeout=0):
        self.asked = [*getattr(self,"asked",[]),url]
        names = [x["image"].rsplit("/",1)[1] for x in software.SYSTEMS.values()]
        body = self.image if url.endswith((".qcow2",".img")) else "".join(f'{hashlib.sha256(b"an image").hexdigest()}  {n}\n' for n in names).encode()
        answer = io.BytesIO(body)
        answer.headers = {"Content-Length":str(len(body))}
        return answer

    def act(self,**body):
        answer = proxmox.act(self.folder,body)
        for _ in range(500):
            if proxmox.job.get("state")!="running":
                break
            time.sleep(0.01)
        return answer

    def test_from_the_pasted_line_to_a_clean_machine_and_back(self):
        self.act(action="connect",line=self.pve.line()+"\n")
        self.assertEqual((self.folder/"proxmox.json").stat().st_mode&0o777,0o600)
        self.act(action="create",name="My lab",system="almalinux-9",memory=2048,cores=2,disk=32)
        self.assertEqual(proxmox.job["error"],"")
        vm = self.pve.vms[101]
        self.assertEqual((vm["memory"],vm["cores"],vm["scsi1"],vm["state"],vm["name"],vm["snapshot"],vm["size"],vm["net0"]),("2048","2","fast:5,backup=0,serial=RHCSALAB","running","my-lab","clean","32G","virtio,bridge=vmbr0,tag=5"))
        self.assertIn("import-from=own:import/study-lab-almalinux-9.qcow2",vm["scsi0"])
        # The answer disc was there for the first start only, and it holds the key of the app.
        disc, = (v for k,v in self.pve.files.items() if "study-lab-cloud" in k)
        self.assertIn(machines.public_key(self.folder).encode(),disc)
        self.assertNotIn("ide2",vm)
        # The clean state was taken with the VM switched off.
        order = [p.split("101/")[-1] for _,p,_ in self.pve.log]
        self.assertEqual(order[-4:],["status/shutdown","config","snapshot","status/start"])
        m, = machines.rows(self.folder)
        self.assertEqual((m["name"],m["host"],m["user"],m["source"],m["vm"]),("My lab","192.0.2.7","study","proxmox",101))
        shown = proxmox.status(self.folder)
        self.assertEqual(shown["vms"],[dict(id=101,name="My lab",ready=True,machine=m["id"],manual=False,console=shown["vms"][0]["console"],state="running")])
        self.assertNotIn(SECRET,json.dumps(shown))
        self.act(action="reset",vm=101,confirm=101)
        self.assertEqual([p.split("101/")[-1] for _,p,_ in self.pve.log[-3:]],["status/stop","snapshot/clean/rollback","status/start"])
        self.act(action="stop",vm=101)
        self.assertEqual(self.pve.vms[101]["state"],"stopped")
        self.act(action="start",vm=101)
        with self.assertRaisesRegex(machines.MachineError,"full"):
            self.act(action="disconnect")
        self.act(action="delete",vm=101,confirm=101)
        self.assertEqual((sorted(self.pve.vms),machines.rows(self.folder)),([100],[]))
        self.act(action="disconnect")
        self.assertFalse((self.folder/"proxmox.json").exists())

    def test_only_touches_what_it_made(self):
        self.act(action="connect",line=self.pve.line())
        for body in (dict(action="delete",vm=100,confirm=100),dict(action="stop",vm=100),dict(action="reset",vm=9000,confirm=9000),dict(action="keep",vm=100,confirm=100),dict(action="delete",vm="100/../9000",confirm="100/../9000"),dict(action=["delete"],vm=100)):
            with self.subTest(body=body), self.assertRaisesRegex(machines.MachineError,"unknown"):
                self.act(**body)
        self.act(action="create",name="lab")
        with self.assertRaisesRegex(machines.MachineError,"unknown"):
            self.act(action="delete",vm=101)
        # Someone deleted it by hand and gave its number to another VM.
        self.pve.vms[101] = dict(description="precious",state="running")
        before = len(self.pve.log)
        for action in ("stop","reset","delete","start","keep"):
            self.act(action=action,vm=101,confirm=101)
            self.assertEqual(proxmox.job["error"],"changed")
        self.assertEqual(len(self.pve.log),before)
        # If it is simply gone, it can be forgotten.
        del self.pve.vms[101]
        self.act(action="delete",vm=101,confirm=101)
        self.assertEqual((proxmox.job["error"],proxmox.load(self.folder)["vms"]),("",{}))

    def test_token_is_not_sent_to_another_certificate(self):
        with self.assertRaisesRegex(machines.MachineError,"changed"):
            self.act(action="connect",line=self.pve.line(fingerprint="AA:"*31+"AA"))
        self.assertEqual(self.pve.auth,[])
        with self.assertRaisesRegex(machines.MachineError,"login"):
            self.act(action="connect",line=self.pve.line(secret="0"*8+SECRET[8:]))
        for bad in (None,"","hello","e30=",self.pve.line(host="a b"),self.pve.line(node="../x"),self.pve.line(token="x\r\ny@pve!a"),self.pve.line(port="8006"),self.pve.line(vlan=True),self.pve.line(files="a/b"),self.pve.line(bridge="x,tag=1")):
            with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError,"line"):
                self.act(action="connect",line=bad)
        self.assertIsNone(proxmox.load(self.folder))

    def test_failures_leave_something_that_can_be_deleted(self):
        self.act(action="connect",line=self.pve.line())
        self.pve.works = False
        self.act(action="create",name="lab")
        self.assertEqual((proxmox.job["error"],proxmox.load(self.folder)["vms"]),("failed",{}))
        self.pve.works = True
        self.act(action="create",name="lab")
        self.pve.next,self.broken = 102,"set -- lab"
        self.act(action="create",name="lab")
        self.assertEqual(proxmox.job["error"],"tools")
        self.assertEqual([(v["id"],v["ready"]) for v in proxmox.status(self.folder)["vms"]],[(101,True),(102,False)])
        self.assertEqual(sorted(m["vm"] for m in machines.rows(self.folder)),[101,102])
        self.act(action="reset",vm=102,confirm=102)
        self.assertEqual(proxmox.job["error"],"reset")
        self.act(action="delete",vm=102,confirm=102)
        self.assertNotIn(102,self.pve.vms)
        for body in (dict(name=""),dict(name="x",memory=999_999),dict(name="x",cores=64),dict(name="x",disk=5),dict(name="a\nb")):
            with self.subTest(body=body), self.assertRaisesRegex(machines.MachineError,"host"):
                self.act(action="create",**body)
        self.pve.shutdown()
        self.pve.server_close()
        shown = proxmox.status(self.folder)
        self.assertEqual((shown["error"],shown["vms"][0]["state"]),("unreachable",""))

    def test_the_software_is_part_of_the_clean_state(self):
        self.act(action="connect",line=self.pve.line())
        self.act(action="create",name="lab",system="debian-13",software=["grafana"],packages="htop jq")
        m, = machines.rows(self.folder)
        self.assertEqual([x["id"] for x in m["software"]],["docker","grafana","packages"])
        app = m["software"][1]
        self.assertEqual((app["port"],app["user"],len(app["password"])),(3001,"admin",16))
        self.assertTrue(any(app["password"] in x for x in self.ran))
        # Something tried without keeping it goes away with the clean state, and what was kept stays.
        self.act(action="install",id=m["id"],software=["nginx"])
        self.assertIn("nginx",[x["id"] for x in machines.rows(self.folder)[0]["software"]])
        self.act(action="reset",vm=101,confirm=101)
        self.assertEqual([x["id"] for x in machines.rows(self.folder)[0]["software"]],["docker","grafana","packages"])
        self.act(action="install",id=m["id"],software=["redis"],keep=True)
        self.assertEqual((self.pve.vms[101]["snapshot"],self.pve.vms[101]["all"]),("clean2",["clean2"]))
        self.act(action="reset",vm=101,confirm=101)
        self.assertIn("redis",[x["id"] for x in machines.rows(self.folder)[0]["software"]])
        # Without room for the new clean state the old one is still there, and the machine is left on.
        self.pve.full = True
        self.act(action="keep",vm=101,confirm=101)
        self.assertEqual((proxmox.job["error"],self.pve.vms[101]["all"],self.pve.vms[101]["state"]),("failed",["clean2"],"running"))
        self.pve.full = False
        self.act(action="reset",vm=101,confirm=101)
        self.assertEqual(proxmox.job["error"],"")
        # An application that is tried again gets the same password.
        self.assertEqual(app["password"],software._password(self.folder,m,"grafana"))
        self.assertNotEqual(app["password"],software._password(self.folder,m,"gitea"))
        # The reason of a failure is shown, and nothing is written down as installed.
        self.broken = "cosa-rara"
        self.act(action="install",id=m["id"],packages="cosa-rara")
        self.assertEqual((proxmox.job["error"],proxmox.job["detail"]),("install","no such package"))
        self.assertEqual(sum(x["id"]=="packages" for x in machines.rows(self.folder)[0]["software"]),1)

    def test_from_an_iso(self):
        self.act(action="connect",line=self.pve.line())
        self.assertEqual([(x["name"],x["alone"]) for x in self.act(action="isos")["isos"]],[("rhel-10.2-x86_64-dvd.iso",True),("windows.iso",False)])
        self.act(action="create",name="red hat",system="own:iso/rhel-10.2-x86_64-dvd.iso",memory=1536)
        self.assertEqual(proxmox.job["error"],"")
        vm = self.pve.vms[101]
        # It installed itself with more memory, and then it was left as it was asked for.
        self.assertEqual((vm["memory"],vm["boots"],"ide2" in vm,vm["snapshot"]),("1536",3,False,"clean"))
        self.assertEqual(next(b for _,p,b in self.pve.log if p.endswith("/qemu"))["memory"],"3072")
        self.assertIn("scsi1",vm)
        self.assertNotIn("scsi1",next(b for _,p,b in self.pve.log if p.endswith("/qemu")),"the installer sees one disk")
        self.pve.next = 102
        with self.assertRaisesRegex(machines.MachineError,"byhand"):
            self.act(action="create",name="other",system="own:iso/windows.iso",packages="jq")
        self.act(action="create",name="other",system="own:iso/windows.iso")
        v = proxmox.status(self.folder)["vms"][1]
        self.assertEqual((proxmox.job["error"],v["manual"],v["ready"],v["machine"]),("",True,False,None))
        self.assertTrue(v["console"].startswith("https://127.0.0.1:"))
        # Once installed by hand, starting it connects it, and its state can be kept.
        self.act(action="start",vm=102)
        self.act(action="keep",vm=102,confirm=102)
        v = proxmox.status(self.folder)["vms"][1]
        self.assertEqual((v["manual"],v["ready"],bool(v["machine"])),(False,True,True))

    def test_a_server_that_is_busy_for_a_moment(self):
        self.act(action="connect",line=self.pve.line())
        self.pve.busy = 9
        self.act(action="create",name="red hat",system="own:iso/rhel-10.2-x86_64-dvd.iso")
        self.assertEqual((proxmox.job["error"],self.pve.busy,self.pve.vms[101]["snapshot"]),("",0,"clean"))
        # One that does not come back is an error.
        self.pve.busy = 99
        self.act(action="keep",vm=101,confirm=101)
        self.assertEqual(proxmox.job["error"],"failed")

    def test_a_download_that_is_not_the_published_one(self):
        self.act(action="connect",line=self.pve.line())
        self.image = b"something else"
        self.act(action="create",name="lab",system="debian-13")
        self.assertEqual((proxmox.job["error"],sorted(self.pve.vms)),("image",[100]))
        self.image = b"an image"
        self.act(action="create",name="lab",system="debian-13")
        many = len(self.asked)
        self.pve.next = 102
        self.act(action="create",name="lab2",system="debian-13")
        self.assertEqual((proxmox.job["error"],len(self.asked)),("",many),"it is downloaded once")
        for bad in ("nothing","file:///etc/passwd","own:iso/../x.iso","https://x/a b","own:import/x.qcow2"):
            with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError,"image"):
                self.act(action="create",name="x",system=bad)
        self.act(action="connect",line=self.pve.line(cpu=1))
        self.act(action="create",name="x",system="centos-10")
        self.assertEqual(proxmox.job["error"],"cpu")
        # One connected with the first version of the script asks for the new line.
        proxmox._edit(self.folder,lambda d:d.pop("files"))
        self.assertEqual(proxmox.status(self.folder)["error"],"line")
        with self.assertRaisesRegex(machines.MachineError,"line"):
            self.act(action="create",name="x")

    def test_the_terminal_and_the_page_wait_for_each_other(self):
        self.act(action="connect",line=self.pve.line())
        with open(self.folder/".job","a") as held:
            proxmox.fcntl.flock(held,proxmox.fcntl.LOCK_EX)
            with self.assertRaisesRegex(machines.MachineError,"busy"):
                self.act(action="create",name="lab")
            # What the other one is doing is shown here.
            machines._write(self.folder/"job.json",json.dumps(dict(state="running",step="install",vm=101)))
            self.assertEqual(proxmox.status(self.folder)["job"]["step"],"install")
        self.assertNotEqual(proxmox.status(self.folder)["job"].get("state"),"running","it ended, or it was cut short")
        self.act(action="create",name="lab")
        self.assertEqual(json.loads((self.folder/"job.json").read_text())["kind"],"create")


SCRIPT = next((p for p in (ROOT/"vm/proxmox.sh",ROOT/"distribution/vm/proxmox.sh") if p.is_file()),None)
STUBS = {
    "id":"echo 0", "hostname":'[ "$1" = -s ] && echo pve || echo "192.0.2.5 fd00::1"', "pveversion":'echo "pve-manager/${PVE:-9.1.2}/abc (running kernel: 6)"',
    "dpkg":'[ "$(printf "%s\\n%s\\n" "$2" "$4" | sort -V | head -1)" = "$4" ]',
    "pvesm":'''case "$*" in add*) echo "pvesm $*" >> "$STATE/log"; touch "$STATE/made";;
*images*) printf "Name Type Status\\nlocal dir inactive\\nfast lvmthin active\\n";;
*) printf "Name Type Status\\n"; case "$*" in *iso*) echo "local dir active";; esac; [ ! -e "$STATE/made" ] || echo "study-lab-pve dir active";; esac''',
    "pveum":'''echo "pveum $*" >> "$STATE/log"
case "$*" in *" list "*) echo "[]";; "role add"*GuestAgent*) [ -z "$OLD" ] || exit 1;; *"token add"*) echo '{"value":"%s"}';; esac''' % SECRET,
    "openssl":'echo "sha256 Fingerprint=%s"' % ":".join(["AB"]*32),
}


class Admin:
    """What Proxmox answers to an administrator. Everything written is noted."""
    def __init__(self,second=False,version="9.1.2",power=True):
        self.roles,self.acl,self.users,self.pools = [],[],[dict(userid="root@pam")],[]
        self.tokens,self.storages,self.fail_delete = [dict(tokenid="app")],None,set()
        self.second,self.version,self.power,self.wrote,self.logins,self.drives = second,version,power,[],[],[dict(storage="local",content="iso,vztmpl"),dict(storage="fast",content="images",active=1,avail=9e10)]

    def __call__(self,method,path,body,headers):
        if path=="/access/ticket":
            self.logins.append(body)
            if body.get("tfa-challenge"):
                return (dict(ticket="PVE:root@pam:AA+/=",CSRFPreventionToken="csrf"),) if body["password"]=="totp:123456" else (None,401)
            if (body["username"],body["password"])!=("root@pam","p4ss word&é"):
                return None,401
            return (dict(ticket="PVE:!tfa!%7B%22totp%22%3Atrue%7D:x",NeedTFA=1,CSRFPreventionToken="no") if self.second else dict(ticket="PVE:root@pam:AA+/=",CSRFPreventionToken="csrf"),)
        cookie,token = headers.get("Cookie"),headers.get("Authorization")
        if cookie!="PVEAuthCookie=PVE%3Aroot%40pam%3AAA%2B%2F%3D" and token!="PVEAPIToken=root@pam!study=abc":
            return None  # the limited user, as in the other tests
        if method!="GET":
            if cookie and headers.get("CSRFPreventionToken")!="csrf":
                return None,401
            if not self.power:
                return None,403
            self.wrote.append((method,path,body))
            if method=="DELETE" and path in self.fail_delete:
                return None,500
            return (dict(value=SECRET) if "/token/web-" in path and method=="POST" else None,)
        return {"/version":(dict(version=self.version),),"/nodes":([dict(node="pve",status="online"),dict(node="gone",status="offline")],),
                "/nodes/pve/storage?content=images&enabled=1":(self.drives[1:],),"/nodes/pve/storage":(self.drives,),"/storage":(self.drives if self.storages is None else self.storages,),
                "/nodes/pve/network?type=any_local_bridge":([dict(iface="vmbr1"),dict(iface="vmbr0")],),"/pools":(self.pools,),"/access/roles":(self.roles,),"/access/acl":(self.acl,),"/access/users":(self.users,),
                "/cluster/resources?type=vm":([dict(vmid=100,name="mine",node="pve",type="qemu",status="running"),dict(vmid=200,name="box",node="pve",type="lxc",status="running"),dict(vmid=300,name="quiet",node="pve",type="qemu",status="stopped"),dict(vmid=9,name="base",node="pve",type="qemu",template=1)],),
                "/access/users/study-lab@pve/token":(self.tokens,),"/nodes/pve/status":(dict(cpuinfo=dict(flags="sse avx2")),),
                "/nodes/pve/qemu/100/agent/network-get-interfaces":(dict(result=[{"name":"docker0","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"172.17.0.1"}]},{"name":"eth0","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"192.0.2.8"}]}]),),
                "/nodes/pve/lxc/200/interfaces":([dict(name="lo",inet="127.0.0.1/8"),dict(name="eth0",inet="192.0.2.9/24",inet6="2001:db8::2/64")],)}.get(path,(None,500))


@unittest.skipUnless(shutil.which("openssl"),"needs openssl")
class FromThePage(Machines):
    """Connecting without a terminal: the address, the identity and entering once."""
    for name in [x for x in dir(Machines) if x.startswith("test_")]:
        locals()[name] = None
    del name

    def enter(self,**more):
        where = self.act(action="find",host=f"https://127.0.0.1:{self.pve.server_port}/#v1:0")
        self.assertEqual(where["fingerprint"],self.pve.fingerprint)
        return self.act(**{**dict(where,action="enter",user="root",password="p4ss word&é"),**more})

    def setUp(self):
        super().setUp()
        self.pve.vms[100]["description"] = "somebody else's"
        self.admin = self.pve.admin = Admin()
        self.addCleanup(proxmox.leave)

    def test_from_the_address_to_a_machine(self):
        got = self.enter()
        self.assertEqual(got["nodes"],[dict(name="pve",storages=[dict(name="fast",free=90000000000)],bridges=["vmbr0","vmbr1"])])
        self.assertEqual([x["name"] for x in got["others"]],["box","mine","quiet"])
        self.assertEqual(self.admin.wrote,[],"looking changes nothing")
        with patch.object(proxmox.logging,"warning") as said:
            shown = self.act(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0",vlan=5)
        said.assert_not_called()
        self.assertEqual((shown["connected"],shown["error"]),(True,""))
        kept = (self.folder/"proxmox.json").read_text()
        for never in ("p4ss","csrf","PVE:root","root@pam"):
            self.assertNotIn(never,kept+json.dumps(shown)+json.dumps(got))
        saved = json.loads(kept)
        self.assertRegex(saved["token"],r"^study-lab@pve!web-[0-9a-f]{16}$")
        self.assertEqual({k:saved[k] for k in ("secret","storage","files","bridge","vlan","cpu","node")},dict(secret=SECRET,storage="fast",files="study-lab-pve",bridge="vmbr0",vlan=5,cpu=3,node="pve"))
        # The session is over.
        with self.assertRaisesRegex(machines.MachineError,"expired"):
            self.act(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0")

    def test_the_permissions_are_the_ones_of_the_script(self):
        got = self.enter()
        self.act(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0")
        acl = {(b["path"],b["roles"],b["users"]) for m,p,b in self.admin.wrote if p=="/access/acl"}
        who = "study-lab@pve"
        self.assertEqual({b["tokens"] for m,p,b in self.admin.wrote if p=="/access/acl"},{proxmox.load(self.folder)["token"]})
        self.assertEqual([b["privsep"] for m,p,b in self.admin.wrote if "/token/web-" in p and m=="POST"],["1"])
        self.assertEqual(acl,{("/pool/study-lab","StudyLab",who),("/storage/fast","PVEDatastoreUser",who),("/storage/study-lab-pve","StudyLabFiles",who),("/storage/local","StudyLabRead",who),("/sdn/zones/localnetwork/vmbr0","PVESDNUser",who)})
        roles = {p.rsplit("/",1)[1] if m=="PUT" else b["roleid"]:b["privs"] for m,p,b in self.admin.wrote if p.startswith("/access/roles")}
        self.assertTrue(roles["StudyLab"].endswith(" VM.GuestAgent.Audit"))
        if SCRIPT:
            script = SCRIPT.read_text()
            self.assertIn(f'VMS="{proxmox.VMS}"',script)
            for role in ("StudyLabFiles","StudyLabRead"):
                self.assertIn(f'role {role} "{roles[role]}"',script)
        self.assertEqual({p.split("/")[1] for m,p,b in self.admin.wrote},{"access","storage","pools"},"no machine is touched")

    def test_two_steps_and_a_token(self):
        self.admin.second = True
        for code,error in (("","code"),("000000","badcode")):
            with self.subTest(code=code),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                self.enter(code=code)
        self.assertTrue(self.enter(code="123 456")["session"])
        self.admin.logins.clear()
        self.assertTrue(self.enter(user="root@pam!study",password="abc")["session"])
        self.assertEqual(self.admin.logins,[])

    def test_what_it_refuses(self):
        for more,error in ((dict(password="no"),"wrong"),(dict(password=""),"wrong"),(dict(user="root@pam!study",password="bad"),"wrong"),(dict(fingerprint="AB:"*31+"AB"),"changed"),(dict(fingerprint=""),"changed")):
            with self.subTest(more=more),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                before = len(self.admin.logins)
                self.enter(**more)
            if error=="changed":
                self.assertEqual(len(self.admin.logins),before,"the password never left")
        for host in ("","a b","http://[","x:99999",None,"-oProxy=1"):
            with self.subTest(host=host),self.assertRaisesRegex(machines.MachineError,"^address$"):
                self.act(action="find",host=host)
        self.admin.version = "8.3.1"
        with self.assertRaisesRegex(machines.MachineError,"^old$"):
            self.enter()
        self.admin.version = "8.4.1"
        got = self.enter()
        for more,error in ((dict(node="gone"),"node"),(dict(storage="local"),"storage"),(dict(bridge="vmbr9"),"storage"),(dict(vlan=5000),"storage"),(dict(session="other"),"expired")):
            with self.subTest(more=more),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                self.act(**{**dict(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0"),**more})
        self.assertEqual(self.admin.wrote,[])
        self.admin.power = False
        with self.assertRaisesRegex(machines.MachineError,"^admin$"):
            self.act(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0")
        self.assertFalse((self.folder/"proxmox.json").exists())
        with patch.object(proxmox.time,"monotonic",lambda:1e12),self.assertRaisesRegex(machines.MachineError,"^expired$"):
            self.act(action="address",session=got["session"],vm=100)

    def test_the_address_of_one_that_exists(self):
        got = self.enter()
        ask = lambda vm: self.act(action="address",session=got["session"],vm=vm)
        self.assertEqual((ask(100),ask(200)),(dict(host="192.0.2.8",name="mine",ips=["192.0.2.8"]),dict(host="192.0.2.9",name="box",ips=["192.0.2.9","2001:db8::2"])))
        for vm,error in ((300,"noaddress"),(9,"unknown"),("100","unknown"),(True,"unknown")):
            with self.subTest(vm=vm),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                ask(vm)
        self.assertEqual((self.admin.wrote,machines.rows(self.folder)),([],[]))

    def test_checks_off_never_contacts_proxmox(self):
        with patch.dict(os.environ,STUDY_ENABLE_CHECKS="0"),patch.object(proxmox,"call",side_effect=AssertionError):
            for action in ("find","enter","address","setup","connect","create","install","isos",*proxmox.WORK):
                with self.subTest(action=action),self.assertRaisesRegex(machines.MachineError,"^off$"):
                    self.act(action=action)
            self.assertEqual(proxmox.status(self.folder)["error"],"off")
            self.assertFalse(self.admin.wrote)

    def test_setup_protects_existing_roles_and_session(self):
        body = dict(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        with proxmox.configuration,self.assertRaisesRegex(machines.MachineError,"busy"):
            self.act(**body)
        self.assertFalse(self.admin.wrote)
        self.admin.roles = [dict(roleid="StudyLab",privs="VM.Audit")]
        with self.assertRaisesRegex(machines.MachineError,"role"):
            self.act(**body)
        self.assertFalse(self.admin.wrote)
        self.admin.roles = []
        self.admin.users.append(dict(userid=proxmox.WHO,comment="Study Lab"))
        with self.assertRaisesRegex(machines.MachineError,"account"):
            self.act(**body)
        self.assertFalse(self.admin.wrote)
        self.admin.users.pop()
        self.admin.roles = [dict(roleid="StudyLab",privs=proxmox.VMS.replace(" ",",")+",VM.GuestAgent.Audit")]
        self.act(**body)
        self.assertFalse(any(m=="PUT" and p.startswith("/access/roles") for m,p,_ in self.admin.wrote))

    def test_failed_rotation_keeps_working_token(self):
        def setup():
            self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        setup()
        before = proxmox.load(self.folder)
        previous = before["token"].split("!")[1]
        self.admin.drives.append(dict(storage="study-lab-pve",type="dir",path="/var/lib/study-lab-files",content="iso,import",nodes="pve"))
        self.admin.pools = [dict(poolid=proxmox.POOL,comment="Practice machines of Study Lab")]
        self.admin.roles = [dict(roleid="StudyLab",privs=proxmox.VMS+" VM.GuestAgent.Audit"),
                            dict(roleid="StudyLabFiles",privs="Datastore.Audit Datastore.AllocateTemplate"),
                            dict(roleid="StudyLabRead",privs="Datastore.Audit")]
        self.admin.users.append(dict(userid=proxmox.WHO,comment="Study Lab"))
        self.admin.tokens = [dict(tokenid=previous,privsep=1)]
        self.admin.acl = [dict(type="user",ugid=proxmox.WHO,path="/storage/fast",roleid="PVEDatastoreUser")]
        self.admin.wrote.clear()
        with patch.object(proxmox,"_adopt",side_effect=proxmox.ProxmoxError("denied")),self.assertRaisesRegex(machines.MachineError,"denied"):
            setup()
        self.assertEqual(proxmox.load(self.folder),before)
        created = next(p for m,p,b in self.admin.wrote if m=="POST" and "/token/" in p)
        self.assertEqual([p for m,p,b in self.admin.wrote if m=="DELETE"],[created])
        self.assertFalse(created.endswith(previous))
        undone = {b["path"] for m,p,b in self.admin.wrote if p=="/access/acl" and b.get("delete")=="1"}
        self.assertEqual(undone,{"/pool/study-lab","/storage/study-lab-pve","/storage/local","/sdn/zones/localnetwork/vmbr0"})
        setup()
        self.assertNotEqual(proxmox.load(self.folder)["token"],before["token"])
        self.assertTrue(self.admin.wrote[-1][1].endswith("/"+previous))
        self.assertEqual(self.admin.wrote[-1][0],"DELETE")

    def test_existing_files_storage_must_match_type_path_and_nodes(self):
        base = dict(storage="study-lab-pve",type="dir",path="/var/lib/study-lab-files",content="iso,import",nodes="pve")
        for label,cfg,on_node in (
            ("type",dict(base,type="nfs"),True),
            ("path",dict(base,path="/srv/isos"),True),
            ("no-nodes",{k:v for k,v in base.items() if k!="nodes"},True),
            ("two-nodes",dict(base,nodes="pve,pve2"),True),
            ("other-node",dict(base,nodes="other"),True),
            ("content",dict(base,content="iso"),True),
            ("missing-on-node",base,False),
        ):
            with self.subTest(label=label):
                self.admin.drives = [dict(storage="local",content="iso,vztmpl"),dict(storage="fast",content="images",active=1,avail=9e10),*([cfg] if on_node else [])]
                self.admin.storages = [*self.admin.drives[:2],cfg]
                self.admin.wrote.clear()
                with self.assertRaisesRegex(machines.MachineError,"^storage$"):
                    self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
                self.assertEqual(self.admin.wrote,[])
        self.admin.drives = [dict(storage="local",content="iso,vztmpl"),dict(storage="fast",content="images",active=1,avail=9e10),base]
        self.admin.storages = list(self.admin.drives)
        self.admin.wrote.clear()
        self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        self.assertFalse(any(m=="POST" and p=="/storage" for m,p,_ in self.admin.wrote))
        self.assertTrue(any(p=="/access/acl" and b.get("path")=="/storage/study-lab-pve" and b.get("roles")=="StudyLabFiles" for m,p,b in self.admin.wrote))

    def test_script_replacement_and_failed_cleanup_remember_tokens(self):
        def setup():
            self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        setup()
        first = proxmox.load(self.folder)["token"].split("!")[1]
        with patch.object(proxmox,"_save",side_effect=OSError),self.assertRaises(OSError):
            self.act(action="connect",line=self.pve.line())
        self.assertEqual(proxmox._pending_revokes(self.folder),[])
        self.assertTrue(proxmox.load(self.folder)["token"].endswith(first))
        self.act(action="connect",line=self.pve.line())
        self.assertEqual([x["id"] for x in proxmox._pending_revokes(self.folder)],[first])
        failed = "f"*16
        self.admin.fail_delete = {f"/access/users/{proxmox.WHO}/token/web-{failed}"}
        with patch.object(proxmox.secrets,"token_hex",return_value=failed),patch.object(proxmox,"_adopt",side_effect=proxmox.ProxmoxError("denied")),self.assertRaisesRegex(machines.MachineError,"denied"):
            setup()
        self.assertEqual([x["id"] for x in proxmox._pending_revokes(self.folder)],[first,"web-"+failed])

    def test_disconnect_queues_web_token_for_next_admin_setup(self):
        self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        first_id = proxmox.load(self.folder)["token"].split("!")[1]
        self.act(action="disconnect")
        self.assertFalse((self.folder/"proxmox.json").exists())
        revoke_path = self.folder/"proxmox-revoke.json"
        self.assertTrue(revoke_path.exists())
        self.assertEqual(revoke_path.stat().st_mode&0o777,0o600)
        raw = revoke_path.read_text()
        self.assertNotIn(SECRET,raw)
        pending = json.loads(raw)
        self.assertEqual(pending,[dict(host="127.0.0.1",port=self.pve.server_port,id=first_id)])
        other = dict(host="192.0.2.99",port=8006,id="web-"+"0"*16)
        proxmox._save_revokes(self.folder,[*pending,other])
        self.admin.users.append(dict(userid=proxmox.WHO,comment="Study Lab"))
        self.admin.tokens = [dict(tokenid=first_id,privsep=1)]
        self.admin.fail_delete = {f"/access/users/{proxmox.WHO}/token/{first_id}"}
        self.admin.wrote.clear()
        self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        second_id = proxmox.load(self.folder)["token"].split("!")[1]
        self.assertEqual(json.loads(revoke_path.read_text()),[dict(host="127.0.0.1",port=self.pve.server_port,id=first_id),other])
        self.admin.fail_delete = set()
        self.admin.wrote.clear()
        self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        deleted = [p for m,p,_ in self.admin.wrote if m=="DELETE"]
        self.assertIn(f"/access/users/{proxmox.WHO}/token/{first_id}",deleted)
        self.assertIn(f"/access/users/{proxmox.WHO}/token/{second_id}",deleted)
        self.assertFalse(any(other["id"] in p for p in deleted))
        self.assertEqual(json.loads(revoke_path.read_text()),[other])
        proxmox._save_revokes(self.folder,[dict(host="127.0.0.1",port=self.pve.server_port,id=first_id)])
        self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        self.assertFalse(revoke_path.exists())

    def test_failed_initial_setup_rolls_back_created_resources(self):
        self.admin.wrote.clear()
        with patch.object(proxmox,"_adopt",side_effect=proxmox.ProxmoxError("denied")),self.assertRaisesRegex(machines.MachineError,"denied"):
            self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        created_token = next(p for m,p,_ in self.admin.wrote if m=="POST" and "/token/" in p)
        deleted = [p for m,p,_ in self.admin.wrote if m=="DELETE"]
        self.assertEqual(deleted,[
            created_token,
            "/access/users/study-lab@pve",
            "/access/roles/StudyLabRead",
            "/access/roles/StudyLabFiles",
            "/access/roles/StudyLab",
            "/pools/study-lab",
            "/storage/study-lab-pve",
        ])
        self.admin.pools = [dict(poolid=proxmox.POOL,comment="Practice machines of Study Lab")]
        self.admin.roles = [dict(roleid="StudyLab",privs=proxmox.VMS+" VM.GuestAgent.Audit")]
        self.admin.wrote.clear()
        with patch.object(proxmox,"_adopt",side_effect=proxmox.ProxmoxError("denied")),self.assertRaisesRegex(machines.MachineError,"denied"):
            self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr0")
        created_token = next(p for m,p,_ in self.admin.wrote if m=="POST" and "/token/" in p)
        deleted = [p for m,p,_ in self.admin.wrote if m=="DELETE"]
        self.assertEqual(deleted,[
            created_token,
            "/access/users/study-lab@pve",
            "/access/roles/StudyLabRead",
            "/access/roles/StudyLabFiles",
            "/storage/study-lab-pve",
        ])

    def test_connecting_again_keeps_the_machines(self):
        self.pve.files["own:import/x.qcow2"] = b""
        self.act(action="connect",line=self.pve.line())
        self.act(action="create",name="lab")
        mark = proxmox.load(self.folder)["mark"]
        got = self.enter()
        self.act(action="setup",session=got["session"],node="pve",storage="fast",bridge="vmbr0")
        self.admin.wrote.clear()
        with self.assertRaisesRegex(machines.MachineError,"resources"):
            self.act(action="setup",session=self.enter()["session"],node="pve",storage="fast",bridge="vmbr1")
        self.assertFalse(self.admin.wrote)
        now = proxmox.load(self.folder)
        self.assertEqual((now["mark"],list(now["vms"])),(mark,["101"]))


@unittest.skipUnless(SCRIPT,"needs the script")
class OnTheServer(unittest.TestCase):
    def run_script(self,state,*args,**env):
        stubs = Path(state)/"bin"
        stubs.mkdir(exist_ok=True)
        for name,body in STUBS.items():
            (stubs/name).write_text("#!/bin/bash\n"+body+"\n")
            (stubs/name).chmod(0o755)
        done = subprocess.run(["bash",str(SCRIPT),*args],env=dict(dict(PATH=f"{stubs}:{os.environ['PATH']}",STATE=str(state),BRIDGE="lo",OLD=""),**env),capture_output=True,text=True,timeout=30)
        log = Path(state)/"log"
        return done,log.read_text() if log.exists() else ""

    @unittest.skipUnless(sys.platform=="linux","the server and the practice machines are always Linux")
    def test_the_line_it_prints_is_the_one_the_page_reads(self):
        with tempfile.TemporaryDirectory() as d:
            done,log = self.run_script(d,VLAN="5")
            self.assertEqual(done.returncode,0,done.stderr)
            line = done.stdout.split()[-1]
            sent = json.loads(base64.b64decode(line))
            self.assertEqual({k:v for k,v in sent.items() if k!="cpu"},dict(host="192.0.2.5",port=8006,node="pve",pool="study-lab",token="study-lab@pve!app",secret=SECRET,fingerprint=":".join(["AB"]*32),storage="fast",files="study-lab-pve",bridge="lo",vlan=5))
            with patch.object(proxmox,"call",lambda *a,**k:{"content":"iso,import"}):
                proxmox.connect(Path(d)/"m",line)
            for want in ("pvesm add dir study-lab-pve","acl modify /pool/study-lab","acl modify /storage/fast","acl modify /storage/local --users study-lab@pve --roles StudyLabRead","acl delete /storage/local --users study-lab@pve --roles StudyLabFiles","VM.GuestAgent.Audit"):
                self.assertIn(want,log)
            for never in ("acl modify / ","acl modify /nodes","Sys."):
                self.assertNotIn(never,log)
            again,log = self.run_script(d)
            self.assertEqual((again.returncode,log.count("pvesm add")),(0,1),"a second run uses the same folder")

    @unittest.skipUnless(sys.platform=="linux","the server and the practice machines are always Linux")
    def test_what_it_refuses(self):
        for env,text in ((dict(PVE="8.3.1"),"needs Proxmox 8.4"),(dict(FILES="local"),"must allow"),(dict(BRIDGE="none0"),"there is no network"),(dict(VLAN="5;x"),"VLAN is a number")):
            with self.subTest(env=env), tempfile.TemporaryDirectory() as d:
                done,log = self.run_script(d,**env)
                self.assertEqual((done.returncode,"token" in log),(1,False))
                self.assertIn(text,done.stderr)

    def test_revoking_deletes_no_machine(self):
        with tempfile.TemporaryDirectory() as d:
            done,log = self.run_script(d,"--revoke")
            self.assertEqual((done.returncode,"qm " in log,"user delete study-lab@pve" in log),(0,False,True))


if __name__=="__main__":
    unittest.main()
