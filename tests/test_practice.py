"""Exercises taken from the sources: what is recognised, where it goes and what is left out."""
from pathlib import Path
import sys
import unittest
ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core/ai"),str(ROOT/"core")]
import practice
import synthesis
import webpage


def section(ident,title,text,source="Curso",lesson="",part="",file="a.html"):
    return dict(id=ident,source=source,file=file,title=title,topic=title,text=text,chunks=[ident],lesson=lesson,part=part)


def fence(*lines):
    return "```\n"+"\n".join(lines)+"\n```"


RPM = "Los paquetes se consultan con rpm.\n\n- rpm -q : consulta un paquete instalado\n- rpm -e : borra un paquete instalado del equipo\n- rpm -V : verifica los ficheros de un paquete\n\nrpm también lee ficheros sueltos."
LINKS = "Los enlaces se crean con ln.\n\nln admite rutas absolutas. ln crea enlaces duros si no se dice otra cosa."
PAGE = """<h1>Capítulo 3. Paquetes</h1><p>Se instalan programas.</p>
<h2>3.1 Averiguar de qué paquete viene un fichero</h2>
<h3>Problema</h3><p>Tienes un fichero y quieres saber qué paquete lo instaló.</p>
<h3>Solución</h3><p>Pregunta a la base de datos de paquetes:</p><pre>$ rpm -qf /etc/passwd</pre>
<h3>Ver también</h3><ul><li>man 8 rpm</li></ul>"""


class Practice(unittest.TestCase):
    def book(self,page=PAGE):
        parts = webpage.sections("",page)
        return [section(f"b{n}",title,text,"Libro") for n,(title,text) in enumerate(parts)]

    def chapters(self,*rows,extra=()):
        own = [dict(s,own=True) for s in rows]
        units = [dict(id=s["id"]+"-u",title=s["lesson"] or s["title"],hidden=False,sections=[s],own=[s]) for s in own]
        return units,[*own,*extra]

    def find(self,*rows,extra=(),lang="es"):
        return practice.find(*self.chapters(*rows,extra=extra),lang)

    def test_a_comment_is_not_an_order(self):
        for line in ("server: # the server", "reboot # restarts it", "ptr->next = NULL"):
            with self.subTest(line=line):
                self.assertIsNone(practice._PROMPT.match(line))
        self.assertTrue(practice._PROMPT.match("FGT (root) # get system status"))

    def test_the_label_keeps_the_title_it_belongs_to(self):
        titles = [t for t,_ in webpage.sections("",PAGE)]
        name = "3.1 Averiguar de qué paquete viene un fichero"
        self.assertEqual(titles,["Capítulo 3. Paquetes",name+" › Problema",name+" › Solución",name+" › Ver también"])
        # A long title is cut before its label, never after.
        self.assertTrue(webpage.shorten("a"*200+" › Problema",160).endswith("a › Problema"))
        self.assertEqual(len(webpage.shorten("a"*200+" › Problema",160)),160)
        self.assertEqual(len(webpage.shorten("a"*200,160)),160)

    def test_a_problem_goes_to_the_chapter_that_teaches_its_command(self):
        rows = self.find(section("p","Paquetes",RPM),section("e","Enlaces",LINKS),extra=self.book())
        found = [x for x in rows if x["title"].startswith("3.1")]
        self.assertEqual([(x["unit"],x["title"]) for x in found],[("p-u","3.1 Averiguar de qué paquete viene un fichero")])
        lab = found[0]
        self.assertEqual(lab["statement"],"Tienes un fichero y quieres saber qué paquete lo instaló.")
        self.assertIn("rpm -qf /etc/passwd",lab["solution"])
        self.assertEqual(lab["hints"],["man 8 rpm"])
        self.assertEqual((lab["origin"],lab["sources"],lab["kind"]),("source",["b1","b2"],"exercise"))

    def test_what_fits_nowhere_is_left_out(self):
        rows = self.find(section("e","Enlaces",LINKS),extra=self.book())
        self.assertEqual([x for x in rows if x["title"].startswith("3.1")],[])

    def test_commands_introduced_by_a_sentence(self):
        text = "\n\n".join((
            "Lista todos los paquetes instalados:",fence("$ rpm -qa"),
            "El siguiente comando muestra los ficheros de un paquete:",fence("$ rpm -ql bash"),
            "Podrías instalar un paquete descargado:",fence("$ sudo rpm -i bash.rpm"),
            "Si esto no funciona, prueba otra cosa:",fence("$ rpm --rebuilddb"),      # needs what came before
            "La base de datos está en /var/lib:",fence("$ rpm --initdb"),             # not an action
            "Verifica con rpm -Va todo el sistema:",fence("$ rpm -Va"),               # gives the answer
            "Crea el paquete y pruébalo:",fence("$ rpm -b x","$ rpm -i x"),           # a procedure, not one answer
            "Muestra una configuración típica de rpm:",fence("# the file says so","key=1"),
        ))
        lab = next(x for x in self.find(section("p","Paquetes",text)) if x["tasks"])
        self.assertEqual(lab["tasks"],["Lista todos los paquetes instalados","Muestra los ficheros de un paquete","Instalar un paquete descargado"])
        self.assertEqual(lab["solution"],"1. rpm -qa\n2. rpm -ql bash\n3. sudo rpm -i bash.rpm")
        self.assertEqual(lab["sources"],["p"])

    def test_lists_define_commands(self):
        shown = section("s","Paquetes",RPM+"\n\n"+fence("$ rpm -q bash")+"\n\n"+fence("$ rpm -qa"))
        lab = next(x for x in self.find(shown) if x["tasks"])
        self.assertIn("Borra un paquete instalado del equipo",lab["tasks"])
        self.assertIn("2. rpm -e",lab["solution"].splitlines())

    def test_a_comment_is_not_a_program(self):
        text = "el paquete, el fichero, el enlace y el resto. "*30+"\n\nMuestra una configuración:\n\n"+fence("# el fichero de siempre")
        self.assertEqual(self.find(section("p","Paquetes",text)),[])

    def test_practical_lessons_of_the_course(self):
        talk = section("t","Práctica con tar","vamos a ver cómo se hace esto paso a paso "*30,part="talk")
        short = section("x","Práctica breve","vamos allá",part="talk")
        plain = section("y","Teoría de tar","vamos a ver cómo se hace esto paso a paso "*30,part="talk")
        rows = self.find(talk,short,plain)
        self.assertEqual([(x["title"],x["sources"]) for x in rows],[("Práctica con tar",["t"])])
        self.assertIn("«Práctica con tar»",rows[0]["statement"])
        self.assertIn("Watch it once",self.find(talk,lang="en")[0]["statement"])

    def test_nothing_is_made_up(self):
        for text in ("La Edad Media empieza en 476 y acaba en 1492. Se divide en alta y baja.","","Ejemplo: sí."):
            self.assertEqual(self.find(section("h","Edad Media",text)),[],text)
        self.assertEqual(practice.find([],[]),[])

    def test_identity_does_not_depend_on_the_rest(self):
        first = self.find(section("p","Paquetes",RPM),extra=self.book())
        again = self.find(section("p","Paquetes",RPM),section("e","Enlaces",LINKS),extra=self.book())
        self.assertLessEqual({x["id"] for x in first},{x["id"] for x in again})

    def test_answers_at_the_end_of_the_book(self):
        ask = "Las soluciones están en el apéndice.\n\n1. Averigua qué paquete instaló el fichero de contraseñas del equipo.\n2. Lista después todos los ficheros de ese mismo paquete instalado.\n3. Este no tiene respuesta en el apéndice de este libro."
        told = "1. Pregunta con `rpm`:\n\n"+fence("$ rpm -qf /etc/passwd")+"\n\n2. Se listan así:\n\n"+fence("$ rpm -ql setup")
        book = [section("x1","Ejercicios de muestra",ask,"Libro","Capítulo 3. Paquetes"),section("x2","Resumen","Nada.","Libro","Capítulo 3. Paquetes"),
                section("x3","Capítulo 2, Enlaces",fence("$ ln a b"),"Libro","Apéndice A"),section("x4","Capítulo 3, Paquetes",told,"Libro","Apéndice A")]
        self.assertEqual([(x[0],x[4]["id"],x[5]["id"]) for x in practice.asked(book)],[("Paquetes · 1","x1","x4"),("Paquetes · 2","x1","x4")])
        rows = [x for x in self.find(section("p","Paquetes",RPM),section("e","Enlaces",LINKS),extra=book) if x["title"].startswith("Paquetes ·")]
        self.assertEqual([(x["unit"],x["sources"]) for x in rows],[("p-u",["x1","x4"])]*2)
        self.assertEqual(len({x["id"] for x in rows}),2)
        # Without the appendix there is no answer to compare with, so there is no exercise.
        self.assertEqual(practice.asked(book[:3]),[])

    def test_when_every_chapter_uses_the_same_program_the_words_decide(self):
        talk = lambda word,more:(f"Aquí vemos {word} con detalle. "+more+" ")*60+"\n\n"+"\n\n".join(fence(f"$ kubectl get {word}{n}") for n in range(4))
        rows = [section("v","Volumes",talk("volumes","Guardan datos en un disco persistente aunque el contenedor desaparezca.")),
                section("s","Secrets",talk("secrets","Protegen contraseñas y certificados codificados en base64.")),
                section("p","Probes",talk("probes","Vigilan la salud del contenedor y lo reinician.")),
                section("n","Namespaces",talk("namespaces","Separan equipos y proyectos dentro del clúster."))]
        recipe = lambda k,title,problem:[section(f"{k}1",f"{title} › Problema",problem,"Libro"),section(f"{k}2",f"{title} › Solución","Hazlo así:\n\n"+fence("$ kubectl apply -f x.yaml"),"Libro")]
        book = [*recipe("a","Utilizar un volumen persistente","Quieres guardar los datos en un disco persistente."),*recipe("b","Preparar la merienda","Quieres algo rico.")]
        found = [x for x in self.find(*rows,extra=book) if x["title"] in ("Utilizar un volumen persistente","Preparar la merienda")]
        self.assertEqual([(x["title"],x["unit"]) for x in found],[("Utilizar un volumen persistente","v-u")])

    def test_hidden_chapters_get_none(self):
        units,sections = self.chapters(section("p","Paquetes",RPM),extra=self.book())
        units[0]["hidden"] = True
        self.assertEqual(practice.find(units,sections),[])

    def test_the_merge_offers_them(self):
        rows = [section("p","Paquetes con rpm",RPM+"\n\nLista los paquetes instalados:\n\n"+fence("$ rpm -qa"),lesson="Paquetes con rpm"),
                section("e","Enlaces con ln",LINKS,lesson="Enlaces con ln",file="b.html"),*self.book()]
        state = synthesis.initial(rows,{k:dict(title=k,kind=kind,date="") for k,kind in (("Curso","course"),("Libro","book"))})
        state["spine"] = ["Curso"]
        # As when a course is prepared: what the book says beyond the syllabus stays hidden.
        state["decisions"]["hide"] = [u["id"] for u in synthesis.synthesize(state)[0] if not any(m["source"]=="Curso" for m in u["matrix"])]
        units,labs = synthesis.synthesize(state)
        unit = next(u for u in units if u["title"]=="Paquetes con rpm")
        self.assertIn("3.1 Averiguar de qué paquete viene un fichero",[x["title"] for x in labs if x["unit"]==unit["id"]])
        self.assertNotIn("practice",[g["kind"] for g in unit["gaps"]])
        other = next(u for u in units if u["title"]=="Enlaces con ln")
        self.assertIn("practice",[g["kind"] for g in other["gaps"]])

    def test_equipment_and_databases_are_commands(self):
        samples = (
            ("Muestra los vecinos OSPF del router de borde.", "R1#show ip ospf neighbor", "show ip ospf neighbor"),
            ("Muestra el resumen de las VLAN del switch.", "SW1(config)#show vlan brief", "show vlan brief"),
            ("Muestra el estado del firewall de la sede.", "FGT #get system status", "get system status"),
            ("Muestra los recursos del router de la sede.", "[admin@MikroTik] > /system resource print", "/system resource print"),
            ("Cuenta las rutas guardadas en la tabla de prácticas.", "mysql> select count(*) from study_lab.rutas", "select count(*) from study_lab.rutas"),
            ("Muestra la versión del servidor de bases de datos.", "postgres=# select version()", "select version()"),
            ("Muestra el nombre del sistema operativo de Windows.", r"PS C:\> Get-ComputerInfo OsName", "Get-ComputerInfo OsName"),
        )
        for says, line, command in samples:
            with self.subTest(line):
                self.assertEqual(practice.pairs(says+"\n\n"+fence(line)), [(says.rstrip("."), command, False)])
        self.assertEqual(practice.commands("Please type show vlan brief\n\n"+fence("Please type show vlan brief")), ())

class Prompts(unittest.TestCase):
    def test_a_redirection_or_a_variable_is_not_a_prompt(self):
        typed = lambda line: next(filter(None,practice._PROMPT.match(line).groups()),"") if practice._PROMPT.match(line) else ""
        for line in ("cat > notas.txt","echo $name","ls -la > out.txt"):
            self.assertEqual(typed(line),"",line)
        for line,command in (("R1>show version","show version"),("FGT # get system status","get system status"),("$ ls","ls"),("mysql> SELECT 1;","SELECT 1;")):
            self.assertEqual(typed(line),command,line)


class CommandExercises(unittest.TestCase):
    def test_contextual_commands_in_spanish_and_english(self):
        es_doc = """# Registros
## Ejemplo: errores
Busca sin distinguir mayúsculas «error» en /var/log/messages.

```sh
grep -i error /var/log/messages
```

## Enlaces simbólicos
Apunta current a la segunda versión. Sin -n, ln crearía el enlace dentro de la carpeta antigua.

```bash
sudo ln -sfn /srv/shop/v2 /srv/shop/current
```

## Contenedores
```sh
# Lista todos los contenedores activos e inactivos
docker ps -a
# Muestra los registros en vivo de api
docker logs -f api
docker restart api # Reinicia el contenedor api
```

## Definiciones
- `ss -ltnp` : Muestra los puertos TCP en escucha con su proceso
"""
        exs_es = practice.command_exercises([("linux", es_doc)], "es")
        by_ans = {e["answer"]: e for e in exs_es}
        self.assertEqual(by_ans["grep -i error /var/log/messages"]["task"],
                         "Busca sin distinguir mayúsculas «error» en /var/log/messages")
        self.assertEqual(by_ans["grep -i error /var/log/messages"]["title"], "grep · Registros")
        self.assertEqual(by_ans["sudo ln -sfn /srv/shop/v2 /srv/shop/current"]["task"],
                         "Apunta current a la segunda versión")
        self.assertEqual(by_ans["docker ps -a"]["task"], "Lista todos los contenedores activos e inactivos")
        self.assertEqual(by_ans["docker logs -f api"]["task"], "Muestra los registros en vivo de api")
        self.assertEqual(by_ans["docker restart api"]["task"], "Reinicia el contenedor api")
        self.assertEqual(by_ans["ss -ltnp"]["task"], "Muestra los puertos TCP en escucha con su proceso")
        self.assertFalse(any("visto en" in e["task"] for e in exs_es))

        en_doc = """# Logs
Search case-insensitively for "error" in /var/log/messages.

```
$ grep -i error /var/log/messages
line 1: error happened
```

## Example: services
Point current to the second version. Without -n, ln would create the link inside the old folder.

```sh
sudo ln -sfn /srv/shop/v2 /srv/shop/current
```
"""
        exs_en = practice.command_exercises([("linux", en_doc)], "en")
        self.assertEqual([(e["title"], e["task"], e["answer"]) for e in exs_en], [
            ("grep · Logs", 'Search case-insensitively for "error" in /var/log/messages', "grep -i error /var/log/messages"),
            ("ln · Logs", "Point current to the second version", "sudo ln -sfn /srv/shop/v2 /srv/shop/current"),
        ])

    def test_commands_without_context_or_unsafe_are_skipped(self):
        import engine
        doc = """# Varios
```sh
grep -i error /var/log/messages
```

```sh
docker build -t app .
docker run -d app
```

Esta línea describe el formato de los registros:

```sh
grep -i error /var/log/syslog
```

Ejecuta grep -i error /var/log/auth.log para revisar accesos:

```sh
grep -i error /var/log/auth.log
```

```sh
# Borra la carpeta temporal
rm -rf /tmp/demo
```
"""
        self.assertEqual(practice.command_exercises([("varios", doc)], "es", unsafe=engine._UNSAFE_CMD_RE, secret=engine.SECRET), [])

    def test_examples_and_empty_draft_exercises(self):
        import build
        import tempfile
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "apuntes.md").write_text("# Redes\n\nUna red conecta dos máquinas.\n\n```sh\nip addr\n```\n", encoding="utf-8")
            draft = build.draft(root, "es")
            self.assertEqual(draft["exercises"], [])
        for name, expected in (
            ("linux-es", {"Apunta current a la segunda versión", "Cuenta cuántas veces ha fallado cada servicio"}),
            ("linux-en", {"Point current to the second version", "Count how many times each service failed"}),
        ):
            draft = build.draft(ROOT / "examples" / name)
            tasks = {e["task"] for e in draft["exercises"]}
            self.assertTrue(expected <= tasks, (name, tasks))
            self.assertFalse(any("visto en" in t or "covered in" in t or "Explica sin consultar" in t or "Explain from memory" in t for t in tasks))


class Alone(unittest.TestCase):
    def test_an_exercise_is_understood_by_itself(self):
        alone = practice._alone
        self.assertEqual(alone("Para ver el detalle de un pod, puedes usar","kubectl describe pod web"),"Ver el detalle de un pod")
        self.assertEqual(alone("To list the running containers, run","docker ps"),"List the running containers")
        for says,command in (("Para recuperar el Secret creado en la sección anterior","kubectl get secret x"),("Para averiguarlo, recarga la terminal","source ~/.bashrc"),
                             ("Aplica los recursos con `kubectl apply` y la opción -k","kubectl apply -k web"),("Ver esto","ls -l")):
            self.assertEqual(alone(says,command),"",says)

    def test_shell_tagged_blocks_without_prompt_yield_command_exercises(self):
        md = (
            "# Minikube\n\n"
            "Ver los deployments activos:\n\n```shell\nkubectl get deployments\n```\n\n"
            "Ver los pods del clúster:\n\n```shell\nkubectl get pods\n```\n\n"
            "Ver los eventos recientes del clúster:\n\n```shell\nkubectl get events\n```\n"
        )
        self.assertEqual(practice.commands(md), ("kubectl", "kubectl", "kubectl"))
        ps = practice.pairs(md, frozenset({"kubectl"}))
        self.assertEqual([cmd for _, cmd, _ in ps], ["kubectl get deployments", "kubectl get pods", "kubectl get events"])

if __name__=="__main__":
    unittest.main()
