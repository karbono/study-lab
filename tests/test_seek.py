"""What is understood from a search, which places are asked, and what a pasted page or a key of Reddit may do. Nothing leaves this machine."""
import json
from pathlib import Path
import socket
import stat
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib import error

BASE = Path(__file__).parents[1]
for part in ("core","core/ai","core/importer"):
    sys.path.insert(0,str(BASE/part))

import asked
import community
import discover
import gather
import official
import pages
import reddit

BREAD = "como hacer pan con queso sin panificadora"


def entries(titles):
    """A tiny encyclopaedia with its links to the English one."""
    known = {"Pan":"Bread","Queso":"Cheese","Kafka":"Franz Kafka","Base de datos":"Database","Fotografía nocturna":"Night photography","Fotografía":"Photography","Copia de seguridad":"Backup"}
    moved = {"Bases de datos":"Base de datos","Copias de seguridad":"Copia de seguridad"}
    return dict(query=dict(redirects=[{"from":t,"to":moved[t]} for t in titles if t in moved],
        pages=[dict(title=moved.get(t,t),**(dict(langlinks=[dict(lang="en",title=known[moved.get(t,t)])]) if moved.get(t,t) in known else {})) for t in titles]))


class Asked(unittest.TestCase):
    def test_only_the_subject_counts(self):
        for text,words in ((BREAD,["pan","queso"]),("quiero aprender a tocar la guitarra",["tocar","guitarra"]),("How to make bread at home without a machine",["bread"]),
                           ("Prometheus",["Prometheus"]),("la república romana",["república","romana"]),("IT",["IT"]),("cómo hacer",["cómo","hacer"]),("C++",["C++"])):
            with self.subTest(text):
                self.assertEqual(asked.subject(text),words)
        self.assertEqual(asked.excluded(BREAD),["panificadora"])
        self.assertEqual(asked.excluded("pan"),[])

    def test_english_from_the_encyclopaedia(self):
        for text,ways in ((BREAD,[["Bread","Cheese"]]),("Kafka",[]),("bases de datos SQL",[["Database","SQL"],["Database"]]),
                          ("fotografía nocturna",[["Night","photography"]]),("copias de seguridad con restic",[["Backup","restic"],["Backup"]]),("zzzz",[])):
            with self.subTest(text):
                self.assertEqual(asked.english(text,asked.subject(text),entries),ways)

    def test_a_word_is_a_word(self):
        self.assertTrue(asked.says("Dos panes de pueblo","pan"))
        self.assertFalse(asked.says("Panel de control","pan"))
        self.assertFalse(asked.says("Hacker Panel","hacer"))
        self.assertTrue(asked.says("learn_kubernetes-now","kubernetes"))
        self.assertTrue(asked.says("FOTOGRAFIA básica","fotografía"))
        self.assertEqual(asked.share("Cheese bread",[["pan","queso"],["Bread","Cheese"]]),1)
        self.assertEqual(asked.share("Pan casero",[["pan","queso"],["Bread","Cheese"]]),.5)


class Places(unittest.TestCase):
    def setUp(self):
        discover._kept.clear()

    def test_recipes_and_not_whatever_shares_a_word(self):
        """The search that found a talk about activism and a Spanish lesson when it was asked for bread."""
        hit = lambda title,note="": dict(title=title,snippet=note)
        def get(url,limit=0,timeout=0,data=None,tries=3,patience=20):
            from urllib.parse import parse_qs,urlsplit
            q,host = {k:v[0] for k,v in parse_qs(urlsplit(url).query).items()},urlsplit(url).hostname
            if q.get("titles"):
                return json.dumps(entries(q["titles"].split("|"))).encode()
            if host=="es.wikibooks.org":
                self.assertEqual(q["srsearch"],"intitle:pan")
                found = [hit("Artes culinarias/Recetas/Pan casero"),hit("Artes culinarias/Recetas/Pan de masa madre en panificadora"),hit("Español/Lección 1","pan")]
            elif host=="en.wikibooks.org":
                found = [hit("Cookbook:Khachapuri (Georgian Cheese Bread)")]
            elif host=="es.wikipedia.org":
                found = [hit("Pan de queso","Pan de queso puede referirse a:"),hit("Pan de queso (Venezuela)")]
            elif host=="sepiasearch.org":
                row = lambda name: dict(uuid="0"*8+"-0000-0000-0000-"+"0"*12,name=name,url="https://a.example/v",licence=dict(label="Public Domain"),description="hacer como con")
                return json.dumps(dict(data=[row("Como hacer activismo")])).encode()
            else:
                raise error.URLError("down")
            return json.dumps(dict(query=dict(search=found))).encode()
        with patch.object(discover,"_get",get):
            found = discover.search(BREAD,"es")
        self.assertEqual([x["title"] for x in found["results"]],["Khachapuri (Georgian Cheese Bread) · Cookbook","Pan casero · Artes culinarias","Pan de queso (Venezuela)"])
        self.assertEqual(found["results"][1]["url"],"https://es.wikibooks.org/wiki/Artes_culinarias/Recetas/Pan_casero")
        self.assertIn("Internet Archive",found["failed"])

    def test_who_asks_to_wait_is_not_who_fails(self):
        with patch.object(discover,"_get",side_effect=error.HTTPError("u",429,"",{},None)):
            found = discover.search("ajedrez","en")
            self.assertEqual((found["failed"],len(found["busy"])),([],len(discover.SITES)))
            notices = gather.seek("ajedrez","es",["free"])["notices"]
        self.assertTrue(any("esperar un minuto" in x for x in notices))

    def test_the_forum_of_each_subject(self):
        self.assertEqual(community.everyday([["pan","queso"],["Bread","Cheese"]]),("cooking",))
        self.assertEqual(community.everyday([["Prometheus"]]),())
        self.assertTrue(all(site in community.STACK for site in community.SUBJECTS))
        asked_for = []
        def transport(url):
            asked_for.append(url)
            return 200,dict(items=[dict(item_type="question",title="Cheese bread falls apart",question_id=5),dict(item_type="question",title="Washing a pot",question_id=6)])
        rows = community.search("pan con queso",transport=transport,now=1,ways=[["pan","queso"],["Bread","Cheese"]])["rows"]
        self.assertEqual([x["url"] for x in rows],["https://cooking.stackexchange.com/questions/5"])
        self.assertTrue(all("site=cooking" in x and "Bread+Cheese" in x for x in asked_for),asked_for)

    def test_official_documentation_can_be_brought(self):
        row = official.match("Prometheus")[0]
        self.assertEqual((row["site"],row["ref"]),("github","prometheus/docs"))
        self.assertTrue(discover._REF["github"].fullmatch(row["ref"]))
        self.assertNotIn("ref",official.match("Fortigate")[0])
        # Only for the documentation of that list. Any other project still needs a licence made for texts.
        repo = dict(license=dict(key="apache-2.0"),default_branch="main",owner=dict(login="x"),full_name="x/y")
        with patch.object(discover,"_json",return_value=repo),self.assertRaises(ValueError):
            discover._take_github("x/y",Path("."),1000)

    def test_little_found_offers_simpler_words_and_reddit(self):
        with patch.object(discover,"ways",return_value=[["pan","queso"]]),patch.object(discover,"search",return_value=dict(results=[],failed=[])),patch.object(community,"search",return_value=dict(rows=[],notices=[])):
            found = gather.seek(BREAD,"es")
        self.assertEqual((found["simpler"],found["reddit"]["connected"]),(["pan","queso"],False))
        self.assertEqual(found["reddit"]["url"],"https://www.reddit.com/search/?q=pan+queso&type=posts")


class Pages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def why(self,url,**k):
        with self.assertRaises(pages.PageError) as c:
            pages.read(url,**k)
        return str(c.exception)

    def test_only_public_pages(self):
        for url in ("javascript:alert(1)","file:///etc/passwd","https://a:b@example.com/","https://example.com:8443/","","https://exa mple.com/"):
            self.assertEqual(self.why(url),"address",url)
        self.assertEqual(self.why("https://www.reddit.com/r/Breadit/"),"reddit")
        for ip in ("127.0.0.1","192.168.56.61","10.0.0.1","169.254.169.254","::1","fd00::1","100.64.0.1"):
            with patch.object(socket,"getaddrinfo",return_value=[(0,0,0,"",("93.184.216.34",443)),(0,0,0,"",(ip,443))]),patch.object(socket,"create_connection") as line:
                self.assertEqual(self.why("https://trap.example/"),"private",ip)
                line.assert_not_called()

    def test_a_redirect_is_checked_too(self):
        class Line:
            def __init__(self,host,port,timeout): self.host = host
            def request(self,*a,**k):
                if self.host!="good.example": raise AssertionError(self.host)
            def getresponse(self):
                return type("R",(),dict(status=302,getheader=lambda s,n:"http://user:x@192.168.56.1/"))()
            def close(self): pass
        with self.assertRaises(pages.PageError) as c:
            pages._get("https://good.example/",Line)
        self.assertEqual(str(c.exception),"address")

    def test_a_page_becomes_a_source_with_its_address(self):
        html = "<title>Pan &amp; queso</title><main><h1>Receta</h1><p>"+"Amasa la harina con el agua y deja reposar. "*20+"</p></main><script>alert(1)</script>"
        with patch.object(pages,"read",lambda url: ("Pan & queso",url,html)):
            made = gather.bring_page(self.root,dict(url="https://cocina.example/pan#x",topic="pan",lang="es"))
        folder = self.root/made["folder"]
        kept = json.loads((folder/"course.json").read_text())["sources"]
        self.assertEqual([(k,v["url"],v["licence"]) for k,v in kept.items()],[("pan-queso.html","https://cocina.example/pan","")])
        name,url,text = pages.read("https://cocina.example/pan",get=lambda u:(u,"text/html",html))
        self.assertEqual((name,text),("Pan & queso",html))
        self.assertEqual(self.why("https://cocina.example/pan",get=lambda u:(u,"text/html","<title>x</title><p>Activa JavaScript</p>")),"empty")

    def test_pasted_text_does_not_need_the_site(self):
        body = dict(url="https://www.reddit.com/r/Breadit/comments/abc12/cheese_bread_without_machine/",text="Amasa y espera una hora.",lang="es")
        with patch.object(pages,"_get",side_effect=AssertionError):
            made = [gather.bring_page(self.root,body) for _ in range(2)]
        self.assertEqual(made[0]["title"],"Cheese bread without machine")
        self.assertNotEqual(made[0]["folder"],made[1]["folder"])
        self.assertIn("Amasa y espera",next((self.root/made[0]["folder"]).glob("*.md")).read_text())
        self.assertRaises(pages.PageError,gather.bring_page,self.root,dict(body,text="x"*200_001))
        self.assertFalse(list(self.root.glob(".free-*")))


class Reddit(unittest.TestCase):
    ID,SECRET = "abcdefghij12345","s3cr3t-abcdefghijklmnop"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.key = Path(tmp.name)/".reddit"/"key.json"
        reddit._pass.clear()

    def answer(self,url,headers,data=None):
        if url==reddit.TOKEN:
            return dict(access_token="pass",expires_in=3600)
        self.assertEqual(headers["Authorization"],"Bearer pass")
        post = lambda title,link,**k: dict(data=dict(title=title,permalink=link,score=9,created_utc=1_700_000_000,selftext="private words",**k))
        return dict(data=dict(children=[post("Cheese bread without a machine","/r/Breadit/comments/abc/cheese_bread/"),post("My cat","/r/cats/comments/abd/my_cat/"),
                                        post("Cheese bread","https://evil.example/"),post("Cheese bread","/r/x/comments/abe/a/",over_18=True)]))

    def test_the_key_is_tried_kept_apart_and_never_shown(self):
        with patch.object(reddit,"_call",side_effect=reddit.RedditError("key")):
            self.assertRaises(reddit.RedditError,reddit.connect,self.key,self.ID,self.SECRET)
        self.assertFalse(self.key.exists())
        self.assertRaises(reddit.RedditError,reddit.connect,self.key,"x\r\ny",self.SECRET)
        with patch.object(reddit,"_call",self.answer):
            reddit.connect(self.key,self.ID,self.SECRET)
            rows = reddit.search(self.key,[["pan","queso"],["Bread","Cheese"]])
            found = gather.seek("ajedrez","es",[],reddit_key=self.key)
        self.assertEqual(stat.S_IMODE(self.key.stat().st_mode),0o600)
        self.assertEqual([(x["title"],x["url"],x["copy"]) for x in rows],[("Cheese bread without a machine","https://www.reddit.com/r/Breadit/comments/abc/cheese_bread/",False)])
        self.assertNotIn("private words",json.dumps(rows))
        self.assertNotIn(self.SECRET,json.dumps(found))
        reddit.forget(self.key)
        self.assertEqual(reddit.search(self.key,[["pan"]]),[])

    def test_each_failure_says_why(self):
        for code,why in ((401,"key"),(403,"refused"),(429,"wait"),(500,"down")):
            with patch.object(reddit._opener,"open",side_effect=error.HTTPError("u",code,"",{},None)),self.assertRaises(reddit.RedditError) as c:
                reddit._call("https://oauth.reddit.com/search",{})
            self.assertEqual(str(c.exception),why)

    def test_a_folder_is_not_named_with_half_a_sentence(self):
        self.assertEqual(asked.short("como hacer pan con queso sin panificadora"),"como hacer pan con queso")
        self.assertEqual(asked.short("Linux"),"Linux")
        self.assertEqual(len(asked.short("x"*90)),40)

    def test_computing_is_not_mistaken_for_a_hobby(self):
        for words in (["bases","datos","design","sql"],["Go","sistemas"],["cloud","photo"]):
            self.assertEqual(community.everyday([words]),())
        self.assertEqual(community.everyday([["pan"]]),("cooking",))

    def test_what_is_left_out_may_be_two_words(self):
        self.assertEqual(asked.subject("bread without a bread machine"),["bread"])
        self.assertEqual(asked.excluded("bread without a bread machine"),["bread machine"])
        self.assertEqual(asked.excluded(BREAD),["panificadora"])
        self.assertEqual(asked.subject("pan sin gluten con queso"),["pan","queso"])
        self.assertEqual(asked.subject("aprender C"),["C"])
        self.assertEqual(asked.subject("Python a fondo"),["Python","fondo"])

    def test_only_what_was_asked_for_goes_out(self):
        with patch.object(gather.discover,"ways",side_effect=AssertionError("asked outside")):
            self.assertTrue(gather.seek("Prometheus","es",["official"])["groups"]["official"])

    def test_reddit_looks_for_the_words_and_not_for_the_exact_phrase(self):
        asked_for = []
        def search(key,ways,lang="es"):
            asked_for.append(ways)
            return []
        with patch.object(gather.reddit,"load",return_value=dict(id="a",secret="b")),patch.object(gather.reddit,"search",side_effect=search), \
             patch.object(gather.themed,"search",return_value=dict(free=[],forums=[],notices=[],failed=[],busy=[],bare=[])):
            gather.seek("docker compose, redes de ordenadores","es",["community"],reddit_key=Path("key"))
        self.assertEqual(len(asked_for),2)
        self.assertTrue(asked_for)
        self.assertTrue(all(" " not in w for ways in asked_for for way in ways for w in way),asked_for)
        self.assertFalse({"de","y"}&{w.lower() for ways in asked_for for way in ways for w in way})

    def test_what_a_forum_says_gives_way_to_the_official_pages(self):
        row = lambda:dict(title="Docker volumes",url="https://stackoverflow.com/q/1",site="stackexchange",note="",theme="Docker")
        with patch.object(gather.themed,"search",return_value=dict(free=[],forums=[row()],notices=[],failed=[],busy=[],bare=[])):
            for lang,said in (("es","manda la oficial"),("en","the official one wins")):
                self.assertIn(said,gather.seek("docker",lang,["official","community"])["groups"]["forums"][0]["note"])
                self.assertNotIn(said,gather.seek("docker",lang,["community"])["groups"]["forums"][0].get("note") or "")

    def test_bring_names_forum_and_official_folders_by_type(self):
        with tempfile.TemporaryDirectory() as tmp:
            forums_es = gather.bring(tmp, {"topic": "aprender ia con python", "lang": "es", "rows": [
                {"title": "Q1", "url": "https://stackoverflow.com/questions/1", "kind": "community", "copy": False},
                {"title": "Q2", "url": "https://stackoverflow.com/questions/2", "kind": "community", "copy": False},
            ]})
            forums_en = gather.bring(tmp, {"topic": "learn ai", "lang": "en", "rows": [
                {"title": "Q1", "url": "https://stackoverflow.com/questions/3", "kind": "community", "copy": False},
            ]})
            official_es = gather.bring(tmp, {"topic": "prometheus", "lang": "es", "rows": [
                {"title": "Docs", "url": "https://prometheus.io/docs/", "kind": "official", "copy": False},
            ]})
            mixed = gather.bring(tmp, {"topic": "mix", "lang": "es", "rows": [
                {"title": "Q1", "url": "https://stackoverflow.com/questions/4", "kind": "community", "copy": False},
                {"title": "Notes", "url": "https://example.org/notes", "kind": "notes", "copy": False},
            ]})
            self.assertTrue(forums_es["folder"].startswith("Foros - "), forums_es["folder"])
            self.assertTrue(forums_en["folder"].startswith("Forums - "), forums_en["folder"])
            self.assertTrue(official_es["folder"].startswith("Oficial - "), official_es["folder"])
            self.assertTrue(mixed["folder"].startswith("Libre - "), mixed["folder"])

    def test_reddit_is_not_read_through_another_address(self):
        class Line:
            def __init__(self,*a,**k): pass
            def request(self,*a,**k): pass
            def close(self): pass
            def getresponse(self):
                return type("R",(),dict(status=302,getheader=lambda s,n:"https://old.reddit.com/r/x/comments/a/b/"))()
        with self.assertRaisesRegex(pages.PageError,"reddit"):
            pages._get("https://example.org/",Line)

    def test_a_pass_that_ended_early_is_asked_again(self):
        with tempfile.TemporaryDirectory() as work:
            key = Path(work)/"key.json"
            key.write_text(json.dumps(dict(id="a"*14,secret="b"*20)))
            answers = [dict(access_token="old",expires_in=3600),reddit.RedditError("key"),dict(access_token="new",expires_in=3600),dict(data=dict(children=[]))]
            reddit._pass.clear()
            with patch.object(reddit,"_call",side_effect=answers) as call:
                self.assertEqual(reddit.search(key,[["pan"]]),[])
            self.assertEqual(call.call_count,4)
            reddit._pass.clear()


if __name__=="__main__":
    unittest.main()
