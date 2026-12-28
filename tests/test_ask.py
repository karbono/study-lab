"""Questions that can be corrected without help, taken from the text."""
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai")]
import ask
import engine


class Ask(unittest.TestCase):
    def one(self,text,title="Tema",es=True):
        return ask.gaps(text,title,es)

    def test_the_word_that_matters(self):
        for text,answer in {
                "Una etiqueta es un nombre fijo para un commit y no se mueve cuando confirmas.":"etiqueta",
                "Sin una línea en /etc/fstab el montaje se pierde al reiniciar.":"/etc/fstab",
                "El programa lo guarda en ~/study-lab/notas.txt cada vez que termina.":"~/study-lab/notas.txt",
                "Sin GROUP BY la agregación se aplica a todas las filas que pasaron.":"GROUP BY",
                "El servicio de SSH escucha siempre en el puerto 22 salvo que lo cambies.":"SSH",
                "Para que arranque solo tienes que usar `systemctl enable` con su nombre.":"systemctl enable"}.items():
            got = self.one(text)
            self.assertEqual([a for _,a in got],[answer],text)
            self.assertNotIn(answer,got[0][0])
            self.assertEqual(got[0][0].count("____"),1)

    def test_what_cannot_be_asked_alone(self):
        for text in ("Esto es una regla que se aplica en /etc/fstab al arrancar el equipo.","Como ves en la figura 3, el fichero /etc/fstab manda en todo esto.",
                     "¿Dónde guarda Linux los montajes, en /etc/fstab o en otro sitio?","El tamaño del disco de la máquina de prácticas es de 20 GB en total.",
                     "SSH pide la clave y SSH la compara con la que tiene guardada.","Corto en /etc/fstab.","Mira https://example.com/etc para saber más de /etc/fstab.",
                     "```\nUn bloque es código con /etc/fstab dentro y no se pregunta.\n```"):
            self.assertEqual(self.one(text),[],text)
        self.assertEqual(self.one("Una etiqueta es un nombre fijo para un commit y no se mueve cuando confirmas.","Etiquetas"),[],"the title says it")
        self.assertEqual(self.one("El servicio seguro de acceso remoto escucha en el puerto 22 de cada equipo.","Puerto 22"),[],"nor a short number")

    def test_a_course_asks_short_things_and_summaries_only_when_there_is_nothing_else(self):
        with tempfile.TemporaryDirectory() as folder:
            Path(folder,"a.md").write_text("# Discos\n\nSin una línea en /etc/fstab el montaje se pierde al reiniciar.\n\n## Errores típicos\n\nUn volumen lógico es una parte de un grupo que se puede ampliar después.\n",encoding="utf-8")
            Path(folder,"b.md").write_text("# Camino\n\nCaminamos despacio por la orilla mientras hablábamos de las cosas de siempre y del verano.\n",encoding="utf-8")
            cards = engine.build(folder,"es")["cards"]
            text = {c["id"]:c["text"] for c in engine.build(folder,"es")["chunks"]}
        short = [c for c in cards if "Completa:" in c["question"]]
        self.assertEqual({c["answer"] for c in short},{"/etc/fstab","volumen lógico"})
        self.assertTrue(all(c["question"].startswith("Discos · ") and c["answer"] in text[c["source"]] for c in short))
        self.assertEqual([c["question"] for c in cards if c not in short],["Resume el punto clave de Camino"])

    def test_the_gap_is_a_name_and_not_half_a_sentence(self):
        for text in ("The day there is a tie, the result will not depend on chance at all.","El sitio que es un empate no depende de la suerte en ningún caso conocido."):
            self.assertEqual(ask.gaps(text,"Orden",text[0]=="E"),[])

    def test_english_names_that_end_like_a_spanish_verb(self):
        found = ask.gaps("A container is a process that runs apart from the rest of the machine it lives on.","What runs",False)
        self.assertEqual([x[1] for x in found],["container"])

    def test_long_material_does_not_slow_it(self):
        import time
        start = time.monotonic()
        for evil in ("`"*20000,"A"*20000+".","A b "*6000+"es una x.","/a"*10000,"**"*9000):
            ask.gaps(evil,"x",True)
        self.assertLess(time.monotonic()-start,5)


if __name__=="__main__":
    unittest.main()
