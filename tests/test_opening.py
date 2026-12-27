"""How the page travels: compressed, kept by the browser under the mark of its content, and never an old one."""
import gzip
import http.client
import os
from pathlib import Path
import re
import shutil
import socket
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

BASE = Path(__file__).parents[1]
sys.path.insert(0,str(BASE/"core"))

import server

catalog = server.catalog


class Opening(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        shutil.copytree(next(p for p in (BASE/"courses/linux-demo",BASE/"tests/courses/linux-demo") if p.is_dir()),cls.root/"courses/linux-demo")
        shutil.copytree(server.WEB,cls.root/"web")
        for mod,values in ((catalog,dict(ROOT=cls.root/"courses",INBOX=cls.root/"inbox",courses={},metadata={},drafts={},store=None)),
                           (server,dict(PROGRESS=cls.root/"progress",WEB=cls.root/"web",API_MODE="open"))):
            ctx = patch.multiple(mod,**values)
            ctx.start()
            cls.addClassCleanup(ctx.stop)
        catalog.init()
        cls.http = server.Server(("127.0.0.1",0),server.Handler)
        cls.addClassCleanup(cls.http.server_close)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
        cls.addClassCleanup(cls.http.shutdown)

    def call(self,path,method="GET",**headers):
        client = http.client.HTTPConnection(*self.http.server_address,timeout=10)
        self.addCleanup(client.close)
        client.request(method,path,headers=headers)
        r = client.getresponse()
        return r.status,r.read(),r

    def marks(self):
        page = self.call("/portable/index.html")[1].decode()
        return dict(re.findall(r'(?:src|href)="([\w./-]+\.(?:js|css))\?v=([0-9a-f]{16})"',page)),page

    def test_a_page_names_each_file_and_the_browser_keeps_it(self):
        marks,page = self.marks()
        self.assertNotRegex(page,r'(?:src|href)="[\w./-]+\.(?:js|css)"')
        self.assertIn("app.js",marks)
        for name,mark in marks.items():
            status,raw,r = self.call(f"/portable/{name}?v={mark}")
            self.assertEqual((status,r.getheader("Cache-Control")),(200,"private, max-age=31536000, immutable"),name)
        # Without its mark, or with another, it is not kept. Neither is the page.
        for path in ("/portable/app.js","/portable/app.js?v=0000000000000000","/portable/index.html","/portable/index.html?v="+marks["app.js"],"/portable/sw.js"):
            self.assertEqual(self.call(path)[2].getheader("Cache-Control"),"no-store",path)

    def test_a_new_version_is_seen_at_once(self):
        before = self.marks()[0]
        file = self.root/"web/portable/app.js"
        old = file.read_text()
        file.write_text(old+"\n// new\n")
        self.addCleanup(file.write_text,old)
        after = self.marks()[0]
        self.assertNotEqual(before["app.js"],after["app.js"])
        self.assertEqual({k for k in after if after[k]!=before[k]},{"app.js"})
        self.assertTrue(self.call("/portable/app.js?v="+after["app.js"])[1].endswith(b"// new\n"))
        self.assertEqual(self.call("/portable/app.js?v="+before["app.js"])[2].getheader("Cache-Control"),"no-store")

    def test_it_travels_compressed_for_whoever_understands_it(self):
        for path in ("/portable/app.js","/portable/shell.css","/portable/index.html","/courses/linux-demo/course-meta.json"):
            plain,small = self.call(path),self.call(path,**{"Accept-Encoding":"gzip, br"})
            self.assertEqual((small[2].getheader("Content-Encoding"),small[2].getheader("Vary")),("gzip","Accept-Encoding"),path)
            self.assertEqual(gzip.decompress(small[1]),plain[1],path)
            self.assertIsNone(plain[2].getheader("Content-Encoding"))
            self.assertIsNone(self.call(path,**{"Accept-Encoding":"gzip;q=0"})[2].getheader("Content-Encoding"))
            status,raw,r = self.call(path,"HEAD",**{"Accept-Encoding":"gzip"})
            self.assertEqual((status,raw,int(r.getheader("Content-Length"))),(200,b"",len(small[1])))
        self.assertEqual(self.call("/courses/linux-demo/course-meta.json?v="+self.marks()[0]["app.js"])[2].getheader("Cache-Control"),"no-store")

    def test_without_a_session_it_stays_closed(self):
        mark = self.marks()[0]["modules.js"]
        for path in ("/portable/modules.js?v="+mark,"/courses/linux-demo/course-meta.json?course=linux-demo"):
            status,_,r = self.call(path,**{"X-Forwarded-Proto":"https"})
            self.assertEqual(status,401)
            self.assertNotIn("immutable",r.getheader("Cache-Control") or "")

    def test_a_page_may_ask_for_everything_at_once(self):
        """Sixty connections before the server attends to the first one: with a short queue some were refused and the page stayed empty."""
        busy = server.Server(("127.0.0.1",0),server.Handler)
        self.addCleanup(busy.server_close)
        clients = []
        for _ in range(60):
            client = socket.create_connection(busy.server_address,timeout=.9)
            self.addCleanup(client.close)
            client.sendall(b"GET /portable/icons.js HTTP/1.0\r\nHost: localhost\r\n\r\n")
            clients.append(client)
        threading.Thread(target=busy.serve_forever,daemon=True).start()
        self.addCleanup(busy.shutdown)
        for client in clients:
            client.settimeout(10)
            self.assertIn(b" 200 ",client.recv(64))

    def test_the_store_has_a_limit_and_notices_a_swap(self):
        one,two = self.root/"one.js",self.root/"two.js"
        one.write_text("a"*600)
        two.write_text("b"*600)
        with patch.object(server,"_shell",{}),patch.object(server,"SHELL_MAX",900):
            for path in (one,two,one):
                self.assertEqual(server.shell_file(str(path))[1],path.read_bytes())
            self.assertEqual(list(server._shell),[str(one)])
            old = one.stat()
            new = self.root/"new.js"
            new.write_text("c"*600)
            os.utime(new,ns=(old.st_atime_ns,old.st_mtime_ns))
            os.replace(new,one)
            self.assertEqual(server.shell_file(str(one))[1],b"c"*600,"same size and same date, another file")

    def test_a_file_that_goes_away_is_an_answer_and_not_a_cut(self):
        with patch.object(server,"shell_file",side_effect=FileNotFoundError):
            self.assertEqual(self.call("/portable/icons.js")[0],404)

    def test_both_pages_know_what_to_do_when_a_file_is_missing(self):
        pages = [server.WEB/name for name in ("portable/index.html","index.html")]
        guards = [re.search(r"<script>\s*\(function \(\) \{\n.*?</script>",p.read_text(),re.S) for p in pages if p.is_file()]
        self.assertTrue(all(guards))
        self.assertEqual(len({re.sub(r"\n\s*","\n",g[0]) for g in guards}),1)


if __name__=="__main__":
    unittest.main()
