from pathlib import Path
import sys
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"tools"))
import announce


class Announce(unittest.TestCase):
    def test_groups_and_escapes(self):
        text = announce.message(dict(version="1.2.0",notes={"es":["Corregido: la tabla <b> se ve","Nuevo: modo examen","Aviso: esto va tal cual"]}))
        self.assertIn("• La tabla &lt;b&gt; se ve",text)
        self.assertIn("• Aviso: esto va tal cual",text)
        self.assertLess(text.index("Novedades"),text.index("Arreglos"))
        self.assertLess(text.index("Arreglos"),text.index("Qué cambia"))
        self.assertNotIn("Mejoras",text)

    def test_long_notes_stay_whole(self):
        text = announce.message(dict(version="1.2.0",notes={"es":["x"*900]*9}))
        self.assertLessEqual(len(text),4096)
        self.assertIn("más en GitHub",text)
        self.assertEqual(text.count("x"*900),4)

    def test_buttons(self):
        row = announce.buttons("a/b","1.2.0","v1.1.0")["inline_keyboard"][0]
        self.assertEqual(row[1]["url"],"https://github.com/a/b/compare/v1.1.0...v1.2.0")
        self.assertEqual(len(announce.buttons("a/b","1.0.0","")["inline_keyboard"][0]),1)


if __name__=="__main__":
    unittest.main()
