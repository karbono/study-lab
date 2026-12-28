"""Word, PowerPoint, OpenDocument and Anki files, written here as their programs do."""
import json
import sqlite3
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import engine
import office
import survey

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" xmlns:mc="http://schemas.openxmlformats.org/markup-compatibility/2006"'
STYLES = f'''<w:styles {W}><w:style w:styleId="Ttulo1"><w:name w:val="heading 1"/></w:style>
<w:style w:styleId="Mio"><w:name w:val="Mi título"/><w:basedOn w:val="Ttulo1"/></w:style>
<w:style w:styleId="Cod"><w:name w:val="Bloque"/><w:rPr><w:rFonts w:ascii="Consolas"/></w:rPr></w:style></w:styles>'''


def par(text,style="",props="",run=""):
    return f'<w:p><w:pPr>{f"""<w:pStyle w:val="{style}"/>""" if style else ""}{props}</w:pPr><w:r>{run}<w:t>{text}</w:t></w:r></w:p>'


DOC = f'''<?xml version="1.0"?><w:document {W}><w:body>{par("Permisos","Ttulo1")}{par("Cada fichero tiene dueño, grupo y permisos para leer, escribir y ejecutar.")}
{par("Leer","",'<w:numPr><w:ilvl w:val="0"/></w:numPr>')}{par("Escribir","",'<w:numPr><w:ilvl w:val="0"/></w:numPr>')}
{par("chmod 640 informe.txt","Cod")}{par("ls -l informe.txt","","",'<w:rPr><w:rFonts w:ascii="Courier New"/></w:rPr>')}
{par("# systemctl restart sshd")}
<w:p><w:del><w:r><w:delText>borrado</w:delText></w:r></w:del><w:r><w:t>Queda </w:t></w:r><w:r><w:t>unido.</w:t></w:r></w:p>
{par("Grupos","Mio")}<w:tbl><w:tr><w:tc>{par("Orden")}</w:tc><w:tc>{par("Uso")}</w:tc></w:tr><w:tr><w:tc>{par("id")}</w:tc><w:tc>{par("ver grupos")}</w:tc></w:tr></w:tbl>
<w:p><w:r><mc:AlternateContent><mc:Choice><w:txbxContent>{par("Nota en un cuadro")}</w:txbxContent></mc:Choice><mc:Fallback><w:pict><w:txbxContent>{par("Nota en un cuadro")}</w:txbxContent></w:pict></mc:Fallback></mc:AlternateContent></w:r></w:p>
</w:body></w:document>'''

P = 'xmlns:p="urn:p" xmlns:a="urn:a" xmlns:r="urn:r"'
RELS = '<Relationships xmlns="urn:rels">%s</Relationships>'


def shape(kind,*lines,font=""):
    ph = f'<p:nvPr><p:ph type="{kind}"/></p:nvPr>' if kind else "<p:nvPr/>"
    face = f'<a:rPr><a:latin typeface="{font}"/></a:rPr>' if font else ""
    return f'<p:sp><p:nvSpPr>{ph}</p:nvSpPr><p:txBody>{"".join(f"<a:p><a:r>{face}<a:t>{x}</a:t></a:r></a:p>" for x in lines)}</p:txBody></p:sp>'


def slide(*shapes,show=""):
    return f'<p:sld {P}{show}><p:cSld><p:spTree>{"".join(shapes)}</p:spTree></p:cSld></p:sld>'


O = 'xmlns:office="urn:o" xmlns:text="urn:t" xmlns:table="urn:tb" xmlns:style="urn:s" xmlns:draw="urn:d" xmlns:presentation="urn:pr"'


class Office(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def pack(self,name,**parts):
        path = self.root/name
        with zipfile.ZipFile(path,"w") as z:
            for k,v in parts.items():
                z.writestr(k,v)
        return path

    def docx(self,name="apuntes.docx",doc=DOC):
        return self.pack(name,**{"word/document.xml":doc,"word/styles.xml":STYLES})

    def test_word(self):
        text = office.markdown(self.docx())
        self.assertTrue(text.startswith("# Permisos\n\nCada fichero"))
        self.assertIn("- Leer\n- Escribir\n",text)
        self.assertIn("```\nchmod 640 informe.txt\nls -l informe.txt\n# systemctl restart sshd\n```",text)
        self.assertIn("Queda unido.",text)
        self.assertNotIn("borrado",text)
        self.assertIn("# Grupos",text)
        self.assertIn("Orden | Uso\nid | ver grupos",text)
        self.assertEqual(text.count("Nota en un cuadro"),1)

    def test_powerpoint(self):
        path = self.pack("redes.pptx",**{
            "ppt/presentation.xml":f'<p:presentation {P}><p:sldIdLst><p:sldId id="256" r:id="b"/><p:sldId id="257" r:id="a"/><p:sldId id="258" r:id="c"/><p:sldId id="259" r:id="gone"/></p:sldIdLst></p:presentation>',
            "ppt/_rels/presentation.xml.rels":RELS%'<Relationship Id="a" Target="slides/slide1.xml"/><Relationship Id="b" Target="/ppt/slides/slide2.xml"/><Relationship Id="c" Target="slides/slide3.xml"/><Relationship Id="w" Target="http://x" TargetMode="External"/>',
            "ppt/slides/slide1.xml":slide(shape("title","Rutas"),shape("body","Tabla de rutas"),shape("","ip route show",font="Consolas"),shape("sldNum","2")),
            "ppt/slides/_rels/slide1.xml.rels":RELS%'<Relationship Id="n" Target="../notesSlides/notesSlide1.xml"/>',
            "ppt/notesSlides/notesSlide1.xml":f'<p:notes {P}>{shape("sldNum","2")}{shape("body","La ruta por defecto sale por el router.")}</p:notes>',
            "ppt/slides/slide2.xml":slide(shape("ctrTitle","Redes"),shape("subTitle","Curso corto")),
            "ppt/slides/slide3.xml":slide(shape("title","Oculta"),show=' show="0"')})
        self.assertEqual(office.markdown(path),"# Redes\n\nCurso corto\n\n# Rutas\n\n- Tabla de rutas\n\n```\nip route show\n```\n\nLa ruta por defecto sale por el router.\n")

    def test_slides_without_a_marked_title(self):
        """As LibreOffice writes a slide made of common boxes."""
        box = lambda *lines,bullet="",font="Arial": f'<p:sp><p:nvSpPr><p:nvPr/></p:nvSpPr><p:txBody>'+"".join(f'<a:p><a:pPr>{bullet}</a:pPr><a:r><a:rPr><a:latin typeface="{font}"/></a:rPr><a:t>{x}</a:t></a:r></a:p>' for x in lines)+"</p:txBody></p:sp>"
        path = self.pack("cajas.pptx",**{
            "ppt/presentation.xml":f'<p:presentation {P}><p:sldIdLst><p:sldId id="256" r:id="a"/></p:sldIdLst></p:presentation>',
            "ppt/_rels/presentation.xml.rels":RELS%'<Relationship Id="a" Target="slides/slide1.xml"/>',
            "ppt/slides/slide1.xml":slide(box("Rutas"),box("Tabla de rutas","Router por defecto",bullet='<a:buChar char="x"/>'),box("ip route show",font="Courier New")),
            "ppt/slides/_rels/slide1.xml.rels":RELS%'<Relationship Id="n" Target="../notesSlides/notesSlide1.xml"/>',
            "ppt/notesSlides/notesSlide1.xml":f'<p:notes {P}>{box("Explicar con un dibujo.")}</p:notes>'})
        self.assertEqual(office.markdown(path),"# Rutas\n\n- Tabla de rutas\n- Router por defecto\n\n```\nip route show\n```\n\nExplicar con un dibujo.\n")

    def test_opendocument(self):
        path = self.pack("guia.odt",**{"content.xml":f'''<office:document-content {O}><office:automatic-styles><style:style style:name="P1" style:parent-style-name="Preformatted_20_Text"/></office:automatic-styles>
<office:body><office:text><text:tracked-changes><text:p>quitado</text:p></text:tracked-changes><text:h text:outline-level="1">Discos</text:h><text:p>Un <text:span>volumen</text:span> agrupa<text:s text:c="2"/>discos.</text:p>
<text:list><text:list-item><text:p>Uno</text:p></text:list-item></text:list><text:p text:style-name="P1">lsblk<text:tab/>-f</text:p></office:text></office:body></office:document-content>'''})
        self.assertEqual(office.markdown(path),"# Discos\n\nUn volumen agrupa  discos.\n\n- Uno\n\n```\nlsblk\t-f\n```\n")
        path = self.pack("charla.odp",**{"content.xml":f'''<office:document-content {O}><office:body><office:presentation><draw:page><draw:frame presentation:class="title"><draw:text-box><text:p>LVM</text:p></draw:text-box></draw:frame>
<draw:frame><draw:text-box><text:list><text:list-item><text:p>Grupos</text:p></text:list-item></text:list></draw:text-box></draw:frame><presentation:notes><draw:frame><draw:text-box><text:p>Repetir.</text:p></draw:text-box></draw:frame></presentation:notes></draw:page></office:presentation></office:body></office:document-content>'''})
        self.assertEqual(office.markdown(path),"# LVM\n\n- Grupos\n\nRepetir.\n")

    def test_broken_and_hostile(self):
        (self.root/"no.docx").write_bytes(b"PK broken")
        self.pack("vacio.docx",x="")
        self.docx("bomba.docx",'<!DOCTYPE x [<!ENTITY a "aaaa">]>'+DOC.partition("?>")[2])
        self.docx("roto.docx",DOC[:-30])
        self.pack("oculta.docx",**{"word/document.xml":('<?xml version="1.0" encoding="utf-16"?><!DOCTYPE x [<!ENTITY a "aaaa">]>'+DOC.partition("?>")[2]).encode("utf-16")})
        self.docx("lejos.docx",'<?xml version="1.0"'+" "*5000+'encoding="no-existe"?>'+DOC.partition("?>")[2])
        self.docx("otra.docx",'<?xml version="1.0" encoding="cp037"?>'+DOC.partition("?>")[2])
        self.docx("hondo.docx",f'<w:document {W}><w:body>'+"<w:x>"*5000+"</w:x>"*5000+"</w:body></w:document>")
        for name in ("no","vacio","bomba","roto","oculta","otra","lejos","hondo"):
            with self.assertRaisesRegex(ValueError,"office",msg=name):
                office.markdown(self.root/(name+".docx"))
        course = engine.build(self.root,"es")
        self.assertEqual(set(course["skipped"].values()),{"office"})
        self.assertEqual({p["reason"] for p in survey.inventory(self.root,course["skipped"])["problems"]},{"office"})

    def test_a_small_file_does_not_grow_without_end(self):
        """Tables inside tables, boxes inside boxes and the same slide a thousand times."""
        deep = "<text:p>Fondo</text:p>"
        for _ in range(60):
            deep = f"<table:table><table:table-row><table:table-cell>{deep}</table:table-cell></table:table-row></table:table>"
        for _ in range(60):
            deep = f"<text:p><draw:frame><draw:text-box>{deep}</draw:text-box></draw:frame></text:p>"
        path = self.pack("t.odt",**{"content.xml":f"<office:document-content {O}><office:body><office:text>{deep}</office:text></office:body></office:document-content>"})
        self.assertEqual(office.markdown(path),"Fondo\n")
        deep = par("Fondo")
        for _ in range(60):
            deep = f"<w:p><w:r><w:pict><w:txbxContent>{deep}</w:txbxContent></w:pict></w:r></w:p>"
        self.assertEqual(office.markdown(self.docx("c.docx",f"<w:document {W}><w:body>{deep}</w:body></w:document>")),"Fondo\n")
        path = self.pack("mil.pptx",**{"ppt/presentation.xml":f'<p:presentation {P}><p:sldIdLst>{"<p:sldId r:id=&quot;a&quot;/>".replace("&quot;",chr(34))*1000}</p:sldIdLst></p:presentation>',
            "ppt/_rels/presentation.xml.rels":RELS%'<Relationship Id="a" Target="slides/slide1.xml"/>',"ppt/slides/slide1.xml":slide(shape("","x"*2000))})
        far = self.pack("ruta.pptx",**{"ppt/presentation.xml":f'<p:presentation {P}><p:sldIdLst/></p:presentation>',"ppt/_rels/presentation.xml.rels":RELS%f'<Relationship Id="a" Target="{"a/"*2_000_000}"/>'})
        self.assertEqual(office.markdown(far),"")
        start = time.monotonic()
        office.markdown(self.docx("saltos.docx",f"<w:document {W}><w:body><w:p><w:r>{'<w:br/>'*300_000}<w:t>Fin</w:t></w:r></w:p></w:body></w:document>"))
        self.assertLess(time.monotonic()-start,20)
        with patch.object(office,"MAX_ALL",1_000_000),self.assertRaisesRegex(ValueError,"large"):
            office.markdown(path)

    def test_hidden_slides_and_lines_that_look_like_headings(self):
        for flag in ("0","false"):
            path = self.pack("o.pptx",**{"ppt/presentation.xml":f'<p:presentation {P}><p:sldIdLst><p:sldId r:id="a"/></p:sldIdLst></p:presentation>',
                "ppt/_rels/presentation.xml.rels":RELS%'<Relationship Id="a" Target="slides/slide1.xml"/>',"ppt/slides/slide1.xml":slide(shape("","Oculta"),show=f' show="{flag}"')})
            self.assertEqual(office.markdown(path),"")
        path = self.pack("o.odp",**{"content.xml":f'''<office:document-content {O}><office:automatic-styles><style:style style:name="dp1"><style:drawing-page-properties presentation:visibility="hidden"/></style:style></office:automatic-styles>
<office:body><office:presentation><draw:page draw:style-name="dp1"><draw:frame><draw:text-box><text:p>Oculta</text:p></draw:text-box></draw:frame></draw:page><draw:page><draw:frame><draw:text-box><text:p>Ejecuta:<text:line-break/># sysctl -p</text:p></draw:text-box></draw:frame></draw:page></office:presentation></office:body></office:document-content>'''})
        self.assertEqual(office.markdown(path),"```\nEjecuta:\n# sysctl -p\n```\n")
        path = self.pack("o.odp",**{"content.xml":f'<office:document-content {O}><office:body><office:presentation><draw:page presentation:visibility="hidden"><draw:frame><draw:text-box><text:p>Oculta</text:p></draw:text-box></draw:frame></draw:page></office:presentation></office:body></office:document-content>'})
        self.assertEqual(office.markdown(path),"")
        with self.assertRaisesRegex(ValueError,"office"):
            office.markdown(self.docx("espacio.docx",DOC.replace("xmlns:mc=",f'xmlns:x{" "*500}="urn:{"x"*5000}" xmlns:mc=')))
        with patch.object(office,"MAX_MARKS",5),self.assertRaisesRegex(ValueError,"large"):
            office.markdown(path)

    def anki(self,name,rows,extra=()):
        db = self.root/"tmp.db"
        db.unlink(missing_ok=True)
        base = sqlite3.connect(db)
        base.execute("create table notes(id integer,flds text,tags text)")
        base.executemany("insert into notes values(?,?,?)",[(i,"\x1f".join(f),t) for i,(f,t) in enumerate(rows)])
        base.commit()
        base.close()
        path = self.pack(name,**{"collection.anki2":db.read_bytes(),**dict.fromkeys(extra,b"x")})
        db.unlink()
        return path

    def test_anki_between_documents(self):
        (self.root/"a.md").write_text("File permissions")
        self.anki("b.apkg",[(("Read a file","cat"),"")])
        (self.root/"c.md").write_text("File permissions")
        (self.root/"d.md").write_text("List directories")
        course = engine.build(self.root,"en")
        self.assertEqual(len(course["chunks"]),3)
        self.assertTrue(any(c["answer"]=="cat" for c in course["cards"]))

    def test_anki(self):
        rows = [(("¿Qué hace <b>chmod</b>?","Cambia permisos.<br><pre>chmod 640 x</pre>[sound:a.mp3]"),"permisos::basico otro"),
                (("El puerto de SSH es el {{c1::22::número}}.",""),""),(("Sin respuesta",""),"")]
        cards = office.deck(self.anki("linux.apkg",rows))
        self.assertEqual(cards,[("¿Qué hace chmod?","Cambia permisos.\nchmod 640 x","permisos · basico"),
                                ("El puerto de SSH es el [número].","El puerto de SSH es el 22.","")])
        course = engine.build(self.root,"es")
        self.assertEqual([(c["question"],c["answer"]) for c in course["cards"]],[c[:2] for c in cards])
        where = {c["id"]:c["text"] for c in course["chunks"]}
        self.assertTrue(all(c["question"] in where[c["source"]] for c in course["cards"]))
        self.assertEqual(office.deck(self.anki("dos.apkg",[(("{{c1::Madrid}} es la capital de {{c2::España::país}}, y {{c1::allí}} está.",""),"")])),
            [("[…] es la capital de España, y […] está.","Madrid es la capital de España, y allí está.",""),("Madrid es la capital de [país], y allí está.","Madrid es la capital de España, y allí está.","")])
        (self.root/"dos.apkg").unlink()
        self.assertEqual([c[0] for c in office._cards(["{{c1::El {{c2::kernel}} de Linux::qué}} manda",""],"")],["[qué] manda","El […] de Linux manda"])
        self.assertEqual(list(office._cards(["Sin cerrar {{c1::nada","b"],"")),[("Sin cerrar {{c1::nada","b","")])
        # A gap at the end of a long text is still in the question, and its word in the answer.
        (front,back,_), = office._cards(["palabra "*200+"{{c1::kernel}} final","x"],"")
        self.assertIn("[…] final",front)
        self.assertIn("kernel final",back)
        self.assertNotIn("kernel",front)
        self.assertLess(len(front),902)
        (front,back,_), = office._cards(["palabra "*200+"{{c1::kernel::"+"una pista muy larga "*60+"}} final","x"],"")
        self.assertIn("[una pista",front)
        self.assertIn("kernel final",back)
        self.assertIsNone(office._MONO.search("Monotype Corsiva"))
        self.assertTrue(office._MONO.search("DejaVu Sans Mono"))
        start = time.monotonic()
        for evil in ("{{c1::"*9000,"{{c1::"+"a::"*9000,"<style>"*9000,"["*20000):
            office._side(evil)
            list(office._cards([evil,"x"],""))
        self.assertLess(time.monotonic()-start,15)
        (self.root/"linux.apkg").unlink()
        self.anki("clave.apkg",[(("¿Cuál es la clave?","password: Hunter2-verdadera"),""),(("Escribe {{c en una plantilla","Dos llaves"),"")])
        self.assertEqual([c["question"] for c in engine.build(self.root,"es")["cards"]],["Escribe {{c en una plantilla"])
        (self.root/"clave.apkg").unlink()
        self.anki("nuevo.apkg",rows[:1],("collection.anki21b",))
        self.assertEqual(engine.build(self.root,"es")["skipped"],{"nuevo.apkg":"anki"})

    def test_anki_as_text_comes_back_as_it_left(self):
        (self.root/"mazo.txt").write_text('#separator:tab\n#html:true\n#notetype:Basic\n#deck:Linux\n#tags column:3\n¿Qué es &lt;PID&gt;?\t"El ""número"" de un proceso."\tProcesos\n&#35;! se llama\tShebang\t\n',encoding="utf-8")
        self.assertEqual(office.deck(self.root/"mazo.txt"),[("¿Qué es <PID>?",'El "número" de un proceso.',"Procesos"),("#! se llama","Shebang","")])
        self.assertEqual(len(engine.build(self.root,"es")["cards"]),2)

    def test_a_card_without_its_excerpt_names_no_source(self):
        self.anki("x.apkg",[(("Uno","Primera respuesta"),""),(("Dos","Segunda respuesta"),"")])
        real = engine._deck
        with patch.object(engine,"_deck",lambda path:[*real(path),("Tres","No está en ningún sitio","")]):
            with patch.object(office,"pages",lambda cards,name:[(name,"Uno\nPrimera respuesta\n\nDos\nSegunda respuesta")]):
                course = engine.build(self.root,"es")
                self.assertEqual([c["question"] for c in course["cards"]],["Uno","Dos"])
                self.assertIn("sin fragmento de origen: 1"," ".join(course["warnings"]))

    def test_anki_as_text_keeps_the_lines_of_its_code(self):
        (self.root/"mazo.txt").write_bytes('#separator:tab\r\n#html:false\r\nEjemplo en C\t"#include <stdio.h>\n\n# otra\na < b > c"\r\nPuerto\t22\r\n'.encode())
        self.assertEqual(office.deck(self.root/"mazo.txt"),[("Ejemplo en C","#include <stdio.h>\n\n# otra\na < b > c",""),("Puerto","22","")])
        (self.root/"mazo.txt").write_text("#separator:tab\nUno\t"+"x"*200_000)
        with self.assertRaisesRegex(ValueError,"office"):
            office.deck(self.root/"mazo.txt")
        (self.root/"mazo.txt").write_text("#separator:tab\nLista\tls -l\nClave\tcurl -H 'token: Real-88442211'\n")
        self.assertNotIn("88442211",json.dumps(engine.build(self.root,"es"),default=str))

    def test_cards_that_begin_alike_keep_their_own_excerpt(self):
        same = "Con esta configuración de red en el servidor principal de la oficina de Madrid, di qué hace la orden número "
        rows = [((f"{same}{n}",f"Respuesta {n}: "+"detalle "*60),"b" if n%2 else "a") for n in range(30)]
        self.anki("red.apkg",rows)
        course = engine.build(self.root,"es")
        where = {c["id"]:c["text"] for c in course["chunks"]}
        self.assertEqual(len(course["cards"]),30)
        for c in course["cards"]:
            said = where[c["source"]]+" "  # a card may be cut between two excerpts: either half is right
            self.assertTrue(c["question"]+" " in said or c["answer"].split(":")[0]+":" in said,c["question"])

    def test_a_deck_with_a_calculation_instead_of_notes(self):
        db = self.root/"v.db"
        base = sqlite3.connect(db)
        base.execute("create view notes as with recursive n(id) as (select 1 union all select id+1 from n) select id,'a' flds,'' tags from n")
        base.commit()
        base.close()
        with self.assertRaisesRegex(ValueError,"office"):
            office.deck(self.pack("v.apkg",**{"collection.anki2":db.read_bytes()}))

    def test_only_the_usual_ways_to_compress(self):
        for way in (zipfile.ZIP_BZIP2,zipfile.ZIP_LZMA):
            for name in ("a.docx","a.apkg"):
                with zipfile.ZipFile(self.root/name,"w",way) as z:
                    z.writestr("word/document.xml","<a/>")
                with self.assertRaisesRegex(ValueError,"office"):
                    (office.deck if name.endswith("apkg") else office.markdown)(self.root/name)

    def test_the_course_has_its_chapters_and_exercises(self):
        self.docx()
        course = engine.build(self.root,"es")
        self.assertEqual({c["title"] for c in course["chunks"]},{"Permisos","Grupos"})
        self.assertFalse(course["skipped"])
        self.assertIn("```\nchmod 640",next(r for _,_,rows in course["origins"] for _,r,_,_ in rows if "chmod" in r))


if __name__=="__main__":
    unittest.main()
