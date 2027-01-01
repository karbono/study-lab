import base64
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]
os.environ.pop("STUDY_EMBED_MODEL", None)

import importer  # noqa: E402
if (Path(__file__).resolve().parents[1]/"core/ai/rhcsa.py").is_file():
    import rhcsa  # noqa: E402,F401  (must stay importable from core/ai)


class ImporterTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.inbox = base / "inbox"
        self.courses = base / "courses"
        (self.inbox / "linux basics" / "01 intro").mkdir(parents=True)
        (self.inbox / "linux basics" / "01 intro" / "files.md").write_text(
            "# Files\n\nUse `ls -l` to list files and chmod to change permissions.\n", encoding="utf-8")
        (self.inbox / ".hidden").mkdir()
        (self.inbox / "notes.txt").write_text("x")
        outside = base / "outside"
        outside.mkdir()
        (outside / "a.md").write_text("outside content")
        os.symlink(outside, self.inbox / "linked")

    def tearDown(self):
        self.tmp.cleanup()

    def body(self, **kw):
        return dict(dict(folder="linux basics", id="linux", title="Linux", lang="en",
                         lab="theory", ai=False, transcribe=False), **kw)

    def test_inbox_lists_only_real_dirs(self):
        self.assertEqual(importer.inbox(self.inbox), ["linux basics"])

    def test_draft_and_publish(self):
        pack = importer.draft(self.inbox, self.body())
        self.assertEqual(pack["id"], "linux")
        self.assertEqual(pack["meta"]["id"], "linux")
        self.assertEqual(pack["meta"]["labProvider"], "theory")
        self.assertTrue(pack["chunks"])
        self.assertFalse(self.courses.exists())
        importer.publish(pack, self.courses)
        out = self.courses / "linux"
        self.assertEqual(json.loads((out / "course-meta.json").read_text())["title"], "Linux")
        self.assertEqual(json.loads((out / "pack.json").read_text())["status"], "published")
        for key in importer.DATA:
            self.assertTrue((out / "data" / (key + ".json")).is_file())
        self.assertEqual([p.name for p in self.courses.iterdir() if p.name.startswith(".publish-")], [])

    def test_multiple_practice_environments(self):
        providers = ["ssh", "docker", "code", "kubernetes", "openshift", "proxmox"]
        pack = importer.draft(self.inbox, self.body(lab="ssh", labProviders=providers))
        self.assertEqual(importer.preview(pack)["labProviders"], providers)
        importer.publish(pack, self.courses)
        for filename, primary in [("pack.json", "lab"), ("course-meta.json", "labProvider")]:
            saved = json.loads((self.courses / "linux" / filename).read_text())
            self.assertEqual(saved[primary], "ssh")
            self.assertEqual(saved["labProviders"], providers)

    def test_invalid_practice_environments(self):
        for values in [None, [], "ssh", ["ssh", "theory"], ["ssh", "ssh"],
                       ["docker", "ssh"], ["ssh", "unknown"], ["ssh", {}]]:
            with self.subTest(values=values), self.assertRaises(ValueError):
                importer.draft(self.inbox, self.body(lab="ssh", labProviders=values))
        pack = importer.draft(self.inbox, self.body())
        pack["labProviders"] = ["theory", "code"]
        with self.assertRaises(ValueError):
            importer.publish(pack, self.courses)

    def test_excluded_shortcuts_do_not_return_as_references(self):
        folder = self.inbox / "linux basics"
        (folder / "02 extra").mkdir()
        for path, key in [("02 extra/drop.url", "folder"), ("skip.url", "single"), ("keep.url", "kept")]:
            (folder / path).write_text("[InternetShortcut]\nURL=https://example.org/" + key + "\n")
        pack = importer.build.draft(folder, omit=["02 extra/", "skip.url"])
        self.assertEqual([c["url"] for c in pack["chunks"] if c.get("url")], ["https://example.org/kept"])

    def test_shortcuts_are_references_not_lessons(self):
        folder = self.inbox / "linux basics"
        link = "https://archive.org/details/fixture"
        (folder / "enlace.URL").write_text("[InternetShortcut]\nURL="+link+"\n")
        (folder / "links.yaml").write_text("- title: Manual\n  url: https://example.org/docs")
        (folder / "guide.md").write_text("Use curl to check a response from https://example.org/test in the terminal.")
        def smart(course, lang):
            self.assertFalse(any(c["url"] for c in course["chunks"]))
            self.assertIn("https://example.org/test", str(course["chunks"]))
            course["embedding_model"] = "mock"
            for c in course["chunks"]:
                c["vector"] = [1, 0]
        with patch.dict(os.environ, STUDY_EMBED_MODEL="mock"), patch.object(importer.engine, "smart", side_effect=smart) as model:
            pack = importer.draft(self.inbox, self.body(ai=True))
            model.assert_called_once()
            importer.publish(pack, self.courses)
        refs = {c["id"]:c["url"] for c in pack["chunks"] if c["url"]}
        self.assertEqual(set(refs.values()), {link, "https://example.org/docs"})
        self.assertTrue(pack["lessons"])
        self.assertTrue(pack["cards"])
        self.assertFalse(any(set(l["sources"]) & refs.keys() for l in pack["lessons"]))
        self.assertFalse(any(c["source"] in refs for c in pack["cards"]))
        self.assertNotIn("enlace.URL", json.dumps(pack["synthesis"]))
        self.assertIn("references", str(pack["warnings"]))
        # A later decision in the review can leave only the links behind.
        importer.build.scope.strip(pack, [c["id"] for c in pack["chunks"] if not c["url"]])
        self.assertEqual(pack["chunks"], [])

    def test_shortcut_alone_cannot_create_a_course(self):
        folder = self.inbox / "references"
        folder.mkdir()
        (folder / "enlace.url").write_text("[InternetShortcut]\nURL=https://archive.org/details/book\n")
        with patch.object(importer.engine, "smart") as model:
            with self.assertRaisesRegex(ValueError, "No usable content"):
                importer.draft(self.inbox, self.body(folder=folder.name, ai=True))
            model.assert_not_called()

    def test_publish_never_overwrites(self):
        pack = importer.draft(self.inbox, self.body())
        (self.courses / "linux").mkdir(parents=True)
        with self.assertRaises(FileExistsError):
            importer.publish(pack, self.courses)
        self.assertEqual(list((self.courses / "linux").iterdir()), [])

    def test_rejects_bad_bodies(self):
        bad = [self.body(folder="../outside"), self.body(folder="linked"), self.body(folder=".hidden"),
               self.body(folder="notes.txt"), self.body(id="../x"), self.body(id="Bad"),
               self.body(lang="fr"), self.body(lab="a/b"), self.body(ai="yes"),
               self.body(title="password=hunter22"), dict(self.body(), extra=1), "nope"]
        for body in bad:
            with self.subTest(body=body), self.assertRaises(ValueError):
                importer.draft(self.inbox, body)

    def test_publish_rejects_secrets_and_tampering(self):
        pack = importer.draft(self.inbox, self.body())
        cases = []
        leak = json.loads(json.dumps(pack))
        leak["chunks"][0]["text"] += " api_key=abcdef123456"
        cases.append(leak)
        traversal = json.loads(json.dumps(pack))
        traversal["id"] = "../evil"
        cases.append(traversal)
        orphan = json.loads(json.dumps(pack))
        orphan["cards"].append({"question": "q", "answer": "a", "source": "missing"})
        cases.append(orphan)
        mismatch = json.loads(json.dumps(pack))
        mismatch["meta"]["id"] = "other"
        cases.append(mismatch)
        for case in cases:
            with self.subTest(), self.assertRaises(ValueError):
                importer.publish(case, self.courses)
        self.assertFalse((self.courses / "linux").exists())
        self.assertFalse((self.courses / "evil").exists())
        self.assertFalse((self.courses.parent / "evil").exists())

    def test_concurrent_publish(self):
        from concurrent.futures import ThreadPoolExecutor
        pack = importer.draft(self.inbox, self.body())
        def attempt(_):
            try:
                importer.publish(pack, self.courses)
                return True
            except FileExistsError:
                return False
        with ThreadPoolExecutor(2) as pool:
            self.assertCountEqual(pool.map(attempt, range(2)), [True, False])
        self.assertTrue((self.courses/"linux"/"pack.json").is_file())

    def test_private_vectors(self):
        from unittest.mock import patch
        pack = importer.draft(self.inbox, self.body())
        with patch.dict(os.environ, STUDY_EMBED_MODEL="demo"):
            pack["embedding_model"] = "demo"
            for c in pack["chunks"]:
                c["vector"] = [3., 4.]
            importer.publish(pack, self.courses)
        root = self.courses / "linux"
        self.assertEqual(json.loads((root/"pack.json").read_text())["chunks"][0]["vector"], [0.6, 0.8])
        self.assertNotIn("vector", json.loads((root/"data/chunks.json").read_text())[0])

    def test_secret_in_manifest_excluded_before_preview(self):
        (self.inbox/"linux basics"/"course.json").write_text(json.dumps({"objectives":["api_key=example"]}))
        with self.assertRaises(ValueError):
            importer.draft(self.inbox, self.body())

    def test_extra_keys_are_dropped(self):
        pack = importer.draft(self.inbox, self.body())
        pack["evil"] = "x"
        pack["chunks"][0]["vector"] = [1.0]
        importer.publish(pack, self.courses)
        saved = json.loads((self.courses / "linux" / "pack.json").read_text())
        self.assertNotIn("evil", saved)
        self.assertNotIn("vector", saved["chunks"][0])




class MobileLibrary(unittest.TestCase):
    def test_a_damaged_book_does_not_drop_the_rest(self):
        """Its list of files is fine and the text inside does not unpack."""
        import library
        rows = {}
        for name,inside in (("libro.epub","uno.xhtml"),("tema.docx","word/document.xml")):
            pack = io.BytesIO()
            with zipfile.ZipFile(pack,"w",zipfile.ZIP_DEFLATED) as z:
                z.writestr(inside,"".join(f"<p>Párrafo {n*n} de prueba</p>" for n in range(300)))
            raw = bytearray(pack.getvalue())
            start = raw.index(inside.encode())+len(inside)
            raw[start:start+60] = b"\xff"*60
            rows[name] = bytes(raw)
        encode = lambda b:base64.b64encode(b).decode()
        pack = library.prepare(None,dict(id="linux-roto",title="Linux",lang="es",lab="theory",topic="linux",files=[
            dict(name="notas.md",data=encode("# Permisos\n\nLa orden chmod cambia los permisos de un fichero de Linux.\n".encode())),
            *(dict(name=k,data=encode(v)) for k,v in rows.items())]))
        self.assertIn("chmod",pack["chunks"][0]["text"])
        self.assertEqual({c["source"] for c in pack["chunks"]},{"notas.md"})
        said = "\n".join(pack["warnings"])
        self.assertIn("libro.epub",said)
        self.assertIn("tema.docx",said)

    def test_epub(self):
        import library
        stream = io.BytesIO()
        with zipfile.ZipFile(stream, "w") as archive:
            archive.writestr("text/01.xhtml","<p>Deploy a cloud resource</p>")
        pack = library.prepare(None, dict(id="cloud", files=[dict(name="book.epub",
            data=base64.b64encode(stream.getvalue()).decode())]))
        self.assertIn("cloud resource",pack["chunks"][0]["text"])

    def test_awkward_names_and_office_files_do_not_drop_the_rest(self):
        """A quote, an emoji or a Word file must not throw away the notes next to it."""
        import base64
        import library
        bread = "# Masa madre\n\nLa masa madre es un fermento de harina y agua que se refresca cada día.\n"
        oven = "# Horno\n\nEl pan se hornea cuando el horno ya está caliente y la hogaza ha doblado su volumen.\n"
        encode = lambda raw: base64.b64encode(raw if isinstance(raw, bytes) else raw.encode()).decode()
        files = [
            dict(name="notas con ñ.md", data=encode(bread)),
            dict(name="mis notas.md", data=encode(bread)),
            dict(name='receta "pan".md', data=encode(oven)),
            dict(name="🍞 pan.md", data=encode(oven + " Se corta al día siguiente.\n")),
            dict(name="pagina.html", data=encode("<h1>Masa</h1><p>La hogaza reposa en un banetón de mimbre antes de hornear.</p>")),
            dict(name="clase.mp4", data=encode(b"\x00\x00\x00\x18ftypmp42")),
            dict(name="clase.vtt", data=encode("WEBVTT\n\n00:00:01.000 --> 00:00:03.000\nEl banetón da forma a la hogaza.\n")),
            dict(name="temario.docx", data=encode(b"PK\x03\x04not-a-document")),
            dict(name="vacio.md", data=encode("")),
            dict(name="roto.pdf", data=encode(b"%PDF-1.1\nnot a pdf")),
            dict(name="../fuera.md", data=encode("Esto no debe salir del directorio de materiales.\n")),
        ]
        pack = library.prepare(None, dict(id="pan", title="Pan de masa madre", lang="es", lab="theory",
                                           topic="pan de masa madre", files=files))
        text = "\n".join(c["text"] for c in pack["chunks"])
        self.assertIn("masa madre", text)
        self.assertIn("hogaza", text)
        self.assertIn("día siguiente", text)
        self.assertIn("banetón", text)
        self.assertNotIn("directorio de materiales", text)
        problems = pack["inventory"]["problems"]
        self.assertTrue(any(p["file"].endswith(".docx") and p["reason"] == "office" for p in problems))
        warnings = "\n".join(pack["warnings"])
        self.assertIn("vacio.md", warnings)
        self.assertIn("roto.pdf", warnings)
        self.assertIn("Guardado como", warnings)
        self.assertIn("receta pan.md", warnings)
        with self.assertRaises(ValueError):
            library.prepare(None, dict(id="pan", files=[dict(name="../x.md", data=encode(bread))]))

    def test_names_that_do_not_fit_or_repeat(self):
        import base64
        import library
        self.assertLessEqual(len(library._stored_name("面"*100+".txt").encode()), 240)
        data = base64.b64encode("# Masa\n\nHarina, agua y tiempo para la hogaza de pan.\n".encode()).decode()
        pack = library.prepare(None, dict(id="pan", title="Pan", lang="es", lab="theory", topic="pan", files=[dict(name="a.md", data=data), dict(name="a?.md", data=data)]))
        self.assertIn("a (2).md", "\n".join(pack["warnings"]))

    def test_sixteen_megabytes_is_kept_and_one_more_byte_is_refused(self):
        """The upload limit is 16 MB. That size is stored; one byte more is refused before a draft."""
        import base64
        from unittest.mock import patch
        import library
        encode = lambda raw: base64.b64encode(raw).decode()
        exact = b"a" * library.MAX_UPLOAD
        over = b"a" * (library.MAX_UPLOAD + 1)
        pack = {"title": "Limite", "meta": {"title": "Limite"}, "lang": "es", "warnings": []}
        with patch("library.importer.draft", return_value=pack) as draft:
            library.prepare(None, dict(id="limite", lang="es", files=[dict(name="limite.md", data=encode(exact))]))
        draft.assert_called_once()
        with self.assertRaises(ValueError) as caught:
            library.prepare(None, dict(id="limite", lang="es", files=[dict(name="limite.md", data=encode(over))]))
        self.assertEqual(str(caught.exception), "Too large")

    def test_connector_contract(self):
        import downloads
        from unittest.mock import patch
        with tempfile.TemporaryDirectory() as d, patch.dict(os.environ, STUDY_DOWNLOADERS="udemy"):
            base = Path(d)
            queue, inbox = base/"queue", base/"inbox"
            for bad in ("http://udemy.com/course","https://udemy.com.other.org/course",
                        "https://udemy.com@x.org/course","https://udemy.com/a?token=test"):
                with self.assertRaises(ValueError):
                    downloads.submit(queue,bad)
            result=downloads.submit(queue,"https://www.udemy.com/course/demo")
            (base/"udemy").write_text("adapter")
            def adapter(argv,**opts):
                self.assertEqual(argv[1],"https://www.udemy.com/course/demo")
                (Path(argv[2])/"lesson.md").write_text("Cloud and containers")
            with patch.object(downloads.subprocess,"run",side_effect=adapter):
                downloads.run(queue,inbox,base)
            self.assertTrue((inbox/result["folder"]/"lesson.md").is_file())
            self.assertNotIn("url",json.loads((queue/(result["job"]+".json")).read_text()))

    def test_bad_batch_does_not_hide_other_courses(self):
        import library
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)/"cloud"
            (folder/".materials").mkdir(parents=True)
            (folder/".materials"/"batch-1.json").write_text("{")
            with self.assertLogs(level="WARNING"):
                self.assertEqual(list(library.batches(folder)),[])


if __name__ == "__main__":
    unittest.main()
