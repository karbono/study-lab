import http.client
import io
import json
import os
import sys
import tempfile
import time
import unittest
import zipfile
from email.message import Message
from pathlib import Path
from unittest.mock import patch
from urllib import error, parse

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import catalog
import discover

BY_SA = "https://creativecommons.org/licenses/by-sa/4.0/"


def wiki(url,data):
    """A tiny Wikibooks with one book of two chapters."""
    if data:
        text = parse.parse_qs(data.decode())["text"][0]
        return dict(parse=dict(text="".join(f'<div class="{discover.MARK}">{n}</div><p>Usa el comando {n} para listar archivos del sistema.</p>' for n in range(text.count(discover.MARK)))))
    q = {k:v[0] for k,v in parse.parse_qs(parse.urlsplit(url).query).items()}
    if q.get("meta")=="siteinfo":
        return dict(query=dict(rightsinfo=dict(url=BY_SA)))
    if q.get("list")=="prefixsearch":
        return dict(query=dict(prefixsearch=[dict(title="Libro/Primero"),dict(title="Libro/Segundo"),dict(title="Otro/No")]))
    if q.get("list")=="search":
        return dict(query=dict(search=[dict(title="Linux/Primero",snippet="x"),dict(title="Linux/Segundo",snippet="x"),dict(title="Otra cosa",snippet="<b>Linux</b> de pasada")]))
    return dict(parse=dict(text='<a title="Libro/Segundo">2</a><a title="Libro/Primero">1</a><p>Un libro sobre el sistema.</p>'))


class Net:
    """Answers by host. Nothing leaves this machine."""
    def __init__(self,**sites):
        self.sites,self.asked = sites,[]

    def __call__(self,url,limit=0,timeout=0,data=None,tries=3,patience=20):
        discover._allowed(url)
        self.asked.append(url)
        host = parse.urlsplit(url).hostname
        for name,answer in self.sites.items():
            if name in host:
                out = answer(url,data) if callable(answer) else answer
                raw = out if isinstance(out,bytes) else json.dumps(out).encode()
                if len(raw)>limit>0:
                    raise ValueError("Too large")
                return raw
        raise error.URLError("down")


class Case(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        discover.job = None
        discover._kept.clear()

    def net(self,**sites):
        net = Net(**sites)
        p = patch.object(discover,"_get",net)
        p.start()
        self.addCleanup(p.stop)
        return net

    def collect(self,picks,taken=(),text="linux",lang="es"):
        discover.collect(self.root/"free",dict(text=text,lang=lang,picks=picks),taken)
        for _ in range(500):
            j = discover.status()["job"]
            if j["state"]!="working":
                return j
            time.sleep(0.01)
        self.fail("It never ends")


class Discover(Case):
    def test_only_free_licences(self):
        for url,name in ((BY_SA,"CC BY-SA 4.0"),("http://creativecommons.org/licenses/by-nc-nd/3.0/es/","CC BY-NC-ND 3.0"),
                         ("https://creativecommons.org/publicdomain/zero/1.0/","CC0"),("https://creativecommons.org/publicdomain/mark/1.0/","Public domain"),
                         ("https://example.org/all-rights-reserved",None),("https://creativecommons.org/licenses/sampling/1.0/",None),(None,None)):
            got = discover.licence(url)
            self.assertEqual(got and got[0],name,url)

    def test_only_known_addresses(self):
        for url in ("http://archive.org/x","https://archive.org.evil.com/x","https://evilarchive.org/x","https://user@archive.org/x",
                    "https://archive.org:8443/x","https://127.0.0.1/","file:///etc/passwd"):
            with self.assertRaises(ValueError,msg=url):
                discover._allowed(url)
        discover._allowed("https://ia800.us.archive.org/x")
        # A redirect obeys the same list.
        with self.assertRaises(ValueError):
            discover._Redirects().redirect_request(None,None,302,"",{},"http://10.0.0.1/")

    def test_waits_when_asked_and_gives_up(self):
        slow = Message()
        slow["Retry-After"] = "3"
        replies = [error.HTTPError("u",429,"",slow,None),io.BytesIO(b"ok")]
        with patch.object(discover._opener,"open",side_effect=replies),patch.object(discover.time,"sleep") as nap:
            self.assertEqual(discover._get("https://archive.org/a"),b"ok")
            nap.assert_called_once_with(3)
        with patch.object(discover._opener,"open",side_effect=error.HTTPError("u",404,"",slow,None)) as once:
            self.assertRaises(error.HTTPError,discover._get,"https://archive.org/a")
            self.assertEqual(once.call_count,1)
        with patch.object(discover._opener,"open",return_value=io.BytesIO(b"12345")):
            self.assertRaises(ValueError,discover._get,"https://archive.org/a",4)

    def test_search_names_who_failed_and_filters(self):
        repo = lambda name,key,note: dict(full_name=name,license=dict(key=key),owner=dict(login="ana"),description=note,topics=[],fork=False)
        self.net(wikibooks=wiki,github=dict(items=[repo("ana/linux","cc-by-4.0","Notes"),repo("ana/cooking","cc-by-4.0","Recipes"),repo("ana/linux-x","mit","Linux")]))
        r = discover.search("linux","es")
        self.assertEqual({(x["site"],x["ref"]) for x in r["results"]},{("github","ana/linux"),("wikibooks","es:Linux"),("wikibooks","en:Linux")})
        self.assertEqual(sorted(r["failed"]),["Internet Archive","PeerTube","Wikipedia","Wikiversity"])
        self.assertTrue(all(x["licence"] and x["url"].startswith("https://") and x["where"] for x in r["results"]))
        self.assertEqual(r["results"][0]["ref"],"es:Linux")
        # "Course" alone does not make a result about Linux.
        self.assertEqual([x["ref"] for x in discover.search("introducción cooking","es")["results"]],["ana/cooking"])

    def test_search_refuses_private_or_empty_text(self):
        net = self.net()
        for bad in ("","!",None,["x"],"x"*81,"password=hunter2"):
            with self.assertRaises(ValueError,msg=bad):
                discover.search(bad)
        self.assertEqual(net.asked,[])

    def test_book_keeps_order_author_and_licence(self):
        self.net(wikibooks=wiki)
        j = self.collect([dict(site="wikibooks",ref="es:Libro")])
        self.assertEqual((j["state"],j["folder"],j["failed"]),("done","Libre - linux",[]))
        folder = self.root/"free/Libre - linux"
        with zipfile.ZipFile(folder/"Libro/Libro.epub") as book:
            self.assertEqual(book.namelist(),["000 - Libro.html","001 - Segundo.html","002 - Primero.html"])
        self.assertEqual(discover.credits(folder),[dict(title="Libro",author="Wikibooks",licence="CC BY-SA 4.0",terms=BY_SA,url="https://es.wikibooks.org/wiki/Libro")])
        self.assertEqual([p.name for p in (self.root/"free").iterdir()],["Libre - linux"])
        # The same search again goes to another folder, and names of the inbox are respected.
        self.assertEqual(self.collect([dict(site="wikibooks",ref="es:Libro")],{"Libre - linux (2)"})["folder"],"Libre - linux (3)")

    def test_a_page_left_as_a_link_is_asked_again(self):
        def lazy(url,data):
            out = wiki(url,data)
            if data:
                out["parse"]["text"] = out["parse"]["text"].replace("<p>Usa el comando 1 para listar archivos del sistema.</p>",'<a title="x">Libro/Primero</a>')
            elif "page=Libro%2FPrimero" in url:
                out["parse"]["text"] = "<p>La página entera.</p>"
            return out
        self.net(wikibooks=lazy)
        self.collect([dict(site="wikibooks",ref="es:Libro")])
        with zipfile.ZipFile(self.root/"free/Libre - linux/Libro/Libro.epub") as book:
            self.assertIn("La página entera",book.read("002 - Primero.html").decode())

    def test_an_answer_cut_short_only_loses_that_one(self):
        with patch.object(discover._opener,"open",side_effect=http.client.IncompleteRead(b"")):
            self.assertRaises(OSError,discover._get,"https://archive.org/a")

    def test_licence_is_checked_again_when_bringing(self):
        self.net(archive=dict(metadata=dict(identifier="x",title="X",mediatype="texts"),files=[dict(name="x.txt",size="5")]))
        j = self.collect([dict(site="archive",ref="xx")])
        self.assertEqual((j["state"],j["error"],j["failed"]),("failed","Nothing brought",["xx"]))
        self.assertEqual(list((self.root/"free").iterdir()),[])

    def test_copies_of_paid_courses_are_not_free(self):
        bad = dict(identifier="linux-x",title="Linux from A to Z",description="Udemy course",licenseurl=BY_SA,mediatype="movies")
        good = dict(bad,identifier="linux-y",description="Clases de una asociación")
        self.net(archive=lambda url,data:dict(metadata=bad,files=[]) if "/metadata/" in url else dict(response=dict(docs=[bad,good] if "movies" in url else [])))
        self.assertEqual([x["ref"] for x in discover.search("linux")["results"]],["linux-y"])
        self.assertEqual(self.collect([dict(site="archive",ref="linux-x")])["error"],"Nothing brought")

    def test_archive_takes_one_edition_and_no_path_escapes(self):
        meta = dict(metadata=dict(title="Curso",licenseurl=BY_SA,creator=["Ana","Luis"],mediatype="texts",language="spa",year="2021"),
                    files=[dict(name="../../a.epub",size="4"),dict(name="b.pdf",size="4"),dict(name="c.epub",size="999999999999")])
        self.net(archive=lambda url,data:meta if "/metadata/" in url else b"book")
        self.assertEqual(self.collect([dict(site="archive",ref="curso")])["state"],"done")
        files = [p.relative_to(self.root).as_posix() for p in self.root.rglob("*") if p.is_file()]
        self.assertEqual(sorted(files),["free/Libre - linux/Curso/a.epub","free/Libre - linux/course.json"])
        self.assertEqual(discover.credits(self.root/"free/Libre - linux")[0]["author"],"Ana, Luis")

    def test_repository_one_language_and_limits(self):
        blob = lambda path,size=6: dict(type="blob",path=path,size=size)
        repo = dict(full_name="ana/linux",license=dict(key="cc-by-4.0"),owner=dict(login="ana"),default_branch="main")
        tree = dict(tree=[blob("content/en/a.md"),blob("content/es/a.md"),blob("content/es/b.md"),blob("LICENSE.md"),blob("x.sh"),blob("node_modules/y.md"),blob("../../z.md")])
        self.net(api=lambda url,data:tree if "/trees/" in url else repo,raw=b"# Hola")
        with patch.object(discover,"MAX_DOCS",1):
            j = self.collect([dict(site="github",ref="ana/linux")])
        self.assertEqual(j["brought"][0]["left"],1)
        got = [p.relative_to(self.root/"free").as_posix() for p in self.root.rglob("*.md")]
        self.assertEqual(len(got),1)
        self.assertTrue(got[0].startswith("Libre - linux/ana linux/"),got)
        # What does not fit is left out, and said.
        with patch.object(discover,"MAX_TOTAL",7):
            self.assertEqual(self.collect([dict(site="github",ref="ana/linux")])["brought"][0]["left"],1)
        with patch.object(discover,"MAX_TOTAL",3):
            self.assertEqual(self.collect([dict(site="github",ref="ana/linux")])["error"],"Nothing brought")

    def test_examples_kept_in_their_own_file(self):
        blob = lambda path:dict(type="blob",path=path,size=200)
        repo = dict(full_name="ana/docs",license=dict(key="cc-by-4.0"),owner=dict(login="ana"),default_branch="main")
        tree = dict(tree=[blob("content/es/docs/pod.md"),blob("content/es/blog/fiesta.md"),blob("content/en/examples/pods/a.yaml"),blob("content/es/examples/pods/a.yaml")])
        page = '# Pod\n{{% code_sample file="pods/a.yaml" %}}\n{{% code_sample file="pods/falta.yaml" %}}\n'
        self.net(api=lambda url,data:tree if "/trees/" in url else repo,raw=lambda url,data:page.encode() if url.endswith(".md") else url.encode())
        self.collect([dict(site="github",ref="ana/docs")])
        files = [p for p in self.root.rglob("*.md")]
        self.assertEqual([p.name for p in files],["pod.md"])
        text = files[0].read_text()
        self.assertIn("```yaml\nhttps://raw.githubusercontent.com/ana/docs/main/content/es/examples/pods/a.yaml\n```",text)
        self.assertIn("falta.yaml",text)

    def test_a_course_with_one_folder_for_each_lesson(self):
        blob = lambda path,size=2000:dict(type="blob",path=path,size=size)
        repo = dict(full_name="ana/curso",license=dict(key="cc-by-4.0"),owner=dict(login="ana"),default_branch="main")
        tree = dict(tree=[blob("README.md"),blob("1-uno/README.md"),blob("1-uno/tarea.md"),blob("2-dos/index.md"),blob("3-tres/_index.md",200),blob("enorme.pdf",79_000_000),blob("4-rota/README.md")])
        def raw(url,data):
            if "rota" in url:
                raise OSError("cut")
            return b"caf\xe9" if "tarea" in url else b"# Hola"
        self.net(api=lambda url,data:tree if "/trees/" in url else repo,raw=raw)
        with patch.object(discover,"MAX_TOTAL",70_000_000):
            job = self.collect([dict(site="github",ref="ana/curso")])
        files = {"/".join(p.parts[-2:]):p for p in self.root.rglob("*.md")}
        # The lessons are there. The front page of the project, a bare list and what does not fit are not.
        self.assertEqual(sorted(files),["1-uno/README.md","1-uno/tarea.md","2-dos/index.md"])
        self.assertEqual(files["1-uno/tarea.md"].read_bytes(),b"caf\xe9")
        self.assertEqual(job["brought"][0]["left"],2)

    def test_no_space(self):
        self.net()
        with patch.object(discover,"SPARE",10**18):
            self.assertEqual(self.collect([dict(site="wikibooks",ref="es:Libro")])["error"],"No space")

    def test_bad_picks(self):
        for picks in (None,[],[dict(site="archive",ref="aa")]*11,[dict(site="nope",ref="aa")],[dict(site="archive",ref="../etc")],[dict(site="archive",ref="a/b")],
                      [dict(site="wikibooks",ref="xx:Libro")],[dict(site="wikibooks",ref="es:a|b")],[dict(site="github",ref="a/../b")],[dict(site="github",ref="../..")],[dict(site="peertube",ref="x")],["archive"]):
            with self.assertRaises(ValueError,msg=picks):
                discover.collect(self.root,dict(text="linux",picks=picks))
        self.assertIsNone(discover.job)

    def test_credits_of_a_strange_file(self):
        for text in ("","[]","{}",'{"sources":[]}','{"sources":{"a":{"licence":"x","url":"javascript:alert(1)"}}}','{"sources":{"a":1}}'):
            (self.root/"course.json").write_text(text)
            self.assertEqual(discover.credits(self.root),[],text)
        self.assertEqual(discover.clean([dict(title="<b>A</b>",licence="CC0",terms="javascript:1",url="https://a.org")])[0],
                         dict(title="A",author="",licence="CC0",terms="",url="https://a.org"))


class Course(Case):
    """From the search to a course, through the same doors as the page."""

    def setUp(self):
        super().setUp()
        for name in ("courses","inbox"):
            (self.root/name).mkdir()
        os.chmod(self.root/"inbox",0o500)
        self.addCleanup(os.chmod,self.root/"inbox",0o700)
        for name,value in dict(ROOT=self.root/"courses",INBOX=self.root/"inbox",courses={},metadata={},drafts={},store=self.root/"drafts",shelf=None,free=None,job=None).items():
            p = patch.object(catalog,name,value)
            p.start()
            self.addCleanup(p.stop)
        catalog.init(self.root/"drafts",None,self.root/"free")

    def ask(self,action,**body):
        return catalog.change(action,body)

    def test_from_search_to_course(self):
        self.net(wikibooks=wiki)
        found = self.ask("find",text="linux",lang="es")
        self.assertEqual(found[0],200)
        self.assertEqual(self.ask("collect",text="linux",lang="es",picks=[dict(site="wikibooks",ref="es:Libro")])[0],202)
        while self.ask("found")[1]["job"]["state"]=="working":
            time.sleep(0.01)
        self.assertEqual((catalog.brought(),catalog._inbox()),(["Libre - linux"],[]))
        self.assertEqual(catalog.metadata,{})  # Nothing became a course by itself.
        self.assertEqual(self.ask("scan",folder="Libre - linux")[1]["kinds"]["ebook"],1)
        status,r = self.ask("draft",folder="Libre - linux",id="linux",title="Linux",lang="es",lab="theory")
        self.assertEqual(status,200,r)
        accept = {}
        for x in r["draft"]["review"]["blockers"]:
            accept.setdefault(x["unit"],[]).append(x["id"])
        self.ask("review",token=r["token"],decisions=dict(accept=accept))
        # A restart before publishing does not lose who wrote it.
        catalog.drafts.clear()
        catalog.init(self.root/"drafts",None,self.root/"free")
        self.assertEqual(self.ask("publish",token=r["token"])[0],201)
        self.assertEqual([x["licence"] for x in catalog.metadata["linux"]["credits"]],["CC BY-SA 4.0"])
        # The course keeps its credits without the folder, also after a restart.
        self.assertEqual(self.ask("remove",folder="Libre - linux")[0],200)
        self.assertEqual(catalog.brought(),[])
        catalog.metadata.clear()
        catalog.init(None,None,self.root/"free")
        self.assertEqual(len(catalog.metadata["linux"]["credits"]),1)

    def test_only_brought_folders_are_removed(self):
        os.chmod(self.root/"inbox",0o700)
        (self.root/"inbox/mine").mkdir()
        (self.root/"free/mine").mkdir(parents=True)
        for name in ("mine","devops","..","../courses",".free-x",None,["mine"]):
            self.assertEqual(self.ask("remove",folder=name)[0],404,name)
        self.assertTrue((self.root/"inbox/mine").is_dir() and (self.root/"free/mine").is_dir())

    def test_an_import_does_not_stop_the_search(self):
        self.net(wikibooks=wiki)
        with catalog.lock:
            self.assertEqual(self.ask("find",text="linux")[0],200)
            self.assertEqual(self.ask("found"),(200,dict(job=None)))
        self.assertEqual(self.ask("find",text="")[0],400)
        self.assertEqual(self.ask("collect",text="linux",picks=[])[0],400)


if __name__=="__main__":
    unittest.main()
