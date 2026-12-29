import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"core"/"ai"))
import json
import os
import shutil
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

import engine


class TestImport(unittest.TestCase):
    def setUp(self):
        env = patch.dict(os.environ, {k:"" for k in ("STUDY_AI_URL","STUDY_AI_MODEL",
                                                      "STUDY_EMBED_MODEL","STUDY_AI_KEY","STUDY_GGUF","STUDY_LLAMA")})
        env.start()
        self.addCleanup(env.stop)
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = Path(t.name)
        # Never use the learner's saved provider or consume their daily allowance.
        os.environ["STUDY_PROGRESS_DIR"] = str(self.root/"progress")

    def test_command_round_keeps_context_and_one_language(self):
        doc = self.root/"Claude Code.md"
        doc.write_text("""# Dynamic model switching (mid-session)
```sh
/model opus # Switch to deep reasoning
grep -n fence guide.md # Lister tous les délimiteurs de code
cp logo.png extension/ # Copier le logo dans l'extension
docker service scale api=3 # Scale the service
```
""")
        course = engine.build(self.root, "es")
        self.assertEqual([x["answer"] for x in course["exercises"]], ["/model opus"])
        self.assertIn(course["exercises"][0]["source"],course["lessons"][0]["sources"])
        self.assertFalse(course["cards"])
        (self.root/"Pods.md").write_text("# Pods\n```sh\n# Lista los pods del clúster\nkubectl get pods\n```")
        self.assertEqual([x["answer"] for x in engine.build(self.root,"es")["exercises"]],["kubectl get pods"])
        self.assertEqual([x["answer"] for x in engine.build(self.root,"en")["exercises"]],["/model opus"])

    def test_cheatsheet_template_is_not_a_card_or_offline_fallback(self):
        text = ("WHAT: [Concrete deliverable] WHERE: [File paths] HOW: [Constraints, approach] "
                "VERIFY: [Success criteria] Plan Mode & Thinking Activation saves levels through xhigh per model.")
        (self.root/"cheatsheet.txt").write_text(text)
        course = engine.build(self.root)
        self.assertTrue(course["chunks"])
        self.assertEqual(course["cards"], [])
        self.assertEqual(engine.generate(course), [])
        self.assertEqual(engine.ask.gaps(text,"cheatsheet",True), [])
        self.assertTrue(engine.ask.template("Be specific in requests (WHAT, WHERE, HOW, VERIFY) 4."))

    def test_pdf_template_and_prose_keep_their_boundary(self):
        page = "WHAT: [Concrete deliverable] WHERE: [File paths] HOW: [Constraints, approach] VERIFY: [Success criteria]\n\nEl servicio de SSH escucha siempre en el puerto 22 salvo que lo cambies."
        (self.root/"notes.pdf").touch()
        def extract(cmd, **kwargs):
            Path(cmd[-1]).write_text(page)
        with patch.object(engine.subprocess,"run",side_effect=extract):
            course = engine.build(self.root)
        self.assertEqual(len(course["cards"]),1)
        self.assertEqual(course["cards"][0]["answer"],"SSH")
        self.assertNotIn("WHERE",course["cards"][0]["question"])

    def test_command_source_is_not_guessed_from_a_prefix(self):
        text = "```sh\n# List local branches\ngit branch\n```"
        chunks = [dict(id="delete",text="List local branches git branch -d trial"),dict(id="list",text="List local branches git branch")]
        rows = engine._extract_command_exercises([("Git",text,chunks)],"en")
        self.assertEqual(rows[0]["source"],"list")
        chunks.append(dict(id="copy",text=chunks[1]["text"]))
        self.assertNotIn("source",engine._extract_command_exercises([("Git",text,chunks)],"en")[0])

    def test_template_preserves_independent_paragraphs_and_numeric_lists(self):
        useful = "Puertos: [80, 443]. El servidor web escucha en los dos puertos."
        self.assertEqual(engine.ask.prose("WHAT: [Deliverable]\n\n"+useful), useful)

    def test_code_and_private_material(self):
        (self.root/"cmd.md").write_text("# Shell\n```\n# dnf install httpd\n# other\n```")
        (self.root/"credentials.txt").write_text("DB_PASSWORD=synthetic")
        course = engine.build(self.root)
        self.assertIn("dnf install",course["chunks"][0]["text"])
        self.assertEqual(len(course["chunks"]),1)
        self.assertFalse(engine._safe_url("https://example.org/#access_token=synthetic"))

    def test_import(self):
        (self.root/"intro.md").write_text("# Accounts\nCreate users in the console.")
        (self.root/"demo.srt").write_text("1\n00:01:02,300 --> 00:01:04,000\nOpen the storage\nmenu\n\n")
        (self.root/"demo.mp4").write_bytes(b"")
        (self.root/"links.yaml").write_text('- title: Guide\n  url: https://example.org/help')
        (self.root/"notes.html").write_text("<script>bad()</script><p>A &amp; B.</p>")
        course = engine.build(self.root, title="Example")
        self.assertEqual(len(course["chunks"]),4)
        self.assertEqual(course["warnings"],[])
        self.assertEqual(engine.search(course,"usuarios")[0]["source"], "intro.md")
        self.assertEqual(engine.search(course,"almacenamiento")[0]["seconds"],62)
        self.assertEqual(engine.search(course,"Guide")[0]["url"], "https://example.org/help")
        self.assertFalse(engine.tutor(course,"user")["ai"])
        self.assertFalse(engine.tutor(course,"xyz")["sources"])
        self.assertIn("____",engine.generate(course,"en")[0]["question"])
        self.assertNotIn("bad()",json.dumps(course))
        target = self.root/"approved.json"
        engine.publish(course,target)
        self.assertEqual(json.loads(target.read_text())["status"],"published")
        self.assertEqual(course["status"],"draft")
        course["cards"][0]["source"]="abc"
        with self.assertRaises(ValueError):
            engine.publish(course,target)

    def test_web_page_keeps_its_parts(self):
        (self.root/"servicios.html").write_text(
            "<!doctype html><title>Docs</title><nav><ul><li>Menu</li></ul></nav><div>Sidebar</div><main>"
            '<h1>Servicios<a class="headerlink" href="#s">#</a></h1><p>Se arranca con <code>systemctl start</code>.</p>'
            '<h2>Arrancar en C#</h2><div class="highlight-bash"><div class="highlight"><pre><span># nota</span>\n'
            "systemctl&#160;enable <b>--now</b> tienda</pre></div></div>"
            "<ol><li>Mira</li><li><p>Repite</p></li></ol>"
            "<table><tr><th>Modo</th><th>Uso</th></tr><tr><td><p>640</p></td><td>Grupo</td></tr></table>"
            "<dl><dt>umask</dt><dd><p>Permisos nuevos</p></dd></dl><button>Copiar</button></main><footer>Pie</footer>")
        course = engine.build(self.root)
        self.assertEqual([c["title"] for c in course["chunks"]],["Servicios","Arrancar en C#"])
        self.assertEqual(course["chunks"][0]["text"],"Se arranca con `systemctl start`.")
        found = list(engine._records(self.root/"servicios.html",False,"es"))
        self.assertEqual(found[1][1],"```bash\n# nota\nsystemctl enable --now tienda\n```\n\n1. Mira\n2. Repite\n\n"
                                     "Modo | Uso\n640 | Grupo\n\numask: Permisos nuevos")

    def test_broken_web_pages_lose_nothing(self):
        import webpage
        for raw,want in (("<nav>roto <p>texto",None),("",[]),("<nav>Menu</nav>",[]),
                         ('<h2><a class="permalink">Instalar</a><a class="anchor-link">#</a></h2>x',[("Instalar","x")]),
                         ('<pre class="linenos">1 ls\n2 id</pre><td class="gutter"><pre>1\n2</pre></td>',[("n","```\n1 ls\n2 id\n```")]),
                         ("<main>a<nav>b</main>",None),
                         ("<main></main><p>fuera</p>",[("n","fuera")]),
                         ("<h2>Sin cerrar<p>texto</p>",[("Sin cerrar","texto")]),
                         ("<pre>sin cerrar",[("n","```\nsin cerrar\n```")]),
                         ("<p>```bash</p><pre>```\nls\n```</pre>",[("n"," ```bash\n\n~~~\n```\nls\n```\n~~~")]),
                         ("<h1>A</h1><h2></h2>x",[("A","x")])):
            self.assertEqual(webpage.sections("n",raw),want,raw)
        (self.root/"roto.html").write_text("<h1>Uno</h1><nav>dos <p>tres")
        self.assertEqual(engine.build(self.root)["chunks"][0]["text"],"Uno dos tres")

    def test_secrets_and_hidden(self):
        (self.root/".private.txt").write_text("hidden-value")
        (self.root/"symlink.md").symlink_to(self.root/".private.txt")
        (self.root/"credentials.txt").write_text("password=hidden-value")
        (self.root/"links.txt").write_text("https://example.org?token=hidden-value")
        (self.root/"test.webm").write_bytes(b"")
        course = engine.build(self.root)
        self.assertFalse(course["chunks"])
        self.assertNotIn("hidden-value",json.dumps(course))
        self.assertIn("Faltan subtítulos",json.dumps(course,ensure_ascii=False))

    def test_fallback(self):
        (self.root/"lesson.txt").write_text("The group manages permissions.")
        course = engine.build(self.root,"en",use_ai=True)
        self.assertIn("Using local cards",course["warnings"])
        self.assertEqual(engine.tutor(course,"group","en","explain")["answer"],
                         "Source excerpt · The group manages permissions.")

    def test_openai_protocol(self):
        class Model(BaseHTTPRequestHandler):
            def log_message(self,*args):
                pass

            def do_POST(self):
                req = json.loads(self.rfile.read(int(self.headers['Content-Length'])))
                if self.path=="/v1/embeddings":
                    body = {"data":[dict(index=i,embedding=[0,1]) for i in range(len(req["input"]))]}
                elif self.path=="/v1/chat/completions":
                    docs = json.loads(req["messages"][1]["content"])
                    text = "Grounded response" if docs[0]["id"]=="question" else json.dumps(
                        [dict(question="Question",answer="Answer",source=docs[0]["id"])])
                    body = {"choices":[{"message":{"content":text}}]}
                else:
                    self.send_error(404)
                    return
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

        with HTTPServer(("127.0.0.1",0), Model) as server:
            threading.Thread(target=server.serve_forever,daemon=True).start()
            try:
                os.environ.update(STUDY_AI_URL=f"http://127.0.0.1:{server.server_port}/v1",
                                  STUDY_AI_MODEL="test",STUDY_EMBED_MODEL="test-embed")
                (self.root/"note.md").write_text("A storage guide")
                course = engine.build(self.root,"en",use_ai=True)
                self.assertEqual(course["cards"][0]["answer"], "Answer")
                hits = engine.search(course,"unrelated")
                self.assertEqual(hits[0]["text"], "A storage guide")
                self.assertNotIn("vector",hits[0])
                self.assertTrue(engine.tutor(course,"storage")["ai"])
            finally:
                server.shutdown()

    @unittest.skipUnless(shutil.which("pdftotext"), "requires Poppler")
    def test_pdf(self):
        pdf = b"""%PDF-1.4
1 0 obj << /Type /Catalog /Pages 2 0 R >> endobj
2 0 obj << /Type /Pages /Count 1 /Kids [3 0 R] >> endobj
3 0 obj << /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << /Font << /F 4 0 R >> >> /Contents 5 0 R >> endobj
4 0 obj << /Type /Font /Subtype /Type1 /BaseFont /Helvetica >> endobj
5 0 obj << /Length 44 >> stream
BT /F 14 Tf 50 700 Td (Test PDF page) Tj ET
endstream
endobj
trailer << /Root 1 0 R /Size 6 >>
%%EOF"""
        (self.root/"book.pdf").write_bytes(pdf)
        c = engine.build(self.root)
        self.assertEqual(c["chunks"][0]["text"],"Test PDF page")

    def test_multisource_importers_and_command_extraction(self):
        # Tracker ficha metadata (exported courses)
        (self.root/"ficha.txt").write_text("Título: Curso de Contenedores\nIdioma: Español\n")
        meta = engine.detect_meta(self.root)
        self.assertEqual(meta, {"title": "Curso de Contenedores", "lang": "es"})
        # Section hierarchy + locale suffix stripping + enlaces.txt
        sec = self.root / "01 - Fundamentos"
        sec.mkdir()
        (sec/"01 - Intro.es.srt").write_text("1\n00:00:05,000 --> 00:00:09,000\nHola contenedores\n\n")
        (sec/"01 - Intro - enlaces.txt").write_text("Docs oficiales\n  https://example.org/docs\n")
        # Udemy quiz_html structure
        (sec/"02 - Test.html").write_text(
            "<!doctype html><html><body><h1>Test</h1>"
            "<div class=q><h3><span class=n>1.</span></h3><p>¿Qué comando lista pods?</p>"
            '<ol type="a"><li>oc get pods</li><li>ls -l</li></ol>'
            "<details><summary>Ver respuesta</summary><ul><li><span class=ok>a) oc get pods ✔</span></li></ul>"
            "<div>Lista los pods activos.</div></details></div></body></html>"
        )
        # Red Hat *_toc.txt structure
        (self.root/"rh124_toc.txt").write_text(
            "# comment\nch01|#1 Intro Linux\nch01s01|GE:Open shell\nch01s02|LAB:First lab\n"
        )
        # Safe CLI code block extraction (ignores rm -rf and # comment lines)
        (sec/"03 - Commands.md").write_text(
            "# Pods\n```sh\n# find the largest files\noc get pods -n demo\nrm -rf /tmp/bad\n```\n"
        )
        # Preserve YAML title: across metadata lines in links.yaml
        (self.root/"links.yaml").write_text(
            "- title: Official Docs\n  type: guide\n  url: https://example.org/official\n"
        )
        # O'Reilly course_structure.json embedded transcript
        (self.root/"course_structure.json").write_text(json.dumps({
            "title": "Fallback Title",
            "modules": [{"title": "Mod A", "lessons": [{"videos": [
                {"title": "Video X", "transcript": "Understanding SELinux contexts"},
                {"title": "01 - Intro", "transcript": "Module A duplicate allowed"},
            ]}]}]
        }))
        course = engine.build(self.root, lang="es", title=meta["title"])
        titles = {l["title"] for l in course["lessons"]}
        self.assertIn("01 - Intro", titles)
        self.assertIn("1 Intro Linux", titles)
        self.assertIn("Video X", titles)
        self.assertEqual(next(l for l in course["lessons"] if l["title"] == "01 - Intro")["module"], "01 - Fundamentos")
        self.assertTrue(any(c["answer"].startswith("a) oc get pods") for c in course["cards"]))
        self.assertTrue(any(c["url"] == "https://example.org/docs" for c in course["chunks"]))
        self.assertEqual(next(c["title"] for c in course["chunks"] if c["url"] == "https://example.org/official"), "Official Docs")
        self.assertTrue(any(e["answer"] == "oc get pods -n demo" for e in course["exercises"]))
        self.assertTrue(any(e["answer"] == "oc get pods -n demo" and e["task"] == "Find the largest files" for e in course["exercises"]))
        self.assertFalse(any("visto en" in e["task"] for e in course["exercises"]))
        self.assertFalse(any("find the largest" in e["answer"] for e in course["exercises"]))
        self.assertFalse(any("rm -rf" in e["answer"] for e in course["exercises"]))
        self.assertIn("1 Intro Linux", course["objectives"])
        # Malformed course_structure.json and invalid tutor mode do not crash or leak
        (self.root/"course_structure.json").write_text('{"modules": 123}')
        self.assertEqual(list(engine._embedded_transcripts(self.root, set())), [])
        self.assertIn("sources", engine.tutor(course, "oc", "es", "bogus_mode"))

    def test_local_model_prompt_localization_and_format_vtt_time(self):
        import local_model
        self.assertEqual(engine._format_vtt_time(3661.25), "01:01:01.250")
        chunks = [{"id": "question", "text": "como uso chmod"}, {"id": "abc", "text": "chmod 640 report.txt"}]
        sys_es, usr_es, n_es = local_model._build_prompt("[mode:hint] hint", chunks, "es")
        self.assertIn("español", sys_es)
        self.assertIn("No escribas comandos", sys_es)
        self.assertIn("Pregunta del alumno: como uso chmod", usr_es)
        self.assertEqual(n_es, 180)
        sys_en, usr_en, _ = local_model._build_prompt("[mode:explain] explain", chunks, "en")
        self.assertIn("English", sys_en)
        self.assertIn("Student question: como uso chmod", usr_en)
        sys_c, usr_c, n_c = local_model._build_prompt("Return only a JSON array", chunks, "es")
        self.assertIn("autocontenida", sys_c)
        self.assertIn("Fragmento (abc):", usr_c)
        self.assertEqual(n_c, 220)

    def test_rst_headings_code_blocks_and_directives(self):
        rst_doc = (
            ".. _intro_anchor:\n\n"
            "**************\n"
            "Inventory Guide\n"
            "**************\n\n"
            ".. toctree::\n"
            "   :maxdepth: 2\n\n"
            "   other_page\n\n"
            "Use ``ansible-inventory`` to inspect hosts. See :ref:`more <details>`.\n\n"
            "Listing hosts\n"
            "=============\n\n"
            ".. note::\n"
            "   Keep your inventory in version control.\n\n"
            ".. warning::\n\n"
            "   Run it first with:\n\n"
            "   .. code-block:: bash\n\n"
            "      ansible-inventory --graph\n\n"
            ".. tabs::\n\n"
            "   Text inside a tab.\n\n"
            "Call :py:func:`os.path.join` or :func:`__init__`, and see :doc:`/guide/my_page`.\n\n"
            ".. py:function:: run(cmd)\n\n"
            "   Runs a command.\n\n"
            ".. tab-set::\n\n"
            "   .. tab-item:: Fedora\n\n"
            "      .. prompt:: bash $\n\n"
            "         # as root\n\n"
            "         :key: value\n"
            "         dnf install ansible\n\n"
            ".. |name| replace:: Ansible\n\n"
            "List all hosts in YAML format:\n\n"
            ".. code-block:: bash\n"
            "   :caption: Check inventory\n\n"
            "   ansible-inventory -i inventory.ini --list\n"
        )
        (self.root / "guide.rst").write_text(rst_doc, encoding="utf-8")
        course = engine.build(self.root, "en", "RST Demo")
        titles = [c["title"] for c in course["chunks"]]
        all_text = "\n".join(c["text"] for c in course["chunks"])
        self.assertTrue(any("Inventory Guide" in t for t in titles))
        self.assertTrue(any("Listing hosts" in t for t in titles))
        self.assertNotIn(".. _intro_anchor:", all_text)
        self.assertNotIn(".. toctree::", all_text)
        self.assertNotIn(".. code-block::", all_text)
        self.assertNotIn("**************", all_text)
        self.assertNotIn("::", all_text)
        self.assertIn("ansible-inventory --graph", all_text)
        self.assertIn("Text inside a tab.", all_text)
        for part in ("`os.path.join` or `__init__`","see my page","`run(cmd)`","**Fedora**","dnf install ansible",":key: value"):
            self.assertIn(part, all_text)
        self.assertNotIn("as root", " ".join(titles))
        self.assertNotIn("replace", all_text)
        self.assertIn("Keep your inventory in version control.", all_text)
        self.assertIn("`ansible-inventory`", all_text)
        self.assertIn("See more.", all_text)
        self.assertTrue(any("ansible-inventory -i inventory.ini --list" in e["answer"] for e in course["exercises"]))

    def test_epub_ocr_skips_notice_strips_head_and_splits_parts(self):
        import zipfile
        epub = self.root / "2014_sample_book.epub"
        with zipfile.ZipFile(epub, "w") as z:
            z.writestr("EPUB/content.opf", "<package><metadata><dc:title>Sample Book</dc:title></metadata></package>")
            z.writestr("EPUB/notice.html", "<html><body><p>Notice This book was produced in EPUB format by the Internet Archive.</p></body></html>")
            z.writestr("EPUB/nav.xhtml", "<html><body><h1></h1></body></html>")
            for n in range(1, 41):
                extra = "<h1>$title</h1>" if n == 20 else ""
                z.writestr(f"EPUB/page_{n}.html", f"<html><head><title>Page {n}</title></head><body>{extra}<p>Contenido real de la pagina numero {n} sobre comandos y ficheros en Linux.</p></body></html>")
        course = engine.build(self.root, "es", "Sample")
        all_text = "\n".join(c["text"] for c in course["chunks"])
        titles = [c["title"] for c in course["chunks"]]
        self.assertNotIn("Internet Archive", all_text)
        self.assertNotIn("Page 1", all_text)
        self.assertNotIn("Page 20", all_text)
        self.assertFalse(any("$title" in t for t in titles))
        # Long headingless OCR book is split into multiple readable parts instead of one monolith
        parts = {t.partition(" › ")[0] for t in titles if " › " in t}
        self.assertGreaterEqual(len(parts), 2)
        self.assertTrue(all("Sample Book · Parte" in p for p in parts))

    def test_cards_do_not_repeat_and_skip_indexes_and_halves(self):
        for name in ("uno","dos"):
            (self.root/f"{name}.md").write_text(f"# Tema {name}\n\nLos Pods son las unidades más pequeñas que se pueden crear en Kubernetes, según el tema {name}.\n",encoding="utf-8")
        (self.root/"tres.md").write_text("# Libro\n\nInstalar Git 12 Configurar 18 Ayuda 21 Ramas 34 Fusionar 41 Servidores 57 Resumen 63\n\n## Ramas\n\nUna rama es un puntero a un commit. Se mueve con cada commit nuevo que haces en ella.\n",encoding="utf-8")
        course = engine.build(self.root,"es","Demo")
        asked = [c["question"] for c in course["cards"]]
        self.assertEqual(asked.count("¿Qué son los Pods?"),1)
        self.assertEqual(len(asked),len(set(asked)),asked)
        self.assertFalse([c for c in course["cards"] if "Configurar 18" in c["answer"]])
        book = next(x for x in course["lessons"] if x["title"]!="uno" and "rama" in x["summary"].lower())
        self.assertNotIn("Configurar 18",book["summary"])

    def test_parts_of_a_page_that_are_not_text(self):
        import time
        self.assertEqual(engine._without("İ<style/>uno<style>x</style>dos",("style",)),"İ<style/>unodos")
        self.assertEqual(engine._without("a<HEAD><title>x</title></head >b<script>1</script>c<style>d",("head","script","style")),"abc<style>d")
        start = time.monotonic()
        engine._without("<script>"*200_000,("head","script","style"))
        self.assertLess(time.monotonic()-start,5)

    def test_epub_with_few_titles_keeps_its_chapters(self):
        import zipfile
        with zipfile.ZipFile(self.root/"largo.epub","w") as z:
            for n in range(1,121):
                z.writestr(f"p{n:03}.xhtml",f"<html><body>{f'<h1>Capítulo {n//40+1}: Redes</h1>' if n%40==1 else ''}<p>La página {n} explica cómo viaja un paquete por la red.</p></body></html>")
        titles = {c["title"] for c in engine.build(self.root,"es","Redes")["chunks"]}
        for n in (1,2,3):
            self.assertIn(f"Capítulo {n}: Redes",titles)

    def test_epub_keeps_the_text_of_odd_titles(self):
        import zipfile
        with zipfile.ZipFile(self.root/"libro.epub","w") as z:
            z.writestr("a.xhtml","<html><body><h1>Shell</h1><p>El shell expande las variables antes de ejecutar.</p><h2>La variable $PATH</h2><p>Dice dónde buscar los programas.</p>"
                "<h2>Redirigir con &lt; y &gt;</h2><p>Cambian la entrada y la salida.</p><h2>$titulo</h2><p>Este texto sigue siendo del capítulo.</p></body></html>")
        course = engine.build(self.root,"es","Shell")
        titles = " ".join(c["title"] for c in course["chunks"])
        text = " ".join(c["text"] for c in course["chunks"])
        self.assertIn("$PATH",titles)
        self.assertNotIn("$titulo",titles)
        for part in ("buscar los programas","la entrada y la salida","sigue siendo del capítulo"):
            self.assertIn(part,text)

    def test_cards_ask_real_questions_without_leaking_answer_or_boilerplate(self):
        md = (
            "# Documentación\n\n"
            "**¡Bienvenido a la documentación en Castellano!** Esta página solo enlaza a secciones.\n\n"
            "## Bake\n\n"
            "Bake is an abstraction for the `docker build` command that lets you manage your build configuration consistently across your team.\n\n"
            "## Drenar un nodo de forma segura\n\n"
            "Antes de realizar tareas de mantenimiento en un nodo del clúster debes expulsar los pods en ejecución de forma controlada.\n"
        )
        (self.root / "guia.md").write_text(md, encoding="utf-8")
        course = engine.build(self.root, "es", "Demo")
        qs = [c["question"] for c in course["cards"]]
        ans = [c["answer"] for c in course["cards"]]
        self.assertTrue("¿Qué es Bake?" in qs, qs)
        self.assertFalse(any(q.startswith("Resume el punto clave de ") for q in qs), qs)
        self.assertFalse(any("¡Bienvenido" in a for a in ans))
        for c in course["cards"]:
            self.assertNotIn(c["answer"][:35], c["question"])
        # Lesson summary skips the welcome boilerplate
        self.assertIn("Bake is an abstraction", course["lessons"][0]["summary"])

    def test_html_doc_strips_permalink_anchors_nav_bar_and_feedback_sections(self):
        import webpage
        html = (
            "<html><body>"
            "<h2>2.5. Querying a Table <a href='#top'>#</a></h2>"
            "<p>Use SELECT to retrieve rows from a table.</p>"
            "<p>Prev | Up | Next</p>"
            "<h2>Submit correction</h2>"
            "<p>If you see anything in the documentation that is not correct, use this form.</p>"
            "</body></html>"
        )
        parts = webpage.sections("doc", html)
        self.assertEqual(len(parts), 1)
        self.assertEqual(parts[0][0], "2.5. Querying a Table")
        self.assertIn("Use SELECT", parts[0][1])
        self.assertNotIn("Prev | Up | Next", parts[0][1])

class OfflineTutor(unittest.TestCase):
    def test_batch_contract(self):
        item = dict(question="Task",reference="Answer",response="Attempt")
        first = dict(id=1,verdict="right",reason="Equivalent.")
        second = dict(first,id=2)
        with patch.object(engine.provider,"current",return_value=dict(kind="api")), patch.object(engine,"_chat") as chat:
            for rows in ("bad",[],[first],[first,first],[first,dict(second,verdict="maybe")],
                         [first,dict(second,reason="")],[dict(first,id=True),second],[first,dict(second,id=3)],[second,first]):
                chat.return_value = json.dumps(rows)
                result = engine.tutor({},"","en","grade",dict(items=[item,item]))
                self.assertEqual(result["ai"],rows==[second,first])
                if not result["ai"]:
                    self.assertEqual(result["answer"],"")
            # Wrapped, as many models do.
            chat.return_value = "Here it is:\n```json\n"+json.dumps([first,second])+"\n```"
            result = engine.tutor({},"","en","grade",dict(items=[item,item]))
            self.assertEqual(json.loads(result["answer"]),[first,second])

    def test_review_commands_and_prose(self):
        for work,example in (("Reiniciaría el servicio","systemctl restart web"),("git commit","git status\ngit commit"),
                            ("chmod 644 file","chmod 600 file"),("grep old file","grep new file")):
            reply = engine._review_fallback(work,"",[dict(text=example,title="Task")],True)
            self.assertNotIn("en lugar de",reply)
        self.assertEqual(engine._cmd_subcommand(["-C","repo","commit"],"git"),"commit")

    def test_hint_excludes_the_answer_and_reason(self):
        with patch.object(engine.provider,"secret",return_value=""), patch.object(engine,"search",return_value=[]), \
                patch.object(engine.provider,"current",return_value=dict(kind="api",model="test")), \
                patch.object(engine,"_chat",return_value="Hint") as chat:
            engine.tutor(dict(chunks=[]),"Question","en","hint",dict(reference="answer",reason="answer"))
            self.assertNotIn("answer",str(chat.call_args.args[1]))
