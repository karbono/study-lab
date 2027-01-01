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

    def test_five_free_materials_with_four_unavailable_then_retry(self):
        meta = dict(metadata=dict(title="Libro",licenseurl=BY_SA,mediatype="texts",year="2025"),
                    files=[dict(name="libro.pdf",size="4")])
        picks = [dict(site="archive",ref=f"libro-{i}") for i in range(5)]
        self.net(archive=lambda url,data: (meta if url.endswith("libro-0") else {}) if "/metadata/" in url else b"book")
        first = self.collect(picks)
        self.assertEqual((first["state"],len(first["brought"]),len(first["failed"])),("done",1,4))
        self.assertEqual(set(first["failed"]),set(first["reasons"]))
        self.net(archive=lambda url,data:meta if "/metadata/" in url else b"book")
        second = self.collect([p for p in picks if p["ref"] in first["failed"]])
        self.assertEqual(len(second["brought"]),4)
        self.assertEqual(len(list((self.root/"free").rglob("*.pdf"))),5)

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

    def test_plan_filters_noise_orders_and_caps_official_docs(self):
        blob = lambda path,size=2000: dict(type="blob",path=path,size=size)
        tree = [
            blob("STYLE.md"), blob("COMPONENTS.md"), blob("AGENTS.md"), blob("CONTRIBUTING.md"),
            blob("_vale/config/accept.txt"), blob("_vendor/github.com/docker/cli/docs/reference/run.md"),
            blob("content/includes/compose/networks.md"), blob("content/blog/news.md"),
            blob("content/release-notes/v1.md"), blob("archetypes/guides.md"),
            blob("layouts/list.md"), blob("templates/page.md"),
            blob("content/manuals/reference/cli.md"),
            *(blob(f"content/manuals/engine/guides/g{i}.md") for i in range(15)),
            *(blob(f"content/manuals/compose/how-tos/c{i}.md") for i in range(12)),
            blob("content/manuals/intro/overview.md"),
            blob("content/manuals/concepts/architecture.md"),
            blob("content/manuals/install/linux.md"),
            *(blob(f"content/manuals/build/b{i}.md") for i in range(12)),
        ]
        chapters,total = discover.plan(tree,lang="es",topic="Docker",ref="docker/docs")
        paths = [x["path"] for _,pages in chapters for x in pages]
        self.assertLessEqual(len(paths),discover.MAX_DOCS)
        self.assertLess(len(paths),total)
        for bad in ("STYLE.md","COMPONENTS.md","AGENTS.md","CONTRIBUTING.md","_vale/","_vendor/","includes/","blog/","release-notes/","archetypes/","layouts/","templates/","reference/"):
            self.assertFalse(any(bad in p for p in paths),bad)
        self.assertTrue(paths[0].endswith("intro/overview.md"))
        self.assertLess(paths.index("content/manuals/concepts/architecture.md"),paths.index("content/manuals/install/linux.md"))
        self.assertLess(paths.index("content/manuals/install/linux.md"),next(i for i,p in enumerate(paths) if "guides/" in p))
        by_area = {}
        for _,pages in chapters:
            for x in pages:
                area = discover._parts(x["path"])[0][0]
                by_area[area] = by_area.get(area,0)+1
        self.assertTrue(all(n<=discover.MAX_AREA for n in by_area.values()),by_area)
        # Asking for a folder name puts that area first.
        comp_ch,_ = discover.plan(tree,lang="es",topic="Docker compose",ref="docker/docs")
        self.assertEqual(discover._parts(comp_ch[0][1][0]["path"])[0][0],"compose")
        # Asking for "networks" puts the matching subfolder first.
        tree_net = [*tree,blob("content/manuals/engine/network/bridge.md"),blob("content/manuals/engine/network/overlay.md")]
        net_ch,_ = discover.plan(tree_net,lang="es",topic="Docker networks",ref="docker/docs")
        self.assertIn("engine/network/",net_ch[0][1][0]["path"])

    def test_official_docs_drop_redirects_stubs_group_chapters_and_warn(self):
        import build
        long_text = lambda heading,body: f"---\ntitle: {heading}\n---\n\n"+(body+" ")*12
        blob = lambda path,size=2000: dict(type="blob",path=path,size=size)
        repo = dict(full_name="docker/docs",license=dict(key="apache-2.0"),owner=dict(login="docker"),default_branch="main")
        tree = dict(tree=[
            blob("content/manuals/intro/overview.md"),
            blob("content/manuals/concepts/containers.md"),
            blob("content/manuals/install/linux.md"),
            blob("content/manuals/compose/networking.md"),
            blob("content/manuals/redirect-fm.md"),
            blob("content/manuals/redirect-html.md"),
            blob("content/manuals/stub.md"),
            blob("content/manuals/extra.mdx"),
            *(blob(f"content/manuals/build/p{i}.md") for i in range(30)),
        ])
        pages = {
            "overview.md": long_text("Overview","Docker packages applications and their dependencies into portable containers for reliable runs."),
            "containers.md": long_text("Containers","A container isolates processes and filesystems while sharing the host kernel cleanly."),
            "linux.md": long_text("Install on Linux","Install Docker Engine on Linux using the official package repository and verify with hello-world."),
            "networking.md": long_text("Compose networking","Docker Compose creates a default bridge network so services reach each other by name."),
            "redirect-fm.md": "---\ntitle: Old\nredirect_to: /new/\n---\n\nMoved page content repeated here to look long enough.",
            "redirect-html.md": '<meta http-equiv="refresh" content="0;url=/new/"><p>Redirecting</p>',
            "stub.md": "---\ntitle: Empty\n---\n\nJust a short stub.",
            "extra.mdx": "---\ntitle: Extra\n---\nimport Box from './Box'\n\n"+("Learn how Docker builds cached image layers efficiently. "*12),
        }
        def raw(url,data):
            name = url.rsplit("/",1)[-1]
            return pages.get(name,long_text(name.removesuffix(".md"),"Docker builds image layers efficiently from instructions in a Dockerfile every time.")).encode()
        self.net(api=lambda url,data: tree if "/trees/" in url else repo,raw=raw)
        job = self.collect([dict(site="github",ref="docker/docs")],text="Docker",lang="es")
        self.assertEqual(job["state"],"done")
        self.assertGreater(job["brought"][0]["left"],0)
        self.assertEqual(job["brought"][0]["url"],"https://docs.docker.com/")
        folder = self.root/"free"/job["folder"]
        meta = json.loads((folder/"course.json").read_text())["sources"]
        entry = next(iter(meta.values()))
        self.assertEqual(entry["kind"],"official")
        self.assertEqual(entry["docs_url"],"https://docs.docker.com/")
        self.assertGreater(entry["left"],0)
        md_files = sorted(p for p in (folder/"docker docs").rglob("*.md") if p.is_file())
        saved_md = [p.relative_to(folder/"docker docs").as_posix() for p in md_files]
        self.assertLessEqual(len(saved_md),discover.MAX_DOCS)
        self.assertFalse(any("redirect" in p or "stub" in p for p in saved_md))
        chapter_dirs = sorted({p.split("/")[0] for p in saved_md})
        self.assertTrue(all(discover._NUMBERED_DIR.match(d) for d in chapter_dirs),chapter_dirs)
        self.assertTrue(any("extra.md" in p for p in saved_md),saved_md)
        self.assertFalse(any("import Box from" in p.read_text() for p in md_files))
        draft = build.draft(folder,lang="es",topic="Docker")
        self.assertTrue(any("https://docs.docker.com/" in w and "consulta" in w for w in draft["warnings"]),draft["warnings"])
        draft_en = build.draft(folder,lang="en",topic="Docker")
        self.assertTrue(any("https://docs.docker.com/" in w and "reference pages" in w for w in draft_en["warnings"]),draft_en["warnings"])


    def test_what_goes_in_a_plan(self):
        blob = lambda path,size=2000: dict(type="blob",path=path,size=size)
        paths = lambda tree: [x["path"] for _,pages in discover.plan(tree)[0] for x in pages]
        # One folder with everything fills the course. With several, each one leaves room for the rest.
        self.assertEqual(len(paths([blob(f"docs/p{i}.md") for i in range(50)])),discover.MAX_DOCS)
        # mdBook keeps the chapters in src/. In any other project that is code.
        book = paths([blob("src/SUMMARY.md"),blob("src/ch01-start.md"),blob("src/ch02-types.md"),blob("README.md")])
        self.assertEqual(sorted(book),["src/ch01-start.md","src/ch02-types.md"])
        self.assertEqual(paths([blob("src/notes.md"),blob("docs/start.md")]),["docs/start.md"])

    def test_an_example_of_a_redirect_is_not_one(self):
        lesson = "# Redirects\n\nThe browser goes to another page with this line:\n\n```html\n<meta http-equiv=\"refresh\" content=\"0;url=/new/\">\n```\n\nIn a script it is `window.location = '/new'` and it does the same."
        self.assertFalse(discover._is_redirect(lesson))
        self.assertTrue(discover._is_redirect('<meta http-equiv="refresh" content="0;url=/new/">\n'+"The page is now in another place of the site. "*20))

    def test_two_pages_with_the_same_name_are_both_saved(self):
        repo = dict(full_name="ana/curso",license=dict(key="cc-by-4.0"),owner=dict(login="ana"),default_branch="main")
        tree = dict(tree=[dict(type="blob",path=p,size=2000) for p in ("1-uno/guia.md","1-uno/guia.mdx")])
        self.net(api=lambda url,data:tree if "/trees/" in url else repo,raw=lambda url,data:b"# X" if url.endswith("x") else b"# Hola")
        self.collect([dict(site="github",ref="ana/curso")])
        self.assertEqual(sorted(p.read_text() for p in self.root.rglob("guia*.md")),["# Hola","# X"])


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

    def test_plan_drops_root_index_keeps_agents_out_of_fallback_and_orders_install_before_deep_intro(self):
        blob = lambda path,size=2000: dict(type="blob",path=path,size=size)
        # Small repo with only AGENTS.md and README.md never pulls AGENTS.md
        ch_small,_ = discover.plan([blob("AGENTS.md"), blob("CLAUDE.md"), blob("README.md")], lang="es", topic="PostgreSQL", ref="org/repo")
        small_paths = [x["path"] for _,pages in ch_small for x in pages]
        self.assertEqual(small_paths, ["README.md"])
        # Root _index.md is dropped when chapters exist, and build/bake/introduction.md stays after install/
        tree = [
            blob("content/_index.md"),
            blob("content/build/bake/introduction.md"),
            blob("content/engine/install/linux.md"),
            blob("content/concepts/overview.md"),
        ]
        ch,_ = discover.plan(tree, lang="es", topic="Docker", ref="docker/docs")
        paths = [x["path"] for _,pages in ch for x in pages]
        self.assertNotIn("content/_index.md", paths)
        self.assertLess(paths.index("content/concepts/overview.md"), paths.index("content/engine/install/linux.md"))
        self.assertLess(paths.index("content/engine/install/linux.md"), paths.index("content/build/bake/introduction.md"))

    def test_failed_collect_records_reason_and_wiki_ratelimit_is_busy(self):
        with patch.dict(discover.TAKE,{"archive":lambda *a,**k: (_ for _ in ()).throw(ValueError("No free licence"))}):
            j = self.collect([dict(site="archive",ref="xx")])
        self.assertEqual((j["state"],j["failed"],j["reasons"]),("failed",["xx"],{"xx":"licence"}))
        with patch.object(discover,"_wikimedia",return_value={"error":{"code":"ratelimited"}}):
            found = discover.search("kubernetes","es")
        self.assertIn("Wikibooks",found["busy"])
        self.assertIn("Wikiversity",found["busy"])

    def test_plan_filters_top_level_foreign_locale_dirs_without_dropping_tech_dirs(self):
        blob = lambda path,size=2000: dict(type="blob",path=path,size=size)
        tree = [
            blob("README.md"),
            blob("go/intro.md"),
            blob("fr/guide.md"),
            blob("de/guide.md"),
            blob("ru/guide.md"),
            blob("es/guide.md"),
        ]
        ch,_ = discover.plan(tree, lang="es", topic="Docker", ref="org/repo")
        paths = [x["path"] for _,pages in ch for x in pages]
        self.assertIn("es/guide.md", paths)
        self.assertIn("go/intro.md", paths)
        self.assertNotIn("fr/guide.md", paths)
        self.assertNotIn("de/guide.md", paths)
        self.assertNotIn("ru/guide.md", paths)


if __name__=="__main__":
    unittest.main()
