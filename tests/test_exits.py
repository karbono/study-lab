"""One file loaded again into a draft, and what a search with no results offers."""
import base64
import json
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]
import catalog
import server  # noqa: E402


def _enc(data):
    return base64.b64encode(data if isinstance(data, bytes) else data.encode("utf-8")).decode()


def _pdf(texts):
    body = [b"<< /Type /Catalog /Pages 2 0 R >>", b"", b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in texts:
        stream = b"BT /F1 12 Tf 40 700 Td (%s) Tj ET" % text.encode() if text else b""
        kids.append(b"%d 0 R" % (len(body) + 1))
        body.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>" % (len(body) + 2))
        body.append(b"<< /Length %d >>\nstream\n%s\nendstream" % (len(stream), stream))
    body[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>" % (b" ".join(kids), len(kids))
    out, at = b"%PDF-1.4\n", []
    for i, x in enumerate(body, 1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n" % (i, x)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n" % (len(body) + 1) + b"".join(b"%010d 00000 n \n" % x for x in at)
    return out + b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n" % (len(body) + 1, start)


class ReloadSingleFileTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.prev = (catalog.ROOT, catalog.INBOX, catalog.store, catalog.shelf, catalog.free,
                     dict(catalog.courses), dict(catalog.metadata), dict(catalog.drafts), catalog.job)
        catalog.ROOT = base / "courses"
        catalog.INBOX = base / "inbox"
        catalog.ROOT.mkdir()
        catalog.INBOX.mkdir()
        catalog.courses.clear()
        catalog.metadata.clear()
        catalog.drafts.clear()
        catalog.job = None
        catalog.init(base / "progress/.drafts", base / "progress/.covers", base / "progress/.free")

    def tearDown(self):
        (catalog.ROOT, catalog.INBOX, catalog.store, catalog.shelf, catalog.free,
         courses, metadata, drafts, catalog.job) = self.prev
        catalog.courses.clear()
        catalog.courses.update(courses)
        catalog.metadata.clear()
        catalog.metadata.update(metadata)
        catalog.drafts.clear()
        catalog.drafts.update(drafts)
        self.tmp.cleanup()

    def test_reload_document_batch(self):
        old = dict(name="base.md", data=_enc("# Permisos\n\nchmod 640 cambia permisos de lectura y escritura para el grupo."))
        st, draft = catalog.change("draft", dict(files=[old], id="curso-mix", title="Linux permisos", lang="es", lab="theory", plan=dict(goal="learn")))
        self.assertEqual(st, 200, draft)
        raw = b"# Services\n\nUse systemctl enable --now nginx to start the web server and enable automatic startup."
        st, upload = catalog.change("video", dict(documents=True, files=[dict(name="services.md", size=len(raw))]))
        self.assertEqual(st, 200, upload)
        st, part = catalog.change("video", dict(batch=upload["batch"], index=0, offset=0, data=_enc(raw)))
        self.assertEqual(st, 200, part)
        request = dict(token=draft["token"], replace="base.md", documentBatch=upload["batch"])
        self.assertEqual(catalog.change("reload", dict(request, file=old))[0], 400)
        st, result = catalog.change("reload", request)
        self.assertEqual(st, 200, result)
        self.assertEqual(result["added"]["file"], "services.md")

    def test_reload_endpoint_is_registered(self):
        self.assertIn("/api/import/reload", server.IMPORT)
        self.assertGreaterEqual(server.LIMITS["/api/import/reload"], 16_000_000)

    @unittest.skipUnless(shutil.which("pdftotext"), "poppler")
    def test_reload_replaces_scanned_problem_and_preserves_draft(self):
        folder = catalog.INBOX / "curso-mix"
        folder.mkdir()
        (folder / "base.md").write_text("# Permisos\n\nchmod 640 cambia permisos de lectura y escritura para el grupo.\n", encoding="utf-8")
        (folder / "escaneado.pdf").write_bytes(_pdf([None, None]))
        (folder / "clase.mp4").write_bytes(b"0")

        st, created = catalog.change("draft", dict(folder="curso-mix", id="curso-mix", title="Linux permisos", lang="es", lab="theory", plan=dict(goal="learn")))
        self.assertEqual(st, 200, created)
        token = created["token"]
        problems = {p["file"]: p["reason"] for p in created["draft"]["inventory"]["problems"]}
        self.assertEqual(problems["escaneado.pdf"], "scanned")
        self.assertEqual(problems["clase.mp4"], "transcript")
        before_chunks = len(created["draft"]["chunks"])

        st_empty, res_empty = catalog.change("reload", dict(token=token, replace="escaneado.pdf", file=dict(name="vacio.txt", data=_enc("   "))))
        self.assertEqual(st_empty, 400)
        self.assertIn("Empty file: vacio.txt", res_empty["error"])
        # Still intact after failed reload
        self.assertEqual(len(catalog.drafts[token]["pack"]["chunks"]), before_chunks)

        fixed_text = "# Servicios\n\nCon systemctl enable --now nginx activas y arrancas el servicio de red de forma persistente.\n"
        st_ok, res_ok = catalog.change("reload", dict(token=token, replace="escaneado.pdf", file=dict(name="escaneado-ocr.txt", data=_enc(fixed_text))))
        self.assertEqual(st_ok, 200, res_ok)
        after_problems = {p["file"]: p["reason"] for p in res_ok["draft"]["inventory"]["problems"]}
        self.assertNotIn("escaneado.pdf", after_problems)
        self.assertEqual(after_problems["clase.mp4"], "transcript")
        self.assertGreater(len(res_ok["draft"]["chunks"]), before_chunks)
        self.assertTrue(any("systemctl" in c["text"] for c in res_ok["draft"]["chunks"]))

        st_missing, _ = catalog.change("reload", dict(token="no-existe", replace="a.pdf", file=dict(name="a.txt", data=_enc("hola"))))
        self.assertEqual(st_missing, 404)

    def test_reload_replaces_non_pdf_problems_and_preserves_draft(self):
        folder = catalog.INBOX / "curso-mix-nopdf"
        folder.mkdir()
        (folder / "base.md").write_text("# Permisos\n\nchmod 640 cambia permisos de lectura y escritura para el grupo.\n", encoding="utf-8")
        (folder / "esquema.png").write_bytes(b"\x89PNG\r\n\x1a\n")
        (folder / "clase.mp4").write_bytes(b"0")
        (folder / "guia.docx").write_bytes(b"PK\x03\x04")
        (folder / "vacio.txt").write_text("", encoding="utf-8")

        st, created = catalog.change("draft", dict(folder="curso-mix-nopdf", id="curso-mix-nopdf", title="Linux permisos", lang="es", lab="theory", plan=dict(goal="learn")))
        self.assertEqual(st, 200, created)
        token = created["token"]
        inv = created["draft"]["inventory"]
        problems = {p["file"]: p["reason"] for p in inv["problems"]}
        self.assertEqual(problems["esquema.png"], "image")
        self.assertEqual(problems["clase.mp4"], "transcript")
        self.assertEqual(problems["guia.docx"], "office")
        self.assertEqual(problems["vacio.txt"], "empty")
        self.assertEqual(inv["silent"], 1)
        before_chunks = len(created["draft"]["chunks"])
        before_problems = dict(problems)

        st_empty, res_empty = catalog.change("reload", dict(token=token, replace="clase.mp4", file=dict(name="vacio2.txt", data=_enc("   "))))
        self.assertEqual(st_empty, 400)
        self.assertIn("Empty file: vacio2.txt", res_empty["error"])
        self.assertEqual(len(catalog.drafts[token]["pack"]["chunks"]), before_chunks)
        cur_problems = {p["file"]: p["reason"] for p in catalog.drafts[token]["pack"]["inventory"]["problems"]}
        self.assertEqual(cur_problems, before_problems)

        transcript = "# Servicios\n\nCon systemctl enable --now nginx activas y arrancas el servicio.\n"
        st_tr, res_tr = catalog.change("reload", dict(token=token, replace="clase.mp4", file=dict(name="clase.txt", data=_enc(transcript))))
        self.assertEqual(st_tr, 200, res_tr)
        inv_tr = res_tr["draft"]["inventory"]
        problems_tr = {p["file"]: p["reason"] for p in inv_tr["problems"]}
        self.assertNotIn("clase.mp4", problems_tr)
        self.assertEqual(inv_tr["silent"], 0)
        self.assertEqual(problems_tr["esquema.png"], "image")
        self.assertEqual(problems_tr["guia.docx"], "office")
        self.assertEqual(problems_tr["vacio.txt"], "empty")
        self.assertGreater(len(res_tr["draft"]["chunks"]), before_chunks)
        self.assertTrue(any("systemctl" in c["text"] for c in res_tr["draft"]["chunks"]))

        img_desc = "# Esquema de red\n\nEl esquema muestra el cortafuegos nftables entre la red interna y la salida.\n"
        st_img, res_img = catalog.change("reload", dict(token=token, replace="esquema.png", file=dict(name="esquema.md", data=_enc(img_desc))))
        self.assertEqual(st_img, 200, res_img)
        problems_img = {p["file"]: p["reason"] for p in res_img["draft"]["inventory"]["problems"]}
        self.assertNotIn("esquema.png", problems_img)
        self.assertEqual(problems_img["guia.docx"], "office")
        self.assertEqual(problems_img["vacio.txt"], "empty")

        st_missing, _ = catalog.change("reload", dict(token="no-existe", replace="clase.mp4", file=dict(name="clase.txt", data=_enc("hola"))))
        self.assertEqual(st_missing, 404)


    def test_a_better_copy_takes_the_place_of_what_was_read(self):
        folder = catalog.INBOX / "partes"
        folder.mkdir()
        (folder / "permisos.md").write_text("# Permisos\n\nchmod 640 cambia permisos de lectura y escritura para el grupo en Linux.\n", encoding="utf-8")
        (folder / "redes.md").write_text("# Redes\n\nip addr rnuestra las direccíones de la maquína Linux en cada interfaz.\n", encoding="utf-8")
        st, made = catalog.change("draft", dict(folder="partes", id="partes", title="Linux", lang="es", lab="theory", plan=dict(goal="learn")))
        self.assertEqual(st, 200, made)
        token = made["token"]
        inventory = catalog.drafts[token]["pack"]["inventory"]
        inventory["problems"] = [dict(file="redes.md", kind="notes", reason="partly"), *(dict(file=f"i{n}.png", kind="image", reason="image") for n in range(199))]
        inventory["reasons"] = dict(partly=1, image=950)
        better = "# Redes\n\nip addr muestra las direcciones de la máquina Linux en cada interfaz.\n"
        st, res = catalog.change("reload", dict(token=token, replace="redes.md", file=dict(name="redes-ocr.md", data=_enc(better))))
        self.assertEqual(st, 200, res)
        text = "\n".join(c["text"] for c in res["draft"]["chunks"])
        self.assertIn("muestra las direcciones", text)
        self.assertIn("chmod 640", text)
        self.assertNotIn("rnuestra", text)
        self.assertNotIn("rnuestra", json.dumps(catalog.drafts[token]["units"], ensure_ascii=False))
        self.assertEqual(res["draft"]["inventory"]["reasons"], dict(image=950))

    def test_a_file_that_could_not_be_read_is_not_called_empty(self):
        self.assertEqual(catalog._empty_upload_names(dict(files=[dict(name="roto.pdf", data=base64.b64encode(b"%PDF-1.4 x").decode())])), [])


class SearchFallbackTest(unittest.TestCase):
    def test_empty_search_returns_suggestions_simpler_and_topics(self):
        course = dict(
            title="Linux",
            lang="es",
            status="published",
            lab="theory",
            lessons=[dict(title="Cortafuegos y puertos", summary="...", sources=["c1"])],
            cards=[],
            objectives=[],
            exercises=[],
            warnings=[],
            chunks=[
                dict(id="c1", title="Cortafuegos", text="Usa nftables para filtrar puertos en el servidor linux.", source="linux.md", seconds=None, url=""),
            ],
        )
        res = catalog.respond({"linux": course}, dict(course="linux", action="search", query="cortafuegs kubernetes", lang="es"))
        self.assertEqual(res["sources"], [])
        self.assertIn("cortafuegos", res["suggestions"])
        self.assertIn("Cortafuegos y puertos", res["topics"])
        self.assertTrue(isinstance(res["simpler"], list))
        res_simple = catalog.respond({"linux": course}, dict(course="linux", action="search", query="nftables inexistente", lang="es"))
        self.assertTrue(res_simple["sources"])
        res_miss = catalog.respond({"linux": course}, dict(course="linux", action="search", query="cortafuegs inexistente", lang="es"))
        self.assertEqual(res_miss["sources"], [])
        self.assertIn("cortafuegos", res_miss["suggestions"])


if __name__ == "__main__":
    unittest.main()
