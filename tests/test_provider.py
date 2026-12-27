"""All traffic goes to loopback or a fake SSH transport."""
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

CORE = Path(__file__).resolve().parents[1]/"core"
sys.path[:0] = [str(CORE),str(CORE/"ai")]
import backup
import machines
import provider


class Fake(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def do_GET(self):
        self.send_response(200)
        self.end_headers()
        self.wfile.write(b'{"data":[{"id":"demo"}]}')

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        self.server.calls.append(body)
        mode = self.server.mode
        if mode=="slow":
            time.sleep(.25)
            return
        if mode=="cut":
            return
        if mode=="retry" and "temperature" in body:
            mode = 400
        self.send_response(mode if isinstance(mode,int) else 200)
        if mode==302:
            self.send_header("Location","/v1/models")
        if mode=="large":
            self.send_header("Content-Length",str(provider.MAX+1))
        self.end_headers()
        answer = self.headers.get("Authorization") if mode=="echo" or isinstance(mode,int) else self.server.answer
        self.wfile.write(json.dumps(dict(choices=[dict(message=dict(content=answer))])).encode())


class Fixture(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        env = patch.dict(os.environ,dict(STUDY_PROGRESS_DIR=folder.name,STUDY_AI_URL="",STUDY_GGUF="",STUDY_EMBED_MODEL=""))
        env.start()
        self.addCleanup(env.stop)
        s = self.server = ThreadingHTTPServer(("127.0.0.1",0),Fake)
        s.calls,s.mode,s.answer = [],None,"4"
        threading.Thread(target=s.serve_forever,args=(.01,),daemon=True).start()
        self.addCleanup(s.server_close)
        self.addCleanup(s.shutdown)
        self.body = dict(kind="api",model="demo",url=f"http://127.0.0.1:{s.server_port}/v1",key="dummy-abcd",action="test")


class Provider(Fixture):
    def test_private(self):
        self.assertEqual(provider.act(dict(self.body,action="models"))["models"],["demo"])
        self.assertEqual(provider.current()["kind"],"off")
        state = provider.act(dict(self.body,action="save"))
        self.assertNotIn(self.body["key"],json.dumps(state))
        self.assertEqual(state["suffix"],"abcd")
        self.assertEqual((self.root/".ai").stat().st_mode & 0o777,0o700)
        self.assertEqual((self.root/".ai/provider.json").stat().st_mode & 0o777,0o600)
        (self.root/"course.json").write_text("{}")
        self.assertEqual(list(backup._gather(self.root/"courses",self.root,self.root/"covers")),["progress/course.json"])
        self.assertFalse(provider.candidate(dict(self.body,url="https://example.org",key="",reuse=True))["key"])
        os.environ.update(STUDY_AI_URL=self.body["url"],STUDY_AI_MODEL="env")
        self.assertEqual(provider.act(dict(action="disconnect"))["kind"],"off")

    def test_addresses(self):
        for url in ["http://example.org","https://169.254.169.254","http://169.254.169.254","http://localhost@evil","https://[::ffff:127.0.0.1]"]:
            with self.assertRaisesRegex(provider.Problem,"address"):
                provider.candidate(dict(self.body,url=url))
        for url in ["http://[fd01::1]","http://10.1.1.1","http://host.docker.internal"]:
            provider.candidate(dict(self.body,url=url,lan=True))
        # A private address has to be chosen as such, and a name of the network may only lead to one.
        for url in ["http://10.1.1.1","https://10.1.1.1","http://ollama:11434/v1"]:
            with self.assertRaisesRegex(provider.Problem,"address"):
                provider.candidate(dict(self.body,url=url))
        provider.candidate(dict(self.body,url="http://ollama:11434/v1",lan=True))
        with patch("socket.getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("93.184.216.34",80))]):
            with self.assertRaisesRegex(provider.Problem,"address"):
                provider.act(dict(self.body,url="http://ollama:11434/v1",lan=True))
        with patch("socket.getaddrinfo",return_value=[(socket.AF_INET,socket.SOCK_STREAM,6,"",("10.23.1.2",443))]):
            with self.assertRaisesRegex(provider.Problem,"address"):
                provider.act(dict(self.body,url="https://example.org"))

    def test_failures(self):
        for mode,reason in [(302,"address"),(401,"key"),(429,"quota"),(404,"model"),("large","invalid"),("cut","network"),("echo","invalid")]:
            self.server.mode = mode
            with self.assertRaisesRegex(provider.Problem,"^"+reason+"$"):
                provider.act(self.body)
        self.server.mode = "slow"
        with patch.object(provider,"TIMEOUT",.05),self.assertRaisesRegex(provider.Problem,"timeout"):
            provider.act(self.body)

    def test_retry(self):
        self.server.mode = "retry"
        self.assertEqual(provider.act(self.body)["answer"],"4")
        self.assertIn("max_completion_tokens",self.server.calls[-1])
        self.assertNotIn("temperature",self.server.calls[-1])
        self.assertEqual(provider.status()["used"],2)  # both of them reached the service

    def test_settings_of_the_server(self):
        os.environ.update(STUDY_AI_URL="http://ollama:11434/v1",STUDY_AI_MODEL="m")
        self.assertEqual((provider.current()["kind"],provider.current()["lan"]),("api",True))
        os.environ["STUDY_AI_URL"] = "https://api.example.org/v1"
        self.assertFalse(provider.current()["lan"])
        os.environ["STUDY_AI_URL"] = "http://169.254.169.254/v1"
        self.assertEqual(provider.current()["warning"],"address")

    def test_concurrent(self):
        provider.act(dict(self.body,action="save",limit=1))
        def trial(_):
            try:
                return provider.act(self.body)["answer"]
            except provider.Problem as e:
                return str(e)
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(trial,range(2)),["4","daily"])

    def test_machine(self):
        for kind in provider.COMMANDS:
            with patch.object(machines,"find",return_value={"id":"m"}), patch.object(machines,"remote",return_value="4\nSTATUS:0\n") as remote:
                body = dict(action="test",kind=kind,machine="m")
                self.assertEqual(provider.act(body)["answer"],"4")
                script = remote.call_args.args[2]
                self.assertNotIn("2 + 2",script)
                self.assertIn("read-only" if kind=="codex" else '--tools ""',script)
                remote.return_value = "missing"
                with self.assertRaisesRegex(provider.Problem,"missing"):
                    provider.act(body)
