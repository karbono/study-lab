"""Covers: what is accepted, who can see it and what is taken from the material."""
from pathlib import Path
from unittest.mock import patch
import base64
import shutil
import sys
import tempfile
import threading
import unittest
import zipfile
import http.client
import json

BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(BASE/"core"))
import server
import catalog
import covers

JPG = b"\xff\xd8\xff\xe0"+b"\x00"*40
PNG = b"\x89PNG\r\n\x1a\n"+b"\x01"*40
b64 = lambda raw: base64.b64encode(raw).decode()


def as_is(raw):
    return raw if covers.kind(raw) else None


class Covers(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)/"covers"
        self.source = Path(temp.name)/"material"
        self.source.mkdir()

    def test_choose_a_photo_and_go_back(self):
        self.assertIsNone(covers.load(self.root,"a"))
        saved = covers.save(self.root,"a",{"photo":"tux","focus":"30% 40%"})
        self.assertEqual(saved,{"cover":{"photo":"tux","focus":"30% 40%"},"pictures":[]})
        self.assertEqual(covers.save(self.root,"a",{})["cover"],None)

    def test_upload_keeps_only_the_last(self):
        first = covers.save(self.root,"a",{"image":b64(JPG)})["cover"]["file"]
        self.assertRegex(first,r"^/portable/covers/a/own-[0-9a-f]{16}\.jpg$")
        second = covers.save(self.root,"a",{"image":b64(PNG)})
        self.assertEqual(second["pictures"],[second["cover"]["file"]])
        self.assertTrue(second["cover"]["file"].endswith(".png"))
        self.assertIsNone(covers.path(self.root,"a",first.rsplit("/",1)[1]))
        # Moving the focus keeps the picture.
        moved = covers.save(self.root,"a",{"file":second["cover"]["file"],"focus":"0% 100%"})
        self.assertEqual(moved["cover"],{"file":second["cover"]["file"],"focus":"0% 100%"})

    def test_a_bad_upload_keeps_the_last(self):
        kept = covers.save(self.root,"a",{"image":b64(JPG)})
        with self.assertRaises(ValueError):
            covers.save(self.root,"a",{"image":b64(PNG),"focus":"no"})
        self.assertEqual(covers.options(self.root,"a"),kept)

    def test_only_whole_words_name_a_front_page(self):
        for name,front in (("Portada",1),("mi_cover-2",1),("carátula final",1),("cover01",1),("recovery",0),("discover",0),("folders",0)):
            self.assertEqual(bool(covers.FRONT.search(name)),bool(front),name)

    def test_bad_requests(self):
        for body in ({"photo":"../x"},{"photo":3},{"image":"%%"},{"image":b64(b"<svg onload=alert(1)>")},{"image":b64(JPG+b"0"*covers.MAX)},
                     {"file":"cover.json"},{"file":"/etc/passwd"},{"photo":"tux","image":b64(JPG)},{"other":1},{"photo":"tux","focus":"101% 5%"},{"photo":"tux","focus":"url(x)"}):
            with self.assertRaises(ValueError,msg=str(body)[:60]):
                covers.save(self.root,"a",body)
        self.assertIsNone(covers.load(self.root,"a"))

    def test_damaged_choice_and_links(self):
        covers.save(self.root,"a",{"photo":"tux"})
        for text in ("{","[]",'{"photo":"../x"}','{"photo":"tux","focus":"1"}','{"file":"own-0000000000000000.jpg"}'):
            (self.root/"a/cover.json").write_text(text)
            self.assertIsNone(covers.load(self.root,"a"),text)
        name = covers.save(self.root,"a",{"image":b64(JPG)})["cover"]["file"].rsplit("/",1)[1]
        (self.root/"b").symlink_to(self.root/"a")
        self.assertIsNone(covers.path(self.root,"b",name))
        with self.assertRaises(ValueError):
            covers.save(self.root,"b",{"photo":"tux"})

    def test_harvest(self):
        big = lambda head: head+bytes(range(256))*20
        (self.source/"portada.jpg").write_bytes(big(JPG))
        (self.source/"grafico.png").write_bytes(big(PNG))
        (self.source/"icono.png").write_bytes(PNG)
        (self.source/"roto.epub").write_bytes(b"PK broken")
        (self.source/"fuera.jpg").symlink_to(self.source/"portada.jpg")
        with zipfile.ZipFile(self.source/"libro.epub","w") as z:
            z.writestr("META-INF/container.xml",'<rootfiles><rootfile full-path="OPS/book.opf"/></rootfiles>')
            z.writestr("OPS/book.opf",'<manifest><item id="c" href="img/tapa%201.jpg" properties="cover-image"/></manifest>')
            z.writestr("OPS/img/tapa 1.jpg",big(JPG)+b"libro")
        before = sorted((f.name,f.lstat().st_mtime_ns) for f in self.source.iterdir())
        with patch.object(covers,"_fit",as_is), self.assertLogs(level="WARNING"):
            names = covers.harvest(self.root,"a",self.source)
        self.assertEqual([n.split("-")[0] for n in names],["main","found","main"])
        self.assertEqual(sorted((f.name,f.lstat().st_mtime_ns) for f in self.source.iterdir()),before,"The material is only read")
        # Automatic, so a photo that everybody recognises may still go first.
        self.assertTrue(covers.load(self.root,"a")["found"])
        self.assertEqual(covers.harvest(self.root,"a",self.root/"no-existe"),[])

    def test_epub_bomb_and_outside_paths(self):
        with zipfile.ZipFile(self.source/"x.epub","w") as z:
            z.writestr("META-INF/container.xml",'<rootfile full-path="book.opf"/>')
            z.writestr("book.opf",'<item id="c" href="../../etc/passwd" properties="cover-image"/>')
        self.assertIsNone(covers._epub(self.source/"x.epub"))


class Address(unittest.TestCase):
    """The same through HTTP, with and without a session."""
    @classmethod
    def setUpClass(cls):
        temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(temp.cleanup)
        cls.root = Path(temp.name)
        shutil.copytree(next(p for p in (BASE/"courses/linux-demo",BASE/"tests/courses/linux-demo") if p.is_dir()),cls.root/"courses/linux-demo")
        for mod,values in ((catalog,dict(ROOT=cls.root/"courses",INBOX=cls.root/"inbox",courses={},metadata={},drafts={},store=None)),
                           (server,dict(PROGRESS=cls.root/"progress",API_MODE="open"))):
            ctx = patch.multiple(mod,**values)
            ctx.start()
            cls.addClassCleanup(ctx.stop)
        catalog.init()
        cls.http = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        cls.addClassCleanup(cls.http.server_close)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
        cls.addClassCleanup(cls.http.shutdown)

    def call(self,path,data=None,**headers):
        client = http.client.HTTPConnection(*self.http.server_address,timeout=10)
        self.addCleanup(client.close)
        client.request("GET" if data is None else "POST",path,json.dumps(data) if data is not None else None,{"Content-Type":"application/json",**headers})
        r = client.getresponse()
        return r.status,r.read(),r

    def test_save_and_serve(self):
        status,raw,_ = self.call("/api/cover?course=linux-demo",{"image":b64(JPG)})
        self.assertEqual(status,200)
        file = json.loads(raw)["cover"]["file"]
        status,raw,r = self.call(file)
        self.assertEqual((status,raw,r.getheader("Content-Type")),(200,JPG,"image/jpeg"))
        self.assertIn("private",r.getheader("Cache-Control"))
        self.assertEqual(json.loads(self.call("/api/courses")[1])["courses"][0]["cover"]["file"],file)
        self.assertEqual(json.loads(self.call("/api/academy")[1])["courses"][0]["cover"]["file"],file)
        for path,body in (("/api/cover?course=linux-demo",{"photo":"../x"}),):
            self.assertEqual(self.call(path,body)[0],400)
        for path in ("/api/cover?course=nope","/portable/covers/linux-demo/cover.json","/portable/covers/linux-demo/own-0000000000000000.jpg","/portable/covers/../progress/x.json"):
            self.assertEqual(self.call(path)[0],404,path)
        self.assertEqual(self.call("/api/cover?course=nope",{"photo":"tux"})[0],404)

    def test_private_without_session(self):
        file = json.loads(self.call("/api/cover?course=linux-demo",{"image":b64(PNG)})[1])["cover"]["file"]
        outside = {"X-Forwarded-Proto":"https"}
        self.assertNotEqual(self.call(file,**outside)[0],200)
        self.assertEqual(self.call("/api/cover?course=linux-demo",**outside)[0],401)
        self.assertEqual(self.call("/api/cover?course=linux-demo",{"photo":"tux"},**outside)[0],401)
        # Photos and fonts of the app are public: the sign-in page uses them.
        for path in ("/portable/photos/library.webp","/portable/fonts/archivo.woff2"):
            status,raw,r = self.call(path,**outside)
            self.assertEqual(status,200,path)
            self.assertIn("public",r.getheader("Cache-Control"))


if __name__=="__main__":
    unittest.main()
