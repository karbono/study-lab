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
