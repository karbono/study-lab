"""A fresh installation: its own access key, the language of each browser and no private course."""
from pathlib import Path
import os
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from unittest.mock import patch

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"core"))
import server
import catalog


class OwnKey(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/"progress"

    def test_made_once_and_private(self):
        env = {"STUDY_AUTO_KEY":"1"}
        path = server.own_key(self.folder,env)
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        key = path.read_text()
        self.assertGreaterEqual(len(key.strip()),server.MIN_TOKEN)
        self.assertEqual(server.own_key(self.folder,env),path)
        self.assertEqual(path.read_text(),key)
        self.assertEqual([p.name for p in self.folder.iterdir()],[".access-key"])
        self.assertEqual(server.load_token({"STUDY_API_TOKEN_FILE":str(path)})[0],key.strip())

    def test_a_missing_connector_is_named_in_both_languages(self):
        self.assertEqual(server.connector_notice([]), "")
        notice = server.connector_notice(["pg8000", "oracledb"])
        self.assertIn("Missing connector", notice)
        self.assertIn("Falta el conector", notice)
        self.assertIn("pg8000", notice)
        self.assertIn("oracledb", notice)

    def test_only_when_asked_and_without_a_token(self):
        for env in ({},{"STUDY_AUTO_KEY":"0"},{"STUDY_AUTO_KEY":"1","STUDY_API_TOKEN":"x"*20},{"STUDY_AUTO_KEY":"1","STUDY_API_TOKEN_FILE":"/x"}):
            self.assertIsNone(server.own_key(self.folder,env))
        self.assertFalse(self.folder.exists())

    def test_a_disk_without_hard_links(self):
        with patch.object(server.os,"link",side_effect=PermissionError):
            path = server.own_key(self.folder,{"STUDY_AUTO_KEY":"1"})
        self.assertEqual(path.stat().st_mode & 0o777,0o600)
        self.assertGreaterEqual(len(path.read_text().strip()),server.MIN_TOKEN)

    def test_an_empty_file_is_made_again(self):
        self.folder.mkdir()
        (self.folder/".access-key").touch()
        self.assertGreaterEqual(len(server.own_key(self.folder,{"STUDY_AUTO_KEY":"1"}).read_text().strip()),server.MIN_TOKEN)

    def test_the_log_says_where_and_never_the_key(self):
        env = {k:v for k,v in os.environ.items() if not k.startswith(("STUDY_","RHCSA_"))}
        env.update(STUDY_AUTO_KEY="1",STUDY_LANGUAGE="auto",STUDY_COURSES_DIR=str(self.folder/"none"),PYTHONPATH=str(BASE/"core"))
        code = ("import sys,server\n"
                "server.ThreadingHTTPServer=type('S',(),dict(__init__=lambda s,*a:None,serve_forever=lambda s:None))\n"
                "sys.argv=['x','0']\nserver.main()")
        env["STUDY_PROGRESS_DIR"] = str(self.folder)
        first,second = (subprocess.run([sys.executable,"-c",code,str(self.folder)],env=env,capture_output=True,text=True,timeout=30) for _ in range(2))
        self.assertEqual((first.returncode,second.returncode),(0,0),first.stderr+second.stderr)
        key = (self.folder/".access-key").read_text().strip()
        for r in (first,second):
            self.assertNotIn(key,r.stdout+r.stderr)
            self.assertIn(".access-key",r.stdout)


class Pages(unittest.TestCase):
    def serve(self):
        http = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        self.addCleanup(http.server_close)
        self.addCleanup(http.shutdown)
        return f"http://127.0.0.1:{http.server_port}"

    def test_language_of_the_browser(self):
        base = self.serve()
        for auto,want in ((True,b"navigator.language"),(False,b'"es"')):
            with patch.multiple(catalog,AUTO=auto,LANGUAGE="en" if auto else "es"):
                with urllib.request.urlopen(base+"/language-default.js",timeout=5) as r:
                    self.assertIn(want,r.read())

    def test_key_is_never_served(self):
        with tempfile.TemporaryDirectory() as temp, patch.multiple(server,PROGRESS=Path(temp),API_MODE="open"):
            server.own_key(temp,{"STUDY_AUTO_KEY":"1"})
            base = self.serve()
            for path in ("/progress/.access-key","/.access-key","/portable/../progress/.access-key"):
                with self.assertRaises(urllib.error.HTTPError):
                    urllib.request.urlopen(base+path,timeout=5)

    def test_exam_without_its_module(self):
        with patch.object(server,"exam",None):
            self.assertEqual(server.run_exam({"action":"new"})[0],503)


if __name__=="__main__":
    unittest.main()
