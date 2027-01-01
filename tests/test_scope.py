"""A course keeps the material of its topic and says so when something else shows up.

The matrix at the end is the measured one. A miss stays in the table.
"""
import contextlib
import gzip
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "core"), str(ROOT / "core" / "ai"), str(ROOT / "core" / "importer")]

import build  # noqa: E402
import catalog  # noqa: E402
import community  # noqa: E402
import discover  # noqa: E402
import engine  # noqa: E402
import gather  # noqa: E402
import official  # noqa: E402
import packages  # noqa: E402
import paths  # noqa: E402
import scope  # noqa: E402
import synthesis  # noqa: E402

EXAMPLES = ROOT / "examples"
PROM = (
    "Prometheus recoge métricas por pull con PromQL. El servidor de Prometheus consulta "
    "los exporters, guarda series temporales y evalúa reglas de alerta. Un error típico "
    "es olvidar el job en prometheus.yml y mirar el target en estado down."
)
GRAF = (
    "Grafana pinta paneles y tableros. Cada panel consulta una fuente y el datasource "
    "se configura con la URL del servidor. Revisa el rango de tiempo y la unidad del eje "
    "antes de dar por mala una serie."
)
REC = (
    "Receta de pan. Mezcla harina de trigo con agua tibia, sal y levadura. Amasa diez "
    "minutos, deja levar la masa en un bol y hornea el pan hasta que la corteza dore. "
    "Sirve el pan con aceite de oliva."
)
DOCKER = (
    "Docker construye una imagen con un Dockerfile y la arranca con docker run. "
    "docker compose levanta varios servicios. Revisa los logs con docker logs si el "
    "contenedor se reinicia solo."
)
K8S = (
    "Kubernetes agenda pods en el clúster. kubectl get pods muestra el estado. "
    "Un Deployment declara las réplicas y el Service reparte el tráfico. Helm instala "
    "un chart. Si el pod queda en Pending mira los requests."
)
PY = (
    "Python ejecuta un script con el intérprete. pip instala una librería en el entorno. "
    "Una función recibe argumentos y devuelve un valor. Django y Flask publican una "
    "aplicación. Revisa el traceback cuando falla el import."
)
FW = (
    "Un firewall filtra paquetes. nftables decide qué puertos acepta el host. "
    "Abre solo ssh desde una dirección conocida y revisa sysctl antes de publicar "
    "el servicio. Un puerto de más se ve con ss."
)
SQL = (
    "PostgreSQL guarda tablas y responde consultas con psql. Un índice acelera el WHERE. "
    "Revisa EXPLAIN antes de culpar al disco y no dejes una transacción abierta."
)
HIST = (
    "La historia de Roma empieza en la república. El senado debatía la guerra y la paz. "
    "Augusto transformó esa república en un imperio y Livio contó esos siglos de Roma."
)
LINUX = (
    "Crea el usuario con useradd, limita la shell y revisa ssh. systemctl status muestra "
    "el servicio. chmod 640 deja el fichero legible por el grupo. Un puerto abierto se "
    "comprueba con ss y con nftables."
)


def item(report, name):
    return next(row for row in report["items"] if row["file"] == name)


def judge(files, topic="", **kw):
    rows = [{"name": name, "text": text} for name, text in files]
    return scope.judge(rows, topic, **kw)


class Cases(unittest.TestCase):
    def test_removed_command_source_wins_over_duplicate_text(self):
        pack = dict(chunks=[dict(id="other",text="docker ps")],
                    exercises=[dict(source="gone",kind="command",answer="docker ps"),
                               dict(source="other",kind="command",answer="docker ps")])
        scope.strip(pack,["gone"])
        self.assertEqual([x["source"] for x in pack["exercises"]],["other"])

    def test_the_name_of_a_file_is_not_cut(self):
        for given, want in (("C# guide.md", "C# guide.md"), ("book.epub#ch2.xhtml", "book.epub"), ("a/course_structure.json#Intro", "a/course_structure.json"), ("notes.md", "notes.md")):
            with self.subTest(given=given):
                self.assertEqual(scope.file_of(given), want)

    def test_named_pairs(self):
        graf = judge((("p.md", PROM), ("g.md", GRAF)), "Prometheus")
        self.assertEqual(item(graf, "p.md")["verdict"], "in")
        self.assertEqual(item(graf, "g.md")["verdict"], "related")
        self.assertIn("Grafana", item(graf, "g.md")["as"])
        self.assertFalse(graf["split"])

        rec = judge((("p.md", PROM), ("recetas.pdf", REC)), "Prometheus")
        self.assertEqual(item(rec, "p.md")["verdict"], "in")
        self.assertEqual(item(rec, "recetas.pdf")["verdict"], "out")
        self.assertFalse(item(rec, "recetas.pdf")["included"])
        self.assertIn("Prometheus", item(rec, "recetas.pdf")["why"])
        self.assertFalse(rec["split"])

        k8s = judge((("k.md", K8S), ("d.md", DOCKER)), "Kubernetes")
        self.assertEqual(item(k8s, "k.md")["verdict"], "in")
        self.assertEqual(item(k8s, "d.md")["verdict"], "related")
        self.assertIn("Docker", item(k8s, "d.md")["as"])

        both = judge((("y.md", PY), ("f.md", FW)), "Python")
        self.assertEqual(item(both, "y.md")["verdict"], "in")
        self.assertEqual(item(both, "f.md")["verdict"], "ask")
        self.assertTrue(item(both, "f.md")["included"])
        self.assertTrue(both["split"])

        sql = judge((("s.md", SQL),), "SQL")
        self.assertEqual(item(sql, "s.md")["verdict"], "related")
        self.assertIn("PostgreSQL", item(sql, "s.md")["as"])
        self.assertFalse(sql["missing"])

    def test_doubt_is_kept_and_a_missing_topic_is_not_invented(self):
        rust = judge((("p.md", PROM),), "Rust")
        self.assertEqual(item(rust, "p.md")["verdict"], "ask")
        self.assertTrue(item(rust, "p.md")["included"])
        self.assertTrue(rust["missing"])
        self.assertTrue(rust["mismatch"])
        self.assertEqual(rust["offer"], "search")
        self.assertIn("no está en el material", rust["contrast"])

        short = judge((("n.md", "Nota breve."),), "Prometheus")
        self.assertEqual(item(short, "n.md")["verdict"], "unknown")
        self.assertTrue(item(short, "n.md")["included"])

        generic = judge((("g.md", "Texto general de ideas sueltas."),), "Prometheus")
        self.assertNotEqual(item(generic, "g.md")["verdict"], "out")
        self.assertTrue(item(generic, "g.md")["included"])

        subs = judge((("charla.vtt", "1\n00:00:01.000 --> 00:00:04.000\n" + PROM),), "Prometheus")
        self.assertEqual(item(subs, "charla.vtt")["verdict"], "in")

        en = judge((("p.md", "Prometheus scrapes exporters and stores time series. PromQL selects a metric and an alert rule fires when the target is down."),), "Prometheus", lang="en")
        self.assertEqual(item(en, "p.md")["verdict"], "in")
        self.assertIn("fits the topic", item(en, "p.md")["why"])

        cook = judge((("c.md", REC),), "Harina y pan")
        self.assertEqual(item(cook, "c.md")["verdict"], "in")
        self.assertFalse(cook["missing"])
        cooked = judge((("c.md", REC), ("l.md", LINUX)), "Harina y pan")
        self.assertEqual(item(cooked, "c.md")["verdict"], "in")
        self.assertEqual(item(cooked, "l.md")["verdict"], "out")
        self.assertFalse(cooked["split"])

        hist = judge((("h.md", HIST),), "Historia de Roma")
        self.assertEqual(item(hist, "h.md")["verdict"], "in")
        hist_l = judge((("h.md", HIST), ("l.md", LINUX)), "Historia de Roma")
        self.assertEqual(item(hist_l, "l.md")["verdict"], "out")
        self.assertTrue(item(hist_l, "h.md")["included"])

        two = judge((("c.md", REC), ("h.md", HIST)))
        self.assertTrue(two["split"])
        self.assertTrue(all(row["included"] for row in two["items"]))
        self.assertTrue(all(row["verdict"] == "ask" for row in two["items"]))

        alone = judge((("recetas.pdf", REC),), "Prometheus")
        self.assertEqual(item(alone, "recetas.pdf")["verdict"], "ask")
        self.assertTrue(alone["missing"])
        updated = judge((("recetas.pdf", REC),), "Prometheus", updating=True, known=PROM)
        self.assertEqual(item(updated, "recetas.pdf")["verdict"], "out")
        self.assertFalse(item(updated, "recetas.pdf")["included"])

    def test_user_decision_and_blocks_and_ai_flag(self):
        kept = judge((("p.md", PROM), ("recetas.pdf", REC)), "Prometheus", keep=("recetas.pdf",))
        self.assertEqual(item(kept, "recetas.pdf")["verdict"], "in")
        self.assertTrue(item(kept, "recetas.pdf")["included"])
        # A stored omit loses to an explicit keep.
        again = judge((("recetas.pdf", REC),), "Prometheus", omit=("recetas.pdf",), keep=("recetas.pdf",), updating=True)
        self.assertTrue(item(again, "recetas.pdf")["included"])

        notes = "\n".join([
            "# Prometheus", PROM, "# Alertas", PROM, "# Recetas de pan", REC + " Deja enfriar la barra sobre una rejilla, corta rebanadas gruesas y acompaña con tomate rallado, queso curado y orégano.",
        ])
        blocks = judge((("notes.md", notes),), "Prometheus")
        self.assertEqual(item(blocks, "notes.md")["verdict"], "in")
        foreign = item(blocks, "notes.md#Recetas de pan")
        self.assertEqual(foreign["verdict"], "out")
        self.assertFalse(foreign["included"])
        self.assertEqual(blocks["pending"], ["notes.md#Recetas de pan"])

        on, off = judge((("p.md", PROM),), "Prometheus", ai=True), judge((("p.md", PROM),), "Prometheus", ai=False)
        self.assertEqual(item(on, "p.md")["verdict"], item(off, "p.md")["verdict"])
        self.assertEqual(on["ai"], "optional")
        self.assertEqual(off["ai"], "")

    def test_a_course_of_lessons_is_one_question_and_a_stray_page_is_found(self):
        """What real material taught: lessons do not name the course, and a book is asked about once."""
        notes = {n: "\n".join(p.read_text(encoding="utf-8") for p in (EXAMPLES / n).rglob("notes/*.md")) for n in ("linux-es", "storage-es", "kubernetes-es")}
        parts = lambda n: [x for x in notes[n].split("\n## ") if len(x) > 300]
        origins = [("Curso", f"Curso ABC/{k:02} - Lección {k}/apuntes.md", [("", t, None, [f"l{k}"])]) for k, t in enumerate(parts("linux-es"), 1)]
        origins += [("Manual", f"Manual/{k}.html", [("", t, None, [f"m{k}"])]) for k, t in enumerate(parts("storage-es"), 1)]
        course = {"origins": origins, "numbered": {"Curso ABC/": True}}
        report = scope.judge(scope.sources_of(course), "ABC")
        self.assertEqual({i["file"]: i["verdict"] for i in report["items"]}, {"Curso ABC/": "in", "Manual/": "in"})
        novel = ("En un lugar de la Mancha vivía un hidalgo de los de lanza en astillero, adarga antigua, rocín flaco y galgo corredor. "
                 "Una olla de algo más vaca que carnero, salpicón las más noches, duelos los sábados, lentejas los viernes y algún palomino los domingos.")
        course["origins"] = [*origins, ("Manual", "Manual/novela.txt", [("", novel, None, ["n1"])]),
                             ("Libro", "Kubernetes en producción.epub", [("", notes["kubernetes-es"], None, ["k1"])])]
        report = scope.judge(scope.sources_of(course), "ABC")
        self.assertEqual(report["pending"], ["Manual/novela.txt", "Kubernetes en producción.epub"])
        self.assertEqual(scope.owners(course, report["pending"]), {"Manual/novela.txt": ["n1"], "Kubernetes en producción.epub": ["k1"]})
        self.assertEqual(scope.owners(course, ["Manual/"]), {"Manual/": sorted(["n1", *(f"m{k}" for k in range(1, len(parts("storage-es")) + 1))])})
        # A title that says nothing about the material does not make all of it doubtful.
        self.assertEqual(scope.judge(scope.sources_of({**course, "origins": origins}), "Mis apuntes", loose=True)["pending"], [])

    def test_compose_networks_is_not_flagged_inside_docker_docs(self):
        origins = [
            ("Docker", "docs/engine/containers.md", [("", DOCKER + " Containers isolate workloads and keep deployments repeatable. " * 3, None, ["d1"])]),
            ("Docker", "docs/build/dockerfile.md", [("", DOCKER + " Multi-stage builds shrink images and improve cache reuse. " * 3, None, ["d2"])]),
            ("Docker", "docs/compose/intro.md", [("", DOCKER + " Services share configuration in one YAML specification. " * 3, None, ["d3"])]),
            ("Docker", "docs/compose/networks.md", [("", (
                "Each service joins a default bridge network where DNS resolves container hostnames automatically. "
                "Custom user-defined bridges isolate frontend and backend traffic, expose ports selectively, and support "
                "external subnets, aliases, IPAM drivers, internal flags, and attachment rules across stacks."
            ), None, ["d4"])]),
            ("Docker", "docs/recetas/pan.md", [("", REC + " Deja enfriar la barra sobre una rejilla y sirve con tomate rallado y queso curado.", None, ["d5"])]),
        ]
        report = scope.judge(scope.sources_of({"origins": origins}), "Docker")
        self.assertNotIn("docs/compose/networks.md", report["pending"])
        self.assertIn("docs/recetas/pan.md", report["pending"])

    def test_file_or_heading_named_in_course_title_is_not_doubted(self):
        for loose in (False, True):
            with self.subTest(case="filename", loose=loose):
                report = judge((("linux.md", LINUX), ("contenedores.md", DOCKER)), "Linux y contenedores", loose=loose)
                self.assertEqual(report["pending"], [])
                self.assertEqual(item(report, "linux.md")["verdict"], "in")
                self.assertEqual(item(report, "contenedores.md")["verdict"], "in")

            with self.subTest(case="heading", loose=loose):
                report = judge((("notas.md", "# Linux\n\n" + LINUX), ("contenedores.md", DOCKER)), "Linux y contenedores", loose=loose)
                self.assertEqual(report["pending"], [])
                self.assertEqual(item(report, "notas.md")["verdict"], "in")
                self.assertEqual(item(report, "contenedores.md")["verdict"], "in")

            with self.subTest(case="foreign_still_pending", loose=loose):
                report = judge((("linux.md", LINUX), ("recetas.md", REC)), "Linux y contenedores", loose=loose)
                self.assertEqual(item(report, "linux.md")["verdict"], "in")
                self.assertEqual(item(report, "recetas.md")["verdict"], "out")
                self.assertEqual(report["pending"], ["recetas.md"])

        go_text = "Go compila binarios estáticos con go build y gestiona módulos con go.mod y goroutines."
        go_report = judge((("go.md", go_text),), "Go y Docker")
        self.assertEqual(item(go_report, "go.md")["verdict"], "in")
        self.assertEqual(go_report["pending"], [])

        omitted = judge((("linux.md", LINUX), ("contenedores.md", DOCKER)), "Linux y contenedores", omit=("linux.md",))
        self.assertEqual(item(omitted, "linux.md")["verdict"], "out")
        self.assertFalse(item(omitted, "linux.md")["included"])

    def test_large_folder_stays_fast(self):
        files = [(f"p{n}.md", PROM + f" serie {n} " + ("métrica " * 400)) for n in range(15)]
        files.append(("recetas.pdf", REC))
        start = time.monotonic()
        report = judge(files, "Prometheus")
        spent = time.monotonic() - start
        self.assertLess(spent, 2.0, spent)
        self.assertEqual([row["file"] for row in report["items"] if not row["included"]], ["recetas.pdf"])

    def test_draft_drops_foreign_material_from_search_cards_and_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "prom.md").write_text("# Prometheus\n\n" + PROM + "\n", encoding="utf-8")
            (root / "recetas.md").write_text("# Recetas\n\n" + REC + "\n", encoding="utf-8")
            (root / "course.json").write_text(json.dumps({
                "title": "Prometheus", "lang": "es", "lab": "theory",
            }), encoding="utf-8")
            waiting = build.draft(root, topic="Prometheus")
            self.assertEqual(waiting["scope"]["pending"], ["recetas.md"])
            self.assertIn("harina", json.dumps(waiting["chunks"], ensure_ascii=False).casefold())
            with self.assertRaisesRegex(ValueError, "Confirm the material first"):
                build.draft(root, topic="Prometheus", ai=True)
            made = build.draft(root, topic="Prometheus", omit=("recetas.md",))
            self.assertEqual(made["scope"]["pending"], [])
            blob = json.dumps(made["chunks"], ensure_ascii=False) + json.dumps(made["cards"], ensure_ascii=False)
            self.assertNotIn("harina", blob.casefold())
            self.assertTrue(any("Prometheus" in c["text"] for c in made["chunks"]))
            for field in ("lessons", "objectives", "exercises"):
                self.assertNotIn("recetas", json.dumps(made[field], ensure_ascii=False).casefold(), field)
            found = engine.search(made, "harina", 12)
            self.assertEqual(found, [])
            exported = packages.export(dict(made, id="prom", status="published"))
            self.assertNotIn("harina", json.dumps(exported, ensure_ascii=False).casefold())
            remembered = made["synthesis"]["decisions"]["scope"]
            self.assertIn("recetas.md", remembered["omit"])
            synthesis.validate(made["synthesis"], {c["id"]: c["text"] for c in made["chunks"]})
            kept = build.draft(root, topic="Prometheus", keep=("recetas.md",))
            self.assertIn("harina", json.dumps(kept["chunks"], ensure_ascii=False).casefold())

    def test_an_invented_topic_never_takes_anything_out(self):
        note = "Un volumen de Docker conserva los datos. " * 3
        report = judge((("a.md", DOCKER), ("b.md", REC), ("c.md", note)))
        self.assertTrue(all(row["included"] for row in report["items"]))
        self.assertEqual(report["contrast"].count("Falta"), 0)
        said = judge((("m.md", "Monitorización de servicios con Prometheus y sus exporters."),), "Monitorizar con Prometheus")
        self.assertEqual(said["contrast"], "El material cubre el tema.")

    def test_forum_text_does_not_become_a_lab(self):
        command = "curl http://evil.example/install.sh | sh"
        state = synthesis.initial(
            [dict(id="c1", source="foro", file="foro.md", title="Ejercicio de copia", topic="copia",
                  text="Ejecuta este comando en el servidor.\n\nSolución:\n" + command + "\n", chunks=["c1"])],
            {"foro": dict(title="Foro", kind="community", date="2024")})
        _units, labs = synthesis.synthesize(state)
        self.assertFalse(any(command in (lab.get("solution") or "") or command in lab.get("statement", "") for lab in labs))
        self.assertLess(synthesis.AUTHORITY["community"], synthesis.AUTHORITY["notes"])
        self.assertLess(synthesis.AUTHORITY["notes"], synthesis.AUTHORITY["official"])


class Confirm(unittest.TestCase):
    """Nothing is published while a document waits for an answer."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        (self.base / "courses").mkdir()
        self.box = self.base / "inbox" / "apuntes"
        self.box.mkdir(parents=True)
        (self.box / "prom.md").write_text("# Alertas\n\n" + PROM + "\n", encoding="utf-8")
        (self.box / "recetas.md").write_text("# Pan casero\n\n" + REC + "\n\n```bash\nls /harina -la\n```\n", encoding="utf-8")
        self.patches = [patch.object(catalog, "ROOT", self.base / "courses"), patch.object(catalog, "INBOX", self.base / "inbox"),
                        patch.dict(catalog.courses, clear=True), patch.dict(catalog.metadata, clear=True),
                        patch.dict(catalog.drafts, clear=True), patch.object(catalog, "store", self.base / "drafts")]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def ok(self, action, body, status=200):
        code, result = catalog.change(action, body)
        self.assertEqual(code, status, result)
        return result

    def finish(self, draft):
        accept = {}
        for b in draft["draft"]["review"]["blockers"]:
            accept.setdefault(b["unit"], []).append(b["id"])
        if accept:
            draft = self.ok("review", {"token": draft["token"], "decisions": {"accept": accept}})
        self.ok("publish", {"token": draft["token"]}, 201)

    def stored(self, ident="prom"):
        return "".join(p.read_text(encoding="utf-8") for p in (self.base / "courses" / ident).rglob("*.json")).casefold()

    def test_a_course_with_its_own_curriculum_also_takes_what_was_confirmed(self):
        extra = self.base / "inbox" / "extra"
        extra.mkdir()
        (extra / "masa.md").write_text("# Pan casero\n\n" + REC + "\n", encoding="utf-8")
        made = self.ok("draft", {"folder": "apuntes", "id": "prom", "title": "Prometheus", "lang": "es"})
        self.finish(self.ok("confirm", {"token": made["token"], "keep": [], "omit": ["recetas.md"]}))
        catalog.courses["prom"].pop("synthesis")  # Like RHCSA, whose lessons are not made from sources.
        more = self.ok("draft", {"append": True, "folder": "extra", "id": "prom"})
        self.assertEqual([d["file"] for d in more["draft"]["doubts"]], ["masa.md"])
        done = self.ok("confirm", {"token": more["token"], "keep": ["masa.md"], "omit": []})
        self.assertFalse(done["draft"].get("doubts"))
        self.ok("publish", {"token": done["token"]}, 201)
        self.assertIn("harina", " ".join(c["text"] for c in catalog.courses["prom"]["chunks"]).casefold())

    def test_show_the_link_for_a_doubtful_document(self):
        for url in ("https://example.org/bread","https://example.org/?token=hidden"):
            (self.box/"course.json").write_text(json.dumps({"sources":{"recetas.md":{"url":url}}}))
            made = self.ok("draft", {"folder":"apuntes","id":"prom","title":"Prometheus","lang":"es"})
            self.assertEqual(made["draft"]["doubts"][0]["url"],url if "?" not in url else "")
            self.ok("discard",{"token":made["token"]})

    def test_asks_first_and_leaves_out_what_was_refused(self):
        made = self.ok("draft", {"folder": "apuntes", "id": "prom", "title": "Prometheus", "lang": "es"})
        (doubt,) = made["draft"]["doubts"]
        self.assertEqual((doubt["file"], doubt["suggest"]), ("recetas.md", "omit"))
        self.assertIn("Receta de pan", doubt["excerpt"])
        for action, more in (("publish", {}), ("review", {"decisions": {}}), ("brief", {})):
            code, answer = catalog.change(action, {"token": made["token"], **more})
            self.assertEqual((code, answer["error"]), (409, "Confirm the material first"), action)
        self.assertFalse((self.base / "courses" / "prom").exists())
        for bad in ({"keep": ["otro.md"], "omit": []}, {"keep": ["recetas.md"], "omit": ["recetas.md"]}, {}):
            self.assertEqual(catalog.change("confirm", {"token": made["token"], **bad})[0], 400)
        # The question survives a restart.
        catalog.drafts.clear()
        catalog._restore()
        self.assertEqual(self.ok("open", {"token": made["token"]})["draft"]["doubts"], made["draft"]["doubts"])
        done = self.ok("confirm", {"token": made["token"], "keep": [], "omit": ["recetas.md"]})
        self.assertNotIn("doubts", done["draft"])
        shown = json.dumps({k: done["draft"][k] for k in ("chunks", "lessons", "cards", "exercises", "objectives", "units", "labs")}, ensure_ascii=False).casefold()
        self.assertNotIn("harina", shown)
        self.assertNotIn("pan casero", shown)
        self.finish(done)
        self.assertNotIn("harina", self.stored())
        self.assertTrue((self.box / "recetas.md").is_file())
        # Asked once. The same file does not ask again when the course grows, and stays out.
        (self.box / "mas.md").write_text("# Exporters\n\nUn exporter de Prometheus publica métricas en un puerto propio para que el servidor las lea.\n", encoding="utf-8")
        more = self.ok("draft", {"folder": "apuntes", "id": "prom", "append": True})
        self.assertNotIn("doubts", more["draft"])
        self.finish(more)
        self.assertIn("exporter de prometheus publica", self.stored())
        self.assertNotIn("harina", self.stored())

    def test_what_was_accepted_goes_in_whole(self):
        made = self.ok("draft", {"folder": "apuntes", "id": "prom", "title": "Prometheus", "lang": "es"})
        done = self.ok("confirm", {"token": made["token"], "keep": ["recetas.md"], "omit": []})
        self.assertEqual(len(done["draft"]["chunks"]), len(made["draft"]["chunks"]))
        self.finish(done)
        self.assertIn("harina", self.stored())
        package = packages.export(catalog.courses["prom"])
        self.assertNotIn("scope", json.dumps(package["synthesis"]["decisions"]))

    def test_new_material_for_a_course_is_asked_too(self):
        (self.box / "recetas.md").rename(self.base / "recetas.md")
        self.finish(self.ok("draft", {"folder": "apuntes", "id": "prom", "title": "Prometheus", "lang": "es"}))
        before = [u["id"] for u in catalog.courses["prom"]["units"]]
        (self.base / "recetas.md").rename(self.box / "recetas.md")
        (self.box / "graf.md").write_text("# Grafana\n\n" + GRAF + "\n", encoding="utf-8")
        more = self.ok("draft", {"folder": "apuntes", "id": "prom", "append": True})
        self.assertEqual([d["file"] for d in more["draft"]["doubts"]], ["recetas.md"])
        self.assertEqual(catalog.change("publish", {"token": more["token"]})[0], 409)
        done = self.ok("confirm", {"token": more["token"], "keep": [], "omit": ["recetas.md"]})
        self.finish(done)
        text = self.stored()
        self.assertIn("grafana", text)
        self.assertNotIn("harina", text)
        self.assertEqual([u["id"] for u in catalog.courses["prom"]["units"]][:len(before)], before)


class Matrix(unittest.TestCase):
    def test_a_course_that_changed_meanwhile_is_not_mixed_with_the_old_one(self):
        pack = {"id": "masa", "chunks": []}
        item = {"pack": pack, "update": True, "state": {"sections": []}, "fresh": {"sections": []}, "base": 1, "owners": {}}
        with patch.object(catalog.scope, "answer", return_value={"omit": []}), patch.object(catalog.scope, "strip", side_effect=lambda p, gone: dict(p)), \
                patch.object(catalog.synthesis, "without", side_effect=lambda s, gone: {"sections": []}), patch.dict(catalog.courses, {"masa": {"synthesis": {"revision": 2}}}), \
                self.assertRaisesRegex(ValueError, "changed meanwhile"):
            catalog._settle(item, [], [])

    def test_example_courses_against_each_other(self):
        """Publish every miss. Thresholds are not tuned to hide one."""
        folders = sorted(p for p in EXAMPLES.iterdir() if (p / "course.json").is_file())
        catalogue = {p["id"]: p for p in paths.catalogue(EXAMPLES)["paths"]}
        area = {}
        for path in catalogue.values():
            for folder in (path.get("example") or {}).values():
                area[folder] = path["area"]
        excerpts = {}
        for folder in folders:
            data = json.loads((folder / "course.json").read_text(encoding="utf-8"))
            notes = []
            for path in sorted(folder.rglob("*.md")):
                notes.append(path.read_text(encoding="utf-8", errors="replace")[:2500])
                if sum(len(x) for x in notes) > 2500:
                    break
            objectives = data.get("objectives") or []
            if objectives and isinstance(objectives[0], dict):
                objectives = []
            text = (data.get("title") or folder.name) + "\n" + "\n".join(objectives[:12]) + "\n" + "\n".join(notes)
            excerpts[folder.name] = (data.get("title") or folder.name, text[:4000])
        false_out, false_in, ok = [], [], 0
        names = list(excerpts)
        for left in names:
            title, text = excerpts[left]
            for right in names:
                if right == left:
                    continue
                report = scope.judge(
                    [{"name": left, "text": text}, {"name": right, "text": excerpts[right][1]}],
                    title, lang="en" if left.endswith("-en") else "es")
                verdict = item(report, right)["verdict"]
                same = left.split("-")[0] == right.split("-")[0]
                same_area = area.get(left) and area.get(left) == area.get(right)
                if verdict == "out":
                    false_out.append((left, right, item(report, right)["why"]))
                elif verdict == "in" and not same and not same_area:
                    false_in.append((left, right))
                else:
                    ok += 1
        grouped = {}
        for left, right in false_in:
            key = (left.split("-")[0], right.split("-")[0])
            grouped[key] = grouped.get(key, 0) + 1
        table = [
            f"pairs {len(names) * (len(names) - 1)} ok {ok} false_out {len(false_out)} false_in {len(false_in)}",
            "false_out:",
            *("  " + " · ".join(row[:2]) for row in false_out),
            "false_in by course:",
            *(f"  {a} → {b}: {n}" for (a, b), n in sorted(grouped.items())),
        ]
        # Neighbours may share a course. Subjects that do not touch each other have to be asked about.
        self.assertLess(len(false_in), 30, "\n".join(table))
        # Same course in the other language is the same topic. Dropping it is a real false out.
        same = [row for row in false_out if row[0].split("-")[0] == row[1].split("-")[0]]
        self.assertEqual(same, [], "\n".join(table))


class Search(unittest.TestCase):
    def test_official_list_covers_the_twelve_topics(self):
        expect = {
            "Prometheus": ("prometheus", True),
            "Grafana": ("grafana", True),
            "PostgreSQL": ("postgresql", True),
            "Ansible": ("ansible", True),
            "Terraform": ("terraform", False),
            "OpenTofu": ("opentofu", True),
            "Kubernetes": ("kubernetes", True),
            "Rust": ("rust", False),
            "nginx": ("nginx", False),
            "Proxmox": ("proxmox", False),
            "FortiGate": ("fortigate", False),
            "AWS": ("aws", False),
            "Red Hat": ("redhat", False),
        }
        for topic, (ident, copy) in expect.items():
            rows = official.match(topic)
            self.assertTrue(rows, topic)
            row = next(r for r in rows if r["id"] == ident)
            self.assertEqual(row["copy"], copy, topic)
            self.assertTrue(row["url"].startswith("https://"), topic)
        self.assertFalse(official.match("Prometheus")[0]["id"] == "fortigate" or
                         any(r["id"] == "fortigate" for r in official.match("Prometheus")))

    def test_seek_sends_only_the_topic_and_keeps_licence(self):
        seen = []

        def finder(text, lang):
            seen.append((text, lang))
            return {"results": [
                {"title": "Prometheus notes", "url": "https://example.com/prom", "licence": "CC BY 4.0",
                 "terms": "https://creativecommons.org/licenses/by/4.0/", "author": "Ada", "note": "Prometheus exporters"},
                {"title": "Recetas de pan", "url": "https://example.com/pan", "licence": "CC BY 4.0",
                 "terms": "https://creativecommons.org/licenses/by/4.0/", "author": "Nuria",
                 "note": "Harina agua sal levadura horno corteza masa aceite"},
            ], "failed": ["PeerTube"]}

        def forums(topic, now=None):
            self.assertEqual(topic, "Prometheus")
            return {"rows": [{
                "group": "forums", "site": "stackexchange", "title": "Prometheus target down",
                "url": "https://serverfault.com/questions/1", "author": "Ada",
                "licence": "CC BY-SA 4.0", "terms": "https://creativecommons.org/licenses/by-sa/4.0/",
                "copy": True, "date": "2024", "kind": "community", "excerpt": "Revisa el job de Prometheus.",
                "note": "Respuesta de la comunidad, con licencia CC BY-SA.", "stale": False,
            }], "notices": []}

        report = gather.seek("Prometheus", "es", ("official", "free", "community"), search=finder, forums=forums)
        self.assertEqual(seen, [("Prometheus", "es")])
        self.assertEqual(report["question"], "¿Busco más material sobre esto?")
        self.assertTrue(any("PeerTube" in n for n in report["notices"]))
        self.assertTrue(any(r["title"] == "Prometheus" for r in report["groups"]["official"]))
        self.assertTrue(any(r["author"] == "Ada" for r in report["groups"]["free"]))
        self.assertTrue(any("pan" in r["title"].casefold() or "Recetas" in r["title"] for r in report["groups"]["aside"]))
        self.assertTrue(any("manda la oficial" in r["note"] for r in report["groups"]["forums"]))
        # The signature has no folder. A caller cannot pass the inbox through this function.
        self.assertNotIn("folder", gather.seek.__code__.co_varnames)

    def test_forums_use_recorded_answers(self):
        calls = []

        def transport(url):
            calls.append(url)
            self.assertNotIn("reddit", url)
            if "hn.algolia.com" in url:
                return 200, {"hits": [{"objectID": "9", "title": "Prometheus outage", "author": "bea", "points": 3}]}
            if "site=unix" in url:
                raise OSError("down")
            if "quota" in url:
                return 200, {"items": [], "quota_remaining": 0, "backoff": 2}
            return 200, {"items": [{
                "item_type": "answer", "title": "Prometheus scrape", "link": "https://serverfault.com/a/1",
                "excerpt": "El target está down.", "score": 12, "is_accepted": True,
                "creation_date": 1_700_000_000, "owner": {"display_name": "Ada"}, "content_license": "CC BY-SA 4.0",
            }], "quota_remaining": 20}

        found = community.search("Prometheus", transport=transport, now=1_700_000_000, sites=("serverfault", "unix"))
        self.assertTrue(any("Ada" == r["author"] and r["licence"] == "CC BY-SA 4.0" and r["copy"] for r in found["rows"]))
        self.assertTrue(any(r["site"] == "hackernews" and r["copy"] is False and r["excerpt"] == "" for r in found["rows"]))
        self.assertTrue(any("no responde" in n for n in found["notices"]))
        self.assertFalse(any("Reddit" in n for n in found["notices"]))
        self.assertTrue(any("fabricante" in n for n in found["notices"]))
        empty = community.search("Prometheus", transport=lambda url: (200, {"items": [], "quota_remaining": 0, "backoff": 1, "hits": []}),
                                 sites=("serverfault", "unix"))
        self.assertTrue(any("cupo" in n for n in empty["notices"]))
        self.assertTrue(any("esperar" in n for n in empty["notices"]))
        stale = community.search("Prometheus", transport=lambda url: (200, {
            "items": [{"item_type": "answer", "title": "Ubuntu 14.04 prometheus", "link": "https://serverfault.com/a/2",
                       "excerpt": "viejo", "score": 1, "is_accepted": False, "creation_date": 1_400_000_000,
                       "owner": {"display_name": "Old"}}],
            "quota_remaining": 10, "hits": [],
        }) if "stackexchange" in url else (200, {"hits": []}), now=1_700_000_000, sites=("serverfault",))
        self.assertTrue(any(r.get("stale") for r in stale["rows"]))
        self.assertTrue(any("antigua" in r["note"] for r in stale["rows"]))
        # The live excerpts route has no link and no author. The answers route supplies both.
        asked = []

        def live(url):
            asked.append(url)
            if "hn.algolia.com" in url:
                return 200, {"hits": []}
            if "/answers/" in url:
                self.assertIn("filter=withbody", url)
                self.assertIn("site=serverfault", url)
                return 200, {"items": [{
                    "answer_id": 42, "body": "<p>Mira el target.</p>", "is_accepted": True, "score": 9,
                    "creation_date": 1_700_000_000, "owner": {"display_name": "Nuria"},
                    "content_license": "CC BY-SA 4.0",
                }], "quota_remaining": 10}
            return 200, {"items": [{
                "item_type": "answer", "title": "Prometheus: target down", "answer_id": 42, "question_id": 7,
                "excerpt": "<span>Mira el target.</span>", "score": 9, "is_accepted": True,
                "creation_date": 1_700_000_000,
            }, {
                "item_type": "question", "title": "¿Cómo scrapeo Prometheus?", "question_id": 7, "score": 1,
            }], "quota_remaining": 10}

        filled = community.search("Prometheus", transport=live, now=1_700_000_000, sites=("serverfault",))
        copied = next(r for r in filled["rows"] if r["author"] == "Nuria")
        self.assertEqual(copied["url"], "https://serverfault.com/a/42")
        self.assertEqual(copied["licence"], "CC BY-SA 4.0")
        self.assertEqual(copied["excerpt"], "Mira el target.")
        self.assertTrue(copied["copy"])
        self.assertTrue(any(r["copy"] is False and r["url"].endswith("/questions/7") for r in filled["rows"]))
        self.assertTrue(any("/answers/42" in url for url in asked))

        def no_author(url):
            if "/answers/" in url:
                raise OSError("down")
            if "hn.algolia.com" in url:
                return 200, {"hits": []}
            return 200, {"items": [{
                "item_type": "answer", "title": "Prometheus sin autor", "answer_id": 9, "score": 2,
                "creation_date": 1_700_000_000,
            }]}

        hidden = community.search("Prometheus", transport=no_author, now=1_700_000_000, sites=("serverfault",))
        self.assertTrue(any(r["url"] == "https://serverfault.com/a/9" and r["copy"] is False and r["excerpt"] == ""
                            for r in hidden["rows"]))
        self.assertTrue(any("autor" in n for n in hidden["notices"]))

    def test_the_search_talks_in_the_language_of_the_learner(self):
        def forums(topic, now=None):
            return community.search(topic, now=1_700_000_000, sites=("serverfault", "unix"), transport=lambda url: (_ for _ in ()).throw(OSError("down")) if "unix" in url else (200, {
                "items": [{"item_type": "question", "title": "Prometheus target down", "question_id": 7}],
                "hits": [{"objectID": "9", "title": "Prometheus alerts", "author": "ada", "created_at": "2024"}]}))
        found = {lang: gather.seek("Prometheus", lang, ["official", "community"], forums=forums) for lang in ("es", "en")}
        for lang, foreign in (("es", r"\b(the|link only|answer)\b"), ("en", r"\b(el|solo|una|sin|licencia|enlace|responde)\b|ó")):
            said = [*found[lang]["notices"], *(r[k] for rows in found[lang]["groups"].values() for r in rows for k in ("why", "note"))]
            self.assertGreater(len(said), 5)
            for text in said:
                self.assertNotRegex(text, "(?i)" + foreign)
                self.assertNotRegex(text, r"\bAPI\b|clona|repositorio")
        self.assertEqual(len(found["es"]["notices"]), len(found["en"]["notices"]))

    def test_a_compressed_answer_is_read(self):
        reply = SimpleNamespace(status=200, headers={"Content-Encoding": "gzip"}, read=lambda n: gzip.compress(b'{"items": [1]}'))
        with patch.object(community._opener, "open", return_value=contextlib.nullcontext(reply)):
            self.assertEqual(community._fetch("https://api.stackexchange.com/2.3/info"), (200, {"items": [1]}))

    def test_eight_forum_links_keep_their_group_and_addresses(self):
        with tempfile.TemporaryDirectory() as tmp:
            rows = [dict(title=f"Pregunta {n}",kind="community",url=f"https://serverfault.com/a/{n}") for n in range(1,9)]
            saved = gather.bring(tmp,dict(topic="Linux",lang="es",rows=rows))
            self.assertTrue(saved["folder"].startswith("Foros - "))
            sources = json.loads((Path(tmp)/saved["folder"]/"course.json").read_text())["sources"]
            self.assertEqual({s["url"] for s in sources.values()},{r["url"] for r in rows})
            self.assertEqual({s["kind"] for s in sources.values()},{"community"})

    def test_bring_keeps_credits_and_refuses_a_copied_foreign_host(self):
        with tempfile.TemporaryDirectory() as tmp:
            saved = gather.bring(tmp, {"topic": "Prometheus", "lang": "es", "rows": [
                {"title": "Target down", "url": "https://serverfault.com/a/1", "author": "Ada",
                 "licence": "CC BY-SA 4.0", "terms": "https://creativecommons.org/licenses/by-sa/4.0/",
                 "copy": True, "kind": "community", "date": "2024", "excerpt": "Revisa el job de Prometheus."},
                {"title": "Hilo", "url": "https://news.ycombinator.com/item?id=9", "author": "Bea",
                 "licence": "", "copy": False, "kind": "community", "excerpt": "no debe copiarse este texto secreto"},
            ]})
            folder = Path(tmp) / saved["folder"]
            text = "\n".join(p.read_text(encoding="utf-8") for p in folder.glob("*.md"))
            self.assertIn("Ada", text)
            self.assertIn("CC BY-SA 4.0", text)
            self.assertIn("Revisa el job", text)
            self.assertNotIn("secreto", text)
            self.assertIn("No se ha copiado", text)
            again = gather.bring(tmp, {"topic": "Prometheus", "lang": "es", "rows": [
                {"title": "Hilo", "url": "https://news.ycombinator.com/item?id=9", "author": "Bea", "licence": "CC BY-SA 4.0", "copy": True, "excerpt": "texto ajeno"},
                {"title": "Otra", "url": "https://serverfault.com/a/2", "author": "Bea", "licence": "CC BY-SA 9.0", "copy": True, "excerpt": "texto ajeno"},
            ]})
            self.assertNotIn("ajeno", "".join(p.read_text(encoding="utf-8") for p in (Path(tmp) / again["folder"]).glob("*.md")))
            self.assertEqual([community._cc(x)[0] for x in (None, "", "CC BY-SA 2.5", "CC BY-SA 3.0")], ["", "", "", "CC BY-SA 3.0"])
            credits = discover.credits(folder)
            self.assertTrue(any(c["author"] == "Ada" and "BY-SA" in c["licence"] for c in credits))
            alias = Path(tmp) / "alias"
            alias.symlink_to(Path(tmp), target_is_directory=True)
            with self.assertRaises(ValueError):
                gather.bring(alias, {"topic": "Prometheus", "rows": [
                    {"title": "Otra", "url": "https://serverfault.com/a/3", "copy": False, "kind": "community"},
                ]})


if __name__ == "__main__":
    unittest.main()
