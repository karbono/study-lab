"""Local diagnostics and a TLS delivery between two independent installations."""
import http.client
import json
import os
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"core"))
import mailbox
import reports
import server


def row(**kw):
    return dict(dict(version="1.0.4",system="Linux",browser="Chrome 156",screen="360x820",
                     language="es",theme="dark",view="academy",type="TypeError",message="Invalid type",
                     stack=["app.js:42"],count=1,date=1798419187),**kw)


def packet(**kw):
    return dict(event=secrets.token_hex(16),installation="a"*32,report=row(**kw))


class Reports(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        for ctx in (patch.object(reports,"ROOT",self.root/".reports"),patch.object(reports,"INBOX",self.root/"box"),
                    patch.dict(os.environ,STUDY_REPORTS_URL="https://localhost/api/reports/in",STUDY_REPORTS_INBOX=""),
                    patch.object(reports,"_hits",{})):
            ctx.start()
            self.addCleanup(ctx.stop)

    def test_allowed_fields_and_backup(self):
        private = "/users/student/key C:\\secret student@example.invalid 203.0.113.8 answer=secret token=abc"
        try:
            raise ValueError(private)
        except ValueError:
            reports.failure("ai")
        reports.failure("ai",ValueError(private))
        saved = reports.read()
        self.assertEqual(saved["rows"][0]["count"],2)
        for part in private.split():
            self.assertNotIn(part,json.dumps(saved))
        for field in [*row(),"password"]:
            with self.assertRaises(ValueError):
                reports.accept(reports.encode(packet(**{field:[private] if field=="stack" else private})))
        self.assertEqual({},server.backup._gather(self.root/"courses",self.root,self.root/"covers"))
        with patch.object(reports,"write",side_effect=OSError(private)):
            reports.failure("backup",RuntimeError(private))

    def test_consent_cut_and_retry(self):
        with patch.object(reports,"send",side_effect=[ssl.SSLCertVerificationError(),204]) as send:
            reports.remember(row())
            reports.deliver()
            reports.deliver()
            send.assert_not_called()
            choice = reports.settings(dict(action="choose",yes=True),True)
            self.assertFalse(reports.deliver())
            manual = row(type="Grade",message="Disputed grade",question="Example",reference="Yes",answer="No")
            reports.remember(manual,share="")
            self.assertFalse(reports.deliver())
            reports.remember(manual,share=choice["grant"])
            self.assertFalse(reports.deliver())
            self.assertFalse(reports.deliver())
            self.assertEqual(send.call_count,1)
            with patch.object(time,"time",return_value=time.time()+40):
                self.assertTrue(reports.deliver())
            self.assertEqual(send.call_args_list[0],send.call_args_list[1])
            reports.remember(row())
            reports.settings(dict(action="choose",yes=False),True)
            self.assertNotIn("installation",reports.read())
            self.assertFalse(reports.deliver())
            self.assertEqual(send.call_count,2)
        for url in ("","http://localhost"):
            os.environ["STUDY_REPORTS_URL"] = url
            self.assertFalse(reports.settings(dict(action="status"),True)["configured"])

    def test_a_notice_nobody_accepts_does_not_hold_back_the_rest(self):
        reports.settings(dict(action="choose",yes=True),True)
        for i in range(3):
            reports.remember(row(stack=[f"app.js:{i}"],date=int(time.time())+1))
        data = reports.read()
        data["queue"][1]["report"]["view"] = "not a page of this version"
        reports.write(data)
        with patch.object(reports,"send",side_effect=[400,204]) as send:
            self.assertFalse(reports.deliver())
            self.assertFalse(reports.deliver())
            self.assertTrue(reports.deliver())
            self.assertEqual(send.call_count,2)
        self.assertEqual(reports.read()["queue"],[])
        (reports.ROOT/"local").write_bytes(b"{cut")
        self.assertEqual(reports.settings(dict(action="list"),True)["rows"],[])

    def test_limits(self):
        with patch.object(time,"monotonic",return_value=60):
            for i in range(6):
                for _ in range(20):
                    self.assertTrue(reports.allowed(str(i)))
                self.assertFalse(reports.allowed(str(i)))
            self.assertFalse(reports.allowed("new"))
        with patch.object(time,"monotonic",return_value=120):
            self.assertTrue(reports.allowed("new"))
        with self.assertRaises(ValueError):
            reports.accept(b" "*16385)
        with self.assertRaises(ValueError):
            reports.accept(reports.encode(packet(type="Grade",message="Disputed grade",question="<b>",reference="",answer="")))
        for i in range(202):
            raw = reports.encode(packet(stack=["app.js:"+str(i)]))
            reports.accept(raw)
        reports.accept(raw)
        self.assertEqual(len(reports.read("inbox")),200)
        for i in range(85):
            reports.remember(row(stack=["app.js:"+str(i)]))
        self.assertEqual(len(reports.read()["rows"]),80)

    def serve(self,tls=False,box=False):
        srv = mailbox.Server(("127.0.0.1",0),mailbox.Handler) if box else server.Server(("127.0.0.1",0),server.Handler)
        if tls:
            cert,key = self.root/"cert",self.root/"key"
            subprocess.run(["openssl","req","-x509","-newkey","rsa:2048","-nodes","-days","1",
                            "-subj","/CN=localhost","-addext","subjectAltName=DNS:localhost",
                            "-keyout",key,"-out",cert],check=True,capture_output=True,timeout=10)
            ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            ctx.load_cert_chain(cert,key)
            srv.socket = ctx.wrap_socket(srv.socket,server_side=True)
            os.environ["SSL_CERT_FILE"] = str(cert)
        self.addCleanup(srv.server_close)
        threading.Thread(target=srv.serve_forever,daemon=True).start()
        self.addCleanup(srv.shutdown)
        return srv.server_port

    def post(self,port,path,data,auth=False,tls=False):
        cls = http.client.HTTPSConnection if tls else http.client.HTTPConnection
        c = cls("localhost",port,timeout=5)
        try:
            headers = {"Content-Type":"application/json"}
            if auth:
                headers["Authorization"] = "Bearer "+server.TOKEN
            c.request("POST","/api/reports"+path,data if isinstance(data,bytes) else reports.encode(data),headers)
            r = c.getresponse()
            return r.status,r.read()
        finally:
            c.close()

    def test_single_public_route(self):
        with patch.object(server,"API_MODE","auth"),patch.object(server,"TOKEN","t"*24):
            # The academy has no open door, and without a folder it has no page either.
            port = self.serve()
            for path in ("/in","","/inbox"):
                self.assertEqual(self.post(port,path,packet())[0],401)
            self.assertEqual(self.post(port,"/inbox",dict(action="list"),True)[0],404)
            port = self.serve(box=True)
            for path in ("","/inbox","/in/","/in?x=1"):
                self.assertEqual(self.post(port,path,dict(action="list")),(404,b""))
            for method in ("GET","HEAD","PUT","OPTIONS"):
                c = http.client.HTTPConnection("localhost",port,timeout=5)
                c.request(method,mailbox.ROUTE)
                r = c.getresponse()
                self.assertEqual((r.status,r.read(),r.getheader("Server")),(501,b"",None))
                c.close()
            with patch.object(reports,"accept",side_effect=OSError):
                self.assertEqual(self.post(port,"/in",packet()),(503,b""))
            self.assertEqual(self.post(port,"/in",b" "*16385),(413,b""))
            self.assertEqual(self.post(port,"/in",{}),(400,b""))
            data = packet()
            for _ in range(2):
                self.assertEqual(self.post(port,"/in",data),(204,b""))
            self.assertEqual(len(reports.read("inbox")),1)

    @unittest.skipUnless(shutil.which("openssl"),"TLS fixture needs openssl")
    def test_two_servers(self):
        # The child has a separate progress directory, a real sender and a failing request.
        with patch.object(server,"API_MODE","auth"),patch.object(server,"TOKEN","t"*24):
            receiver,academy = self.serve(True,True),self.serve()
            os.environ["STUDY_REPORTS_INBOX"]=str(self.root/"box")
            env = dict(os.environ,STUDY_PROGRESS_DIR=str(self.root/"student"),
                       STUDY_REPORTS_URL=f"https://localhost:{receiver}/api/reports/in",
                       STUDY_REPORTS_INBOX="",STUDY_API_TOKEN=server.TOKEN,STUDY_UPDATES="0")
            code = """
import server,reports
class Student(server.Handler):
    def do_GET(self):
        raise RuntimeError('private answer')
s=server.Server(('127.0.0.1',0),Student)
reports.start()
print(s.server_port,flush=True)
s.serve_forever()
"""
            child = subprocess.Popen([sys.executable,"-c",code],cwd=BASE/"core",env=env,
                                     stdout=subprocess.PIPE,stderr=subprocess.DEVNULL)
            try:
                port = int(child.stdout.readline())
                self.assertEqual(self.post(port,"",dict(action="choose",yes=True),True)[0],200)
                c = http.client.HTTPConnection("localhost",port,timeout=4)
                c.request("GET","/api/ai",headers={"Authorization":"Bearer "+server.TOKEN})
                with self.assertRaises(http.client.RemoteDisconnected):
                    c.getresponse()
                c.close()
                for _ in range(80):
                    if reports.read("inbox"):
                        break
                    time.sleep(.1)
                status,body = self.post(academy,"/inbox",dict(action="list"),True)
                self.assertEqual(status,200)
                entry, = json.loads(body)
                self.assertEqual(entry["report"]["type"],"RuntimeError")
                self.assertEqual(entry["report"]["view"],"ai")
                self.assertNotIn(b"private answer",body)
                _,body = self.post(academy,"/inbox",dict(action="resolve",key=entry["key"]),True)
                self.assertTrue(json.loads(body)[0]["resolved"])
                # The same failure again opens it.
                reports.accept(reports.encode(dict(event="b"*32,installation="c"*32,report=entry["report"])))
                again = [x for x in reports.inbox(dict(action="list")) if x["key"]==entry["key"]]
                self.assertEqual(len(again),2)
                self.assertFalse(again[-1]["resolved"])
            finally:
                child.terminate()
                child.wait(timeout=5)
                child.stdout.close()

    def test_launcher(self):
        shutil.copy(BASE/"study",self.root/"study")
        (self.root/"core").mkdir()
        shutil.copy(BASE/"core/VERSION",self.root/"core/VERSION")
        docker = self.root/"docker"
        docker.write_text("""#!/bin/sh
case "$*" in
  --version) echo 'Docker version 27.1.1, build private';;
  *ps*) echo exited;;
  *logs*) echo '  File "/private/server.py", line 37, in private'
          echo 'ValueError: student@example.invalid private key'
          echo 'private answer 203.0.113.8';;
esac
""")
        docker.chmod(0o700)
        for command in ("informe","report"):
            r = subprocess.run(["sh","study",command],cwd=self.root,capture_output=True,check=True,
                               timeout=5,text=True,env=dict(os.environ,PATH=str(self.root)+":"+os.environ["PATH"]))
            data = (self.root/r.stdout.strip()).read_text()
            for word in ("private","answer","203.0","student","key"):
                self.assertNotIn(word,data)
            for word in ("27.1.1","exited","server.py:37","ValueError"):
                self.assertIn(word,data)

    def test_redirect_is_never_followed(self):
        with patch.object(http.client,"HTTPSConnection") as https:
            https.return_value.getresponse.return_value.status = 302
            self.assertEqual(reports.send(reports.endpoint(),packet()),302)
            self.assertEqual(https.return_value.request.call_count,1)
