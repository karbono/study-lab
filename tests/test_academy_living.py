"""Tests for academy living photo pieces, due prompts, and opener questions."""
from datetime import date
import json
from pathlib import Path
import sys
import tempfile
import time
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core/ai"),str(ROOT/"core/importer"),str(ROOT/"core")]
import academy
import catalog


class AcademyLiving(unittest.TestCase):
    def setUp(self):
        self.old_courses = dict(catalog.courses)
        self.old_meta = dict(catalog.metadata)
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(self._restore)
        self.root = Path(tmp.name)

    def _restore(self):
        catalog.courses.clear()
        catalog.courses.update(self.old_courses)
        catalog.metadata.clear()
        catalog.metadata.update(self.old_meta)

    def _register(self, ident="demo"):
        units = [
            dict(id="u1",title="Arranque",rev=2,hidden=False,minutes=20,chunks=["c1"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Texto de arranque")),
            dict(id="u2",title="Redes y DNS",rev=1,hidden=False,minutes=30,chunks=["c2"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Texto de redes")),
            dict(id="u3",title="Seguridad",rev=1,hidden=False,minutes=25,chunks=["c3"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Texto de seguridad")),
        ]
        cards = [
            dict(source="c1",question="¿Qué orden lista servicios?",answer="systemctl list-units"),
            dict(source="c2",question="¿Qué puerto usa DNS?",answer="53/udp y 53/tcp"),
            dict(source="c3",question="¿Qué comando revisa SELinux?",answer="getenforce"),
        ]
        catalog.courses[ident] = dict(id=ident,title="Linux Lab",lang="es",lessons=[],units=units,cards=cards,exercises=[],labs=[])
        catalog.metadata[ident] = dict(id=ident,title="Linux Lab",lang="es",native=False,appearance={},plan=None)

    def test_pieces_prompts_and_opener_use_real_progress(self):
        self._register("demo")
        now_ms = time.time()*1000
        key_c1 = json.dumps(["card","c1","¿Qué orden lista servicios?"],ensure_ascii=False,separators=(",",":"))
        key_c2 = json.dumps(["card","c2","¿Qué puerto usa DNS?"],ensure_ascii=False,separators=(",",":"))
        state = dict(
            units=dict(u1=dict(rev=2,at=now_ms-86400000),u2=dict(rev=1,at=now_ms-172800000)),
            stats={
                key_c1: dict(level=2,due=now_ms-3*86400000),
                key_c2: dict(level=3,due=now_ms+5*86400000),
            },
        )
        row = academy.glance("demo",state,date.today())
        self.assertEqual(row["done"],2)
        self.assertEqual(row["total"],3)
        self.assertEqual(row["due"],1)
        self.assertEqual(len(row["pieces"]),3)
        self.assertEqual(row["pieces"][0]["state"],"fading")
        self.assertGreater(row["pieces"][0]["fading"],0.3)
        self.assertEqual(row["pieces"][0]["due"],1)
        self.assertEqual(row["pieces"][1]["state"],"done")
        self.assertEqual(row["pieces"][1]["fading"],0.0)
        self.assertEqual(row["pieces"][2]["state"],"next")
        self.assertEqual(len(row["prompts"]),1)
        self.assertEqual(row["prompts"][0]["key"],key_c1)
        self.assertEqual(row["prompts"][0]["unitId"],"u1")
        self.assertEqual(row["opener"]["unitId"],"u3")
        self.assertEqual(row["opener"]["question"],"¿Qué comando revisa SELinux?")

    def test_unstarted_course_has_zero_due_and_real_opener(self):
        self._register("fresh")
        row = academy.glance("fresh",{},date.today())
        self.assertEqual(row["done"],0)
        self.assertEqual(row["due"],0)
        self.assertEqual(row["prompts"],[])
        self.assertTrue(all(p["done"]==0 and p["fading"]==0 for p in row["pieces"]))
        self.assertEqual(row["pieces"][0]["state"],"next")
        self.assertEqual(row["opener"]["unitId"],"u1")

    def test_the_front_page_shows_the_next_practice_or_the_last_one_checked(self):
        self._register("fresh")
        labs = [dict(id="a",title="Primera",unit="u1",kind="exercise",minutes=10),dict(id="b",title="Segunda",unit="u2",kind="incident",minutes=25)]
        self.assertIsNone(academy._spot([],{}))
        self.assertIsNone(academy.glance("fresh",{},date.today())["spot"],"a course without practice shows none")
        self.assertEqual(academy._spot(labs,{},"u2"),dict(state="next",id="b",title="Segunda",kind="incident",minutes=25),"the chapter that comes next goes first")
        self.assertEqual(academy._spot(labs,{},"u9")["id"],"a")
        self.assertEqual(academy._spot(labs,{"b":dict(done="checked",at=1)},"u2")["id"],"a","what is done is not proposed again")
        done = {"a":dict(done="checked",at=time.time()*1000-86400000),"b":dict(done="checked",at=time.time()*1000)}
        spot = academy._spot(labs,done)
        self.assertEqual((spot["state"],spot["id"]),("checked","b"))
        self.assertTrue(spot["at"])
        self.assertIsNone(academy._spot(labs,{"a":dict(done="self",at=1),"b":dict(done="self",at=1)}),"only what the machine checked is shown as checked")
        self.assertEqual(academy._spot(labs,{"a":"broken","b":None})["id"],"a")

    def test_real_questions_beat_templates_and_truncated_text_is_rewritten(self):
        units = [
            dict(id="u1",title="Persistencia de datos",rev=1,hidden=False,minutes=20,chunks=["c1"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Un volumen mantiene los datos fuera del contenedor.")),
            dict(id="u2",title="Redes del contenedor",rev=1,hidden=False,minutes=25,chunks=["c2"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Las redes virtuales unen contenedores.")),
        ]
        tpl_q = "Resume el punto clave de Persistencia de datos · El sistema de ficheros del contenedor desaparece al bor..."
        real_q = "¿Qué pasa con los datos de un volumen si borras el contenedor?"
        cards = [
            dict(source="c1",question=tpl_q,answer="El volumen sobrevive al contenedor."),
            dict(source="c2",question=real_q,answer="Los datos del volumen se conservan."),
        ]
        catalog.courses["clean"] = dict(id="clean",title="Docker",lang="es",lessons=[],units=units,cards=cards,exercises=[],labs=[])
        catalog.metadata["clean"] = dict(id="clean",title="Docker",lang="es",native=False,appearance={},plan=None)
        now_ms = time.time()*1000
        key_tpl = json.dumps(["card","c1",tpl_q],ensure_ascii=False,separators=(",",":"))
        key_real = json.dumps(["card","c2",real_q],ensure_ascii=False,separators=(",",":"))
        state = dict(
            units=dict(u1=dict(rev=1,at=now_ms-86400000),u2=dict(rev=1,at=now_ms-86400000)),
            stats={
                key_tpl: dict(level=1,due=now_ms-5*86400000),
                key_real: dict(level=2,due=now_ms-1*86400000),
            },
        )
        row = academy.glance("clean",state,date.today())
        self.assertEqual(len(row["prompts"]),2)
        self.assertEqual(row["prompts"][0]["question"],real_q)
        self.assertEqual(row["prompts"][0]["key"],key_real)
        rewritten = row["prompts"][1]
        self.assertEqual(rewritten["key"],key_tpl)
        self.assertNotIn("Resume el punto clave",rewritten["question"])
        self.assertNotIn("...",rewritten["question"])
        self.assertNotIn("…",rewritten["question"])
        self.assertIn("Persistencia de datos",rewritten["question"])
        self.assertTrue(rewritten["question"].startswith("¿") and rewritten["question"].endswith("?"))

    def test_template_opener_never_exposes_template_or_ellipsis(self):
        units = [
            dict(id="u1",title="Seguridad básica",rev=1,hidden=False,minutes=20,chunks=["c1"],cards=[],examples=[],alternatives=[],nuances=[],theory=dict(text="Aplica mínimos privilegios en cada servicio.")),
        ]
        tpl_q = "Summarise the key point of Seguridad básica · Something long cut off…"
        catalog.courses["tplonly"] = dict(id="tplonly",title="Sec",lang="en",lessons=[],units=units,cards=[dict(source="c1",question=tpl_q,answer="Use least privilege.")],exercises=[],labs=[])
        catalog.metadata["tplonly"] = dict(id="tplonly",title="Sec",lang="en",native=False,appearance={},plan=None)
        row = academy.glance("tplonly",{},date.today())
        op = row["opener"]
        self.assertIsNotNone(op)
        self.assertNotIn("Summarise the key point",op["question"])
        self.assertNotIn("…",op["question"])
        self.assertNotIn("...",op["question"])
        self.assertIn("Seguridad básica",op["question"])


if __name__=="__main__":
    unittest.main()
