"""Pages written for a site generator, and what several books say about the same lesson."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core/ai"),str(ROOT/"core/importer"),str(ROOT/"core")]
import build
import engine
import synthesis
import webpage

PAGE = """---
title: "Volúmenes persistentes"
feature:
  title: Otra cosa
weight: 20
---
<!-- overview -->
Un {{<glossary_tooltip text="volumen" term_id="volume">}} guarda datos. Mira los [Pods](/docs/pods/) y [Docker](https://docker.com).

{{< note >}}
Hace falta la versión {{< skew currentVersion >}} o posterior.
{{< /note >}}

{{< comment >}}Solo para traductores.{{< /comment >}}

## Crear un volumen {#crear}

{{% tab name="Zsh" %}}
```bash
kubectl get pv -o go-template='{{ .items }}'
```
{{% /tab %}}

## {{% heading "whatsnext" %}}

Lee más.
"""


class Pages(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self,name,text):
        path = self.root/name
        path.parent.mkdir(parents=True,exist_ok=True)
        path.write_text(text,encoding="utf-8")

    def test_the_marks_of_the_site_are_not_content(self):
        title,text = webpage.page(PAGE)
        self.assertEqual(title,"Volúmenes persistentes")
        self.assertIn("Un volumen guarda datos. Mira los Pods y [Docker](https://docker.com).",text)
        self.assertIn("versión X.Y o posterior",text)
        self.assertIn("## Crear un volumen\n",text)
        self.assertIn("**Zsh**",text)
        self.assertIn("{{ .items }}",text)  # The template of a command is part of the command.
        for gone in ("{{<","{{%","<!--","traductores","weight","{#crear}"):
            self.assertNotIn(gone,text)
        # Notes of somebody that only look like it stay as they are.
        for text in ("# Hola\n\n---\ntitle: x\n---\n","---\nfecha: hoy\n---\nTexto","---\n\nTexto"):
            self.assertEqual(webpage.page(text),(None,text))

    def test_a_page_is_a_chapter_with_its_parts(self):
        self.write("docs/volumenes.md",PAGE)
        self.write("apuntes.md","# Uno\n\nTexto › con flecha.\n\n# Dos\n\nMás texto.\n")
        titles = [r[0] for r in engine._records(self.root/"docs/volumenes.md",False,"es")]
        self.assertEqual(titles,["Volúmenes persistentes","Volúmenes persistentes › Crear un volumen","Volúmenes persistentes › Next"])
        rows = {s["title"]:s for s in build.draft(self.root,"es")["synthesis"]["sections"]}
        self.assertEqual(rows["Crear un volumen"]["lesson"],"Volúmenes persistentes")
        # What comes next in one book is not the subject of what comes next in another.
        self.assertEqual(rows["Next"]["topic"],"Volúmenes persistentes")
        self.assertFalse(rows["Uno"].get("lesson"))

    def test_manuals_hide_their_sample_passwords_and_notes_are_left_out(self):
        secret = "\n\n```yaml\npassword: hunter2hunter2\n```\n"
        self.write("course.json",'{"sources":{"Manual":{"title":"Manual","licence":"CC BY 4.0"}}}')
        self.write("Manual/secretos.md","---\ntitle: Secretos\n---\nUn secreto guarda una clave."+secret)
        self.write("mias.md","# Mis notas\n\nLa clave de casa."+secret)
        self.write("vault/obsidian.md","---\ntitle: Router\n---\nLa clave de casa."+secret)
        made = build.draft(self.root,"es")
        text = " ".join(c["text"] for c in made["chunks"])
        self.assertIn("Un secreto guarda una clave",text)
        self.assertNotIn("hunter2",text)
        self.assertNotIn("La clave de casa",text)

    def test_paragraphs_lists_and_emphasis_as_they_read(self):
        text = webpage.page("---\ntitle: x\n---\nUn _Pod_ es la unidad\nmás *pequeña* de `mi_app_web`.  \nOtra línea:\n- uno que\n  sigue\n- dos_tres_cuatro\n\n```sh\na\nb _c_\n```\nFin.\n\n![foto](/x.png)\n")[1]
        self.assertEqual(text,"Un Pod es la unidad más pequeña de `mi_app_web`.\nOtra línea:\n- uno que sigue\n- dos_tres_cuatro\n\n```sh\na\nb _c_\n```\nFin.")

    def test_the_foot_of_a_page_is_only_at_its_foot(self):
        page = "<main><h1>Shell</h1><p>Prev | Up | Next</p><p>Text.</p><h2>Feedback</h2><p>This page explains the feedback loop of the kernel.</p><pre>a\nPrev | Up | Next\nb</pre><h2>End</h2><p>Last.</p><p>Prev | Up | Next</p><h2>Feedback</h2><p>Was this page helpful? Yes No</p></main>"
        found = webpage.sections("x",page)
        self.assertEqual([t.split(" › ")[-1] for t,_ in found],["Shell","Feedback","End"])
        self.assertNotIn("Prev",found[0][1])
        self.assertNotIn("Next",found[-1][1])
        self.assertIn("a\nPrev | Up | Next\nb",found[1][1])

    def test_rst_keeps_empty_lines_of_code_and_short_titles(self):
        title,body = webpage.rst("C\n=\n\nText.\n\nGo\n--\n\n.. code-block:: python\n\n   a = 1\n\n\n\n   b = 2\n\n\n\nEnd.\n\n- one\n\nno\n----x\n")
        self.assertEqual(title,"C")
        self.assertIn("## Go",body)
        self.assertIn("a = 1\n\n\n\nb = 2",body)
        self.assertIn("```\n\nEnd.",body)
        self.assertNotIn("# no",body)

    def test_code_is_never_touched(self):
        code = "```js\nfuncs[0](ctx)\n<!-- _a_ -->\n```\n\n    sudo a [x](y)\n    sudo _b_"
        told = code.replace("    sudo a [x](y)\n    sudo _b_","```\nsudo a [x](y)\nsudo _b_\n```")
        self.assertEqual(webpage.page("---\ntitle: x\n---\n"+code+"\n\nMira `a[0](b)` y [`kubectl`](/docs/k).")[1],told+"\n\nMira `a[0](b)` y `kubectl`.")

    def test_code_inside_a_list(self):
        text = "1. Aplica:\n\n        kubectl apply -f a_b_c.yaml\n\n          kubectl get _x_\n\n1. Otra:\n\n    ```yaml\n    a:\n      b: 1\n    ```\n\n   Y ya\n   está.\n"
        self.assertEqual(webpage.page("---\ntitle: x\n---\n"+text)[1],"1. Aplica:\n\n```\nkubectl apply -f a_b_c.yaml\n\n  kubectl get _x_\n```\n\n1. Otra:\n\n```yaml\na:\n  b: 1\n```\n\n   Y ya está.")

    def test_text_inside_a_list_is_text(self):
        text = webpage.page("---\ntitle: x\n---\n1. Uno\n\n    Mira [esto](/a) _bien_\n    y sigue.\n\nFin.\n\n[![f](a.png)](/b)\n")[1]
        self.assertEqual(text,"1. Uno\n\n    Mira esto bien y sigue.\n\nFin.")

    def test_nested_lists_and_tabs(self):
        text = "- a\n    - b\n\n      texto _de_ b\n\nFin:\n\n\tsudo _x_\n\n```\n\tq\n```\n"
        self.assertEqual(webpage.page("---\ntitle: x\n---\n"+text)[1],"- a\n    - b\n\n      texto de b\n\nFin:\n\n```\nsudo _x_\n```\n\n```\n\tq\n```")

    def test_the_explanation_keeps_the_code_it_announces(self):
        text = "Para verlo, ejecuta:\n\n```\nkubectl get pods\n```\n\nEso es todo.\n\n```\nsuelto\n```\n"
        self.assertEqual(synthesis.told(text),"Para verlo, ejecuta:\n\n```\nkubectl get pods\n```\n\nEso es todo.")

    def test_a_written_explanation_wins_over_what_was_only_said(self):
        said = "bueno pues aquí vamos a ver un poco esto que comentábamos antes y que es bastante útil en el día a día "*12
        written = "Un ConfigMap guarda la configuración de una aplicación separada de su imagen y se lee como variables o ficheros. "
        section = lambda ident,source,title,lesson,text,part="":dict(id=ident,source=source,file=source+"/"+ident,title=title,topic=title,text=text,chunks=[ident],lesson=lesson,**(dict(part=part) if part else {}))
        lessons = [section("c1","Curso","ConfigMaps","ConfigMaps",said,"talk"),section("c2","Curso","Volúmenes","Volúmenes",said,"talk"),section("c3","Curso","Sondas","Sondas",said,"talk")]
        books = [section("l0","Libro","Mapas","Otra página","Esta página solo nombra los ConfigMap de pasada."),section("l1","Libro","ConfigMaps","ConfigMaps",written*20),section("l2","Libro","Volúmenes","Volúmenes","Se montan en una ruta.")]
        state = synthesis.initial([*lessons,*books],{k:dict(title=k,kind="unknown",date="") for k in ("Curso","Libro")})
        state["spine"] = ["Curso"]
        made = synthesis.synthesize(state)[0]
        units = {u["title"]:u["theory"]["source"] for u in made}
        # The lesson is still there to watch, and no loose sentence of it is quoted.
        maps = next(u for u in made if u["title"]=="ConfigMaps")
        self.assertEqual(([x["title"] for x in maps["talks"]],maps["nuances"]),(["ConfigMaps"],[]))
        # A passing note is not enough to replace the lesson.
        self.assertEqual((units["ConfigMaps"],units["Volúmenes"],units["Sondas"]),("Libro","Curso","Curso"))

    def test_a_page_about_one_chapter_goes_there_whole(self):
        section = lambda ident,source,title,lesson,text:dict(id=ident,source=source,file=source,title=title,topic=title,text=text,chunks=[ident],lesson=lesson)
        course = [section("c1","Curso","Deployments - despliega como un profesional","Deployments - despliega como un profesional","Un deployment actualiza pods poco a poco. "*9),
                  section("c2","Curso","Autoescalado","Autoescalado","El autoescalador cambia el número de réplicas según la carga del procesador medida en cada nodo. "*9)]
        docs = [section("d1","Manual","Deployment","Deployment","Un deployment actualiza pods poco a poco."),
                section("d2","Manual","Crear el primero","Deployment","El autoescalador cambia el número de réplicas según la carga del procesador medida en cada nodo."),
                section("d3","Manual","Escalar","Otra página","El autoescalador cambia el número de réplicas según la carga del procesador medida en cada nodo.")]
        state = synthesis.initial([*course,*docs],{k:dict(title=k,kind="unknown",date="") for k in ("Curso","Manual")})
        state["spine"] = ["Curso"]
        where = {i:u["title"][:5] for u in synthesis.synthesize(state)[0] for i in u["chunks"]}
        self.assertEqual((where["d1"],where["d2"],where["d3"]),("Deplo","Deplo","Autoe"))


if __name__=="__main__":
    unittest.main()
