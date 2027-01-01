"""The merge keeps one explanation per objective, its provenance and the learner's progress keys."""
import copy
import html
import json
import os
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import build
import catalog
import packages
import synthesis as y

DEMO = ROOT/"examples/devops"
UPDATE = ROOT/"examples/devops-update"


def by_id(units):
    return {u["id"]:u for u in units}


class LinuxExample(unittest.TestCase):
    """The course shipped with the app: both languages, all its exercises and the way in through the importer."""
    def test_both_languages(self):
        import importer as folders
        shape = []
        for lang in ("en","es"):
            pack = folders.draft(ROOT/"examples",dict(folder="linux-"+lang,id="linux-"+lang))
            units,labs = y.synthesize(pack["synthesis"])
            self.assertEqual(pack["lang"],lang)
            self.assertEqual([u["title"] for u in units],json.loads((ROOT/f"examples/linux-{lang}/course.json").read_text())["objectives"])
            place = [u["id"] for u in units]
            mine = sorted((place.index(x["unit"]),x["id"]) for x in labs if x["origin"]!="source")
            self.assertEqual([n for n,_ in mine],list(range(9)))
            shape.append([(i,[c["type"] for c in x["checks"]],x["setup"],x["needs"]) for _,i in mine for x in labs if x["id"]==i])
        self.assertEqual(*shape)
        self.assertTrue(all(x[1] for x in shape[0]))


class Merge(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.course = build.draft(DEMO)
        cls.state = cls.course["synthesis"]
        cls.texts = {c["id"]:c["text"] for c in cls.course["chunks"]}
        cls.units,cls.labs = y.synthesize(cls.state)
        cls.proposal = json.loads((DEMO/"proposal.json").read_text())

    def test_one_theory_with_provenance(self):
        self.assertEqual([u["title"] for u in self.units],json.loads((DEMO/"course.json").read_text())["objectives"])
        unit = by_id(self.units)["imagen-contenedor"]
        self.assertEqual({m["source"]:m["role"] for m in unit["matrix"]},{"docker":"canonical","cicd":"support"})
        self.assertEqual(unit["theory"]["text"].count("plantilla inmutable"),1)
        self.assertNotIn("plantilla inmutable",json.dumps(unit["nuances"],ensure_ascii=False))
        self.assertIn("commit",json.dumps(unit["nuances"]))
        self.assertTrue(unit["theory"]["sources"] and all(i in self.texts for i in unit["theory"]["sources"]))
        self.assertIn(["old","docker-compose → docker compose"],
                      by_id(self.units)["despliegue-con-vuelta-atras"]["matrix"][0]["reasons"])

    def test_examples_progress_and_repeats_fold(self):
        unit = by_id(self.units)["imagen-contenedor"]
        self.assertEqual([e["level"] for e in unit["examples"]],[1,2])
        self.assertEqual(unit["examples"][0]["also"],["cicd"])
        self.assertIn("\n",unit["examples"][1]["code"])

    def test_context_and_labs(self):
        unit = by_id(self.units)["direccion-de-escucha-puertos"]
        self.assertIn("incident",[s["role"] for m in unit["matrix"] for s in m["sections"]])
        # The course's own incident supersedes the similar one found in the source.
        self.assertEqual([x["id"] for x in self.labs if x["kind"]=="incident"],["incidente-502"])
        found = next(x for x in self.labs if x["origin"]=="source")
        self.assertEqual(found["solution"],"chmod 640 tienda.conf")
        self.assertEqual(len(found["hints"]),1)
        self.assertNotIn("Solución",found["statement"])

    def test_contradiction_needs_a_decision(self):
        unit = by_id(self.units)["permisos-de-ficheros"]
        self.assertEqual([c["why"] for c in unit["conflicts"]],["permissions"])
        c = unit["conflicts"][0]
        right = "a" if c["a"]["source"]=="linux" else "b"
        for choice,kept in ((right,True),("a" if right=="b" else "b",False)):
            state = y.decide(self.state,{"conflicts":{c["id"]:choice}})
            fixed = by_id(y.synthesize(state)[0])["permisos-de-ficheros"]
            self.assertEqual("el grupo puede leer y los demás" in fixed["theory"]["text"],kept)
            self.assertFalse([b for b in y.blockers([fixed]) if b["type"]=="conflict"])
        cleared = y.decide(state,{"conflicts":{c["id"]:None}})
        self.assertNotIn("conflicts",cleared["decisions"])

    def test_contradiction_rules(self):
        self.assertEqual(y.contradiction("El servicio web escucha siempre en el puerto 80","El servicio web escucha siempre en el puerto 90"),"number")
        self.assertEqual(y.contradiction("El volumen conserva los datos del contenedor","El volumen no conserva los datos del contenedor"),"negation")
        for a,b in (("Una imagen es una plantilla inmutable","Un volumen guarda los datos aparte"),
                    ("Con 640 el grupo puede leer","Con 660 el grupo puede leer y escribir"),
                    ("El servicio arranca con el sistema","El servicio arranca con el sistema")):
            self.assertIsNone(y.contradiction(a,b))

    def test_gaps_block_only_required_objectives(self):
        pending = {(b["unit"],b["id"]) for b in y.blockers(self.units) if b["type"]=="gap"}
        self.assertEqual(pending,{("imagen-contenedor","practice"),("imagen-contenedor","assessment")})
        state = y.decide(self.state,{"accept":{"imagen-contenedor":["practice","assessment"]}})
        self.assertFalse([b for b in y.blockers(y.synthesize(state)[0]) if b["type"]=="gap"])
        optional = y.decide(self.state,{"required":{"imagen-contenedor":False}})
        self.assertFalse([b for b in y.blockers(y.synthesize(optional)[0]) if b["type"]=="gap"])

    def test_reviewer_picks_source(self):
        state = y.decide(self.state,{"canonical":{"imagen-contenedor":"cicd"}})
        unit = by_id(y.synthesize(state)[0])["imagen-contenedor"]
        self.assertEqual((unit["theory"]["source"],unit["suggest"]),("cicd","docker"))
        for bad in ({"canonical":{"x":"unknown"}},{"other":{}},{"accept":{"x":["all"]}},{"kinds":{"linux":"best"}},[]):
            with self.assertRaises(ValueError):
                y.decide(self.state,bad)

    def test_ai_proposal_is_reviewed_data(self):
        state = y.propose(self.state,self.units,self.proposal,self.texts)
        units,lab_rows = y.synthesize(state)
        self.assertEqual({u["review"] in ("","done") for u in units if u["id"]!="persistencia-de-datos"},{False})
        self.assertFalse(any(g["blocking"] for u in units for g in u["gaps"]))
        self.assertEqual(y.weak_support(units,self.texts),[])
        self.assertEqual(sum(b["type"]=="ai" for b in y.blockers(units)),6)
        done = y.decide(state,{"reviewed":{u["id"]:u["review"] for u in units if u["review"]}})
        self.assertFalse([b for b in y.blockers(y.synthesize(done)[0]) if b["type"]=="ai"])
        # A new answer for the unit asks for a new review.
        again = copy.deepcopy(self.proposal)
        again["units"] = [dict(again["units"][0],title="Permisos")]
        redo = y.propose(done,units,again,self.texts)
        self.assertEqual([b["unit"] for b in y.blockers(y.synthesize(redo)[0]) if b["type"]=="ai"],["permisos-de-ficheros"])
        restored = y.validate(json.loads(json.dumps(done)),self.texts)
        self.assertEqual(y.synthesize(restored)[0],y.synthesize(done)[0])

    def test_ai_exercises_need_approval_too(self):
        extra = dict(self.proposal["labs"][0],id="nuevo",unit="persistencia-de-datos")
        state = y.propose(self.state,self.units,dict(format=y.PROPOSAL,units=[],labs=[extra]),self.texts)
        pending = [b for b in y.blockers(y.synthesize(state)[0]) if b["type"]=="ai"]
        self.assertEqual([b["unit"] for b in pending],["persistencia-de-datos"])
        done = y.decide(state,{"reviewed":{b["unit"]:b["id"] for b in pending}})
        self.assertFalse([b for b in y.blockers(y.synthesize(done)[0]) if b["type"]=="ai"])
        changed = y.propose(done,self.units,dict(format=y.PROPOSAL,units=[],labs=[dict(extra,solution="otra")]),self.texts)
        self.assertTrue([b for b in y.blockers(y.synthesize(changed)[0]) if b["type"]=="ai"])

    def test_ai_exercise_without_its_chapter_stays_out(self):
        state = y.propose(self.state,self.units,self.proposal,self.texts)
        ident = self.proposal["labs"][0]["id"]
        self.assertIn(ident,[x["id"] for x in y.synthesize(state)[1]])
        state["proposals"][0]["labs"][0]["unit"] = "borrado"
        self.assertNotIn(ident,[x["id"] for x in y.synthesize(y.validate(state,self.texts))[1]])

    def test_ai_proposal_rejects_bad_input(self):
        def edit(fn):
            data = copy.deepcopy(self.proposal)
            fn(data)
            return data
        for change in (
            lambda p:p.update(format="other"),
            lambda p:p["units"][0].update(id="unknown"),
            lambda p:p["units"][0]["theory"].update(sources=["invented"]),
            lambda p:p["units"][0]["theory"].update(sources=[]),
            lambda p:p["units"][0]["cards"][0].update(source="invented"),
            lambda p:p["units"][0].update(html="<b>"),
            lambda p:p["units"][0]["theory"].update(text="password=hunter22"),
            lambda p:p["labs"][0].update(setup="rm -rf /"),
            lambda p:p["labs"][0]["checks"].append(dict(id="x",type="shell",label="x")),
            lambda p:p["units"].append(p["units"][0]),
            lambda p:p["labs"][0].update(id="incidente-502"),
            lambda p:p["labs"][0].update(unit=""),
        ):
            with self.subTest(), self.assertRaises(ValueError):
                y.propose(self.state,self.units,edit(change),self.texts)

    def test_brief_is_self_contained(self):
        data = y.brief("demo","Demo","es",self.units,self.state,["permisos-de-ficheros"])
        self.assertEqual(len(data["units"]),1)
        self.assertEqual(data["units"][0]["contradictions"][0]["decided"],"undecided")
        self.assertTrue(all(i in self.texts for e in data["units"][0]["excerpts"] for i in e["cite"]))
        self.assertNotIn("file",data["units"][0]["excerpts"][0])

    def test_update_is_incremental(self):
        first = y.freeze(y.decide(self.state,{"canonical":{"servicio-con-systemd":"linux"}}),self.units)
        fresh = build.draft(UPDATE)["synthesis"]
        units,_ = y.synthesize(y.extend(first,fresh))
        before,after = by_id(self.units),by_id(units)
        self.assertLessEqual(before.keys(),after.keys())
        for key in before:
            self.assertEqual((after[key]["rev"],after[key]["theory"]),(1,before[key]["theory"]))
        self.assertEqual({k:u["change"] for k,u in after.items() if u["change"]},
                         {"servicio-con-systemd":"more","registros-metricas":"new"})
        self.assertEqual([a["approach"] for a in after["servicio-con-systemd"]["alternatives"]],["quadlet"])
        same = y.synthesize(y.extend(first,first))[0]
        self.assertFalse([u for u in same if u["change"]])

    def test_better_source_is_only_suggested(self):
        first = y.freeze(self.state,self.units)
        extra = copy.deepcopy(self.state)
        rows = [s for s in extra["sections"] if s["source"]=="docker" and "Persistencia" in s["title"]]
        extra["sections"] = [dict(rows[0],id="new1",chunks=["new1"],source="oficial",text=rows[0]["text"]+"\n\n```sh\ndocker volume inspect pedidos\n```\n")]
        extra["sources"] = {"oficial":dict(title="Oficial",kind="official",date=str(extra["year"]))}
        unit = by_id(y.synthesize(y.extend(first,extra))[0])["persistencia-de-datos"]
        self.assertEqual((unit["theory"]["source"],unit["suggest"],unit["rev"]),("docker","oficial",1))

    def test_new_edition_replaces_the_old_one(self):
        first = y.freeze(self.state,self.units)
        old = next(s for s in self.state["sections"] if s["source"]=="linux" and s["title"]=="Servicio con systemd")
        edition = dict(old,id="ed2",chunks=["ed2"],text="Un servicio de systemd es un proceso vigilado que arranca con el sistema porque está activado.")
        state = y.extend(first,dict(self.state,sections=[edition]))
        unit = by_id(y.synthesize(state)[0])["servicio-con-systemd"]
        self.assertEqual((unit["theory"]["text"],unit["rev"],unit["change"]),(edition["text"],2,"theory"))

    def edition(self,*bodies):
        """The same file again, with two exercises under one heading."""
        text = "# Volúmenes\n\nUn volumen conserva los datos cuando el contenedor desaparece.\n"
        for n,body in enumerate(bodies):
            text += f"\n## Ejercicio\n\n{body}\n\n## Nota de volúmenes\n\nAnota el resultado {n} del volumen antes de seguir.\n"
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"docker").mkdir()
            (Path(d)/"docker/volumenes.md").write_text(text)
            return build.draft(Path(d))

    def test_repeated_headings_keep_every_edition(self):
        one,two = "Crea el volumen pedidos y monta la carpeta.","Borra el contenedor y comprueba el volumen."
        tasks = lambda state:sorted(s["text"] for s in state["sections"] if s["title"]=="Ejercicio")
        first = self.edition(one,two)["synthesis"]
        self.assertEqual(tasks(first),sorted([one,two]))
        for a,b in ((one+" Hazlo dos veces.",two),(one,two+" Hazlo dos veces."),(one+" Con etiqueta.",two+" Sin etiqueta.")):
            with self.subTest(a=a,b=b):
                self.assertEqual(tasks(y.extend(first,self.edition(a,b)["synthesis"])),sorted([a,b]))
        self.assertEqual(tasks(y.extend(first,self.edition(one,two,"Copia el volumen a otro sitio.")["synthesis"])),
                         sorted([one,two,"Copia el volumen a otro sitio."]))

    def test_change_after_the_first_excerpt_is_kept(self):
        start = "Prepara el volumen pedidos paso a paso y apunta lo que ves en la consola. "*20
        first,again = self.edition(start+"Termina con ls."),self.edition(start+"Termina con df.")
        old = next(s for s in first["synthesis"]["sections"] if s["title"]=="Ejercicio")
        self.assertGreater(len(old["chunks"]),1)
        state = y.extend(y.freeze(first["synthesis"],y.synthesize(first["synthesis"])[0]),again["synthesis"])
        new = next(s for s in state["sections"] if s["title"]=="Ejercicio")
        self.assertEqual((new["id"],new["text"].endswith("df.")),(old["id"],True))
        y.validate(state,{c["id"]:c["text"] for c in [*first["chunks"],*again["chunks"]]})

    def test_raw_notes_survive_validation(self):
        """Colours, page breaks, exact repeats, long objectives and one source per loose file."""
        with tempfile.TemporaryDirectory() as d:
            repeat = "## Resumen\n\nUn proceso tiene un identificador propio en el sistema.\n\n"
            (Path(d)/"terminal.md").write_text("# Procesos\n\nEl estado \x1b[32mactivo\x1b[0m indica\x07 que el proceso funciona.\n\n"+repeat+"## Otra parte\n\nLos procesos forman un árbol completo.\n\n"+repeat)
            for n in range(210):
                (Path(d)/f"nota{n}.md").write_text(f"# Nota {n}\n\nEl concepto{n} explica la pieza{n} del sistema{n}.")
            goal = "Explicar con detalle "+"cada una de las piezas del sistema "*7
            (Path(d)/"course.json").write_text(json.dumps(dict(objectives=[goal.strip()])))
            course = build.draft(Path(d))
        texts = {c["id"]:c["text"] for c in course["chunks"]}
        state = y.validate(course["synthesis"],texts)
        self.assertTrue(any("activo indica que" in s["text"] for s in state["sections"]))
        self.assertGreater(len(state["sources"]),200)
        y.validate(y.freeze(state,y.synthesize(state)[0]),texts)

    def test_exercise_keeps_its_code(self):
        rows = [dict(id="s1",source="n",file="n.md",title="Incidente: proxy",topic="proxy",chunks=["s1"],
                     text="El proxy devuelve 502.\n\n```conf\nBIND=127.0.0.1\n```\n\nPista: mira ss.\n\nSolución: cambia BIND.")]
        (found,) = y.synthesize(y.initial(rows,{"n":dict(title="n",kind="notes",date="")}))[1]
        self.assertIn("```conf\nBIND=127.0.0.1\n```",found["statement"])
        self.assertEqual((found["hints"],found["solution"]),(["mira ss."],"cambia BIND."))

    def test_move_to_an_inferred_unit(self):
        row = lambda n,name,text:dict(id=n,source="n",file="n.md",title=name,topic=name,text=text,chunks=[n])
        state = y.initial([row("a","Permisos","El modo limita quién lee el fichero."),row("b","Redes","Una ruta indica el siguiente salto."),
                           row("c","Volúmenes","El volumen guarda datos aparte.")],{"n":dict(title="n",kind="notes",date="")})
        self.assertEqual(len(y.synthesize(state)[0]),3)
        units = y.synthesize(y.decide(state,{"move":{"c":"redes"}}))[0]
        self.assertEqual({u["id"]:[s["id"] for m in u["matrix"] for s in m["sections"]] for u in units},{"permisos":["a"],"redes":["b","c"]})

    def test_new_objective_never_inherits_another_chapter(self):
        row = lambda n,name,text:dict(id=n,source="n",file="n.md",title=name,topic=name,text=text,chunks=[n])
        long = "Copias de seguridad del servidor de bases de datos"
        state = y.initial([row("a",long+" en cinta","La cinta guarda el histórico fuera de línea.")],{"n":dict(title="n",kind="notes",date="")})
        first = y.freeze(state,y.synthesize(state)[0])
        (old,) = first["anchors"]
        # Same first 44 characters, so the same slug, but another subject.
        self.assertEqual(y._slug(long+" con réplicas remotas"),old)
        units = by_id(y.synthesize(dict(first,objectives=[long+" con réplicas remotas"]))[0])
        self.assertEqual(units[old]["title"],long+" en cinta")
        self.assertEqual(units[old]["objective"],"")
        self.assertEqual(len(units),2)
        # Declaring the chapter itself as an objective keeps its ID and its progress.
        same = by_id(y.synthesize(dict(first,objectives=[long+" en cinta"]))[0])
        self.assertEqual({k:u["objective"] for k,u in same.items()},{old:long+" en cinta"})

    def test_many_sources_on_one_topic_stay_fast(self):
        import time
        words = "servicio arranca sistema puerto proceso usuario fichero permiso volumen imagen contenedor red".split()
        text = lambda n:" ".join(f"El {words[(n+i)%12]} {words[(n+i*5)%12]} usa la opción {n*200+i} del {words[(i*7)%12]}." for i in range(100))
        rows = [dict(id=f"s{n}",source=f"f{n}",file=f"f{n}.md",title="Servicio",topic="Servicio",text=text(n),chunks=[f"s{n}"]) for n in range(250)]
        state = y.initial(rows,{f"f{n}":dict(title="x",kind="notes",date="") for n in range(250)},["Servicio"])
        start = time.monotonic()
        units = y.synthesize(state)[0]
        self.assertLess(time.monotonic()-start,15)
        self.assertLessEqual(max(len(u["conflicts"]) for u in units),12)

    def test_joined_sections_respect_the_limit(self):
        half = "x"*(y.MAX_SECTION//2)
        for size in (len(half)-3,len(half)-2,len(half)-1,len(half)):
            rows = y.collect([("Uno",half,None,["a"]),("Uno","y"*size,None,["b"])],"n","n.md")
            self.assertLessEqual(max(len(r["text"]) for r in rows),y.MAX_SECTION)
            self.assertEqual(len(rows),1 if size<=len(half)-2 else 2)

    def test_long_section_keeps_all_its_text(self):
        blocks = [f"Párrafo {n} sobre el servicio y su puerto."+" Detalle del servicio."*12+(f"\n\n```sh\necho {n}\n\necho fin {n}\n```" if n%5==0 else "") for n in range(120)]
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"largo.md").write_text("# Servicio largo\n\n"+"\n\n".join(blocks))
            course = build.draft(Path(d))
        texts = {c["id"]:c["text"] for c in course["chunks"]}
        rows = y.validate(course["synthesis"],texts)["sections"]
        self.assertGreater(len(rows),2)
        whole = "\n\n".join(r["text"] for r in rows)
        for n in range(120):
            self.assertIn(f"Párrafo {n} sobre",whole)
        self.assertTrue(all(r["text"].count("```")%2==0 for r in rows),"code blocks stay whole")
        self.assertEqual([i for r in rows for i in r["chunks"]],list(texts))
        (unit,) = y.synthesize(course["synthesis"])[0]
        self.assertTrue(unit["theory"]["text"].endswith("."))
        self.assertEqual("".join(y._parts("x"*25_001,12_000)),"x"*25_001)

    def test_every_contradiction_reaches_the_reviewer(self):
        fact = lambda n,port:f"El componente{n} del sistema{n} modelo{n} escucha siempre en el puerto {port}."
        rows = [dict(id=k,source=k,file=k,title="Puertos",topic="Puertos",chunks=[k],text=" ".join(fact(n,p+n) for n in range(20))) for k,p in (("x",100),("z",500))]
        state,seen = y.initial(rows,{k:dict(title=k,kind="notes",date="") for k in "xz"},["Puertos"]),set()
        for _ in range(5):
            (unit,) = y.synthesize(state)[0]
            left = [c for c in unit["conflicts"] if not c["choice"]]
            seen |= {c["id"] for c in left}
            if not left:
                break
            state = y.decide(state,{"conflicts":{c["id"]:"a" for c in left}})
        self.assertEqual((len(seen),left),(20,[]))

    def test_chosen_sentence_is_always_shown(self):
        unit = by_id(self.units)["permisos-de-ficheros"]
        (c,) = unit["conflicts"]
        for side,other in (("a","b"),("b","a")):
            state = y.decide(self.state,{"conflicts":{c["id"]:side},"canonical":{unit["id"]:c[other]["source"]}})
            fixed = by_id(y.synthesize(state)[0])[unit["id"]]
            shown = fixed["theory"]["text"]+" ".join(n["text"] for n in fixed["nuances"])
            self.assertIn(c[side]["text"],shown)
            self.assertNotIn(c[other]["text"],shown)

    def test_loose_files_with_the_same_name_can_disagree(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d)/"redes.md").write_text("# Redes\n\nEl servicio de la tienda escucha siempre en el puerto 8080.")
            (Path(d)/"redes.html").write_text("<p>El servicio de la tienda escucha siempre en el puerto 9090.</p>")
            state = build.draft(Path(d))["synthesis"]
            self.assertEqual({k:v["title"] for k,v in state["sources"].items()},{"redes.md":"redes","redes.html":"redes"})
            self.assertEqual(sum(len(u["conflicts"]) for u in y.synthesize(state)[0]),1)
            for bad in ({"kind":"oficial"},{"date":"ayer"},[]):
                (Path(d)/"course.json").write_text(json.dumps({"sources":{"redes":bad}}))
                with self.subTest(bad=bad), self.assertRaises(ValueError):
                    build.draft(Path(d))
            (Path(d)/"course.json").write_text(json.dumps({"sources":{"redes":{"kind":"notes"},"redes.html":{"kind":"official","date":"2026"}}}))
            kinds = {k:v["kind"] for k,v in build.draft(Path(d))["synthesis"]["sources"].items()}
            self.assertEqual(kinds,{"redes.md":"notes","redes.html":"official"})

    def test_a_web_page_gives_the_same_course_as_its_notes(self):
        def web(text):
            out,code = [],False
            for line in text.splitlines():
                if line.startswith("```"):
                    code = not code
                    out.append(f'<pre><code class="language-{line[3:]}">' if code else "</code></pre>")
                    continue
                line = html.escape(line)
                if not code:
                    line = re.sub("`([^`]+)`",r"<code>\1</code>",line)
                    if m := re.match(r"(#+) (.*)",line):
                        line = f"<h{len(m[1])}>{m[2]}</h{len(m[1])}>"
                    elif m := re.match(r"- (.*)",line):
                        line = f"<li>{m[1]}</li>"
                    elif not line.strip():
                        line = "<p>"
                out.append(line)
            return "<html><body><nav>Menu</nav><main>"+"\n".join(out)+"</main></body></html>"
        with tempfile.TemporaryDirectory() as d:
            for kind in ("notes","web"):
                for path in sorted((ROOT/"examples/devops").rglob("*.md")):
                    to = Path(d)/kind/path.relative_to(ROOT/"examples/devops")
                    to.parent.mkdir(parents=True,exist_ok=True)
                    to.write_text(path.read_text()) if kind=="notes" else to.with_suffix(".html").write_text(web(path.read_text()))
            notes,pages = (y.synthesize(build.draft(Path(d)/k)["synthesis"])[0] for k in ("notes","web"))
        self.assertGreater(len(notes),4)
        for a,b in zip(notes,pages,strict=True):
            with self.subTest(unit=a["title"]):
                self.assertEqual((a["title"],len(a["conflicts"])),(b["title"],len(b["conflicts"])))
                self.assertEqual([c["code"] for c in a["examples"]],[c["code"] for c in b["examples"]])
                self.assertEqual(" ".join(a["theory"]["text"].split())," ".join(b["theory"]["text"].split()))

    def test_long_theory_and_examples_in_words_are_kept(self):
        long = "\n\n".join(f"El servicio número {n} guarda su registro en la carpeta {n} del equipo de prácticas." for n in range(140))
        rows = [dict(id="a",source="x",file="x.md",title="Registros",topic="Registros",chunks=["a"],text=long),
                dict(id="b",source="x",file="x.md",title="Ejemplo: registros",topic="Registros",chunks=["b"],text="Ana busca un error de ayer y filtra el registro por fecha.")]
        (unit,) = y.synthesize(y.initial(rows,{"x":dict(title="x",kind="notes",date="")}))[0]
        self.assertGreater(len(long),6000)
        self.assertIn("número 139",unit["theory"]["text"])
        self.assertEqual([(e["code"],e["text"][:3],e["level"]) for e in unit["examples"]],[("","Ana",1)])
        self.assertNotIn("example",[g["kind"] for g in unit["gaps"]])
        twice = [*rows,dict(rows[1],id="c",source="z",chunks=["c"])]
        (unit,) = y.synthesize(y.initial(twice,{k:dict(title=k,kind="notes",date="") for k in "xz"}))[0]
        self.assertEqual([(e["source"],e["also"]) for e in unit["examples"]],[("x",["z"])])
        # Two stories that start alike and end differently are two examples, and both keep their ending.
        story = " ".join(f"Ana revisa el paso {n} del registro." for n in range(220))
        for n,end in enumerate(("Al final reinicia.","Al final restaura la copia.")):
            twice[n+1] = dict(twice[n+1],text=story+" "+end)
        (unit,) = y.synthesize(y.initial(twice,{k:dict(title=k,kind="notes",date="") for k in "xz"}))[0]
        self.assertGreater(len(story),6000)
        self.assertEqual(sorted(e["text"][len(story)+1:] for e in unit["examples"]),["Al final reinicia.","Al final restaura la copia."])

    def test_another_file_with_the_same_name_is_added_not_replaced(self):
        row = lambda i,text:dict(id=i,source="notes.md",file="notes.md",title="Introducción",topic="Introducción",chunks=[i],text=text)
        meta = {"notes.md":dict(title="notes",kind="notes",date="")}
        old = y.initial([row("a","Un contenedor es un proceso aislado que arranca desde una imagen.")],meta)
        other = y.extend(old,y.initial([row("b","El cortafuegos decide qué tráfico entra en cada zona de red.")],meta))
        self.assertEqual([s["id"] for s in other["sections"]],["a","b"])
        edition = y.extend(other,y.initial([row("c","Un contenedor es un proceso aislado que arranca desde una imagen inmutable.")],meta))
        self.assertEqual([s["id"] for s in edition["sections"]],["c","b"])

    def test_repeated_paragraphs_do_not_cut_the_end(self):
        raw = "\n\n".join(["Este párrafo repetido habla del servicio."]*900+["El final único explica el puerto 8443."])
        rows = y.collect([("Servicio",raw,None,["a","b"])],"x","x.md")
        self.assertIn("8443","".join(r["text"] for r in rows))

    def test_lessons_that_start_with_the_same_excerpt(self):
        chunks = [dict(id=i,title=i,text=f"Texto {i} sobre servicios y puertos.",source="x/a.md",url="") for i in "abc"]
        course = dict(title="C",chunks=chunks,lessons=[dict(title=t,summary="",sources=s) for t,s in (("Uno",["a","b"]),("Dos",["a","c"]),("Tres",["a"]))])
        state = y.validate(y.from_course(course),{c["id"]:c["text"] for c in chunks})
        self.assertEqual([(s["title"],s["chunks"]) for s in state["sections"]],[("Uno",["a","b"]),("Dos",["c","a"])])

    def test_hidden_chapter_is_not_a_prerequisite(self):
        rows = [dict(id=t,source="x",file="x",title=t,topic=t,chunks=[t],text=x) for t,x in (
            ("Volumen","Un volumen conserva los datos cuando el contenedor desaparece."),
            ("Contenedor","Un contenedor es un proceso aislado que arranca desde una imagen."))]
        state = y.initial(rows,{"x":dict(title="x",kind="notes",date="")})
        self.assertEqual([(u["id"],u["prereqs"]) for u in y.synthesize(state)[0]],[("contenedor",[]),("volumen",["contenedor"])])
        state = y.decide(state,{"hide":["contenedor"]})
        self.assertEqual(by_id(y.synthesize(state)[0])["volumen"]["prereqs"],[])

    def test_approval_expires_when_the_cited_text_is_replaced(self):
        state = y.propose(self.state,self.units,self.proposal,self.texts)
        units,_ = y.synthesize(state)
        state = y.decide(state,{"reviewed":{u["id"]:u["review"] for u in units if u["review"]}})
        unit = next(u for u in y.synthesize(state)[0] if u["theory"]["origin"]=="ai")
        self.assertEqual(unit["review"],"done")
        cited = unit["theory"]["sources"][0]
        old = next(s for s in state["sections"] if cited in s["chunks"])
        edition = dict(self.state,sections=[dict(old,id="nuevo",chunks=["nuevo"],text=old["text"]+"\n\nTexto corregido en la edición nueva.")],labs=[])
        later = y.extend(state,edition)
        after = by_id(y.synthesize(later)[0])
        self.assertNotIn(after[unit["id"]]["review"],("","done"))
        self.assertIn(dict(unit=unit["id"],type="ai",id=after[unit["id"]]["review"]),y.blockers(list(after.values())))
        # An update that leaves the cited text alone asks nothing again.
        other = dict(old,id="otro",chunks=["otro"],file="otro.md",title="Copias de seguridad",topic="Copias de seguridad",text="Una copia se prueba restaurando.")
        same = by_id(y.synthesize(y.extend(state,dict(self.state,sections=[other],labs=[])))[0])
        self.assertEqual(same[unit["id"]]["review"],"done")

    def test_moved_section_stays_moved_after_an_update(self):
        first = self.edition("Crea el volumen pedidos.","Borra el contenedor.")["synthesis"]
        old = next(s for s in first["sections"] if s["title"]=="Ejercicio")
        state = y.extend(y.decide(first,{"move":{old["id"]:"otra"}}),self.edition("Crea el volumen pedidos y dos copias.","Borra el contenedor.")["synthesis"])
        new = next(s for s in state["sections"] if "dos copias" in s["text"])
        self.assertEqual(state["decisions"]["move"],{new["id"]:"otra"})

    def test_decision_does_not_depend_on_source_order(self):
        unit = by_id(self.units)["permisos-de-ficheros"]
        state = y.decide(self.state,{"conflicts":{unit["conflicts"][0]["id"]:"a"}})
        turned = dict(state,sections=list(reversed(state["sections"])))
        said = [next(c["a"]["text"] for u in y.synthesize(x)[0] for c in u["conflicts"] if c["choice"]=="a") for x in (state,turned)]
        self.assertEqual(said[0],said[1])

    def test_command_line_still_works(self):
        import subprocess
        done = subprocess.run([sys.executable,str(ROOT/"core/ai/build.py"),"--help"],cwd=self.enterContext(tempfile.TemporaryDirectory()),capture_output=True,text=True,timeout=60)
        self.assertEqual(done.returncode,0,done.stderr)

    def test_large_material_stays_fast(self):
        import time
        words = [f"concepto{i}" for i in range(900)]
        rows = [dict(id=f"s{n}",source=f"src{n%3}",file=f"f{n}.md",title=" ".join(words[n%300:n%300+3]),
                     topic=" ".join(words[n%300:n%300+3]),text=" ".join(words[(n*7)%800:(n*7)%800+60])+".",chunks=[f"s{n}"])
                for n in range(900)]
        state = y.initial(rows,{f"src{i}":dict(title="x",kind="course",date="") for i in range(3)})
        start = time.monotonic()
        units,_ = y.synthesize(state)
        self.assertLess(time.monotonic()-start,15)
        # Neighbouring topics share words but must not chain into a single unit.
        self.assertTrue(10<len(units)<700,len(units))


class Flow(unittest.TestCase):
    """Draft, review, publish, update and share through the same calls the web makes."""
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base/"courses").mkdir()
        self.patches = [patch.object(catalog,"ROOT",base/"courses"),patch.object(catalog,"INBOX",ROOT/"examples"),
                        patch.dict(catalog.courses,clear=True),patch.dict(catalog.metadata,clear=True),
                        patch.dict(catalog.drafts,clear=True),patch.object(catalog,"store",None)]
        for p in self.patches:
            p.start()
        self.base = base

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()
        self.tmp.cleanup()

    def ok(self,action,body,status=200):
        code,result = catalog.change(action,body)
        self.assertEqual(code,status,result)
        return result

    def settle(self,draft):
        decisions = {"conflicts":{},"reviewed":{},"accept":{}}
        for b in draft["draft"]["review"]["blockers"]:
            unit = by_id(draft["draft"]["units"])[b["unit"]]
            if b["type"]=="conflict":
                c = next(c for c in unit["conflicts"] if c["id"]==b["id"])
                decisions["conflicts"][b["id"]] = "a" if c["a"]["source"]=="linux" else "b"
            elif b["type"]=="ai":
                decisions["reviewed"][b["unit"]] = b["id"]
            else:
                decisions["accept"].setdefault(b["unit"],[]).append(b["id"])
        return self.ok("review",{"token":draft["token"],"decisions":decisions})

    def publish(self,ident="devops",proposal=True):
        draft = self.ok("draft",{"folder":"devops","id":ident})
        code,result = catalog.change("publish",{"token":draft["token"]})
        self.assertEqual((code,result["error"]),(409,"Review pending"))
        self.assertFalse((self.base/"courses"/ident).exists())
        if proposal:
            draft = self.ok("proposal",{"token":draft["token"],"proposal":json.loads((DEMO/"proposal.json").read_text())})
        draft = self.settle(draft)
        self.assertEqual(draft["draft"]["review"]["blockers"],[])
        self.ok("publish",{"token":draft["token"]},201)
        return catalog.courses[ident]

    def test_publish_update_and_restart(self):
        course = self.publish()
        self.assertEqual(len(course["units"]),7)
        view = catalog.respond(catalog.courses,{"course":"devops","action":"overview"})
        self.assertGreater(len([c for c in view["cards"] if "640" in c["question"]]),0)
        self.assertFalse([c for c in view["cards"] if c["question"].startswith("Resume el punto clave de Imagen")])
        self.assertNotIn("synthesis",view)
        ids,cards = {u["id"] for u in course["units"]},[c["question"] for c in view["cards"]]
        update = self.ok("draft",{"folder":"devops-update","id":"devops","append":True})
        self.assertEqual({u["id"] for u in update["draft"]["units"] if u["change"]},{"servicio-con-systemd","registros-metricas"})
        self.assertEqual(update["draft"]["review"]["blockers"],[])
        stale = self.ok("revise",{"id":"devops"})
        self.ok("publish",{"token":update["token"]},201)
        code,_ = catalog.change("publish",{"token":stale["token"]})
        self.assertEqual(code,409)
        self.assertEqual(catalog.change("draft",{"folder":"devops-update","id":"devops","append":True})[0],409)
        catalog.courses.clear()
        catalog.metadata.clear()
        catalog.init()
        again = catalog.respond(catalog.courses,{"course":"devops","action":"overview"})
        self.assertLess(ids,{u["id"] for u in again["units"]})
        self.assertLessEqual(set(cards),{c["question"] for c in again["cards"]})
        self.assertFalse([u for u in again["units"] if u["change"]])

    def test_added_material_keeps_role_and_progress(self):
        self.publish()
        before = {u["id"] for u in catalog.courses["devops"]["units"]}
        progress = self.base/"progress"
        progress.mkdir()
        saved = {"notes":"no tocar","units":{"imagen-contenedor":{"done":True}}}
        (progress/"devops.json").write_text(json.dumps(saved),encoding="utf-8")
        with patch.object(catalog,"_progress_root",lambda: progress):
            refused = catalog.change("draft",{"folder":"devops-update","id":"devops","append":True,"use":"quiz"})
            self.assertEqual(refused[0],400,refused)
            update = self.ok("draft",{"folder":"devops-update","id":"devops","append":True,"use":"test"})
            marked = {k:v.get("use") for k,v in update["draft"]["review"]["sources"].items() if v.get("use")}
            self.assertTrue(marked and set(marked.values())=={"test"},marked)
            self.ok("publish",{"token":update["token"]},201)
            view = catalog.respond(catalog.courses,{"course":"devops","action":"overview"})
            self.assertLess(before,{u["id"] for u in view["units"]})
            self.assertEqual({k for k,v in view["sources"].items() if v.get("use")=="test"},set(marked))
            self.assertFalse(any(v.get("use") for k,v in view["sources"].items() if k not in marked))
            self.assertEqual(json.loads((progress/"devops.json").read_text(encoding="utf-8")),saved)

    def restart(self):
        for table in (catalog.drafts,catalog.courses,catalog.metadata):
            table.clear()
        catalog.init(self.base/"drafts")

    def test_drafts_survive_a_restart(self):
        self.restart()
        draft = self.settle(self.ok("draft",{"folder":"devops","id":"devops"}))
        self.restart()
        (row,) = self.ok("drafts",{})["drafts"]
        self.assertEqual((row["token"],row["id"],row["pending"],row["update"]),(draft["token"],"devops",0,False))
        again = self.ok("open",{"token":row["token"]})
        self.assertEqual(again["draft"],draft["draft"])
        self.assertFalse((self.base/"courses/devops").exists(),"a draft is never published by itself")
        folder = self.base/"drafts"
        self.assertEqual([oct(x.stat().st_mode&0o777) for x in (folder,*folder.iterdir())],["0o700","0o600"])
        self.assertFalse([x for x in folder.iterdir() if row["token"] in x.name],"the token is not in the name")
        self.ok("publish",{"token":row["token"]},201)
        self.assertEqual(list(folder.iterdir()),[])
        # Looking at a published course is not a draft yet. Changing it is.
        view = self.ok("revise",{"id":"devops"})
        self.assertEqual(self.ok("drafts",{})["drafts"],[])
        self.ok("review",{"token":view["token"],"decisions":{"titles":{"permisos-de-ficheros":"Permisos"}}})
        self.restart()
        (row,) = self.ok("drafts",{})["drafts"]
        self.assertTrue(row["update"] and row["revising"])
        self.ok("discard",{"token":row["token"]})
        self.assertEqual((self.ok("drafts",{})["drafts"],list(folder.iterdir())),([],[]))
        self.assertEqual(catalog.change("open",{"token":row["token"]})[0],404)

    def test_old_damaged_and_surplus_drafts(self):
        self.restart()
        self.publish()
        tokens = [self.ok("draft",{"folder":"devops","id":f"curso-{n}"})["token"] for n in range(3)]
        # Looking at a published course over and over never costs saved work.
        views = [self.ok("revise",{"id":"devops"})["token"] for _ in range(9)]
        self.assertEqual([d["token"] for d in self.ok("drafts",{})["drafts"]],tokens)
        self.assertEqual(len(catalog.drafts),3+catalog.MAX_DRAFTS)
        self.assertEqual(catalog.change("review",{"token":views[0],"decisions":{}})[0],404)
        tokens.append(self.ok("draft",{"folder":"devops","id":"curso-3"})["token"])
        for action,body in (("draft",{"folder":"devops","id":"curso-4"}),("revise",{"id":"devops"})):
            code,result = catalog.change(action,body)
            self.assertEqual((code,result["error"]),(409,"Too many drafts"))
        self.assertEqual([d["token"] for d in self.ok("drafts",{})["drafts"]],tokens)
        folder = self.base/"drafts"
        self.assertEqual(len(list(folder.iterdir())),4)
        # Deleting one makes room again.
        self.ok("discard",{"token":tokens[0]})
        tokens[0] = self.ok("draft",{"folder":"devops","id":"curso-4"})["token"]
        path = lambda n:catalog._file(tokens[n])
        path(1).write_text("{")
        old = json.loads(path(2).read_text())
        path(2).write_text(json.dumps(dict(old,until=1)))
        (folder/"otro.json").write_text(path(3).read_text())
        with self.assertLogs(level="WARNING") as log:
            self.restart()
        self.assertEqual(len(log.output),2)
        self.assertEqual({d["token"] for d in self.ok("drafts",{})["drafts"]},{tokens[0],tokens[3]})
        self.assertFalse(path(2).exists(),"expired drafts are removed")
        # A decision that cannot be saved is refused, not half kept.
        before = catalog.drafts[tokens[3]]
        with patch.object(catalog.engine,"_write",side_effect=OSError("disk full")):
            self.assertEqual(catalog.change("review",{"token":tokens[3],"decisions":{}}),(400,{"error":"Draft not saved"}))
            self.ok("discard",{"token":tokens[0]})
            self.assertEqual(catalog.change("draft",{"folder":"devops","id":"curso-9"}),(400,{"error":"Draft not saved"}))
        self.assertIs(catalog.drafts[tokens[3]],before)
        self.assertEqual(list(catalog.drafts),[tokens[3]])

    def test_opened_reviews_respect_the_limit_and_cleanup_never_hides_a_course(self):
        self.restart()
        self.publish()
        views = [self.ok("revise",{"id":"devops"})["token"] for _ in range(3)]
        drafts = [self.ok("draft",{"folder":"devops","id":f"curso-{n}","title":f"Curso {n}"})["token"] for n in range(4)]
        self.assertEqual(catalog.change("review",{"token":views[0],"decisions":{}}),(409,{"error":"Too many drafts"}))
        self.ok("discard",{"token":drafts[3]})
        self.ok("review",{"token":views[0],"decisions":{}})
        ready = self.settle({"token":drafts[0],"draft":self.ok("open",{"token":drafts[0]})["draft"]})
        with patch.object(Path,"unlink",side_effect=OSError("read only")), self.assertLogs(level="WARNING"):
            self.ok("publish",{"token":ready["token"]},201)
        self.assertIn("curso-0",catalog.courses)

    def test_example_ships_with_the_app(self):
        inbox = self.base/"inbox"
        (inbox/"devops").mkdir(parents=True)
        (inbox/"devops/mio.md").write_text("# Mi apunte\n\nEl servicio se reinicia después de cambiar la configuración.")
        with patch.object(catalog,"INBOX",inbox):
            self.assertEqual(catalog.samples(),["linux-en","linux-es","networks-en","networks-es","devops-update","cloud-en","cloud-es","security-en","security-es"])
            mine = self.ok("draft",{"folder":"devops","id":"mio"})
            self.assertEqual(len(mine["draft"]["units"]),1,"my folder wins over the example")
            self.assertFalse(mine["draft"]["review"]["included"])
            self.assertEqual(catalog.change("proposal",{"token":mine["token"],"included":True})[0],400)
            (inbox/"devops/mio.md").unlink()
            (inbox/"devops").rmdir()
            draft = self.ok("draft",{"folder":"devops","id":"devops"})
            self.assertTrue(draft["draft"]["review"]["included"])
            draft = self.ok("proposal",{"token":draft["token"],"included":True})
            self.assertIn("ai",{b["type"] for b in draft["draft"]["review"]["blockers"]},"it still needs a person")
            for bad in ("../devops","sandbox","devops/linux"):
                self.assertEqual(catalog.change("draft",{"folder":bad,"id":"otro"})[0],400,bad)

    def test_failed_review_leaves_no_loose_material(self):
        self.publish()
        update = self.ok("draft",{"folder":"devops-update","id":"devops","append":True})
        with patch.object(catalog.library,"revise",side_effect=OSError("disk full")):
            self.assertNotEqual(catalog.change("publish",{"token":update["token"]})[0],201)
        self.assertFalse(list((self.base/"courses/devops/.materials").glob("batch-*")))
        self.ok("publish",{"token":update["token"]},201)
        self.assertEqual(len(catalog.courses["devops"]["units"]),8)

    @unittest.skipUnless(getattr(os,"geteuid",lambda:0)(),"root reads everything")
    def test_unreadable_folder_says_so(self):
        import shutil
        inbox = self.base/"inbox"
        shutil.copytree(DEMO,inbox/"devops")
        with patch.object(catalog,"INBOX",inbox), self.assertLogs(level="WARNING"):
            (inbox/"devops/linux/01-permisos-y-servicio.md").chmod(0)
            draft = self.ok("draft",{"folder":"devops","id":"devops"})
            self.assertTrue([w for w in draft["draft"]["warnings"] if "01-permisos" in w])
            (inbox/"devops/course.json").chmod(0)
            code,result = catalog.change("draft",{"folder":"devops","id":"devops"})
        self.assertEqual((code,result),(400,{"error":"Unreadable files"}))

    def test_hidden_chapter_takes_its_cards_and_labs(self):
        self.publish()
        draft = self.ok("revise",{"id":"devops"})
        self.ok("review",{"token":draft["token"],"decisions":{"hide":["permisos-de-ficheros"]}})
        self.ok("publish",{"token":draft["token"]},201)
        view = catalog.respond(catalog.courses,{"course":"devops","action":"overview"})
        self.assertEqual(len(view["units"]),6)
        self.assertFalse([x for x in view["labs"] if x["unit"]=="permisos-de-ficheros"])
        away = {i for u in catalog.courses["devops"]["units"] if u["hidden"] for i in u["chunks"]}
        self.assertTrue(away)
        self.assertFalse([c for c in view["cards"] if c["source"] in away])

    def test_publishing_without_review_is_refused(self):
        pack = build.draft(DEMO)
        pack.update(id="directo",lab="theory",meta=dict(id="directo",title="x",lang="es",labProvider="theory"))
        with self.assertRaisesRegex(ValueError,"Review pending"):
            catalog.importer.publish(pack,self.base/"courses")

    def test_damaged_revision_falls_back(self):
        self.publish()
        revised = self.ok("revise",{"id":"devops"})
        self.ok("review",{"token":revised["token"],"decisions":{"titles":{"imagen-contenedor":"Imágenes"}}})
        self.ok("publish",{"token":revised["token"]},201)
        self.assertEqual(by_id(catalog.courses["devops"]["units"])["imagen-contenedor"]["title"],"Imágenes")
        (path,) = (self.base/"courses/devops/.materials").glob("revision-*.json")
        path.write_text(path.read_text().replace('"anchors"','"broken"'))
        with self.assertLogs(level="WARNING"):
            catalog.register(self.base/"courses/devops")
        self.assertEqual(by_id(catalog.courses["devops"]["units"])["imagen-contenedor"]["title"],"Imagen y contenedor")

    def test_published_revision_preserves_remaining_links(self):
        course = self.publish(proposal=False)
        active = copy.deepcopy(course)
        state = active["synthesis"]
        gone = [c["id"] for c in active["chunks"]]
        state.update(sections=[],removed=gone)
        active["chunks"].append(dict(id="link",url="https://example.org/ref",text="Reference"))
        catalog._units(active,self.base/"empty")
        self.assertEqual([c["id"] for c in active["chunks"]],["link"])

    def test_remove_published_source_survives_reload(self):
        course = self.publish()
        sections = course["synthesis"]["sections"]
        key = sections[0]["source"]
        removed = {i for s in sections if s["source"]==key for i in s["chunks"]}
        removed -= {i for s in sections if s["source"]!=key for i in s["chunks"]}
        self.assertTrue(removed)
        course["synthesis"]["labs"].extend([
            dict(id="retired",kind="exercise",title="Retired",statement="Retired",sources=[next(iter(removed))]),
            dict(id="unrelated",kind="exercise",title="Unrelated",statement="Retain")])
        draft = self.ok("revise",{"id":"devops"})
        edit = self.ok("review",{"token":draft["token"],"decisions":{"removeSource":key}})
        self.assertIn(key,course["synthesis"]["sources"])
        self.assertNotIn(key,edit["draft"]["review"]["sources"])
        ready = self.settle(edit)
        self.ok("publish",{"token":ready["token"]},201)
        self.restart()
        current = catalog.courses["devops"]
        self.assertTrue(current["chunks"])
        self.assertNotIn(key,current["synthesis"]["sources"])
        self.assertNotIn("retired",{l["id"] for l in current["labs"]})
        self.assertIn("unrelated",{l["id"] for l in current["labs"]})
        self.assertFalse(removed.intersection(c["id"] for c in current["chunks"]))
        self.assertNotIn("removed",packages.export(current)["synthesis"])

    def test_a_removed_source_can_come_back(self):
        state = self.publish()["synthesis"]
        key = state["sections"][0]["source"]
        gone = {i for s in state["sections"] if s["source"]==key for i in s["chunks"]}
        other = next(i for s in state["sections"] if s["source"]!=key for i in s["chunks"] if i not in gone)
        old = dict(y.without(state,gone),removed=sorted({*gone,"still-gone"}))
        back = y.extend(old,state)
        self.assertEqual(back["removed"],["still-gone"])
        self.assertIn(key,back["sources"])
        self.assertIn(other,{i for s in back["sections"] for i in s["chunks"]})

    def test_duplicate_normalized_title_and_blank_exam(self):
        course = self.publish()
        request = dict(folder="devops",id="second",title="  "+course["title"].upper()+"  ")
        self.assertEqual(catalog.change("draft",dict(request,plan={"goal":"exam","target":"   "}))[0],400)
        draft = self.settle(self.ok("draft",request))
        self.assertEqual(self.ok("publish",{"token":draft["token"]},409)["error"],"Duplicate course title")
        self.assertNotIn("second",catalog.metadata)

    def test_bad_review_keeps_the_draft(self):
        draft = self.ok("draft",{"folder":"devops","id":"devops"})
        for action,body in (("review",{"decisions":{"canonical":{"x":"nope"}}}),("proposal",{"proposal":{"format":"x"}})):
            code,_ = catalog.change(action,dict(body,token=draft["token"]))
            self.assertEqual(code,400)
        self.assertEqual(self.ok("review",{"token":draft["token"],"decisions":{}})["draft"]["units"],draft["draft"]["units"])

    def test_package_roundtrip_keeps_the_merge(self):
        course = self.publish()
        package = packages.export(course)
        self.assertNotIn(".md",json.dumps(package["synthesis"]))
        draft = self.ok("draft",{"package":json.loads(json.dumps(package)),"id":"copia"})
        self.assertEqual([u["theory"]["text"] for u in draft["draft"]["units"]],[u["theory"]["text"] for u in course["units"]])
        self.ok("publish",{"token":draft["token"]},201)
        self.assertEqual({u["id"] for u in catalog.courses["copia"]["units"]},{u["id"] for u in course["units"]})
        package["synthesis"]["labs"][0]["checks"][0]["type"] = "shell"
        self.assertEqual(catalog.change("draft",{"package":package,"id":"otra"})[0],400)

    @unittest.skipUnless((ROOT/"courses/rhcsa").is_dir(),"private courses")
    def test_older_courses_gain_units(self):
        import shutil
        for name in ("linux-demo","openshift","rhcsa"):
            shutil.copytree(ROOT/"courses"/name,self.base/"courses"/name)
        catalog.init()
        for name,count in (("linux-demo",3),("openshift",4)):
            self.assertEqual(len(catalog.courses[name]["units"]),count)
            self.assertFalse(any(u["conflicts"] or any(g["blocking"] for g in u["gaps"]) for u in catalog.courses[name]["units"]))
        self.assertNotIn("units",catalog.courses["rhcsa"])
        self.assertEqual(catalog.respond(catalog.courses,{"course":"rhcsa","action":"overview"})["units"],[])
        draft = self.ok("draft",{"id":"linux-demo","append":True,"notes":"# Procesos\n\nUn proceso es un programa en ejecución con su propio identificador."})
        self.assertEqual([u["change"] for u in draft["draft"]["units"]],["","","","new"])
        extra = self.ok("draft",{"id":"rhcsa","append":True,"notes":"Un apunte propio sobre tuned y sus perfiles."})
        self.assertNotIn("review",extra["draft"])
        self.ok("publish",{"token":extra["token"]},201)


class LongCourse(unittest.TestCase):
    """What makes a long course quick to build and to open says the same as reading it all."""
    def test_only_the_lines_that_can_clash_are_compared(self):
        import random
        pick = random.Random(7)
        words = "docker image file port user group owner read write execute never not always 80 443 10 644 must leer no nunca volume cache".split()
        found = 0
        for _ in range(60):
            lines = []
            for source in "abc":
                for n in range(14):
                    text = " ".join(pick.choices(words,k=pick.randint(4,10)))+"."
                    lines.append((source,str(n),text,y._facts(text)))
            worth = y._worth(lines)
            for i,(source,_,_,fact) in enumerate(lines):
                clash = [j for j in range(i+1,len(lines)) if lines[j][0]!=source and y._clash(fact,lines[j][3])]
                near = list(worth(i))
                self.assertEqual(near,sorted(near))
                self.assertLessEqual(set(clash),set(near))
                self.assertTrue(all(j>i and lines[j][0]!=source for j in near))
                found += len(clash)
        self.assertGreater(found,50)

    def test_the_chapters_are_only_worked_out_again_when_something_changes(self):
        notes = lambda source,rows:[dict(id=f"{source}{n}",source=source,file=f"{source}{n}.md",title=t,topic=t,text=text,chunks=[f"{source}{n}"])
                                    for n,(t,text) in enumerate(rows)]
        rows = [*notes("a",[("Volumes","A volume keeps the data of a container."),("Networks","A network joins several containers by name.")]),
                *notes("b",[("Volumes","A volume keeps the data when the container goes.")])]
        state = y.initial(rows,{k:dict(title=k,kind="course",date="") for k in "ab"})
        with patch.object(y,"_group",wraps=y._group) as work:
            first = y.synthesize(copy.deepcopy(state))
            self.assertEqual(json.dumps(y.synthesize(copy.deepcopy(state))),json.dumps(first))
            self.assertEqual(work.call_count,1)
            chapter = next(u["id"] for u in first[0] if u["title"]=="Networks")
            moved = copy.deepcopy(state)
            moved["decisions"]["move"] = {"b0":chapter}
            self.assertIn("b0",next(u for u in y.synthesize(moved)[0] if u["id"]==chapter)["chunks"])
            self.assertEqual(work.call_count,2)
            other = copy.deepcopy(state)
            other["sections"][1]["text"] += " Now it says more."
            self.assertIn("says more",json.dumps(y.synthesize(other)[0]))
            self.assertEqual(work.call_count,3)


class Essential(unittest.TestCase):
    TEXT = """A volume is a folder that Docker keeps outside the container. It survives when the container is removed.
Welcome to this chapter, where we will talk about many things today. For example, a database needs it always.
You must never store passwords in a volume that several people share. The weather was nice that day in the office of the team.
Docker creates the volume by default in its own folder of the disk. Named volumes are used when two containers share the same data."""

    def unit(self,text,**theory):
        return dict(title="Volumes in Docker",theory=dict(text=text,**theory),examples=[dict(code="docker volume create data",text="Create it"),dict(code="x\n"*9)])

    def test_it_keeps_the_sentences_as_they_were_and_in_their_order(self):
        found = y.essential(self.unit(self.TEXT))
        self.assertTrue(1<=len(found["lines"])<=3)
        flat = " ".join(self.TEXT.split())
        places = [flat.index(x) for x in found["lines"]]
        self.assertEqual(places,sorted(places))
        self.assertIn("A volume is a folder that Docker keeps outside the container.",found["lines"])
        self.assertFalse([x for x in found["lines"] if "Welcome" in x or "weather" in x or x.startswith("For example")])
        self.assertEqual([x["code"] for x in found["codes"]],["docker volume create data"])

    def test_what_is_short_or_only_spoken_has_no_summary(self):
        self.assertEqual(y.essential(self.unit("A volume keeps the data of a container."))["lines"],[])
        self.assertEqual(y.essential(self.unit(self.TEXT,aloud=True))["lines"],[])
        self.assertEqual(y.essential(self.unit(""))["lines"],[])

    def test_a_sentence_with_only_common_words_or_numbers_does_not_stop_it(self):
        odd = "De la que el los en por con para sin. 1 2 3 4 5 6 7 8. A la de los que en el por.\n"
        self.assertTrue(y.essential(self.unit(odd+self.TEXT))["lines"])
        self.assertEqual(y.essential(self.unit(odd*3))["codes"],[dict(code="docker volume create data",text="Create it")])

    def test_best_practices_titles_are_theory_not_exercises(self):
        for title in ("Prácticas Recomendadas de Configuración", "Buenas prácticas de seguridad", "Best Practices for Containers", "Good practices"):
            self.assertEqual(y.role(title), "theory", title)
        self.assertEqual(y.role("Práctica 1: Permisos"), "practice")
        self.assertEqual(y.role("Practice: Create a Pod"), "practice")

if __name__=="__main__":
    unittest.main()
