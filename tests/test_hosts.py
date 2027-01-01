"""What the learner already has in other platforms, against servers that only exist in this test."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
import base64
import json
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
import xmlrpc.client

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import hosts
import machines

USER,PASSWORD = "DOMAIN\\ana","p4ss <&> é"
BASIC = "Basic "+base64.b64encode(f"{USER}:{PASSWORD}".encode()).decode()
VIM = '<e:Envelope xmlns:e="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsi="x"><e:Body><R xmlns="urn:vim25">%s</R></e:Body></e:Envelope>'


def vm(ref,name,power,ip="",template="false"):
    val = lambda k,v: f"<propSet><name>{k}</name><val>{v}</val></propSet>" if v else ""
    return f'<objects><obj type="VirtualMachine">{ref}</obj>{val("name",name)}{val("runtime.powerState",power)}{val("guest.ipAddress",ip)}{val("config.template",template)}<propSet><name>guest.net</name><val><GuestNicInfo><ipAddress>fe80::1</ipAddress><ipAddress>{ip or "169.254.1.1"}</ipAddress></GuestNicInfo></val></propSet></objects>'

# These run the script of a Linux guest here, and it needs the GNU tools.
GUEST = unittest.skipUnless(sys.platform.startswith("linux"),"needs a Linux shell")


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def reply(self,data,status=200,**head):
        self.send_response(status)
        for k,v in head.items():
            self.send_header(k.replace("_","-"),v)
        self.send_header("Content-Length",str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def any(self):
        s = self.server
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0)).decode()
        s.asked.append((self.command,self.path,raw))
        if self.path=="/sdk":
            say = lambda x,status=200,**h: self.reply((VIM%x).encode(),status,**h)
            if "<RetrieveServiceContent" in raw:
                return say("<returnval><rootFolder>f</rootFolder><propertyCollector>p</propertyCollector><viewManager>v</viewManager><sessionManager>s</sessionManager></returnval>",Set_Cookie='vmware_soap_session="abc"; Path=/')
            if self.headers.get("Cookie")!='vmware_soap_session="abc"':
                return say("no",500)
            if "<Login" in raw:
                right = "<userName>DOMAIN\\ana</userName><password>p4ss &lt;&amp;&gt; é</password>" in raw
                return say("ok") if right else say("<InvalidLoginFault/>",500)
            if "<CreateContainerView" in raw:
                return say("<returnval>view</returnval>")
            if "<RetrievePropertiesEx" in raw:
                return say("<returnval><token>1</token>"+vm("vm-1","Web &amp; db","poweredOn","192.0.2.21")+vm("vm-2","Base","poweredOff",template="true")+"</returnval>")
            if "<ContinueRetrieve" in raw:
                return say("<returnval>"+vm("vm-3","Quiet","poweredOff")+"</returnval>")
            return say("bye")
        if self.path=="/" and raw.startswith("<"):
            args,name = xmlrpc.client.loads(raw)
            ok = lambda v: self.reply(xmlrpc.client.dumps((dict(Status="Success",Value=v),),methodresponse=True).encode())
            if name=="session.login_with_password":
                return ok("ref") if args[:2]==(USER,PASSWORD) else self.reply(xmlrpc.client.dumps((dict(Status="Failure",ErrorDescription=["SESSION_AUTHENTICATION_FAILED"]),),methodresponse=True).encode())
            one = dict(is_a_template=False,is_control_domain=False,is_a_snapshot=False,power_state="Running")
            return ok({"VM.get_all_records":{"a":dict(one,uuid="u1",name_label="Web",guest_metrics="g"),"b":dict(one,uuid="u2",name_label="T",is_a_template=True,guest_metrics="")},"VM_guest_metrics.get_all_records":{"g":dict(networks={"0/ip":"192.0.2.22","0/ipv6/0":"fe80::2"})}}.get(name,""))
        if self.path=="/v3/auth/tokens":
            if self.command=="DELETE":
                return self.reply(b"",204)
            auth = json.loads(raw)["auth"]
            if auth["identity"]["password"]["user"]["password"]!=PASSWORD:
                return self.reply(b"{}",401)
            if auth["scope"]["project"]["name"]!="lab":
                return self.reply(b"{}",403)
            return self.reply(b"{}",201,X_Subject_Token="test-once")
        if self.path.startswith("/v2.1/servers/detail"):
            if self.headers.get("X-Auth-Token")!="test-once":
                return self.reply(b"{}",401)
            first = "marker=a" not in self.path or getattr(self.server,"repeat",False)
            data = dict(id="a" if first else "b",name="Nova",status="ACTIVE" if first else "SHUTOFF",
                        addresses=dict(net=[dict(addr="2001:db8::1"),dict(addr="192.0.2.25")]))
            return self.reply(json.dumps(dict(servers=[data],servers_links=[dict(rel="next",href="https://unused.invalid")] if first else [])).encode())
        if self.headers.get("Authorization")!=BASIC:
            return self.reply(b"{}",401)
        if self.path.startswith("/api/nutanix"):
            mode = getattr(self.server,"nutanix_mode","")
            offset = json.loads(raw)["offset"]
            item = lambda uid,name,on,ips: dict(metadata=dict(uuid=uid),status=dict(name=name,resources=dict(power_state="ON" if on else "OFF",nic_list=[dict(ip_endpoint_list=[dict(ip=ip) for ip in ips])] if ips else [])))
            if mode=="nototal":
                entities = [item("n1","Web",True,["192.0.2.23"])] if offset==0 else [item("n2","Off",False,[])] if offset==1 else []
                return self.reply(json.dumps(dict(metadata={},entities=entities)).encode())
            if mode=="repeat":
                return self.reply(json.dumps(dict(metadata=dict(offset=offset),entities=[item("n1","Web",True,["192.0.2.23"]),item("","Unknown",False,[])])).encode())
            first = offset==0
            row = item("n1" if first else "n2","Web" if first else "Off",first,["192.0.2.23"] if first else [])
            return self.reply(json.dumps(dict(metadata=dict(total_matches=2),entities=[row])).encode())
        if self.path.startswith("/ovirt-engine/api/vms"):
            return self.reply(json.dumps(dict(vm=[dict(id="o1",name="Web",status="up",reported_devices=dict(reported_device=[dict(ips=dict(ip=[dict(address="fe80::3"),dict(address="192.0.2.24")]))]))])).encode())
        self.reply(b"{}",404)

    do_GET = do_POST = do_DELETE = any


@unittest.skipUnless(shutil.which("openssl"),"needs openssl")
class Platforms(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cert,key = temp.name+"/c",temp.name+"/k"
        subprocess.run(["openssl","req","-x509","-newkey","ec","-pkeyopt","ec_paramgen_curve:prime256v1","-nodes","-keyout",key,"-out",cert,"-days","2","-subj","/CN=x"],check=True,capture_output=True)
        cls.http = ThreadingHTTPServer(("127.0.0.1",0),Handler)
        cls.http.handle_error = lambda *a: None
        cls.http.asked = []
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.load_cert_chain(cert,key)
        cls.http.socket = context.wrap_socket(cls.http.socket,server_side=True)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
        cls.addClassCleanup(cls.http.server_close)
        cls.addClassCleanup(cls.http.shutdown)

    def enter(self,platform,**more):
        url = f"https://127.0.0.1:{self.http.server_port}"
        where = hosts.act(dict(action="find",platform=platform,host=url+("/v3" if platform=="openstack" else "/ui"),nova=url+"/v2.1"))
        where["project"] = "lab"
        self.http.asked.clear()
        return hosts.act({**dict(where,action="enter",platform=platform,user=USER,password=PASSWORD),**more})["others"]

    def test_each_platform_gives_its_list(self):
        for platform,want in (("vmware",[("Web & db",True,["192.0.2.21"]),("Quiet",False,[])]),("nutanix",[("Web",True,["192.0.2.23"]),("Off",False,[])]),("xen",[("Web",True,["192.0.2.22"])]),("ovirt",[("Web",True,["192.0.2.24"])])):
            with self.subTest(platform=platform):
                self.assertEqual([(x["name"],x["on"],x["ips"]) for x in self.enter(platform)],want)
        self.assertEqual({x["id"] for x in hosts.catalogue()},{"vmware","nutanix","xen","ovirt","openstack","hyperv"})

    def test_openstack(self):
        with patch.object(hosts,"_probe",return_value="fixture"):
            args = dict(platform="openstack",host="https://cloud.example/v3",nova="https://cloud.example/v2.1")
            endpoints = hosts.find(args)
            self.assertEqual((endpoints["port"],endpoints["compute"]["port"]),(443,443))
            self.assertEqual(hosts.find(dict(args,port=5000))["port"],5000)
        found = self.enter("openstack")
        self.assertEqual([(x["id"],x["on"]) for x in found],[("a",True),("b",False)])
        self.assertEqual(found[0]["ips"],["192.0.2.25","2001:db8::1"])
        self.assertEqual(self.http.asked[-1][:2],("DELETE","/v3/auth/tokens"))
        with self.assertRaisesRegex(hosts.HostError,"changed"):
            self.enter("openstack",compute=dict(host="127.0.0.1",port=self.http.server_port,path="/v2.1",fingerprint=":".join(["AB"]*32)))
        self.assertEqual([x[0] for x in self.http.asked],["POST","DELETE"])

    def test_bad_inventory(self):
        for addr in [dict(host="test",port=0),dict(host="https://test:0")]:
            with self.assertRaisesRegex(hosts.HostError,"address"):
                hosts._where(dict(addr,platform="vmware"))
        with self.assertRaises(hosts.HostError):
            hosts._xml('<!DOCTYPE x><x/>'.encode("utf-16"))
        with self.assertRaisesRegex(hosts.HostError,"^version$"):
            hosts._xml(b'<?xml version="1.0" encoding="no-such-encoding"?><x/>')
        with patch.object(self.http,"repeat",True,create=True),self.assertRaisesRegex(hosts.HostError,"version"):
            self.enter("openstack")
        self.assertEqual(self.http.asked[-1][:2],("DELETE","/v3/auth/tokens"))

    def test_nutanix_pagination_without_total_matches(self):
        with patch.object(self.http,"nutanix_mode","nototal",create=True):
            got = self.enter("nutanix")
            self.assertEqual([(x["name"],x["on"],x["ips"]) for x in got],[("Web",True,["192.0.2.23"]),("Off",False,[])])
            self.assertEqual(len([x for x in self.http.asked if x[0]=="POST"]),3)
        with patch.object(self.http,"nutanix_mode","repeat",create=True):
            got = self.enter("nutanix")
            self.assertEqual([(x["name"],x["on"],x["ips"]) for x in got],[("Web",True,["192.0.2.23"])])
            self.assertEqual(len([x for x in self.http.asked if x[0]=="POST"]),2)

    def test_hyperv(self):
        key = "ssh-ed25519 "+"A"*68
        item = dict(id="h",name="Web",on=True,ips="192.0.2.26")
        results = iter([item,[],[dict(item,ips=["192.0.2.26","2001:db8::1"])]])
        def ssh(folder,m,command,password,**kwargs):
            self.assertEqual((m["user"],password),(USER,PASSWORD))
            self.assertEqual((Path(folder)/"known_hosts").read_text(),"study-hyperv "+key+"\n")
            script = base64.b64decode(command.split()[-1]).decode("utf-16le")
            self.assertIn("Get-VMNetworkAdapter",script)
            self.assertNotRegex(script,"Start-VM|Stop-VM|Set-VM")
            self.assertIn("machines=$items",script)
            return subprocess.CompletedProcess([],0,json.dumps(dict(machines=next(results))),"")
        with patch.object(machines,"scan",return_value=dict(hostkey=key,fingerprint=machines.fingerprint(key))),patch.object(machines,"once",side_effect=ssh) as once:
            self.assertEqual(self.enter("hyperv")[0]["ips"],["192.0.2.26"])
            self.assertEqual(self.enter("hyperv"),[])
            self.assertEqual(self.enter("hyperv")[0]["ips"],["192.0.2.26","2001:db8::1"])
            with self.assertRaisesRegex(hosts.HostError,"changed"):
                self.enter("hyperv",fingerprint="different")
            self.assertEqual(once.call_count,3)

    def test_it_leaves_and_changes_nothing(self):
        self.enter("vmware")
        self.assertIn("<Logout",self.http.asked[-1][2])
        said = "".join(x[2] for x in self.http.asked)
        for never in ("PowerOn","PowerOff","Destroy","Reconfig","Clone"):
            self.assertNotIn(never,said)
        self.enter("xen")
        self.assertIn("session.logout",self.http.asked[-1][2])

    def test_what_it_refuses(self):
        for platform in set(hosts.PLATFORMS)-{"hyperv"}:
            for more,error in ((dict(password="bad"),"wrong"),(dict(password=""),"wrong"),(dict(fingerprint=":".join(["AB"]*32)),"changed"),(dict(fingerprint=None),"changed")):
                with self.subTest(platform=platform,more=more),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                    self.enter(platform,**more)
                if error=="changed":
                    self.assertEqual(self.http.asked,[],"nothing is sent to another one")
        for body in (dict(platform="none",host="a"),dict(platform="vmware",host="a b"),dict(platform="vmware",host="x:0"),dict(platform="vmware",host=None),dict(platform=["vmware"],host="a")):
            with self.subTest(body=body),self.assertRaises(machines.MachineError):
                hosts.act(dict(body,action="find"))


class Inside(unittest.TestCase):
    """Containers are entered through the machine that holds them."""
    LIST = "@@I|docker|web|running|root|nginx:latest\n@@I|docker|old|exited|root|x\n@@I|docker|a;reboot|running|user|x\n@@I|kubectl|shop/web-1/app|Running|user|aaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaaa\n@@I|vm|My VM|running||192.0.2.30\n@@I|nope|x|running|user|\n@@I end\n"

    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/".machines"
        self.host = dict(id="srv",name="Server",host="192.0.2.10",port=22,user="study",hostkey="ssh-ed25519 "+"A"*68,source="added",caps=["files"],os="",hostname="",reset=False,seen=1,software=[])
        machines._write(machines._folder(self.folder)/"machines.json",json.dumps([self.host]))
        self.orders,self.bash = [],True

    def run_ssh(self,argv,input="",**more):
        order = argv[-1]
        self.orders.append(order)
        out = self.LIST if "@@I end" in input else "" if not self.bash else "@@M bash\n@@M user student\n@@M hostname web\n@@M os Debian\n@@M cap files\n@@M cap root\n@@M end\n"
        return subprocess.CompletedProcess(argv,0,out,"")

    def add(self,kind,name):
        return machines.add_inside(self.folder,"srv",kind,name,self.run_ssh)

    def test_the_list(self):
        got = machines.look_inside(self.folder,"srv",self.run_ssh)
        self.assertEqual([(x["kind"],x["name"],x["on"],x["host"]) for x in got],[("docker","web",True,""),("kubectl","shop/web-1/app",True,""),("vm","My VM",True,"192.0.2.30"),("docker","old",False,"")])

    def test_separate_podman_users(self):
        self.LIST = "@@I|podman|box|running|user|demo\n@@I|podman|box|running|root|demo\n@@I end\n"
        both = [machines.add_inside(self.folder,"srv","podman","box",self.run_ssh,sudo=s) for s in (False,True)]
        self.assertNotEqual(both[0]["id"],both[1]["id"])
        self.assertEqual(both[0]["inside_user"],"student")
        self.LIST = self.LIST.split("\n",1)[1]
        with self.assertRaises(machines.MachineError):
            machines.add_inside(self.folder,"srv","podman","box",self.run_ssh,sudo=False)

    def test_a_container_becomes_a_machine(self):
        m = self.add("docker","web")
        self.assertEqual((m["name"],m["inside"],m["caps"]),("web",dict(kind="docker",name="web",sudo=True),["files","root"]))
        machines.remote(self.folder,m,"true",root=True,run=self.run_ssh)
        self.assertEqual(self.orders[-2:],["sudo -n docker exec -i web bash -s","sudo -n docker exec -i -u 0 web bash -s"])
        self.assertEqual(self.add("kubectl","shop/web-1/app")["name"],"web-1")
        self.assertIn("kubectl exec -i -n shop web-1 -c app -- bash -s",self.orders[-1])
        self.assertIn("a"*64,self.orders[-1])
        with self.assertRaises(machines.MachineError):
            machines.add_inside(self.folder,"srv","kubectl","shop/web-1/app",self.run_ssh,cluster="f"*64)
        self.add("docker","web")
        self.assertEqual(len(machines.rows(self.folder)),3,"twice is the same one")
        self.assertEqual(machines.find(self.folder,"srv"),self.host)

    def test_what_it_refuses(self):
        for kind,name,error in (("docker","old","stopped"),("docker","a;reboot","unknown"),("docker","missing","unknown"),("vm","My VM","unknown"),(None,None,"unknown")):
            with self.subTest(name=name),self.assertRaisesRegex(machines.MachineError,"^"+error+"$"):
                self.add(kind,name)
        for inside in (dict(kind="docker",name="a b"),dict(kind="sh",name="a"),dict(kind="docker",name="-v"),dict(kind="kubectl",name="a/b")):
            with self.subTest(inside=inside),self.assertRaises(machines.MachineError):
                machines.within(inside)
        self.bash = False
        with self.assertRaisesRegex(machines.MachineError,"^nobash$"):
            self.add("docker","web")

    @GUEST
    def test_practice_ai_and_install_stay_in_container(self):
        import labs
        import provider
        import software
        m = self.add("docker","web")
        real = machines.remote
        def simulated(argv,input,**kwargs):
            self.orders.append(argv[-1])
            if "STATUS:" in input:
                out = "answer\nSTATUS:0\n"
            elif "@@M end" in input:
                out = "@@M cap systemd\n@@M cap root\n@@M reset yes\n@@M end\n"
            elif "@@M done" in input:
                out = "@@M done\n"
            else:
                return subprocess.run(["bash","-s"],input=input,env={"HOME":str(self.folder),"PATH":"/usr/bin:/bin"},**kwargs)
            return subprocess.CompletedProcess(argv,0,out,"")
        def inside(*args,**kw):
            kw["run"] = simulated
            return real(*args,**kw)
        lab = labs.validate(dict(id="demo",kind="exercise",title="demo",statement="demo",
            setup=[dict(type="file",path="sample",text="ready",mode="640")],
            checks=[dict(id="a",type="mode",path="sample",mode="640",label="sample")]))
        config = dict(mode="machine",machine=m["id"],caps=["files"],configured=True)
        remote = lambda script,timeout,root: inside(self.folder,m,script,timeout,root)
        self.assertTrue(labs.prepare(lab,config,remote)["ok"])
        self.assertEqual(labs.execute(lab,config,remote=remote)["result"],"passed")
        with patch.object(machines,"remote",side_effect=inside),patch.object(provider,"root",return_value=self.folder.parent):
            self.assertEqual(provider._machine(dict(machine=m["id"],kind="codex"),[]),"answer")
            got = software.install(self.folder,m["id"],software.order(dict(packages="tree")))
            self.assertNotIn("systemd",got["caps"])
            self.assertFalse(got["reset"])
            with self.assertRaisesRegex(machines.MachineError,"nosystemd"):
                software.install(self.folder,m["id"],software.order(dict(software=["docker"])))
        self.assertTrue(all("docker exec" in cmd for cmd in self.orders[-5:]))
        self.assertIn("-u 0 web",self.orders[-2])

    @GUEST
    def test_all_engines_and_guest_tools(self):
        with tempfile.TemporaryDirectory() as d:
            scripts = {
                "docker":"echo 'web|running|demo'", "podman":"echo 'box|running|demo'",
                "incus":"echo 'inc,RUNNING,CONTAINER,10.0.0.1'", "lxc":"echo 'lx,RUNNING,CONTAINER,10.0.0.2'",
                "pct":"echo VMID; echo '101 running sample'", "id":"echo 0",
                "kubectl":"echo 'dev pod api,web Running'", "oc":"echo 'dev pod api Running'",
                "k3s":"echo 'dev pod api Running'",
                "vmrun":'case "$1" in list) echo "/demo/a b.vmx";; getGuestIPAddress) echo 192.0.2.3;; esac',
                "virsh":'case "$*" in *domifaddr*) echo "eth0 mac ipv4 192.0.2.4/24";; *domstate*) echo running;; *) echo guest;; esac',
                "VBoxManage":'case "$1" in list) echo \'"Test" {x}\';; guestproperty) echo "Value: 192.0.2.5";; esac',
            }
            for name,script in scripts.items():
                tool = Path(d)/name
                tool.write_text("#!/bin/bash\n"+script+"\n")
                tool.chmod(0o755)
            for name in ("timeout","sed","awk","head","grep","sha256sum"):
                (Path(d)/name).symlink_to(shutil.which(name))
            done = subprocess.run([shutil.which("bash")],input=machines.INSIDE,capture_output=True,text=True,env={"PATH":d},timeout=20)
            self.LIST = done.stdout
            rows = machines.look_inside(self.folder,"srv",self.run_ssh)
            self.assertEqual({x["host"] for x in rows if x["kind"]=="vm"},{"192.0.2.3","192.0.2.4","192.0.2.5"})
            self.assertEqual({x["kind"] for x in rows},set(machines.ENGINES)|{"vm"})
            for item in rows:
                if item["kind"]!="vm":
                    self.add(item["kind"],item["name"])
                    self.assertIn(item["kind"]+" ",self.orders[-1])
                    self.assertIn("exec",self.orders[-1])

    @GUEST
    def test_the_script_reads_a_real_shell(self):
        with tempfile.TemporaryDirectory() as d:
            fake = Path(d)/"docker"
            fake.write_text("#!/bin/bash\necho 'web|running|nginx'\n")
            fake.chmod(0o755)
            for tool in ("timeout","sed","awk","head"):
                (Path(d)/tool).symlink_to(shutil.which(tool))
            done = subprocess.run([shutil.which("bash")],input=machines.INSIDE,capture_output=True,text=True,env={"PATH":d},timeout=20)
            self.assertEqual((done.stdout,done.stderr),("@@I|docker|web|running|user|nginx\n@@I end\n",""))


if __name__=="__main__":
    unittest.main()
