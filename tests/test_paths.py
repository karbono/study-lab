"""Tests for curated IT learning paths, combined sources and one-click examples."""
from __future__ import annotations

import copy
import json
import sys
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

BASE = Path(__file__).resolve().parents[1]
CORE = BASE / "core"
sys.path[:0] = [str(p) for p in (CORE, CORE / "ai", CORE / "importer", BASE / "providers")]

import catalog  # noqa: E402
import importer  # noqa: E402
import library  # noqa: E402
import paths  # noqa: E402
import server  # noqa: E402
import synthesis  # noqa: E402


class PathsCatalogTests(unittest.TestCase):
    def test_shipped_catalog_is_valid(self):
        errors = paths.validate(examples_root=catalog.EXAMPLES)
        self.assertEqual(errors, [], "\n".join(errors))
        data = paths.load()
        self.assertGreaterEqual(len(data["paths"]), 60)
        self.assertTrue(paths.REQUIRED_AREAS.issubset({a["id"] for a in data["areas"]}))
        by_id = {p["id"]: p for p in data["paths"]}
        for pid in (
            "ceph-storage", "s3-object-storage", "vmware-vsphere",
            "opensearch-search", "kafka-messaging", "siem-soc",
            "itil-service-management", "csharp-dotnet", "php-backend",
            "linux-performance-debugging",
        ):
            self.assertIn(pid, by_id)
        # Future uncreated examples stay linked without breaking catalog output.
        cat = paths.catalogue(catalog.EXAMPLES)
        cat_by_id = {p["id"]: p for p in cat["paths"]}
        self.assertEqual(cat_by_id["kubernetes-admin"]["example"], {"es": "kubernetes-es", "en": "kubernetes-en"})
        self.assertEqual(cat_by_id["ansible-automation"]["example"], {"es": "automation-es", "en": "automation-en"})
        self.assertEqual(cat_by_id["iac-opentofu"]["example"], {"es": "automation-es", "en": "automation-en"})
        self.assertEqual(cat_by_id["aws-architect"]["example"], {"es": "cloud-es", "en": "cloud-en"})
        auto_ex = next(e for e in cat["examples"] if e["folder"] == "automation-es")
        self.assertEqual(auto_ex["software"], ["ansible", "opentofu"])

    def test_validator_catches_invalid_entries(self):
        bad = copy.deepcopy(paths.load())
        bad["paths"][0]["software"] = ["nginx", "apache"]
        bad["paths"][0]["queries"]["es"] = ["!@#$%"]
        bad["paths"][0]["objectives"]["en"] = bad["paths"][0]["objectives"]["en"][:-1]
        bad["paths"][0]["example"] = {"es": "does-not-exist"}
        errors = paths.validate(bad, examples_root=catalog.EXAMPLES, require_examples=True)
        joined = "\n".join(errors)
        self.assertIn("rival", joined)
        self.assertIn("discover._words", joined)
        self.assertIn("count mismatch", joined)
        self.assertIn("missing ready course", joined)

    def test_examples_discovery_skips_proposal_and_supports_dynamic_folders(self):
        ready = paths.examples(catalog.EXAMPLES, existing=("linux-es",))
        by_folder = {item["folder"]: item for item in ready}
        self.assertIn("linux-es", by_folder)
        self.assertIn("linux-en", by_folder)
        self.assertIn("networks-es", by_folder)
        self.assertIn("networks-en", by_folder)
        self.assertNotIn("devops", by_folder)
        self.assertTrue(by_folder["linux-es"]["installed"])
        self.assertFalse(by_folder["networks-es"]["installed"])
        self.assertEqual(by_folder["linux-es"]["path"], "linux-basics")
        self.assertEqual(by_folder["networks-es"]["path"], "routing-switching")

        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            py_dir = root / "python-es"
            py_dir.mkdir()
            (py_dir / "course.json").write_text(json.dumps({
                "id": "python-es",
                "title": "Python básico",
                "lang": "es",
                "lab": "docker",
                "chapters": [{"title": "Variables", "labs": []}],
            }), encoding="utf-8")
            (py_dir / "notes.md").write_text("# Variables\n\nTexto breve de prueba.\n", encoding="utf-8")
            cat = paths.catalogue(root)
            py_path = next(p for p in cat["paths"] if p["id"] == "python-basics")
            self.assertEqual(py_path["example"], {"es": "python-es"})


class PathsImportTests(unittest.TestCase):
    def test_objectives_without_material_become_gaps_without_invented_prose(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            folder = inbox / "linux-notes"
            folder.mkdir()
            (folder / "notes.md").write_text(
                "# Permisos en Linux\n\nUsa chmod 644 para asignar permisos de lectura y escritura al propietario.\n",
                encoding="utf-8",
            )
            missing_obj = "Configurar replicación cuántica hipotética en el núcleo"
            pack = importer.draft(inbox, {
                "folder": "linux-notes",
                "id": "linux-test",
                "title": "Linux prueba",
                "lang": "es",
                "lab": "ssh",
                "path": "linux-basics",
                "objectives": [
                    "Interpretar y cambiar permisos con chmod",
                    missing_obj,
                ],
            })
            self.assertEqual(pack["path"], "linux-basics")
            self.assertEqual(pack["meta"]["path"], "linux-basics")
            units, _ = synthesis.synthesize(pack["synthesis"], "es")
            missing_units = [u for u in units if missing_obj in u["title"] or u["title"] == missing_obj]
            self.assertTrue(missing_units, "Expected uncovered objective to remain as a unit")
            self.assertTrue(any(u["gaps"] for u in missing_units))
            self.assertTrue(synthesis.blockers(units))
            for chunk in pack["chunks"]:
                self.assertNotIn("cuántica", chunk["text"])
            for lesson in pack["lessons"]:
                self.assertNotIn("cuántica", lesson["summary"])

    def test_draft_rejects_invalid_path_and_objectives(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            folder = inbox / "sample"
            folder.mkdir()
            (folder / "a.md").write_text("# Hola\n\nContenido suficiente.\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                importer.draft(inbox, {"folder": "sample", "id": "ok-id", "path": "no-such-path"})
            with self.assertRaises(ValueError):
                importer.draft(inbox, {"folder": "sample", "id": "ok-id", "objectives": []})
            with self.assertRaises(ValueError):
                importer.draft(inbox, {"folder": "sample", "id": "ok-id", "objectives": ["token=ghp_" + "A" * 40]})

    def test_library_prepare_combines_folder_and_notes(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            brought = inbox / "Libre - redes"
            brought.mkdir()
            (brought / "guide.md").write_text(
                "# VLAN 802.1Q\n\nLas etiquetas VLAN separan dominios de difusión en capa dos.\n",
                encoding="utf-8",
            )
            pack = library.prepare(inbox, {
                "folder": "Libre - redes",
                "id": "redes-mix",
                "title": "Redes mix",
                "lang": "es",
                "lab": "docker",
                "path": "routing-switching",
                "notes": "# Mis apuntes\n\nApunte propio sobre rutas estáticas y OSPF.\n",
                "links": ["https://example.org/docs"],
            })
            sources = pack["synthesis"]["sources"]
            self.assertGreaterEqual(len(sources), 2)
            all_text = "\n".join(c["text"] for c in pack["chunks"])
            self.assertIn("VLAN", all_text)
            self.assertIn("rutas estáticas", all_text)
            self.assertEqual(pack["path"], "routing-switching")

    def test_a_folder_with_uploads_keeps_its_links_and_credits(self):
        import base64
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            brought = inbox / "Libre - redes"
            (brought / "references").mkdir(parents=True)
            (brought / "guide.md").write_text("# VLAN 802.1Q\n\nLas etiquetas VLAN separan dominios de difusión en capa dos.\n", encoding="utf-8")
            (brought / "references" / "links.txt").write_text("https://example.org/old\n", encoding="utf-8")
            (brought / "course.json").write_text(json.dumps({"title": "Redes", "lang": "es", "sources": {
                "guide.md": {"title": "Guía de VLAN", "kind": "official", "date": "2024"}}}), encoding="utf-8")
            pack = library.prepare(inbox, {"folder": "Libre - redes", "id": "redes-mix", "lang": "es", "lab": "theory",
                                           "files": [{"name": "guide.md", "data": base64.b64encode("# Rutas\n\nUna ruta estática se escribe a mano en cada router.\n".encode()).decode()}],
                                           "links": ["https://example.org/docs"]})
            self.assertEqual(pack["title"], "Redes")
            text = "\n".join(c["text"] for c in pack["chunks"])
            self.assertIn("VLAN", text)
            self.assertIn("ruta estática", text)
            self.assertIn("Guía de VLAN", json.dumps(pack["synthesis"]["sources"], ensure_ascii=False))
            kept = json.dumps(pack, ensure_ascii=False)
            self.assertIn("https://example.org/old", kept)
            self.assertIn("https://example.org/docs", kept)

    def test_several_folders_make_one_course(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            for name, text, author in (("Libre - a", "Una VLAN separa dominios de difusión en capa dos.", "Ada"), ("Libre - b", "Una ruta estática se escribe a mano en cada router.", "Bea"), ("Libre - c", "OSPF calcula el camino más corto entre routers.", "Cai")):
                (inbox / name).mkdir()
                (inbox / name / "01-fuente.md").write_text(f"# Redes {author}\n\n{text}\n", encoding="utf-8")
                (inbox / name / "course.json").write_text(json.dumps({"title": "Redes", "lang": "es", "sources": {"01-fuente.md": {"title": "Guía de " + author, "kind": "book"}}}), encoding="utf-8")
            pack = library.prepare(inbox, {"folder": "Libre - a", "id": "redes", "title": "Redes", "lang": "es", "lab": "theory"}, "", [(inbox, "Libre - b"), (inbox, "Libre - c")])
            text = "\n".join(c["text"] for c in pack["chunks"])
            told = json.dumps(pack["synthesis"]["sources"], ensure_ascii=False)
            for word, author in (("VLAN", "Ada"), ("ruta estática", "Bea"), ("OSPF", "Cai")):
                with self.subTest(author=author):
                    self.assertIn(word, text)
                    self.assertIn("Guía de " + author, told)
            alone = library.prepare(inbox, {"folder": "", "id": "redes", "title": "Redes", "lang": "es", "lab": "theory"}, "", [(inbox, "Libre - b")])
            self.assertIn("ruta estática", alone["chunks"][0]["text"])
            self.assertEqual(sorted(x.name for x in (inbox / "Libre - a").iterdir()), ["01-fuente.md", "course.json"])
            with self.assertRaises(ValueError):
                library.prepare(inbox, {"folder": "Libre - a", "id": "redes", "lang": "es", "lab": "theory"}, "", [(inbox, "../x")])

    def test_library_prepare_rejects_traversal_folder(self):
        with tempfile.TemporaryDirectory() as tmp:
            inbox = Path(tmp)
            with self.assertRaises(ValueError):
                library.prepare(inbox, {
                    "folder": "../escape",
                    "id": "bad",
                    "notes": "Algún texto de prueba.",
                })


class PathsPublishAndHttpTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = Path(self.tmp.name)
        self.courses_dir = root / "courses"
        self.drafts_dir = root / "drafts"
        self.covers_dir = root / "covers"
        self.free_dir = root / "free"
        self.progress_dir = root / "progress"
        for d in (self.courses_dir, self.drafts_dir, self.covers_dir, self.free_dir, self.progress_dir):
            d.mkdir()
        self.orig = (
            catalog.ROOT, catalog.store, catalog.shelf, catalog.free,
            catalog.courses.copy(), catalog.metadata.copy(), catalog.drafts.copy(),
            server.PROGRESS, server.API_MODE,
        )
        catalog.ROOT = self.courses_dir
        catalog.store = self.drafts_dir
        catalog.shelf = self.covers_dir
        catalog.free = self.free_dir
        catalog.courses.clear()
        catalog.metadata.clear()
        catalog.drafts.clear()
        server.PROGRESS = self.progress_dir
        server.API_MODE = "open"

    def tearDown(self):
        (
            catalog.ROOT, catalog.store, catalog.shelf, catalog.free,
            old_courses, old_meta, old_drafts,
            server.PROGRESS, server.API_MODE,
        ) = self.orig
        catalog.courses.clear()
        catalog.courses.update(old_courses)
        catalog.metadata.clear()
        catalog.metadata.update(old_meta)
        catalog.drafts.clear()
        catalog.drafts.update(old_drafts)
        self.tmp.cleanup()

    def test_one_click_publish_examples_and_errors(self):
        status, payload = catalog.change("example", {"folder": "linux-es"})
        self.assertEqual(status, 201, payload)
        self.assertEqual(payload["id"], "linux-es")
        self.assertGreater(payload["chapters"], 0)
        self.assertEqual(catalog.metadata["linux-es"]["path"], "linux-basics")

        status_dup, _ = catalog.change("example", {"folder": "linux-es"})
        self.assertEqual(status_dup, 409)

        status_net, payload_net = catalog.change("example", {"folder": "networks-es"})
        self.assertEqual(status_net, 201, payload_net)
        self.assertEqual(catalog.metadata["networks-es"]["path"], "routing-switching")

        status_k8s, payload_k8s = catalog.change("example", {"folder": "kubernetes-es"})
        self.assertEqual(status_k8s, 201, payload_k8s)
        self.assertEqual(catalog.metadata["kubernetes-es"]["path"], "kubernetes-admin")
        self.assertEqual(payload_k8s["chapters"], 9)
        self.assertEqual(payload_k8s["labs"], 9)

        status_bad, _ = catalog.change("example", {"folder": "devops"})
        self.assertEqual(status_bad, 404)

        status_missing, _ = catalog.change("example", {"folder": "no-existe"})
        self.assertEqual(status_missing, 404)

    def test_http_paths_example_and_labs_suggest_merge(self):
        httpd = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
        port = httpd.server_address[1]
        thread = threading.Thread(target=httpd.serve_forever, daemon=True)
        thread.start()
        try:
            def get_json(path):
                with urllib.request.urlopen(f"http://127.0.0.1:{port}{path}", timeout=10) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))

            def post_json(path, body):
                req = urllib.request.Request(
                    f"http://127.0.0.1:{port}{path}",
                    data=json.dumps(body).encode("utf-8"),
                    headers={"Content-Type": "application/json"},
                    method="POST",
                )
                with urllib.request.urlopen(req, timeout=20) as resp:
                    return resp.status, json.loads(resp.read().decode("utf-8"))

            st, cat = get_json("/api/import/paths")
            self.assertEqual(st, 200)
            self.assertGreaterEqual(len(cat["paths"]), 45)
            self.assertTrue(any(e["folder"] == "linux-es" for e in cat["examples"]))

            with mock.patch("catalog._pictures"):
                st, pub = post_json("/api/import/example", {"folder": "networks-es"})
            self.assertEqual(st, 201)
            self.assertEqual(pub["id"], "networks-es")

            with mock.patch.object(server.software, "suggest", return_value=["nginx", "apache", "docker"]):
                st, labs_payload = get_json("/api/labs?course=networks-es")
            self.assertEqual(st, 200)
            # Path software comes first, and rival apache is filtered out after nginx.
            self.assertEqual(labs_payload["suggest"][:3], ["frr", "containerlab", "nettools"])
            self.assertIn("nginx", labs_payload["suggest"])
            self.assertNotIn("apache", labs_payload["suggest"])
        finally:
            httpd.shutdown()
            httpd.server_close()
            thread.join(timeout=5)


if __name__ == "__main__":
    unittest.main()
