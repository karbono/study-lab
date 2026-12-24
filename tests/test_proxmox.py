"""VMs made from the web, against a Proxmox API that only exists in this test."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64
import hashlib
import json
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
import machines
import proxmox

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
        self.vms = {9000:{"template":1,"scsi0":"fast:base-9000-disk-0","state":"stopped"},100:{"description":"somebody else's","state":"running"}}
        self.log,self.auth,self.linked,self.next = [],[],True,101

    def handle_error(self,request,client):
        pass  # the client hangs up when the certificate is another one

    def line(self,**more):
        return base64.b64encode(json.dumps(dict(dict(host="127.0.0.1",port=self.server_port,node="pve",pool="study-lab",token="study-lab@pve!app",secret=SECRET,fingerprint=self.fingerprint,template=9000),**more)).encode()).decode()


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
        body = {k:v[0] for k,v in parse_qs(self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()).items()}
        path = self.path.removeprefix("/api2/json")
        s.auth.append(self.headers.get("Authorization"))
        if self.headers.get("Authorization")!=f"PVEAPIToken=study-lab@pve!app={SECRET}":
            return self.reply(status=401)
        if self.command!="GET":
            s.log.append((self.command,path,body))
        if path=="/cluster/nextid":
            return self.reply(str(s.next))
        if path=="/nodes/pve/qemu":
            return self.reply([dict(vmid=k,status=v["state"]) for k,v in s.vms.items()])
        if "/tasks/" in path:
            return self.reply(dict(status="stopped",exitstatus="linked clones are not supported" if "bad" in path else "OK"))
        vmid,_,what = path.removeprefix("/nodes/pve/qemu/").partition("/")
        vm = s.vms.get(int(vmid))
        if not vm:
            return self.reply(status=500)
        if self.command=="DELETE":
            del s.vms[int(vmid)]
        elif what=="config":
            if self.command=="GET":
                return self.reply(vm)
            vm.update(body)
        elif what=="clone":
            if body["full"]=="0" and not s.linked:
                return self.reply("UPID:bad")
            s.vms[int(body["newid"])] = dict(description=body["description"],name=body["name"],scsi0="fast:vm-disk-0",state="stopped")
        elif what=="agent/network-get-interfaces":
            return self.reply({"result":[{"name":"lo","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"127.0.0.1"}]},{"name":"eth0","ip-addresses":[{"ip-address-type":"ipv4","ip-address":"192.0.2.7"}]}]})
        elif what=="status/start":
            vm["state"] = "running"
        elif what in ("status/stop","status/shutdown"):
            vm["state"] = "stopped"
        elif what=="snapshot":
            vm["snapshot"] = body["snapname"]
        elif what!="snapshot/clean/rollback" or vm.get("snapshot")!="clean":
            return self.reply(status=501)
        self.reply("UPID:pve:1")

    do_GET = do_POST = do_DELETE = handle_any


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
                  patch.object(machines,"remote",lambda *a,**k:"@@M tools\n")):
            p.start()
            self.addCleanup(p.stop)
        proxmox.job.clear()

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
        self.act(action="create",name="My lab",memory=2048,cores=2)
        self.assertEqual(proxmox.job["error"],"")
        vm = self.pve.vms[101]
        self.assertEqual((vm["ciuser"],vm["memory"],vm["cores"],vm["scsi1"],vm["state"],vm["name"],vm["snapshot"]),("study","2048","2","fast:5","running","my-lab","clean"))
        self.assertEqual(unquote(vm["sshkeys"]),machines.public_key(self.folder)+" study-lab")
        # The clean state was taken with the VM switched off.
        order = [p.split("101/")[-1] for _,p,_ in self.pve.log]
        self.assertEqual(order[-3:],["status/shutdown","snapshot","status/start"])
        m, = machines.rows(self.folder)
        self.assertEqual((m["name"],m["host"],m["user"],m["source"],m["vm"]),("My lab","192.0.2.7","study","proxmox",101))
        shown = proxmox.status(self.folder)
        self.assertEqual(shown["vms"],[dict(id=101,name="My lab",ready=True,machine=m["id"],state="running")])
        self.assertNotIn(SECRET,json.dumps(shown))
        self.act(action="reset",vm=101,confirm=101)
        self.assertEqual([p.split("101/")[-1] for _,p,_ in self.pve.log[-3:]],["status/stop","snapshot/clean/rollback","status/start"])
        self.act(action="stop",vm=101)
        self.assertEqual(self.pve.vms[101]["state"],"stopped")
        self.act(action="start",vm=101)
        with self.assertRaisesRegex(machines.MachineError,"full"):
            self.act(action="disconnect")
        self.act(action="delete",vm=101,confirm=101)
        self.assertEqual((sorted(self.pve.vms),machines.rows(self.folder)),([100,9000],[]))
        self.act(action="disconnect")
        self.assertFalse((self.folder/"proxmox.json").exists())

    def test_only_touches_what_it_made(self):
        self.act(action="connect",line=self.pve.line())
        for body in (dict(action="delete",vm=100,confirm=100),dict(action="stop",vm=100),dict(action="reset",vm=9000,confirm=9000),dict(action="delete",vm="100/../9000",confirm="100/../9000"),dict(action=["delete"],vm=100)):
            with self.subTest(body=body), self.assertRaisesRegex(machines.MachineError,"unknown"):
                self.act(**body)
        self.act(action="create",name="lab")
        with self.assertRaisesRegex(machines.MachineError,"unknown"):
            self.act(action="delete",vm=101)
        # Someone deleted it by hand and gave its number to another VM.
        self.pve.vms[101] = dict(description="precious",state="running")
        before = len(self.pve.log)
        for action in ("stop","reset","delete","start"):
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
        with self.assertRaisesRegex(machines.MachineError,"template"):
            self.act(action="connect",line=self.pve.line(template=100))
        for bad in (None,"","hello","e30=",self.pve.line(host="a b"),self.pve.line(node="../x"),self.pve.line(token="x\r\ny@pve!a"),self.pve.line(port="8006"),self.pve.line(template=True)):
            with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError,"line"):
                self.act(action="connect",line=bad)
        self.assertIsNone(proxmox.load(self.folder))

    def test_failures_leave_something_that_can_be_deleted(self):
        self.act(action="connect",line=self.pve.line())
        self.pve.linked = False
        self.act(action="create",name="lab")
        self.assertEqual((proxmox.job["error"],[b["full"] for _,p,b in self.pve.log if p.endswith("clone")]),("",["0","1"]))
        self.pve.next = 102
        with patch.object(machines,"remote",lambda *a,**k:""):
            self.act(action="create",name="lab")
        self.assertEqual(proxmox.job["error"],"tools")
        self.assertEqual([(v["id"],v["ready"]) for v in proxmox.status(self.folder)["vms"]],[(101,True),(102,False)])
        self.assertEqual(sorted(m["vm"] for m in machines.rows(self.folder)),[101,102])
        self.act(action="reset",vm=102,confirm=102)
        self.assertEqual(proxmox.job["error"],"reset")
        self.act(action="delete",vm=102,confirm=102)
        self.assertNotIn(102,self.pve.vms)
        for body in (dict(name=""),dict(name="x",memory=999_999),dict(name="x",cores=64),dict(name="a\nb")):
            with self.subTest(body=body), self.assertRaisesRegex(machines.MachineError,"host"):
                self.act(action="create",**body)
        self.pve.shutdown()
        self.pve.server_close()
        shown = proxmox.status(self.folder)
        self.assertEqual((shown["error"],shown["vms"][0]["state"]),("unreachable",""))


SCRIPT = next((p for p in (ROOT/"vm/proxmox.sh",ROOT/"distribution/vm/proxmox.sh") if p.is_file()),None)
STUBS = {
    "id":"echo 0", "hostname":'[ "$1" = -s ] && echo pve || echo "192.0.2.5 fd00::1"',
    "pvesm":'printf "Name Type Status\\nlocal dir inactive\\nfast lvmthin active\\n"',
    "pvesh":'case "$2" in /cluster/nextid) echo "\\"105\\"";; *) cat "$STATE/pool" 2>/dev/null || echo "{}";; esac',
    "pveum":'''echo "pveum $*" >> "$STATE/log"
case "$*" in *" list "*) cat "$STATE/$1" 2>/dev/null || echo "[]";; "role add"*GuestAgent*) [ -z "$OLD" ] || exit 1;; *"token add"*) echo '{"value":"%s"}';; esac''' % SECRET,
    "qm":'echo "qm $*" >> "$STATE/log"', "openssl":'echo "sha256 Fingerprint=%s"' % ":".join(["AB"]*32),
    "curl":'''for a; do last=$a; done; case "$*" in *CHECKSUM*) for f in x86_64 x86_64_v2; do echo "$(printf image | sha256sum | cut -d" " -f1)  AlmaLinux-10-GenericCloud-latest.$f.qcow2"; done;; *) while [ "$1" != -o ]; do shift; done; printf "${BODY:-image}" > "$2";; esac''',
}


@unittest.skipUnless(SCRIPT,"needs the script")
class OnTheServer(unittest.TestCase):
    def run_script(self,state,*args,**env):
        import os
        stubs = Path(state)/"bin"
        stubs.mkdir(exist_ok=True)
        for name,body in STUBS.items():
            (stubs/name).write_text("#!/bin/bash\n"+body+"\n")
            (stubs/name).chmod(0o755)
        done = subprocess.run(["bash",str(SCRIPT),*args],env=dict(PATH=f"{stubs}:{os.environ['PATH']}",STATE=str(state),BRIDGE="lo",OLD="",**env),capture_output=True,text=True,timeout=30)
        log = Path(state)/"log"
        return done,log.read_text() if log.exists() else ""

    def test_the_line_it_prints_is_the_one_the_page_reads(self):
        with tempfile.TemporaryDirectory() as d:
            done,log = self.run_script(d)
            self.assertEqual(done.returncode,0,done.stderr)
            sent = json.loads(base64.b64decode(done.stdout.split()[-1]))
            self.assertEqual(sent,dict(host="192.0.2.5",port=8006,node="pve",pool="study-lab",token="study-lab@pve!app",secret=SECRET,fingerprint=":".join(["AB"]*32),template=105))
            with patch.object(proxmox,"call",lambda *a,**k:{"template":1}):
                proxmox.connect(Path(d)/"m",done.stdout.split()[-1])
            for want in ("qm create 105 --name study-lab-template --pool study-lab","fast:0,import-from=","qm template 105","acl modify /pool/study-lab","acl modify /storage/fast","VM.GuestAgent.Audit"):
                self.assertIn(want,log)
            self.assertNotIn("acl modify / ",log)
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"pool").write_text(json.dumps({"members":[{"type":"storage"},{"type":"qemu","vmid":101,"node":"pve"},{"type":"qemu","vmid":9000,"template":1,"node":"pve"}]}))
            done,log = self.run_script(d,)
            self.assertEqual((json.loads(base64.b64decode(done.stdout.split()[-1]))["template"],"qm " in log),(9000,False),"a second run uses the same template")

    def test_a_wrong_download_stops_it(self):
        with tempfile.TemporaryDirectory() as d:
            done,log = self.run_script(d,BODY="other")
            self.assertEqual((done.returncode,"qm " in log,"token" in log),(1,False,False))
            self.assertIn("not the published image",done.stderr)

    def test_revoking_deletes_no_machine(self):
        with tempfile.TemporaryDirectory() as d:
            done,log = self.run_script(d,"--revoke")
            self.assertEqual((done.returncode,"qm " in log,"user delete study-lab@pve" in log),(0,False,True))


if __name__=="__main__":
    unittest.main()
