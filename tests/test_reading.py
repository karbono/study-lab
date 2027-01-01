import gzip
import io
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch, MagicMock

base = Path(__file__).resolve().parents[1]/"core"
sys.path[:0] = [str(base),str(base/"importer"),str(base/"ai")]
import reading
import shared_folder


class Library(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.progress = self.root/"progress"
        mount = patch.object(reading,"ROOT",self.root)
        mount.start()
        self.addCleanup(mount.stop)
        self.index = self.root/"_catalogo/catalogo.json.gz"
        self.index.parent.mkdir()
        self.source = self.root/"books/redes/Prueba"
        self.source.mkdir(parents=True)
        (self.source/"lesson.md").write_text("Welcome")
        self.save()

    def save(self):
        items = [dict(t="books",p="books/redes/Prueba",title="Guía",author="Ana",ids=["123"]),
                 dict(t="musica",p="musica/private",title="Hidden"),
                 dict(t="books",p="books/../secret",title="Outside")]
        self.index.write_bytes(gzip.compress(json.dumps(dict(generated=12,items=items)).encode()))

    def test_select_and_refresh(self):
        row, = reading.search("guia ana redes 123","books",0)["items"]
        self.assertTrue(row["available"])
        self.assertNotIn("p",row)
        self.assertFalse(reading.search("Hidden","",0)["items"])
        folder = reading.handle("choose",{"id":row["id"]},self.progress)["folder"]
        self.assertEqual((self.progress/".free"/folder/"lesson.md").read_text(),"Welcome")
        self.assertTrue((self.source/"lesson.md").exists())
        (self.source/"lesson.md").write_text("New edition")
        updated = reading.choose(row["id"],self.progress/".free")
        self.assertNotEqual(updated,folder)
        self.assertEqual((self.progress/".free"/updated/"lesson.md").read_text(),"New edition")
        self.index.write_bytes(b"bad")
        self.assertEqual(reading.search("","",0)["total"],0)

    def test_links_and_traversal(self):
        (self.source/"link.md").symlink_to(self.index)
        for path in ["books/redes/Prueba/link.md","books/../secret","/tmp/x"]:
            with self.assertRaises(ValueError):
                reading.local(path)
        row, = reading.search("outside","",0)["items"]
        with self.assertRaises(ValueError):
            reading.choose(row["id"],self.progress)

    def test_metadata_and_requests(self):
        entries = [dict(id="123",type="book",title="Duplicate"),
                   dict(type="audiobook",title="Audio",category="AI"),
                   dict(type="curso",title="DevOps")]
        (self.root/"oreilly.json").write_text(json.dumps(dict(entries=entries)))
        self.assertEqual(reading.search("duplicate","",0)["total"],0)
        self.assertEqual(reading.search("dev","cursos",0)["total"],1)
        self.assertFalse(reading.search("AI","audiolibros",0)["items"][0]["available"])
        with self.assertRaises(ValueError):
            reading.handle("request",dict(query="https://example@learning.oreilly.com/course"),self.progress)
        for title in ("C#?","c#?"):
            reading.handle("request",dict(query=title),self.progress)
        self.assertEqual(len(reading.handle("requests",{},self.progress)["items"]),1)

    def test_cloud(self):
        body = dict(link="https://cloud.example/s/abcdef",password="test")
        xml = b'<d:multistatus xmlns:d="DAV:"><d:response><d:href>/public.php/dav/files/abcdef/My%20Book.pdf</d:href></d:response></d:multistatus>'
        reply = MagicMock(status=207)
        reply.read1 = io.BytesIO(xml).read
        with patch.object(shared_folder.pages,"_Pinned") as client:
            client.return_value.getresponse.return_value=reply
            data = shared_folder.handle("browse",body,self.progress)
            self.assertEqual(data["items"],[dict(name="My Book.pdf",folder=False)])
            reply.status=200
            reply.read1=io.BytesIO(b"pdf").read
            reply.getheader=lambda name: None
            folder = shared_folder.handle("import",dict(body,parts=["My Book.pdf"],folder=False),self.progress)["folder"]
            self.assertEqual((self.progress/".free"/folder/"My Book.pdf").read_bytes(),b"pdf")
            reply.status=302
            with self.assertRaises(ValueError):
                shared_folder.handle("browse",body,self.progress)
        for link in ("http://example.org/s/abcdef","https://user@example.com/s/abcdef","https://example.com/s/abcdef?test"):
            with self.assertRaises(ValueError):
                shared_folder.Share(link,"")
        with self.assertRaises(ValueError):
            shared_folder.handle("browse",dict(body,parts=[".."]),self.progress)

    def test_write_reserve(self):
        with (self.root/"test").open("xb") as stream, patch.object(reading.shutil,"disk_usage") as usage:
            usage.return_value.free = reading.material_io.RESERVE + 1
            reading.material_io.write_chunk(stream,b"a")
            usage.return_value.free -= 1
            with self.assertRaises(ValueError):
                reading.material_io.write_chunk(stream,b"b")
        self.assertEqual((self.root/"test").read_bytes(),b"a")
