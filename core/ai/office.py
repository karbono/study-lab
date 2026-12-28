"""Text of Word, PowerPoint, OpenDocument and Anki files. They are ZIP files with XML, or with a small database."""
import csv
import io
import itertools
import lzma
import re
import shutil
import sqlite3
import tempfile
import time
import zipfile
import zlib
from html import unescape
from pathlib import Path
from xml.etree import ElementTree
from xml.parsers import expat

DOCUMENTS = {".docx",".odt",".pptx",".odp"}
DECKS = {".apkg"}
FILES = DOCUMENTS|DECKS
MAX_PART,MAX_ALL = 32_000_000,96_000_000  # XML with its marks, of one part and of all that is read, also when one is read again
MAX_MARKS = 2_000_000
_MONO = re.compile(r"(?i)consol|courier|mono(?!type)|menlo|monaco|source code|preformat|\bcode\b|código")
_READ = (zipfile.BadZipFile,zlib.error,lzma.LZMAError,OSError,ElementTree.ParseError,expat.ExpatError,RuntimeError,NotImplementedError,LookupError,UnicodeError,EOFError)


def _book(path):
    """The file, with its names at hand: looking for one does not go through all of them."""
    book = zipfile.ZipFile(path)
    book.names = set(book.NameToInfo)
    # The pictures and sounds of a deck are entries too, and nobody reads them.
    if len(book.infolist())>(300_000 if Path(path).suffix.lower() in DECKS else 20_000):
        book.close()
        raise ValueError("large")
    # The other ways to compress do not say how much they will take, and no program saves these files with them.
    if any(x.compress_type not in (zipfile.ZIP_STORED,zipfile.ZIP_DEFLATED) for x in book.infolist()):
        book.close()
        raise ValueError("office")
    return book


def _check(data):
    """Read it once without keeping anything. These programs never write what is refused here, and it is how a small file grows without end."""
    marks = 0
    def refuse(*_):
        raise ValueError("office")
    def start(name,attrs):
        nonlocal marks
        marks += 1+len(attrs)
        if marks>MAX_MARKS:
            raise ValueError("large")
        # The name of its space is written again in each mark.
        if any(len(v)>300 for k,v in attrs.items() if k.startswith("xmlns")):
            refuse()
    reader = expat.ParserCreate()
    reader.StartDoctypeDeclHandler,reader.StartElementHandler = refuse,start
    reader.Parse(data,True)


def _xml(book,name):
    size = book.getinfo(name).file_size
    book.spent = getattr(book,"spent",0)+size
    if size>MAX_PART or book.spent>MAX_ALL:
        raise ValueError("large")
    data = book.read(name)
    _check(data)
    return ElementTree.fromstring(data)


def _tag(x):
    return x.tag.rpartition("}")[2] if isinstance(x.tag,str) else ""


def _get(x,name,default=""):
    return next((v for k,v in x.attrib.items() if k.rpartition("}")[2]==name),default)


def _child(x,*path):
    for name in path:
        x = next((c for c in x if _tag(c)==name),None) if x is not None else None
    return x


def _near(x,*names):
    """The closest elements with those names, in order. What is inside of them is for whoever reads them, so nothing is read twice."""
    left = list(x)[::-1]
    while left:
        c = left.pop()
        if _tag(c) in names:
            yield c
        elif _tag(c)!="Fallback":  # the same again for old versions
            left.extend(list(c)[::-1])


def _page(blocks):
    """Markdown of [(kind, text)]. Lines of code that follow each other are one block."""
    out,code = [],[]
    def close():
        while code and not code[-1].strip():
            code.pop()
        if code:
            fence = "~~~" if any("```" in x for x in code) else "```"
            out.append("\n".join([fence,*code,fence]))
        code.clear()
    for kind,text in blocks:
        # In a document a line with # is an order for the administrator or a comment, never a heading.
        if kind=="code" or not isinstance(kind,int) and re.search(r"(?m)^[^\S\r\n]*(?:#{1,6} |```|~~~)",text):
            code.extend(text.split("\n"))
            continue
        if not text.strip():
            if code:
                code.append("")
            continue
        close()
        if isinstance(kind,int):
            out.append("#"*min(max(kind,1),4)+" "+" ".join(text.split()))
        elif kind=="item":
            out.append("- "+text.strip())
        else:
            out.append(text.strip())
    close()
    joined = ""
    for a,b in zip(["",*out],out):
        joined += ("" if not joined else "\n" if a.startswith("- ") and b.startswith("- ") else "\n\n")+b
    return joined+"\n" if joined else ""


def _table(rows):
    rows = [[" ".join(c.split()) for c in r] for r in rows]
    return "\n".join(" | ".join(r) for r in rows if any(r))


def _run(x):
    """The text of a paragraph of Word or PowerPoint, without what was deleted or is repeated for old versions."""
    out = []
    for c in x:
        name = _tag(c)
        if name=="t":
            out.append(c.text or "")
        elif name=="tab":
            out.append("\t")
        elif name in ("br","cr"):
            out.append("\n")
        elif name=="noBreakHyphen":
            out.append("-")
        elif name not in ("pPr","rPr","del","moveFrom","Fallback","instrText","p","txbxContent"):
            out.append(_run(c))
    return "".join(out)


def _word(book):
    styles = {}
    if "word/styles.xml" in book.names:
        for s in _xml(book,"word/styles.xml"):
            if _tag(s)=="style":
                name,level = _child(s,"name"),_child(s,"pPr","outlineLvl")
                font = _child(s,"rPr","rFonts")
                styles[_get(s,"styleId")] = (_get(name,"val") if name is not None else "",_get(level,"val") if level is not None else "",
                                             _get(font,"ascii") if font is not None else "",_get(based,"val") if (based := _child(s,"basedOn")) is not None else "")
    def style(ident):
        """(heading level, code) of a style, or what it takes from the one it is based on."""
        for _ in range(8):
            name,level,font,ident = styles.get(ident,("","","",""))
            head = re.fullmatch(r"(?i)heading (\d)",name)
            if head or name.lower()=="title" or level.isdigit() and int(level)<9:
                return int(head[1]) if head else 1 if name.lower()=="title" else int(level)+1,False
            if _MONO.search(name) or _MONO.search(font):
                return None,True
            if not ident:
                break
        return None,False
    def blocks(x):
        for c in x:
            name = _tag(c)
            if name=="p":
                props = _child(c,"pPr")
                ident,level = _child(props,"pStyle") if props is not None else None,_child(props,"outlineLvl") if props is not None else None
                head,code = style(_get(ident,"val")) if ident is not None else (None,False)
                if level is not None and _get(level,"val").isdigit() and int(_get(level,"val"))<9:
                    head = int(_get(level,"val"))+1
                text = _run(c)
                fonts = [(_child(r,"rPr","rFonts"),_run(r)) for r in _near(c,"r")]
                said = [f for f,t in fonts if t.strip()]
                code = code or bool(said) and all(f is not None and _MONO.search(_get(f,"ascii")) for f in said)
                item = props is not None and _child(props,"numPr") is not None
                yield (head if head and len(text)<200 else "code" if code else "item" if item else "text"),text
                # A text box hangs from a paragraph.
                for box in _near(c,"txbxContent"):
                    yield from blocks(box)
            elif name=="tbl":
                cells = [[list(blocks(cell)) for cell in _near(row,"tc")] for row in _near(c,"tr")]
                if len(cells)==1 and len(cells[0])==1:
                    yield from cells[0][0]  # a frame around some text
                else:
                    yield "text",_table([[" ".join(t for _,t in cell) for cell in row] for row in cells])
            elif name not in ("del","moveFrom","Fallback","sectPr"):
                yield from blocks(c)
    return _page(blocks(_child(_xml(book,"word/document.xml"),"body")))


def _related(book,part):
    """{id: part} of what a part of the file points to."""
    folder,_,name = part.rpartition("/")
    rels = f"{folder}/_rels/{name}.rels"
    if rels not in book.names:
        return {}
    out = {}
    for r in _xml(book,rels):
        target = _get(r,"Target")
        if _get(r,"TargetMode")=="External" or len(target)>500:
            continue
        where = [] if target.startswith("/") else folder.split("/")
        for step in target.strip("/").split("/"):
            if step!="..":
                where.append(step)
            elif where:
                where.pop()
        out[_get(r,"Id")] = "/".join(where)
    return out


def _slides(pages):
    """Markdown of [(title, blocks, notes)]. A slide without title goes on with the one before."""
    out,last = [],None
    for title,blocks,notes in pages:
        title = " ".join(title.split())
        full = [i for i,(_,t) in enumerate(blocks) if t.strip()]
        if not title and len(full)>1 and blocks[full[0]][0]=="text" and len(blocks[full[0]][1])<=80 and not blocks[full[0]][1].rstrip().endswith((".",":",";",",")):
            # Many slides have their title in a common box: the first short line, with more below it.
            title = " ".join(blocks[full[0]][1].split())
            blocks = blocks[full[0]+1:]
        if title and title!=last:
            out.append((1,title))
            last = title
        out += blocks
        if notes.strip():
            out.append(("text",notes))
    return _page(out)


def _powerpoint(book):
    main = "ppt/presentation.xml"
    known,order = _related(book,main),_child(_xml(book,main),"sldIdLst")
    def paragraphs(shape,plain=False):
        for p in _near(shape,"p"):
            text = _run(p)
            runs = [(_child(r,"rPr","latin"),_run(r)) for r in p if _tag(r)=="r"]
            said = [f for f,t in runs if t.strip()]
            code = bool(said) and all(f is not None and _MONO.search(_get(f,"typeface")) for f in said)
            mark = _child(p,"pPr","buChar") is not None or _child(p,"pPr","buAutoNum") is not None
            yield "code" if code else "text" if plain and not mark else "item",text
    def pages():
        slides = list(order) if order is not None else []
        if len(slides)>20000:
            raise ValueError("large")
        for x in slides:
            # A slide has two identifiers, and the one of the relation has its own namespace.
            part = known.get(next((v for k,v in x.attrib.items() if k.endswith("}id")),""))
            if part not in book.names:
                continue
            slide = _xml(book,part)
            if slide.get("show") in ("0","false"):
                continue
            title,blocks,notes = "",[],""
            for shape in _near(slide,"sp","tbl"):
                if _tag(shape)=="sp":
                    ph = _child(shape,"nvSpPr","nvPr","ph")
                    kind = _get(ph,"type") if ph is not None else ""
                    if kind in ("dt","ftr","sldNum"):
                        continue
                    if kind in ("title","ctrTitle") and not title:
                        title = " ".join(t for _,t in paragraphs(shape))
                    else:
                        blocks += paragraphs(shape,ph is None or kind=="subTitle")
                else:
                    blocks.append(("text",_table([[" ".join(t for _,t in paragraphs(cell)) for cell in row if _tag(cell)=="tc"] for row in shape if _tag(row)=="tr"])))
            for other in _related(book,part).values():
                if re.fullmatch(r"ppt/notesSlides/[^/]+\.xml",other) and other in book.names:
                    for shape in _near(_xml(book,other),"sp"):
                        ph = _child(shape,"nvSpPr","nvPr","ph")
                        if ph is None or _get(ph,"type") not in ("sldNum","sldImg","dt","hdr","ftr"):
                            notes += "\n".join(["",*(t for _,t in paragraphs(shape))])
            yield title,blocks,notes
    return _slides(pages())


def _open(book):
    page,parents,hidden = _xml(book,"content.xml"),{},set()
    for source in [page,*([_xml(book,"styles.xml")] if "styles.xml" in book.names else [])]:
        for s in source.iter():
            if _tag(s)=="style":
                font = _child(s,"text-properties")
                parents[_get(s,"name")] = _get(s,"parent-style-name"),_get(font,"font-name") if font is not None else ""
                if (look := _child(s,"drawing-page-properties")) is not None and _get(look,"visibility")=="hidden":
                    hidden.add(_get(s,"name"))
    def code(ident):
        for _ in range(8):
            if _MONO.search(ident):
                return True
            ident,font = parents.get(ident,("",""))
            if _MONO.search(font):
                return True
            if not ident:
                return False
        return False
    def said(x):
        out = [x.text or ""]
        for c in x:
            name = _tag(c)
            if name=="s":
                out.append(" "*min(int(_get(c,"c","1") or 1),200) if _get(c,"c","1").isdigit() else " ")
            elif name=="tab":
                out.append("\t")
            elif name=="line-break":
                out.append("\n")
            elif name not in ("note","annotation","tracked-changes","frame"):
                out.append(said(c))
            out.append(c.tail or "")
        return "".join(out)
    def blocks(x,item=False):
        for c in x:
            name = _tag(c)
            if name=="h":
                level = _get(c,"outline-level","1")
                yield int(level) if level.isdigit() else 1,said(c)
            elif name=="p":
                text = said(c)
                spans = [s for s in c if _tag(s)=="span" and said(s).strip()]
                mono = code(_get(c,"style-name")) or bool(spans) and not (c.text or "").strip() and not any((s.tail or "").strip() for s in c) and all(code(_get(s,"style-name")) for s in spans)
                yield "code" if mono else "item" if item else "text",text
                yield from blocks(_near(c,"frame"))
            elif name=="table":
                yield "text",_table([[" ".join(t for _,t in blocks(cell)) for cell in row if _tag(cell)=="table-cell"] for row in _near(c,"table-row")])
            elif name=="list":
                yield from blocks(c,True)
            elif name not in ("tracked-changes","notes","forms"):
                yield from blocks(c,item)
    body = _child(page,"body")
    show = _child(body,"presentation")
    if show is None:
        return _page(blocks(_child(body,"text")))
    def pages():
        for slide in show:
            if _tag(slide)!="page" or _get(slide,"visibility")=="hidden" or _get(slide,"style-name") in hidden:
                continue
            title,rest = "",[]
            for part in slide:
                if _get(part,"class")=="title" and not title:
                    title = " ".join(t for _,t in blocks(part))
                elif _tag(part)!="notes":
                    rest += blocks([part])
            notes = _child(slide,"notes")
            yield title,rest,"\n".join(t for _,t in blocks(notes)) if notes is not None else ""
    return _slides(pages())


def markdown(path):
    """The document as Markdown: its headings, lists, tables and code. ValueError says why it cannot be read."""
    ext = Path(path).suffix.lower()
    try:
        with _book(path) as book:
            return (_word if ext==".docx" else _powerpoint if ext==".pptx" else _open)(book)
    except (*_READ,TypeError,AttributeError,RecursionError) as error:
        raise ValueError("office") from error


def _gaps(text,put):
    """The text with each {{c1::word::hint}} replaced by what `put(number, word, hint)` says."""
    open_,at = [[0,"",[]]],0  # number, how it began and what it has so far. One gap may be inside another.
    for m in re.finditer(r"\{\{c(\d{1,3})::|\}\}",text):
        open_[-1][2].append(text[at:m.start()])
        at = m.end()
        if m[1]:
            open_.append([int(m[1]),m[0],[]])
        elif len(open_)>1:
            number,_,inside = open_.pop()
            word,_,hint = "".join(inside).partition("::")
            open_[-1][2].append(put(number,word,hint))
        else:
            open_[-1][2].append(m[0])
    open_[-1][2].append(text[at:])
    return "".join(began+"".join(inside) for _,began,inside in open_)


def _side(text,html=True):
    """A side of a card as text. Sound, images and what is hidden to be guessed leave no marks."""
    text = _gaps(text[:20000],lambda n,word,hint:word)
    if not html:
        return text.replace("\r","").strip()
    text = re.sub(r"(?is)<(style|script)\b.{0,4000}?</\1>|\[sound:[^\[\]]*\]","",text)
    text = re.sub(r"(?i)<br\s*/?>|</(?:p|div|li|tr|pre|h\d)>","\n",text)
    text = unescape(re.sub(r"<[^<>]*>","",text)).replace("\xa0"," ")
    return "\n".join(x.rstrip() for x in re.sub(r"\n{3,}","\n\n",text).strip().split("\n"))


def _cards(fields,tags,html=True):
    """The cards of a note: one, or one for each gap of a sentence."""
    front,back = fields[0][:20000],"\n".join(f for f in fields[1:] if f.strip())[:20000]
    pairs,gaps = [(front,back)],set()
    _gaps(front,lambda n,word,hint:gaps.add(n) or "")
    if gaps:
        # The gap is the question and the whole sentence is the answer. The other gaps are read as they are.
        pairs = [(_gaps(front,lambda k,word,hint:f"\ue000[{hint or '…'}]" if k==n else word),
                  _gaps(front,lambda k,word,hint:"\ue000"*(k==n)+word)+("\n"+back if back else "")) for n in sorted(gaps)[:20]]
    tag = tags.split()[0].replace("_"," ").replace("::"," · ") if tags.split() else ""
    for front,back in pairs:
        front,back = _side(front,html),_side(back,html)
        # A long text is cut around its gap, each side where it has it.
        cuts = [max(0,gap-450) if (gap := side.find("\ue000"))>800 else 0 for side in (front,back)]
        front,back = (("…" if cut else "")+side[cut:cut+900].replace("\ue000","") for side,cut in zip((front,back),cuts))
        if front and back:
            yield front,back,tag


def deck(path):
    """[(question, answer, tag)] of an Anki deck, or of its notes exported as text."""
    path = Path(path)
    if path.suffix.lower()==".txt":
        if path.stat().st_size>MAX_PART:
            raise ValueError("large")
        head,text = {},path.read_bytes().decode("utf-8-sig","replace")
        # Only the first lines say how to read it. Later a # may be a line of code inside a card.
        mark,at = re.compile(r"#([a-z ]+):([^\r\n]*)(?:\r?\n|$)"),0
        while m := mark.match(text,at):
            head[m[1]],at = m[2],m.end()
        text = text[at:]
        sep = {"tab":"\t","comma":",","semicolon":";","pipe":"|","colon":":","space":" "}.get(head.get("separator","").lower(),head.get("separator") or "\t")
        skip = {int(head[k])-1 for k in ("guid column","notetype column","deck column","tags column") if head.get(k,"").isdigit()}
        at = int(head["tags column"])-1 if head.get("tags column","").isdigit() else -1
        html = head.get("html","true").lower()!="false"
        try:
            cards = (c for r in csv.reader(io.StringIO(text,newline=""),delimiter=sep[:1]) for c in _cards([f for i,f in enumerate(r) if i not in skip] or [""],r[at] if 0<=at<len(r) else "",html))
            return list(itertools.islice(cards,20000))
        except (csv.Error,TypeError) as error:
            raise ValueError("office") from error
    try:
        with _book(path) as book:
            # The newest format is compressed in a way Python cannot open, and leaves a single card that says so.
            if "collection.anki21b" in book.names:
                raise ValueError("anki")
            name = "collection.anki21" if "collection.anki21" in book.names else "collection.anki2"
            if book.getinfo(name).file_size>400_000_000:
                raise ValueError("large")
            with tempfile.TemporaryDirectory() as folder:
                with book.open(name) as packed,open(Path(folder,"deck.db"),"wb") as out:
                    shutil.copyfileobj(packed,out)
                base = sqlite3.connect(f"file:{folder}/deck.db?mode=ro&immutable=1",uri=True)
                try:
                    # A real table: a view could be a calculation without end.
                    if base.execute("select type from sqlite_master where name='notes'").fetchone()!=("table",):
                        raise ValueError("office")
                    limit = time.monotonic()+60
                    base.set_progress_handler(lambda:time.monotonic()>limit,100_000)
                    rows = base.execute("select substr(flds,1,20000),substr(tags,1,500) from notes order by id limit 20000")
                    return list(itertools.islice((c for flds,tags in rows for c in _cards(str(flds).split("\x1f"),str(tags))),20000))
                finally:
                    base.close()
    except (*_READ,sqlite3.Error) as error:
        raise ValueError("office") from error


def is_deck(path):
    """Whether a file has cards. Anki says how to read its text in the first line."""
    path = Path(path)
    if path.suffix.lower()!=".txt":
        return path.suffix.lower() in DECKS
    with path.open("rb") as f:
        return f.read(14).removeprefix(b"\xef\xbb\xbf").startswith(b"#separator:")


def pages(cards,name):
    """[(title, text)] of a deck, a page for each tag, so that its cards can also be read and searched."""
    groups = {}
    for front,back,tag in cards:
        groups.setdefault(tag or name,[]).append(front+"\n"+back)
    return [(tag[:160],"\n\n".join(rows)) for tag,rows in groups.items()]
