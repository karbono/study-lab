"""The questionnaire, the report about the material and the plan of a course."""
from datetime import date
from pathlib import Path
from unittest.mock import patch
import json
import shutil
import sys
import tempfile
import threading
import time
import unittest
import zipfile

BASE = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(BASE/"core"),str(BASE/"core/ai"),str(BASE/"core/importer")]
import academy
import build
import catalog
import engine
import packages
import survey

TEXT = """# Permisos

Los permisos de un fichero dicen quién puede leer, escribir o ejecutar. El propietario, el grupo y el resto
tienen cada uno los suyos, y se cambian con la orden chmod. Por ejemplo, con el modo 640 lee el grupo.

```bash
chmod 640 datos.txt
```

# Procesos

Un proceso es un programa en marcha. Cada uno tiene un número, un dueño y una prioridad. La orden ps los
muestra y la orden kill les envía una señal para que terminen de forma ordenada o inmediata.
"""


def pdf(texts):
    """A small valid PDF. A page without text is what a scanner leaves."""
    body = [b"<< /Type /Catalog /Pages 2 0 R >>",b"",b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>"]
    kids = []
    for text in texts:
        stream = b"BT /F1 12 Tf 40 700 Td (%s) Tj ET"%text.encode() if text else b""
        kids.append(b"%d 0 R"%(len(body)+1))
        body.append(b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 600 800] /Resources << /Font << /F1 3 0 R >> >> /Contents %d 0 R >>"%(len(body)+2))
        body.append(b"<< /Length %d >>\nstream\n%s\nendstream"%(len(stream),stream))
    body[1] = b"<< /Type /Pages /Kids [%s] /Count %d >>"%(b" ".join(kids),len(kids))
    out,at = b"%PDF-1.4\n",[]
    for i,x in enumerate(body,1):
        at.append(len(out))
        out += b"%d 0 obj\n%s\nendobj\n"%(i,x)
    start = len(out)
    out += b"xref\n0 %d\n0000000000 65535 f \n"%(len(body)+1)+b"".join(b"%010d 00000 n \n"%x for x in at)
    return out+b"trailer << /Size %d /Root 1 0 R >>\nstartxref\n%d\n%%%%EOF\n"%(len(body)+1,start)


class Answers(unittest.TestCase):
    def test_defaults_and_limits(self):
        self.assertEqual(survey.clean({}),survey.DEFAULTS)
        plan = survey.clean(dict(goal="exam",target=" EX200 ",date="2027-03-01",hours=40,minutes=45,ai="local",uses=["search","cards"]))
        self.assertEqual((plan["target"],plan["uses"]),("EX200",["cards","search"]))
        # Without AI there is nothing to use it for.
        self.assertEqual(survey.clean(dict(ai="no",uses=["cards"]))["uses"],[])
        for bad in (None,[],dict(other=1),dict(goal="x"),dict(date="2027-02-30"),dict(date="1/2/2027"),dict(minutes=0),dict(minutes=True),
                    dict(minutes=30.0),dict(days=8),dict(hours=0),dict(target="x"*121),dict(target="a\nb"),dict(videos="yes"),dict(videos=1),dict(uses="cards"),
                    dict(ai="local",uses=["money"]),dict(goal=["exam"])):
            with self.subTest(bad),self.assertRaises(ValueError):
                survey.clean(bad)

    def test_damaged_plan_is_ignored(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.assertIsNone(survey.load(folder))
            for bad in ("{","[]",'{"minutes":-1}',"["*100000):
                (folder/"plan.json").write_text(bad)
                self.assertIsNone(survey.load(folder))
            survey.store(folder,{})
            self.assertIsNone(survey.load(folder)["minutes"],"not knowing how long is a valid answer")
            survey.store(folder,dict(minutes=15))
            self.assertEqual(survey.load(folder)["minutes"],15)
            (folder/"plan.json").unlink()
            (folder/"plan.json").symlink_to(folder/"elsewhere")
            with self.assertRaises(ValueError):
                survey.store(folder,{})
            self.assertFalse((folder/"elsewhere").exists())


class Material(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.inbox,self.courses = self.root/"inbox",self.root/"courses"
        self.folder = self.inbox/"mezcla"
        self.folder.mkdir(parents=True)
        self.courses.mkdir()
        for name,value in dict(ROOT=self.courses,INBOX=self.inbox,courses={},metadata={},drafts={},store=self.root/"drafts").items():
            p = patch.object(catalog,name,value)
            p.start()
            self.addCleanup(p.stop)

    def fill(self):
        f = self.folder
        (f/"apuntes.md").write_text(TEXT)
        (f/"copia.md").write_text(TEXT)
        (f/"vacio.txt").write_text("")
        (f/"escaneado.pdf").write_bytes(pdf([None,None]))
        (f/"foto.jpg").write_bytes(b"\xff\xd8\xff")
        (f/"temario.docx").write_bytes(b"PK")
        (f/"clase.mp4").write_bytes(b"0")
        (f/"tema.mp4").write_bytes(b"0")
        (f/"tema.vtt").write_text("WEBVTT\n\n00:01.000 --> 00:09.000\nUn servicio se arranca con systemctl start y se activa con enable.\n")
        (f/".oculto").write_text("x")

    def snapshot(self):
        return {p.name:(p.stat().st_mtime_ns,p.read_bytes()) for p in self.folder.iterdir()}

    def draft(self,**extra):
        status,result = catalog.change("draft",dict(folder="mezcla",id="mezcla",title="Mezcla",lang="es",lab="theory",**extra))
        self.assertEqual(status,200)
        return result

    def test_scan_counts_without_touching(self):
        self.fill()
        before = self.snapshot()
        found = catalog.change("scan",dict(folder="mezcla"))[1]
        self.assertEqual(found["kinds"],dict(notes=3,pdf=1,image=1,office=1,video=2,subtitles=1))
        self.assertEqual((found["files"],found["silent"],found["problems"]),(9,1,[]))
        self.assertEqual(self.snapshot(),before)
        for bad in ("../courses","nada",None,[]):
            self.assertEqual(catalog.change("scan",dict(folder=bad))[0],400,bad)

    @unittest.skipUnless(shutil.which("pdftotext"),"poppler")
    def test_every_unread_file_has_a_reason(self):
        self.fill()
        before = self.snapshot()
        shown = self.draft(plan=dict(goal="work"))["draft"]
        self.assertEqual({p["file"]:p["reason"] for p in shown["inventory"]["problems"]},
                         {"copia.md":"repeated","vacio.txt":"empty","escaneado.pdf":"scanned","foto.jpg":"image","temario.docx":"office","clase.mp4":"transcript"})
        self.assertEqual(self.snapshot(),before)

    @unittest.skipUnless(shutil.which("pdftotext"),"poppler")
    def test_partly_scanned(self):
        line = "La orden systemctl arranca, detiene y consulta los servicios del sistema operativo."
        (self.folder/"libro.pdf").write_bytes(pdf([line]+[None]*8+[line.replace("servicios","temporizadores")]))
        self.assertEqual(self.draft()["draft"]["inventory"]["reasons"],{"partly":1})

    def test_videos_can_be_left_out(self):
        self.fill()
        text = lambda r: json.dumps(r["draft"]["units"],ensure_ascii=False)
        self.assertIn("systemctl start",text(self.draft()))
        without = self.draft(videos=False)
        self.assertNotIn("systemctl start",text(without))
        self.assertEqual(without["draft"]["inventory"]["reasons"]["unwanted"],3)

    def test_report(self):
        (self.folder/"apuntes.md").write_text(TEXT)
        report = self.draft(plan=dict(level="new"))["draft"]["report"]
        alone = {x["id"]:x["n"] for x in report["alone"]}
        self.assertEqual((alone["theory"],alone["compared"]),(report["chapters"],0))
        missing = {x["id"]:x["n"] for x in report["missing"]}
        self.assertEqual((missing["single"],missing["official"],missing["undated"]),(report["chapters"],1,1))
        self.assertNotIn("language",missing)
        self.assertEqual(report["language"],"es")
        self.assertTrue(all(v>=0 for v in report["need"].values()))
        slow = report["need"]["reading"]
        fast = self.draft(plan=dict(level="advanced"))["draft"]["report"]["need"]["reading"]
        self.assertGreaterEqual(slow,fast)

    def test_what_the_learner_wants_of_the_course(self):
        self.assertIsNone(survey.clean(dict(parts=list(survey.PARTS)))["parts"])
        self.assertEqual(survey.clean(dict(parts=["tests","summary","tests"]))["parts"],["summary","tests"])
        self.assertEqual(survey.clean(dict(parts=["summary"],main="videos"))["main"],"")
        self.assertEqual(survey.wanted(None),list(survey.PARTS))
        for bad in (dict(parts="tests"),dict(parts=["all"]),dict(parts=[["tests"]]),dict(main="all"),dict(main=None),dict(main=[])):
            self.assertRaises(ValueError,survey.clean,bad)

    def test_the_preview_adds_up_to_the_report(self):
        (self.folder/"apuntes.md").write_text(TEXT)
        for wants in ({},dict(parts=["summary","examples"]),dict(parts=["exercises","tests"],main="exercises"),dict(parts=["summary"],main="summary")):
            report = self.draft(plan=wants)["draft"]["report"]
            self.assertEqual(len(report["outline"]),report["chapters"])
            on = survey.wanted(wants)
            reading = [x["reading"]+(x["minutes"]["examples"] if "examples" in on else 0) for x in report["outline"]]
            if wants.get("main")=="summary":
                reading = [max(3,int(n*survey.BRIEF+.5)) if x["has"]["summary"] else n for n,x in zip(reading,report["outline"])]
            self.assertEqual(sum(reading),report["need"]["reading"])
            self.assertEqual(sum(x["minutes"]["tests"] for x in report["outline"]) if "tests" in on else 0,report["need"]["review"])
            self.assertEqual(sum((x["minutes"]["exercises"] if "exercises" in on else 0)+(x["minutes"]["tries"] if "examples" in on else 0) for x in report["outline"]),report["need"]["practice"])
            self.assertIn(report["sample"]["id"],[x["id"] for x in report["outline"]])

    def test_plan_follows_the_course_but_never_leaves_it(self):
        (self.folder/"apuntes.md").write_text(TEXT)
        plan = dict(goal="exam",target="Mi examen privado",date="2099-05-01",minutes=60)
        result = self.draft(plan=plan)
        token = result["token"]
        units = result["draft"]["units"]
        # A new answer only changes the plan, never the draft.
        status,changed = catalog.change("plan",dict(token=token,plan=dict(plan,days=7)))
        self.assertEqual((status,changed["draft"]["plan"]["days"],changed["draft"]["units"]),(200,7,units))
        self.assertEqual(catalog.change("plan",dict(token=token,plan=dict(days=9)))[0],400)
        catalog.drafts.clear()  # as after a restart
        catalog._restore()
        again = catalog.change("open",dict(token=token))[1]["draft"]
        self.assertEqual((again["plan"]["days"],bool(again["report"])),(7,True))
        self.decide(token)
        self.assertEqual(catalog.change("publish",dict(token=token))[0],201)
        folder = self.courses/"mezcla"
        self.assertEqual(catalog.metadata["mezcla"]["plan"]["target"],"Mi examen privado")
        self.assertNotIn("inventory",json.loads((folder/"pack.json").read_text()))
        self.assertNotIn("Mi examen privado",json.dumps(packages.export(catalog.courses["mezcla"]),ensure_ascii=False))
        row = academy.glance("mezcla",None,date.today())
        self.assertEqual(row["exam"],"2099-05-01")
        self.assertGreater(row["need"],0)
        status,saved = catalog.change("plan",dict(id="mezcla",plan=dict(minutes=15)))
        self.assertEqual((status,saved["plan"]["minutes"]),(200,15))
        self.assertIsNone(academy.glance("mezcla",None,date.today())["exam"])
        self.assertEqual(catalog.change("plan",dict(id="nada",plan={}))[0],400)

    def finish(self):
        for _ in range(200):
            job = catalog.change("job",{})[1]["job"]
            if not job or job["state"]!="working":
                return job
            time.sleep(0.05)
        self.fail("still working")

    def test_an_import_goes_on_alone(self):
        self.addCleanup(setattr,catalog,"job",None)
        (self.folder/"apuntes.md").write_text(TEXT)
        body = dict(folder="mezcla",id="mezcla",title="Mezcla",lang="es",lab="theory",background=True)
        gate,real = threading.Event(),catalog._draft
        with patch.object(catalog,"_draft",side_effect=lambda b:(gate.wait(10),real(b))[1]):
            status,answer = catalog.change("draft",body)
            self.assertEqual((status,answer["job"]["state"]),(202,"working"))
            self.assertEqual(catalog.change("draft",body)[0],409)
            self.assertEqual(catalog.change("drafts",{}),(200,{"drafts":[]}))
            gate.set()
            job = self.finish()
        self.assertEqual((job["state"],job["title"]),("done","Mezcla"))
        self.assertEqual(catalog.change("open",dict(token=job["token"]))[0],200)
        self.assertIsNotNone(catalog.change("job",dict(seen="otra"))[1]["job"])
        self.assertIsNone(catalog.change("job",dict(seen=job["key"]))[1]["job"])

    def test_a_new_draft_replaces_the_old_one_alone(self):
        self.addCleanup(setattr,catalog,"job",None)
        (self.folder/"apuntes.md").write_text(TEXT)
        old = self.draft()["token"]
        for n in range(catalog.MAX_DRAFTS-1):
            catalog.change("draft",dict(folder="mezcla",id=f"otro-{n}",lang="es",lab="theory"))
        body = dict(folder="mezcla",id="mezcla",title="Mezcla",lang="es",lab="theory",background=True)
        # Only a draft of the same course gives up its place.
        catalog.change("draft",dict(body,replaces=next(k for k in catalog.drafts if k!=old)))
        self.assertEqual(self.finish()["error"],"Too many drafts")
        # If the new one fails, the old one is still there.
        with patch.object(catalog,"_draft",return_value=(400,{"error":"no"})):
            catalog.change("draft",dict(body,replaces=old))
            self.assertEqual(self.finish()["state"],"failed")
        self.assertIn(old,catalog.drafts)
        catalog.change("draft",dict(body,replaces=old))
        token = self.finish()["token"]
        self.assertNotIn(old,catalog.drafts)
        self.assertIn(token,catalog.drafts)
        self.assertEqual(len(catalog.drafts),catalog.MAX_DRAFTS)

    def test_subtitles_are_found_under_other_spellings(self):
        for name in ("01 - Intro.mp4","02. Discos.mkv","03 Red.mp4","04 Nada.mp4","05 Fin.mp4"):
            (self.folder/name).write_bytes(b"0")
        (self.folder/"subs").mkdir()
        for name in ("01. intro [ES].srt","subs/02 Discos.en_US.vtt","03_Red.vtt","05 Fin.fr.vtt"):
            (self.folder/name).write_text("WEBVTT\n")
        self.assertEqual(catalog.change("scan",dict(folder="mezcla"))[1]["silent"],1)
        # Two languages of one lesson, or two names a mark apart, never lend their subtitles.
        for name in ("06 C.mp4","06 C++.mp4","07 Clase - inglés.mp4","07 Clase - español.mp4"):
            (self.folder/name).write_bytes(b"0")
        for name in ("06 C.srt","07 Clase - inglés.srt"):
            (self.folder/name).write_text("WEBVTT\n")
        self.assertEqual(catalog.change("scan",dict(folder="mezcla"))[1]["silent"],3)

    def test_a_failed_import_is_told(self):
        self.addCleanup(setattr,catalog,"job",None)
        body = dict(folder="mezcla",id="mezcla",lang="es",lab="theory",background=True)
        catalog.change("draft",body)
        self.assertEqual((self.finish()["state"],self.finish()["error"]),("failed","Check folder, course ID and source files"))
        with patch.object(catalog,"_draft",side_effect=MemoryError),self.assertLogs(level="ERROR"):
            catalog.change("draft",body)
            self.assertEqual(self.finish()["error"],"Import failed")
        self.assertEqual(catalog.change("draft",dict(body,id="../x"))[0],400)
        # The server stops in the middle.
        catalog._note(dict(self.finish(),state="working",error=""))
        catalog._resume()
        self.assertEqual((catalog.job["state"],catalog.job["error"]),("failed","Interrupted"))

    def test_a_lost_plan_is_told(self):
        (self.folder/"apuntes.md").write_text(TEXT)
        token = self.draft(plan=dict(goal="exam",target="EX200"))["token"]
        self.decide(token)
        with patch.object(survey,"store",side_effect=OSError),self.assertLogs(level="WARNING"):
            status,answer = catalog.change("publish",dict(token=token))
        self.assertEqual((status,answer),(201,{"id":"mezcla","plan":False}))

    def decide(self,token):
        for _ in range(4):
            shown = catalog.change("open",dict(token=token))[1]["draft"]
            choice = dict(conflicts={},reviewed={},accept={})
            for x in shown["review"]["blockers"]:
                if x["type"]=="conflict":
                    choice["conflicts"][x["id"]] = "a"
                elif x["type"]=="ai":
                    choice["reviewed"][x["unit"]] = x["id"]
                else:
                    choice["accept"].setdefault(x["unit"],[]).append(x["id"])
            if not any(choice.values()):
                return
            catalog.change("review",dict(token=token,decisions=choice))

    def lessons(self):
        """An invented course the way platforms save it: numbered folders, slides, subtitles, tests and offers."""
        words = "El proceso {0} se explica con calma para que cada persona entienda por qué existe y cuándo conviene usarlo en su equipo. "
        def talk(text):
            return "WEBVTT\n\n"+"".join(f"00:{i:02}.000 --> 00:{i+1:02}.000\n{text}\n\n" for i in range(0,50,2))
        files = {
            "01 - ABC - 1.1 Arranque del equipo/01 - Orden de arranque.es.vtt":talk("El firmware busca el cargador"),
            "01 - ABC - 1.1 Arranque del equipo/adjuntos/01 - X01-1-1-01-Orden-de-arranque.md":words.format("de arranque")*12,
            "02 - Examen del apartado 1.1/01 - Examen.html":"<h1>Examen</h1><div class=q><p>¿Qué busca el firmware?</p><ol><li>El cargador</li><li>La red</li></ol>"
                "<details><ul><li><span class=ok>a) El cargador ✔</span></li></ul></details></div>",
            "03 - ABC - 1.2 Permisos de ficheros/01 - Permisos.es.vtt":talk("Con chmod cambias quién puede leer un fichero"),
            "04 - ABC - 1.3 Procesos/01 - Procesos.md":words.format("en marcha")*12,
            "05 - DESCUENTO para alumnos/01 - Oferta.html":"<h1>Oferta</h1><p>Compra otro curso con descuento.</p>",
        }
        for name,text in files.items():
            path = self.folder/"Curso ABC"/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_text(text)
        page = "<html><body><h1>{}</h1>{}</body></html>"
        with zipfile.ZipFile(self.folder/"Manual.epub","w") as book:
            book.writestr("c1.xhtml",page.format("Capítulo 1. Seguridad","<h2>Permisos de ficheros</h2><p>Los permisos de ficheros se cambian con chmod, y el modo 640 deja leer al grupo.</p>"
                "<pre>chmod 640 datos.txt</pre><h2>Claves</h2><p>Un fichero de ejemplo lleva password = inventada123 y nunca se comparte.</p>"))
            book.writestr("c2.xhtml",page.format("Capítulo 2. Impresoras","<p>Las impresoras se configuran con CUPS desde el navegador, y cada cola tiene un nombre.</p>"))
            book.writestr("c3.xhtml",page.format("Índice","<p>arranque, 1 permisos, 2</p>"))

    def test_numbered_lessons_are_the_syllabus(self):
        self.lessons()
        shown = self.draft()["draft"]
        units = [u for u in shown["units"] if not u["hidden"]]
        self.assertEqual([u["title"] for u in units],["1.1 Arranque del equipo","1.2 Permisos de ficheros","1.3 Procesos"])
        boot,modes,_ = units
        # Slides explain, the recording complements them and the test belongs to its lesson.
        self.assertIn("de arranque",boot["theory"]["text"])
        self.assertNotIn("firmware",boot["theory"]["text"])
        self.assertEqual([x["title"] for x in boot["talks"]],["Orden de arranque"])
        self.assertNotIn("assessment",[g["kind"] for g in boot["gaps"]])
        # Without slides, what the teacher says is the explanation. The book adds its example.
        self.assertIn("chmod",modes["theory"]["text"])
        self.assertNotIn("talks",modes)
        self.assertEqual({m["source"] for m in modes["matrix"]},{"Curso ABC","Manual.epub"})
        self.assertEqual(modes["theory"]["source"],"Curso ABC")
        self.assertEqual(modes["examples"][0]["code"],"chmod 640 datos.txt")
        hidden = {u["title"] for u in shown["units"] if u["hidden"]}
        self.assertIn("Capítulo 2. Impresoras",hidden)
        self.assertFalse(any("ndice" in x for x in hidden))
        self.assertEqual(shown["report"]["extra"],len(hidden))
        self.assertEqual(shown["inventory"]["reasons"],{"masked":1,"advert":1})
        self.assertNotIn("inventada123",json.dumps(shown,ensure_ascii=False))

    def test_syllabus_survives_publishing_and_grows(self):
        self.lessons()
        token = self.draft()["token"]
        self.decide(token)
        self.assertEqual(catalog.change("publish",dict(token=token))[0],201)
        before = {u["title"]:u["id"] for u in catalog.courses["mezcla"]["units"] if not u["hidden"]}
        (self.folder/"Curso ABC/04 - ABC - 1.3 Procesos/02 - Señales.md").write_text("Las señales piden a un proceso que termine o que vuelva a leer su configuración. "*5)
        (self.folder/"Curso ABC/06 - ABC - 1.4 Registros").mkdir()
        (self.folder/"Curso ABC/06 - ABC - 1.4 Registros/01 - Diario.md").write_text("El diario guarda los mensajes del sistema y journalctl los filtra por servicio y fecha. "*5)
        status,result = catalog.change("draft",dict(folder="mezcla",id="mezcla",lang="es",lab="theory",append=True))
        self.assertEqual(status,200)
        after = {u["title"]:u for u in result["draft"]["units"] if not u["hidden"]}
        self.assertEqual({k:after[k]["id"] for k in before},before)
        self.assertIn("1.4 Registros",after)
        self.assertIn("señales",after["1.3 Procesos"]["theory"]["text"].lower())

    def test_slides_read_like_notes(self):
        head = "GESTORES DE ARRANQUE"
        out = build.slides([head+"\n• GRUB2\nEl actual gestor de arranque en casi todas las distribuciones,\npuede cargar módulos.\n‣ Fichero: /boot/grub/grub.cfg\n1",
                            head+"\nEl menú se cambia en otro sitio.\n$ update-grub\n2"])
        self.assertEqual(out,[head+"\n\n- GRUB2\n\nEl actual gestor de arranque en casi todas las distribuciones, puede cargar módulos.\n\n- Fichero: /boot/grub/grub.cfg",
                              "El menú se cambia en otro sitio.\n$ update-grub"])
        self.assertEqual([build.neat(x) for x in ("01 - C04-102-2-01-Gestores-de-Arranque · p. 2","02 - Permisos.es","2026 en cifras","Capítulo 3")],
                         ["Gestores de Arranque · p. 2","Permisos","2026 en cifras","Capítulo 3"])

    def test_large_books_and_key_blocks(self):
        self.assertEqual(engine._mask("a\n-----BEGIN RSA "+"PRIVATE KEY-----\nMIIabc\n-----END RSA PRIVATE KEY-----\nb"),"a\n[…]\nb")
        for text in ("api_key: abc123","export DB_PASSWORD=hunter2 ok","visita http://yo:clave@host.org/x"):
            clean = engine._mask(text)
            self.assertFalse(engine.SECRET.search(clean),clean)
            self.assertTrue(all(engine._safe_url(u) for u in engine.URL.findall(clean)))
            self.assertNotRegex(clean,"abc123|hunter2|clave@")
        # Loose notes with something that looks like a real key are still left out whole.
        (self.folder/"notas.md").write_text(TEXT+"\npassword = de-verdad-99\n")
        (self.folder/"otras.md").write_text(TEXT)
        self.assertEqual(self.draft()["draft"]["inventory"]["reasons"],{"sensitive":1})

    def test_quoted_secrets_are_hidden_whole(self):
        for text in ('password="mi clave real"',"db_password: 'otra clave \\' larga'",'{"api_key": "uno dos tres"}'):
            clean = engine._mask("antes "+text+" después")
            self.assertNotRegex(clean,"real|larga|dos|tres")
            self.assertTrue(clean.startswith("antes ") and clean.endswith("después") or clean.endswith("} después"),clean)

    def test_authorization_headers_are_hidden_whole(self):
        for text in ("token: Bearer abc123xyz","curl -H 'Authorization: Bearer abc123xyz' url","Authorization: Basic abc123xyz"):
            self.assertNotIn("abc123",engine._mask(text))
        for text in ('Authorization: Bearer $TOKEN',"Kubernetes admite authorization: RBAC"):
            self.assertEqual(engine._mask(text),text)

    def test_a_key_split_between_pages_is_hidden(self):
        body = "QUJD"*16
        pages = [("p. 1","Un ejemplo\n-----BEGIN "+"PRIVATE KEY-----\n"+body,None,""),("p. 2",body+"\nQUJDREVGx\n-----END PRIVATE KEY-----\nSigue la lección",None,""),("p. 3","Otra página "+"normal "*5,None,"")]
        with patch.object(engine,"_records",return_value=pages):
            text = " ".join(x["text"] for x in engine._chunks(Path("libro.pdf"),"libro",False,"es"))
        self.assertNotIn("QUJD",text)
        for kept in ("Un ejemplo","Sigue la lección","Otra página"):
            self.assertIn(kept,text)

    def test_lessons_keep_their_order_and_name(self):
        files = [f"{n} - {name}/01 - Tema.md" for n,name in ((1,"Inicio"),(10,"Práctica"),(2,"Redes"),(3,"Práctica"))]
        found = build.syllabus(files)
        self.assertEqual([found[f][1] for f in files],["Inicio","Práctica (10)","Redes","Práctica"])
        for f in files:
            (self.folder/f).parent.mkdir()
            (self.folder/f).write_text("# Tema\n\n"+f"El apartado {f.split('/')[0]} explica con calma una idea distinta de las demás. "*12)
        units = self.draft()["draft"]["units"]
        self.assertEqual([u["title"] for u in units],["Inicio","Redes","Práctica","Práctica (10)"])

    def test_two_commands_stay_apart(self):
        long = "rsync -a --delete /srv/datos/proyecto/ /mnt/copias/proyecto"
        self.assertIn(long+"\ntar -czf copia.tgz /srv/datos",build.slides(["Curso\n"+long+"\ntar -czf copia.tgz /srv/datos\nfin"])[0])

    def test_slides_keep_what_is_not_an_edge(self):
        out = "\n".join(build.slides(["Curso\nPuerto\n443\nexit\n1","Curso\nls -l\ncd /tmp\n8080\nfin\n2","Curso\nuno\nexit\n3"]))
        for line in ("443","8080","ls -l","cd /tmp"):
            self.assertIn(line,out.split("\n"))
        self.assertEqual((out.count("Curso"),out.count("exit")),(1,2))

    def test_numbers_that_are_not_lessons(self):
        self.assertEqual([build.neat(x) for x in ("802.1Q trunks","101.2 Boot","07 - Redes")],["802.1Q trunks","101.2 Boot","Redes"])

    def test_notices_go_as_whole_blocks(self):
        notice = "Visita nuestra página para ver otros libros"
        with tempfile.TemporaryDirectory() as folder:
            book = Path(folder)/"libro.epub"
            with zipfile.ZipFile(book,"w") as z:
                for n in range(4):
                    z.writestr(f"c{n}.xhtml",f"<h1>Tema {n}</h1><p>{notice}</p><p>El texto del tema {n} explica algo distinto y útil.</p>"
                               +(f"<p>El autor escribe: {notice}, y lo comenta.</p>" if n==2 else ""))
            text = " ".join(c["text"] for c in engine._chunks(book,"libro.epub",False,None,[]))
        self.assertEqual(text.count(notice),1)
        self.assertIn("El autor escribe: "+notice,text)

    def test_plan_of_an_update_is_refused(self):
        with patch.dict(catalog.drafts,{"t":dict(update=True,pack={},state=None)}):
            self.assertEqual(catalog.change("plan",dict(token="t",plan={}))[0],400)

    def test_update_preview_keeps_course_plan(self):
        saved_plan = dict(survey.DEFAULTS, minutes=30, days=5, date="2027-02-01")
        item = dict(pack=dict(id="demo",title="Demo",lang="es",lab="theory",chunks=[],cards=[],lessons=[],objectives=[],exercises=[],warnings=[]),
                    update=True,state=None,plan=None)
        with patch.dict(catalog.metadata,{"demo":dict(plan=saved_plan)}):
            self.assertEqual(catalog._preview(item)["plan"],saved_plan)

    def test_language(self):
        say = lambda text: survey.language([dict(text=text)]*3)
        self.assertEqual(say("the files of the system are in a folder that is for you and it can be read"),"en")
        self.assertEqual(say("los ficheros del sistema están en una carpeta que es para el usuario y se puede leer"),"es")
        self.assertEqual(say("ls -la /etc"),"")


if __name__=="__main__":
    unittest.main()
