"""The whole way of a new version: look, check the signature, try it apart, change, fail and return."""
import hashlib
import io
import json
import os
from pathlib import Path
import shutil
import signal
import socket
import subprocess
import sys
import tarfile
import tempfile
import time
import unittest
from unittest.mock import patch
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core")]
import update

TOKEN = "a-key-for-the-tests-0000"


class PrivateVersion(unittest.TestCase):
    def test_local_label_does_not_change_release_order(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(update,"CODE",Path(tmp)), patch.object(update,"BASE",Path(tmp)), patch.object(update,"PLACE",Path(tmp)/"progress"), patch.object(update,"version",return_value="1.0.5"):
            label = Path(tmp)/"core"/"PRIVATE_VERSION"
            label.parent.mkdir()
            self.assertEqual(update.status()["privateVersion"],"")
            for value in ("1.0.5.1","1.0.5.12","1.0.4.2","1.0.5.0","1.0.5.bad"):
                label.write_text(value+"\n")
                self.assertEqual(update.status()["privateVersion"],value if value in ("1.0.5.1","1.0.5.12") else "")
            label.write_text("1.0.5.1")
            update._write("latest.json",dict(version="1.0.6",runtime=2,notes={},date="2026-12-29",size=100))
            state = update.status()
            self.assertEqual((state["version"],state["privateVersion"],state["latest"]["version"]),("1.0.5","1.0.5.1","1.0.6"))
            self.assertEqual(state["privateNotes"],{})
            notes = Path(tmp)/"core"/"PRIVATE_NOTES.json"
            notes.write_text('{"es":["Cambio privado"],"en":["Private change"],"extra":["x"]}')
            self.assertEqual(update.status()["privateNotes"],{"es":["Cambio privado"],"en":["Private change"]})
            notes.write_text('{"es":[{"title":"Vídeos","items":["Sin límite"]}],"en":[{"title":"Videos","items":["No cap"]}]}')
            self.assertEqual(update.status()["privateNotes"],{"es":[{"title":"Vídeos","items":["Sin límite"]}],"en":[{"title":"Videos","items":["No cap"]}]})
            self.assertEqual(update.number("1.0.5.1"),(0,0,0))


@unittest.skipUnless(shutil.which("ssh-keygen"),"needs ssh-keygen")
class Updates(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work = tempfile.TemporaryDirectory()
        w = cls.w = Path(cls.work.name)
        for name in ("mine","other"):
            subprocess.run(["ssh-keygen","-q","-t","ed25519","-N","","-f",str(w/name)],check=True)
        # An installation of its own, which trusts the key of this test.
        cls.app = w/"app"
        for name in ("core","providers","examples"):
            shutil.copytree(ROOT/name,cls.app/name,ignore=shutil.ignore_patterns("__pycache__"))
        (cls.app/"courses").mkdir()
        code = cls.app/"core"/"update.py"
        text = code.read_text().replace(update.SIGNER,"study-lab "+" ".join((w/"mine.pub").read_text().split()[:2]))
        code.write_text(text)
        (cls.app/"core"/"VERSION").write_text("1.0.0\n")

    @classmethod
    def tearDownClass(cls):
        cls.work.cleanup()

    def setUp(self):
        self.shelf = Path(tempfile.mkdtemp(dir=self.w))
        self.progress = Path(tempfile.mkdtemp(dir=self.w))
        (self.progress/"linux.json").write_text('{"version":1}')
        self.server = None

    def tearDown(self):
        if self.server and self.server.poll() is None:
            self.server.send_signal(signal.SIGTERM)
            self.server.wait(20)

    def publish(self,version,key="mine",change=None,extra=None,**meta):
        packed = io.BytesIO()
        with tarfile.open(fileobj=packed,mode="w:gz",compresslevel=1) as tar:
            for f in sorted(self.app.rglob("*")):
                name = f.relative_to(self.app).as_posix()
                if name.split("/")[0] not in ("core","providers","examples") or not f.is_file() or "__pycache__" in name:
                    continue
                data = f.read_bytes()
                if name=="core/VERSION":
                    data = (version+"\n").encode()
                if change:
                    data = change(name,data)
                m = tarfile.TarInfo(name)
                m.size = len(data)
                tar.addfile(m,io.BytesIO(data))
            if extra:
                tar.addfile(extra)
        raw = packed.getvalue()
        (self.shelf/"study-lab.tar.gz").write_bytes(raw)
        row = dict(dict(version=version,date="2026-12-25",runtime=update.RUNTIME,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw),notes={"es":["Algo"],"en":["Something"]}),**meta)
        (self.shelf/"release.json").write_text(json.dumps(row))
        (self.shelf/"release.json.sig").unlink(missing_ok=True)
        subprocess.run(["ssh-keygen","-q","-Y","sign","-f",str(self.w/key),"-n","study-lab-release",str(self.shelf/"release.json")],check=True,capture_output=True)

    def start(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            self.port = s.getsockname()[1]
        env = {k:v for k,v in os.environ.items() if not k.startswith("STUDY_")}
        env.update(STUDY_API_TOKEN=TOKEN,STUDY_PROGRESS_DIR=str(self.progress),STUDY_UPDATE_SOURCE=str(self.shelf),PYTHONDONTWRITEBYTECODE="1")
        self.server = subprocess.Popen([sys.executable,str(self.app/"core"/"start.py"),str(self.port)],env=env,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        self.until(lambda:self.call())

    def call(self,action=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}/api/update",json.dumps({"action":action}).encode() if action else None,{"Authorization":"Bearer "+TOKEN,"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(r,timeout=10) as answer:
                return json.load(answer)
        except urllib.error.HTTPError as error:
            return json.load(error)
        except OSError:
            return None

    def until(self,get,seconds=60):
        end = time.time()+seconds
        while time.time()<end:
            if found := get():
                return found
            time.sleep(0.2)
        self.fail("Timed out")

    def after(self,action):
        """Do it and wait until it is done or refused."""
        self.assertNotIn("Login",str(self.call(action)))
        return self.until(lambda:(lambda s:s if s and "version" in s and not s["step"] else None)(self.call()))

    @unittest.skipUnless(sys.platform=="linux","the server and the practice machines are always Linux")
    def test_update_and_return(self):
        self.publish("1.1.0")
        # Left by an update that a power cut stopped.
        (self.progress/".app"/".new-half"/"core").mkdir(parents=True)
        (self.progress/".app"/".new-copy").write_bytes(b"half")
        self.start()
        self.assertEqual(self.call("check")["latest"]["version"],"1.1.0")
        now = self.after("install")
        self.assertEqual((now["version"],now["latest"],now["previous"],now["failed"]),("1.1.0",None,"1.0.0",""))
        self.assertEqual((self.progress/"linux.json").read_text(),'{"version":1}')
        self.assertEqual([p.name for p in (self.progress/".app").iterdir() if p.name.startswith(".new")],[])
        with tarfile.open(self.progress/".app"/"before.tar.gz") as tar:
            self.assertEqual(tar.getnames(),["linux.json"])
        self.until(lambda:not json.loads((self.progress/".app"/"current.json").read_text())["trial"])
        now = self.after("back")
        self.assertEqual((now["version"],now["latest"]["version"]),("1.0.0","1.1.0"))

    def test_the_new_one_falls_and_the_old_one_returns(self):
        # It passes the trial apart and fails with the data of this installation.
        self.publish("1.2.0",change=lambda name,data:data.replace(b"def main():",b"def main():\n    if (PROGRESS/'linux.json').exists(): sys.exit(3)",1) if name=="core/server.py" else data)
        self.start()
        self.call("check")
        self.call("install")
        now = self.until(lambda:(lambda s:s if s and s.get("failed") else None)(self.call()),90)
        self.assertEqual((now["version"],now["failed"]),("1.0.0","1.2.0"))

    def test_what_is_refused(self):
        self.start()
        broken = lambda name,data:b"raise SystemExit(1)" if name=="core/server.py" else data
        link = tarfile.TarInfo("core/link"); link.type = tarfile.SYMTYPE; link.linkname = "/etc/passwd"
        for want,make in (("signature",lambda:self.publish("1.3.0",key="other")),("broken",lambda:self.publish("1.3.0",sha256="0"*64)),("runtime",lambda:self.publish("1.3.0",runtime=update.RUNTIME+1)),
                          ("broken",lambda:self.publish("1.3.0",change=broken)),("broken",lambda:self.publish("1.3.0",extra=tarfile.TarInfo("../out"))),("broken",lambda:self.publish("1.3.0",extra=link)),
                          ("broken",lambda:self.publish("1.3.0",extra=tarfile.TarInfo("progress/linux.json"))),("latest",lambda:self.publish("0.9.0"))):
            make()
            now = self.after("install")
            self.assertEqual((now["version"],now["error"]),("1.0.0",want))
        # Changed after it was signed.
        self.publish("1.3.0")
        (self.shelf/"release.json").write_text((self.shelf/"release.json").read_text().replace("1.3.0","1.4.0"))
        self.assertEqual(self.call("check")["error"],"signature")
        self.assertEqual([p.name for p in (self.progress/".app").iterdir() if p.name.startswith(".new")],[])

    def test_an_edition_with_its_own_course_stays(self):
        own = self.app/"core"/"web"/"logic.js"
        self.publish("1.3.0")
        existed = own.exists()
        if existed:
            self.skipTest("this edition has it")
        own.write_text("")
        self.addCleanup(own.unlink)
        self.start()
        now = self.after("install")
        self.assertEqual((now["version"],now["error"]),("1.0.0","broken"))

    def test_returning_waits_for_nobody(self):
        with patch.dict(os.environ,{"STUDY_LAUNCHER":"1","STUDY_UPDATES":"1"}),update._lock,self.assertRaisesRegex(update.UpdateError,"busy"):
            update.back()

    def test_a_server_that_does_not_update_itself_is_not_left_busy(self):
        import server
        update._state.update(step="",error="")
        for env in ({"STUDY_LAUNCHER":"0"},{"STUDY_LAUNCHER":"1","STUDY_UPDATES":"0"}):
            with self.subTest(env=env),patch.dict(os.environ,env),patch.object(server,"machine_folder",return_value=self.progress/".machines"):
                for action in ("install","back"):
                    with self.assertRaisesRegex(update.UpdateError,"manual"):
                        server.change_version(action)
                self.assertEqual(update._state["step"],"")

    def test_two_windows_do_not_change_it_at_once(self):
        import server,threading
        update._state.update(step="",error="")
        started,said = [],[]
        gate = threading.Barrier(6)
        def go(action):
            gate.wait()
            try:
                server.change_version(action); said.append("yes")
            except update.UpdateError as error:
                said.append(str(error))
        with patch.dict(os.environ,{"STUDY_LAUNCHER":"1","STUDY_UPDATES":"1"}),patch.object(server,"machine_folder",return_value=self.progress/".machines"), \
             patch.object(update,"install",side_effect=lambda done:started.append(1)),patch.object(update,"back",side_effect=lambda:update._step("restart")),patch.object(server,"restart",lambda:started.append(1)):
            crowd = [threading.Thread(target=go,args=(a,)) for a in ("install","back")*3]
            [t.start() for t in crowd]; [t.join() for t in crowd]
        self.assertEqual(sorted(said),["busy"]*5+["yes"])
        update._state.update(step="",error="")

    def test_terminal_and_image(self):
        place = self.progress/".app"
        for name in ("1.1.0","1.5.0"):
            (place/name/"core").mkdir(parents=True)
            (place/name/"core"/"VERSION").write_text(name)
            (place/name/"core"/"server.py").write_text("")
        (place/"current.json").write_text('{"version":"1.5.0"}')
        self.assertEqual(update.choose(self.app,place),place/"1.5.0")
        (place/"current.json").write_text('{"version":"9.0.0"}')
        self.assertEqual(update.choose(self.app,place),self.app)
        # Somebody built a newer image: the old package no longer counts.
        (place/"current.json").write_text('{"version":"1.0.0"}')
        self.assertEqual(update.choose(self.app,place),self.app)


if __name__=="__main__":
    unittest.main()
