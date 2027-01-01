"""Catalogue of a whole library of courses and books, and the syllabus of one subject out of it. No model is used.

python3 core/importer/corpus.py scan LIBRARY... --out catalog.json
python3 core/importer/corpus.py topic catalog.json "ansible" --out DIR [--lang es|en] [--spine NAME]
python3 core/importer/corpus.py gather DIR/topic.json NEW_FOLDER
python3 core/importer/corpus.py mirror LIBRARY... DEST
python3 core/importer/corpus.py mirror LIBRARY... - > texts.tar

scan reads transcripts and EPUB books; it keeps what it already read while a file does not change.
topic picks the sources of a subject and lines their chapters up behind the most complete course.
gather copies the text of those sources to a folder ready for "Create course": the guide sets the chapters and the
rest completes them, with whatever it says beyond left hidden. The library is only read.
mirror writes a text-only copy for a small disk: transcripts, course outlines and EPUBs without images, fonts or
audio. It keeps the folders, skips what has not changed, and never writes inside a library. With DEST as -, it
writes a tar on standard output so it can be piped over ssh. mirror needs only the Python standard library."""
import argparse
from collections import Counter
import io
import json
import math
import os
from pathlib import Path
import posixpath
import re
import shutil
import sys
import tarfile
import hashlib
import tempfile
import urllib.parse
import zipfile
import zlib

_CORE = Path(__file__).resolve().parents[1]
for _path in (_CORE, _CORE/"ai", _CORE/"importer"):
    if str(_path) not in sys.path:
        sys.path.append(str(_path))

# Loaded on the first catalogue command. mirror stays on the standard library so a copy of this file can run alone.
engine = quality = synthesis = transcripts = None

CAPTIONS = {".srt", ".vtt"}
TERMS = 80              # words kept per chapter: enough to tell what it deals with
ALIKE = 0.22            # two chapters about the same
MOST_COURSES, MOST_BOOKS = 5, 5
MANIFEST = ".corpus-mirror.json"
# What a rewritten book may still hold as text. Pictures are the rest of a fat EPUB.
MAX_TEXT = 16_000_000
_TRANSCRIPT = re.compile(r"(?i)(?:^|[ _.-])transcript(?:ion|o)?\.txt$|[ _.-]transcripci[oó]n\.txt$")
_DROP_EXT = {
    ".png", ".jpg", ".jpeg", ".gif", ".webp", ".svg", ".bmp", ".tif", ".tiff", ".ico", ".avif",
    ".woff", ".woff2", ".ttf", ".otf", ".eot",
    ".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".flac", ".mp4", ".m4v", ".webm", ".avi", ".mov", ".smil",
}
_DROP_MIME = {
    "application/font-sfnt", "application/font-woff", "application/font-woff2",
    "application/vnd.ms-opentype", "application/vnd.ms-fontobject",
    "application/x-font-ttf", "application/x-font-otf", "application/x-font-woff",
}
_MEDIA_TAG = re.compile(r"(?is)<(img|image|audio|video|source|track|object|embed|svg)\b[^>]*?(?:/>|>.*?</\1>|>)")
_FONT_FACE = re.compile(r"(?is)@font-face\s*\{[^{}]*\}")
_MEDIA_URL = re.compile(
    r"""(?is)url\(\s*['"]?[^)'"]+\.(?:png|jpe?g|gif|webp|svg|avif|ico|woff2?|ttf|otf|eot|mp3|m4a|aac|ogg|opus|wav|flac|mp4|m4v|webm)(?:[?#][^)'"]*)?['"]?\s*\)""")


def _need():
    """The catalogue uses the app. The text mirror does not."""
    global engine, quality, synthesis, transcripts
    if engine is not None:
        return
    import engine as engine_mod
    import quality as quality_mod
    import synthesis as synthesis_mod
    import transcripts as transcripts_mod
    engine, quality, synthesis, transcripts = engine_mod, quality_mod, synthesis_mod, transcripts_mod


def _spoken(path):
    _need()
    return path.suffix.lower() in CAPTIONS or path.suffix.lower() == ".txt" and transcripts.named(path.stem)


def _files(root):
    for path in sorted(root.rglob("*")):
        if not path.is_symlink() and path.is_file() and not any(p.startswith(".") for p in path.relative_to(root).parts):
            yield path


def find(root):
    """(courses, books): the folders that are a course and the EPUB files outside them."""
    outlined = {p.parent for p in root.rglob("course_structure.json") if not p.is_symlink()}
    loose = [p for p in _files(root) if not any(c in p.parents for c in outlined)]
    # Courses without an outline: the folder above the numbered lessons that hold the transcripts.
    lessons, flat = set(), Counter()
    for path in loose:
        if _spoken(path):
            home = path.parent
            while home != root and re.match(r"\d{1,3}\s*[-–_.)]", home.name):
                home = home.parent
            if home != path.parent:
                lessons.add(home)
            elif home != root:
                flat[home] += 1
    # One stray transcript does not make a course, and neither does a folder that holds other courses.
    guessed = lessons | {home for home, n in flat.items() if n > 1}
    # A folder with lessons of its own takes in what hangs from it. One that only has loose files gives way.
    courses = outlined | {c for c in guessed
                          if not any(c in other.parents for other in (outlined if c in lessons else outlined | guessed))}
    courses = {c for c in courses if not any(other in c.parents for other in courses)}
    books = [p for p in loose if p.suffix.lower() == ".epub" and not any(c in p.parents for c in courses)]
    return sorted(courses), books


def _chapter(name, parts, text, **extra):
    bag = Counter(w for w in synthesis._terms(text) if not w.isdigit() and len(w) > 2)
    return dict(name=name[:200], parts=[p[:160] for p in parts][:60], words=len(text.split()),
                terms=dict(bag.most_common(TERMS)), **extra)


def course(folder):
    _need()
    outline = None
    try:
        outline = json.loads((folder/"course_structure.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        pass
    said = {}
    for path in _files(folder):
        if _spoken(path):
            lesson = path.relative_to(folder).parts[0] if path.parent != folder else ""
            said.setdefault(lesson, []).append(path)
    chapters, sample, minutes = [], "", 0
    ranks = transcripts.ranks(said, outline)
    told = transcripts.chapters(said)
    for lesson in sorted(said, key=lambda x: (ranks[x], x)):
        parts, texts, labs = [], [], []
        for path in sorted(said[lesson], key=lambda p: [(int(x) if x.isdecimal() else 0, x) for x in re.split(r"(\d+)", p.as_posix())]):
            if path.stat().st_size > engine.MAX_FILE:
                continue
            title = re.sub(r"^\d{1,3}(?!\.\d)\s*[-–_.)]+\s*", "", transcripts.title(path.stem))
            body = path.read_text(encoding="utf-8-sig", errors="replace")
            rows = transcripts.cues(body, True) if path.suffix.lower() == ".txt" else []
            if path.suffix.lower() == ".txt":
                text = " ".join(w for _, w in rows) if rows else body
            else:
                text = " ".join(m[4] for m in engine.CUE.finditer(body))
            parts.append(title)
            texts.append(text)
            if (re.search(r"(?i)\b(lab|exercise|challenge|laboratorio|ejercicio)\b", title)
                    and not re.search(r"(?i)solu|\blab (setup|environment)|entorno", title)):
                labs.append(title)
        text = " ".join(texts)
        sample = sample or text[:5000]
        minutes += len(text)/900
        name = told[lesson][1] if lesson in told else re.sub(r"^\d{1,3}\s*[-–_.)]+\s*", "", lesson)
        chapters.append(_chapter(name or folder.name, parts, text, labs=labs))
    silent = not chapters
    if silent and isinstance(outline, dict):
        # Without transcripts the outline still says what the course covers.
        for name, part in outline.items():
            videos = [str(v.get("title", "")) for v in part.get("Videos", ())] if isinstance(part, dict) else []
            chapters.append(_chapter(name, videos, name+" "+" ".join(videos), labs=[]))
    return dict(kind="course", title=folder.name, silent=silent, minutes=round(minutes), chapters=chapters,
                lang=quality.language(sample or " ".join(c["name"] for c in chapters)))


def book(path):
    _need()
    chapters, sample = {}, ""
    for title, text, _, url in engine._records(path, False, None):
        if url:
            continue
        name, _, section = title.partition(" › ")
        parts, texts = chapters.setdefault(name, ([], []))
        if section:
            parts.append(section)
        texts.append(text)
        sample = sample if len(sample) > 5000 else sample+text[:2000]
    return dict(kind="book", title=path.stem.split(" (Spanish Edition)")[0], silent=False, minutes=0,
                chapters=[_chapter(name, parts, " ".join(texts), labs=[]) for name, (parts, texts) in chapters.items()],
                lang=quality.language(sample))


def _stamp(path):
    files = [path] if path.is_file() else [p for p in _files(path) if _spoken(p) or p.name == "course_structure.json"]
    return [len(files), sum(p.stat().st_size for p in files), max((int(p.stat().st_mtime) for p in files), default=0)]


def scan(roots, known=(), say=print):
    _need()
    old = {item["path"]: item for item in known}
    items, failed = [], []
    for root in roots:
        courses, books = find(Path(root).resolve())
        say(f"{root}: {len(courses)} cursos, {len(books)} libros")
        for n, (path, read) in enumerate([(p, course) for p in courses]+[(p, book) for p in books], 1):
            try:
                stamp = _stamp(path)
                item = old.get(str(path))
                if not item or item["stamp"] != stamp:
                    item = dict(read(path), path=str(path), stamp=stamp)
                if item["chapters"]:
                    items.append(item)
                else:
                    failed.append([str(path), "sin texto"])
            except Exception as problem:  # one broken book must not stop a library
                failed.append([str(path), f"{type(problem).__name__}: {problem}"[:200]])
            if n % 50 == 0:
                say(f"  {n}/{len(courses)+len(books)}")
    return dict(items=items, failed=failed, roots=[str(Path(root).resolve()) for root in roots])


def _outside(target, roots):
    """The library is only read: nothing is ever written into it."""
    target = Path(target).resolve()
    for root in map(Path, roots):
        if target == root or root in target.parents:
            raise ValueError("El destino no puede estar dentro del material")
    return target


def _words(query):
    return set(synthesis._terms(query))


def _about(chapter, words):
    """The chapter names the subject, or keeps coming back to it."""
    named = set(synthesis._terms(chapter["name"]+" "+" ".join(chapter["parts"])))
    often = sum(chapter["terms"].get(w, 0) for w in words)
    return words <= named or often >= max(5, chapter["words"]*0.004) and all(w in chapter["terms"] for w in words)


def relevance(item, words):
    titled = words <= set(synthesis._terms(item["title"]))
    hits = [c for c in item["chapters"] if _about(c, words)]
    share = len(hits)/max(1, len(item["chapters"]))
    score = 2*titled+share+min(len(hits), 10)/10
    return score if titled or share >= 0.25 or len(hits) >= 3 else 0


def _vectors(chapters):
    seen = Counter(w for c in chapters for w in c["terms"])
    out = []
    for c in chapters:
        row = {w: (1+math.log(n))*math.log(1+len(chapters)/(1+seen[w])) for w, n in c["terms"].items()}
        size = math.sqrt(sum(v*v for v in row.values())) or 1
        out.append({w: v/size for w, v in row.items()})
    return out


def topic(catalog, query, lang=None, spine=None):
    _need()
    words = _words(query)
    if not words:
        raise ValueError("Escribe un tema")
    scored = sorted(((relevance(i, words), i) for i in catalog["items"] if not lang or i["lang"] in (lang, "?")),
                    key=lambda row: (-row[0], row[1]["title"]))
    picked = [(s, i) for s, i in scored if s]
    heard = [(s, i) for s, i in picked if i["kind"] == "course" and not i["silent"]]
    if spine:
        named = [(s, i) for s, i in picked if spine.lower() in i["title"].lower()]
        if not named:
            raise ValueError("No encuentro ese curso o libro entre los del tema")
        base = named[0][1]
    else:
        # The course that covers most of the subject leads. Without courses, the book that does.
        pool = heard or [row for row in picked if not row[1]["silent"]] or picked
        base = max(pool, key=lambda row: row[0]*math.log(2+sum(c["words"] for c in row[1]["chapters"])))[1] if pool else None
    if not base:
        return dict(query=query, sources=[], syllabus=[], beyond=[], others=0, roots=catalog.get("roots", []))
    courses = [i for _, i in heard if i is not base][:MOST_COURSES-1]
    books = [i for _, i in picked if i["kind"] == "book" and i is not base][:MOST_BOOKS]
    chosen = [base, *courses, *books]
    rows = [(i, c) for i in chosen for c in i["chapters"]]
    vectors = _vectors([c for _, c in rows])
    head = len(base["chapters"])
    syllabus = [dict(title=c["name"], videos=c["parts"], labs=c["labs"], words=c["words"], support=[]) for c in base["chapters"]]
    beyond = []
    for n in range(head, len(rows)):
        item, chapter = rows[n]
        # Every course opens with an introduction, which completes nothing.
        if transcripts.passing(chapter["name"], 10_000) and chapter["words"] < 1500:
            continue
        score, at = max(((sum(v*vectors[k].get(w, 0) for w, v in vectors[n].items()), k) for k in range(head)
                         if not transcripts.passing(base["chapters"][k]["name"], 10_000)), default=(0, 0))
        row = dict(source=item["title"], title=chapter["name"], lang=item["lang"], words=chapter["words"])
        if score >= ALIKE:
            syllabus[at]["support"].append(dict(row, score=round(score, 2)))
        elif _about(chapter, words) and chapter["words"] > 500:
            beyond.append(row)
    for unit in syllabus:
        unit["support"] = sorted(unit["support"], key=lambda r: -r["score"])[:4]
    return dict(query=query, sources=[dict(title=i["title"], kind=i["kind"], lang=i["lang"], path=i["path"],
                                           minutes=i["minutes"], chapters=len(i["chapters"]), spine=i is base) for i in chosen],
                syllabus=syllabus, beyond=beyond[:80], others=len(picked)-len(chosen), roots=catalog.get("roots", []),
                silent=[i["title"] for _, i in picked if i["silent"]][:30])


def _line(text):
    return " ".join(str(text).split()).replace("|", "/").replace("<", "‹").replace("[", "(").replace("]", ")")


def report(found):
    out = [f"# Temario: {_line(found['query'])}", "", "## Material elegido", ""]
    for s in found["sources"]:
        kind = "Curso" if s["kind"] == "course" else "Libro"
        length = f"{s['minutes']//60} h {s['minutes']%60} min" if s["minutes"] else f"{s['chapters']} capítulos"
        out.append(f"- {kind}{' **guía**' if s['spine'] else ''}: {_line(s['title'])} ({s['lang'] or 'otro idioma'}, {length})")
    if found["others"]:
        out.append(f"- Hay {found['others']} fuentes más que tocan el tema.")
    if len({s["lang"] for s in found["sources"]}) > 1:
        out += ["", "Hay fuentes en idiomas distintos: sin IA solo se cruzan por nombres técnicos y el apoyo saldrá incompleto."]
    out += ["", "## Temario", ""]
    for n, unit in enumerate(found["syllabus"], 1):
        out.append(f"### {n}. {_line(unit['title'])}")
        if unit["videos"]:
            out.append("- Contenido: "+"; ".join(_line(v) for v in unit["videos"][:20]))
        if unit["labs"]:
            out.append("- Prácticas: "+"; ".join(_line(v) for v in unit["labs"]))
        for row in unit["support"]:
            out.append(f"- Completa: {_line(row['title'])} ({_line(row['source'])[:60]})")
        out.append("")
    if found["beyond"]:
        out += ["## Ampliación que la guía no cubre", ""]
        out += [f"- {_line(r['title'])} ({_line(r['source'])[:60]})" for r in found["beyond"]]
    if found.get("silent"):
        out += ["", "## Cursos del tema sin transcripción", ""]+[f"- {_line(t)}" for t in found["silent"]]
    return "\n".join(out).rstrip()+"\n"


def gather(found, target):
    """Copies the text of the chosen sources. Videos stay where they are."""
    target = _outside(target, [*found.get("roots", []), *(s["path"] for s in found["sources"])])
    if target.exists() and any(target.iterdir()):
        raise ValueError("La carpeta de destino tiene que estar vacía")
    copied, taken = 0, set()
    # The guide comes first, so its chapters lead the course. Letters: numbers would read as lessons.
    for n, source in enumerate(sorted(found["sources"], key=lambda s: not s["spine"])):
        path = Path(source["path"])
        name = f"{chr(65+n)} - {(path.stem if source['kind'] == 'book' else path.name)[:150]}"
        if source["kind"] == "book":
            (target/name).mkdir(parents=True, exist_ok=True)
            shutil.copy2(path, target/name/path.name)
            copied += 1
            continue
        for file in _files(path):
            if _spoken(file) or source["spine"] and file.name == "course_structure.json":
                relative = file.relative_to(path)
                if not source["spine"]:
                    # Without lesson numbers a second course completes the guide, as a book does, instead of repeating it.
                    relative = Path(*[re.sub(r"^\d{1,3}\s*[-–_.)]+\s*", "", part) for part in relative.parts[:-1]], relative.name)
                place = target/name/relative
                n = 2
                # "03 - Lab" and "07 - Lab" lose their numbers: neither may overwrite the other.
                while place in taken or place.exists():
                    place = target/name/relative.parent/f"({n}) {relative.name}"
                    n += 1
                taken.add(place)
                place.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(file, place)
                copied += 1
    return copied


def mirror_kind(path):
    """copy, epub, or empty when the file is not part of a text mirror.

    Subtitles stay in the library. This copy is only the text a small disk keeps.
    """
    name = path.name
    if name == "course_structure.json" or _TRANSCRIPT.search(name):
        return "copy"
    if path.suffix.lower() == ".epub":
        return "epub"
    return ""


def library_signature(root):
    """A cheap mark of the text the catalogue reads. It changes when one of those files does."""
    count = total = newest = 0
    for path in _files(Path(root)):
        if not mirror_kind(path) and path.suffix.lower() not in CAPTIONS:
            continue
        stat = path.stat()
        count += 1
        total += stat.st_size
        newest = max(newest, int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1e9))))
    return [count, total, newest]


def _drop_media(media):
    media = (media or "").lower().split(";", 1)[0].strip()
    return media.startswith(("image/", "audio/", "video/", "font/")) or media in _DROP_MIME


def _zip_name(name):
    name = urllib.parse.unquote(str(name).replace("\\", "/").split("#", 1)[0])
    if not name or name.startswith("/") or any(part in ("", ".", "..") for part in name.split("/")):
        return ""
    return name


def _entry(name):
    """The name of a zip entry, as it is: «#» and «%» are ordinary letters there."""
    name = str(name).replace("\\", "/")
    if not name or name.startswith("/") or any(part in ("", ".", "..") for part in name.split("/")):
        return ""
    return name


def _joined(base, href):
    """Where a link of the package leads inside the book. Empty for a remote or unusable one."""
    href = urllib.parse.unquote(str(href).replace("\\", "/").split("#", 1)[0])
    if not href or href.startswith("/") or "://" in href:
        return ""
    path = posixpath.normpath(posixpath.join(base, href))
    return "" if path == ".." or path.startswith("../") or path == "." else path


def _encrypted_text(book, info):
    """Whether something other than fonts or media is encrypted. Books that only hide fonts stay."""
    if info.file_size > 1_000_000:
        return True
    import xml.etree.ElementTree as etree
    try:
        root = etree.fromstring(_zip_text(book, info))
    except etree.ParseError:
        return True
    blocks = [node for node in root.iter() if _local(node.tag) == "EncryptedData"]
    for block in blocks:
        uris = [node.get("URI", "") for node in block.iter() if _local(node.tag) == "CipherReference"]
        if not uris or any(Path(uri).suffix.lower() not in _DROP_EXT for uri in uris):
            return True
    return not blocks


def _decoded(raw):
    found = re.match(rb"""\s*<\?xml[^>]*encoding=['"]([A-Za-z0-9._-]+)['"]""", raw)
    if found and found.group(1).lower() not in (b"utf-8", b"utf8"):
        try:
            text = raw.decode(found.group(1).decode(), errors="replace")
        except LookupError:
            return raw.decode("utf-8-sig", errors="replace")
        return text.replace(found.group(1).decode(), "utf-8", 1)
    return raw.decode("utf-8-sig", errors="replace")


def _plain_media(text, css=False):
    if css:
        text = _FONT_FACE.sub("", text)
        return _MEDIA_URL.sub("none", text)
    return _MEDIA_TAG.sub("", text)


def _local(tag):
    return tag.rsplit("}", 1)[-1]


def _zip_text(book, info):
    """The bytes of one entry. A broken or encrypted entry is an unreadable book, not a failed mirror."""
    try:
        return book.read(info)
    except (zipfile.BadZipFile, zlib.error, EOFError, OSError, RuntimeError, NotImplementedError, KeyError) as error:
        raise ValueError("epub") from error


def slim_epub(src, dest):
    """Write the book again without images, fonts or audio. Raises ValueError with a short reason."""
    try:
        book = zipfile.ZipFile(src)
    except (zipfile.BadZipFile, OSError) as error:
        raise ValueError("epub") from error
    with book:
        names = {}
        for info in book.infolist():
            if info.is_dir():
                continue
            safe = _entry(info.filename)
            if safe:
                names[safe] = info
        if any(name.endswith("encryption.xml") and _encrypted_text(book, info) for name, info in names.items()):
            raise ValueError("protegido")
        opf_name = ""
        container = names.get("META-INF/container.xml")
        if container and container.file_size < 100_000:
            raw = _zip_text(book, container).decode("utf-8-sig", errors="replace")
            found = re.search(r"""full-path=['"]([^'"]+)['"]""", raw, re.I)
            if found:
                opf_name = _entry(found.group(1))
        if opf_name not in names:
            opf_name = next((name for name in names if name.lower().endswith(".opf")), "")
        dropped = set()
        opf_xml = None
        if opf_name:
            info = names[opf_name]
            if info.file_size > 2_000_000:
                raise ValueError("grande")
            import xml.etree.ElementTree as etree
            try:
                opf_xml = etree.fromstring(_zip_text(book, info))
            except etree.ParseError as error:
                raise ValueError("epub") from error
            base = posixpath.dirname(opf_name)
            gone = set()
            for parent in list(opf_xml.iter()):
                for item in list(parent):
                    if _local(item.tag) != "item":
                        continue
                    href = _joined(base, item.get("href", ""))
                    if not href:
                        continue
                    if href in dropped or _drop_media(item.get("media-type", "")) or Path(href).suffix.lower() in _DROP_EXT:
                        dropped.add(href)
                        if item.get("id"):
                            gone.add(item.get("id"))
                        parent.remove(item)
            for parent in list(opf_xml.iter()):
                for ref in list(parent):
                    if _local(ref.tag) in ("itemref", "reference") and (
                            ref.get("idref") in gone or (ref.get("href") and _joined(base, ref.get("href")) in dropped)):
                        parent.remove(ref)
        text_names = []
        kept = []
        text_budget = 0
        for name, info in names.items():
            if name == "mimetype":
                continue
            suffix = Path(name).suffix.lower()
            if name in dropped or suffix in _DROP_EXT:
                continue
            if info.file_size > MAX_TEXT and suffix in {".xhtml", ".html", ".htm", ".css", ".opf"}:
                raise ValueError("grande")
            if suffix in {".xhtml", ".html", ".htm"}:
                text_names.append(name)
                text_budget += info.file_size
            kept.append((name, info))
        if not text_names or text_budget > MAX_TEXT:
            raise ValueError("sin texto" if not text_names else "grande")
        dest.parent.mkdir(parents=True, exist_ok=True)
        try:
            with tempfile.TemporaryDirectory(dir=dest.parent) as folder:
                temporary = Path(folder) / "book.epub"
                with zipfile.ZipFile(temporary, "w", compression=zipfile.ZIP_DEFLATED) as out:
                    first = zipfile.ZipInfo("mimetype")
                    first.compress_type = zipfile.ZIP_STORED
                    out.writestr(first, b"application/epub+zip")
                    written = set()
                    if opf_xml is not None and opf_name:
                        import xml.etree.ElementTree as etree
                        payload = etree.tostring(opf_xml, encoding="utf-8", xml_declaration=True)
                        out.writestr(opf_name, payload)
                        written.add(opf_name)
                    for name, info in kept:
                        if name in written:
                            continue
                        if info.file_size > MAX_TEXT:
                            continue
                        raw = _zip_text(book, info)
                        suffix = Path(name).suffix.lower()
                        if suffix in {".xhtml", ".html", ".htm", ".css"}:
                            text = _decoded(raw)
                            raw = _plain_media(text, suffix == ".css").encode("utf-8")
                        out.writestr(name, raw)
                os.replace(temporary, dest)
        except (zipfile.BadZipFile, OSError, KeyError) as error:
            raise ValueError("epub") from error


def _layout(roots):
    """[(resolved root, prefix inside the mirror)]. Several libraries sit side by side."""
    resolved = []
    for root in roots:
        root = Path(root)
        if root.is_symlink() or not root.is_dir():
            raise ValueError("Tiene que ser una carpeta")
        resolved.append(root.resolve())
    if len(resolved) == 1:
        return [(resolved[0], Path())]
    used, places = set(), []
    for root in resolved:
        base = root.name or "biblioteca"
        name, n = base, 2
        while name in used:
            name = f"{base}-{n}"
            n += 1
        used.add(name)
        places.append((root, Path(name)))
    return places


def _contained(path, roots):
    path = path.resolve()
    return any(path == root or root in path.parents for root in roots)


def _safe_dest(dest, roots):
    dest = Path(dest).resolve()
    if any(_contained(dest, [root]) or dest == root or dest in root.parents for root in roots):
        raise ValueError("El destino no puede estar dentro del material")
    return dest


def _quiet_prefixes(layout, chosen):
    """Roots that contributed no text. An empty or unmounted folder must not erase its previous copy."""
    rels = [rel for rel, _, _ in chosen]
    quiet = []
    for _root, prefix in layout:
        prefix_s = prefix.as_posix()
        if prefix_s in ("", "."):
            hit = bool(rels)
        else:
            hit = any(rel == prefix_s or rel.startswith(prefix_s + "/") for rel in rels)
        if not hit:
            quiet.append(prefix_s)
    return quiet


def _spared(rel, quiet):
    for prefix_s in quiet:
        if prefix_s in ("", "."):
            return True
        if rel == prefix_s or rel.startswith(prefix_s + "/"):
            return True
    return False


def _remember(previous, chosen, layout):
    """Stamps kept so the next run can still update a folder that came back empty this time."""
    quiet = _quiet_prefixes(layout, chosen)
    return {rel: stamp for rel, stamp in previous.items() if _rel_ok(rel) and _spared(rel, quiet)}


def _rel_ok(rel):
    rel = str(rel).replace("\\", "/")
    parts = Path(rel).parts
    return bool(rel) and not rel.startswith("/") and ".." not in parts and not any(part.startswith(".") for part in parts)


def _stamp_file(path):
    stat = path.stat()
    return [stat.st_size, int(getattr(stat, "st_mtime_ns", int(stat.st_mtime * 1e9)))]


def _digest(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _selected(roots):
    """[(relative posix path, source, kind)] in a stable order."""
    found = []
    for root, prefix in _layout(roots):
        for path in _files(root):
            kind = mirror_kind(path)
            if not kind:
                continue
            rel = (prefix / path.relative_to(root)).as_posix()
            if _rel_ok(rel):
                found.append((rel, path, kind))
    found.sort(key=lambda row: row[0])
    seen = {}
    for rel, path, kind in found:
        if rel in seen:
            raise ValueError("Dos archivos caerían en el mismo sitio")
        seen[rel] = (path, kind)
    return [(rel, path, kind) for rel, (path, kind) in seen.items()]


def _read_manifest(path):
    try:
        if not path or not path.is_file() or path.is_symlink() or path.stat().st_size > 32_000_000:
            return {}, {}
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, RecursionError):
        return {}, {}
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        return {}, {}
    hashes = data.get("sha256")
    return _read_manifest_data(files), hashes if isinstance(hashes, dict) else {}


def _linked(dest, place):
    """A folder between dest and place that is a link leads to somebody else's files."""
    return any(parent.is_symlink() for parent in place.parents if dest in parent.parents)


def _apply_member(kind, src, place):
    if place.is_symlink() or place.is_dir():
        raise ValueError("epub")
    place.parent.mkdir(parents=True, exist_ok=True)
    if kind == "epub":
        slim_epub(src, place)
        return
    with tempfile.TemporaryDirectory(dir=place.parent) as folder:
        temporary = Path(folder) / "copy"
        shutil.copy2(src, temporary)
        os.replace(temporary, place)


def mirror(roots, dest, say=print):
    """Write the text mirror under dest. Returns counts. Never writes into a library."""
    roots = [Path(root).resolve() for root in roots]
    dest = _safe_dest(dest, roots)
    if dest.exists() and not dest.is_dir():
        raise ValueError("El destino tiene que ser una carpeta")
    dest.mkdir(parents=True, exist_ok=True)
    if _contained(dest, roots):
        raise ValueError("El destino no puede estar dentro del material")
    previous, hashes = _read_manifest(dest / MANIFEST)
    copied = skipped = 0
    failed, files = [], {}
    chosen = _selected(roots)
    for rel, src, kind in chosen:
        stamp = _stamp_file(src)
        place = dest / rel
        if _linked(dest, place):
            failed.append([rel, "enlace"])
            say(f"  {rel}: enlace")
            if rel in previous:
                files[rel] = previous[rel]
            continue
        if _contained(place, roots):
            raise ValueError("El destino no puede estar dentro del material")
        # Legacy manifests have no proof of ownership. Leave existing files alone.
        ours = (rel in previous and rel in hashes and not place.is_symlink()
                and place.is_file() and _digest(place) == hashes[rel])
        if ours and previous[rel] == stamp:
            files[rel] = stamp
            skipped += 1
            continue
        if not ours and (place.is_symlink() or place.exists()):
            failed.append([rel, "ya existía"])
            say(f"  {rel}: ya existía")
            if rel in previous:
                files[rel] = previous[rel]
            continue
        try:
            _apply_member(kind, src, place)
        except ValueError as error:
            reason = str(error)
            failed.append([rel, reason if reason in {"sin texto", "epub", "grande", "protegido"} else "epub"])
            say(f"  {rel}: {failed[-1][1]}")
            if rel in previous and place.is_file():
                files[rel] = previous[rel]  # the good copy stays, and is tried again next time
            continue
        hashes[rel] = _digest(place)
        files[rel] = stamp
        copied += 1
    for rel, stamp in _remember(previous, chosen, _layout(roots)).items():
        files.setdefault(rel, stamp)
    removed = 0
    for rel in list(previous):
        if rel in files or not _rel_ok(rel):
            continue
        place = dest / rel  # not resolved: a link must be seen as a link, never followed
        if _linked(dest, place) or place.is_symlink() or not place.is_file():
            continue
        if rel not in hashes or _digest(place) != hashes[rel]:
            continue  # changed by hand since it was copied: it stays
        if not _contained(place, roots):
            place.unlink()
            removed += 1
    manifest = {"version": 1, "files": files, "remove": [],
                "sha256": {rel: hashes[rel] for rel in files if rel in hashes}}
    _write_manifest(dest / MANIFEST, manifest)
    say(f"{copied} nuevos, {skipped} iguales, {removed} quitados, {len(failed)} sin copiar")
    return {"copied": copied, "skipped": skipped, "removed": removed, "failed": failed}


def _write_manifest(path, manifest):
    if path.is_symlink():
        raise ValueError("El destino no puede estar dentro del material")
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=path.parent) as folder:
        temporary = Path(folder) / "manifest"
        temporary.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
        os.replace(temporary, path)


def mirror_tar(roots, stream, previous=None, say=print):
    """Stream a tar of the text mirror. previous is a files map; only changes are sent, plus the new manifest."""
    roots = [Path(root).resolve() for root in roots]
    for root in roots:
        if not root.is_dir() or Path(root).is_symlink():
            raise ValueError("Tiene que ser una carpeta")
    previous = previous or {}
    files, failed, members = {}, [], []
    copied = skipped = 0
    chosen = _selected(roots)
    for rel, src, kind in chosen:
        stamp = _stamp_file(src)
        if previous.get(rel) == stamp:
            files[rel] = stamp
            skipped += 1
            continue
        members.append((rel, src, kind, stamp))
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        with tarfile.open(fileobj=stream, mode="w|") as tar:
            for n, (rel, src, kind, stamp) in enumerate(members):
                place = folder / f"{n}.part"
                try:
                    if kind == "epub":
                        slim_epub(src, place)
                        payload = place
                    else:
                        payload = src
                except ValueError as error:
                    reason = str(error)
                    failed.append([rel, reason if reason in {"sin texto", "epub", "grande", "protegido"} else "epub"])
                    say(f"  {rel}: {failed[-1][1]}")
                    if rel in previous:
                        files[rel] = previous[rel]
                    continue
                info = tar.gettarinfo(payload, arcname=rel)
                info.uid = info.gid = 0
                info.uname = info.gname = ""
                with payload.open("rb") as handle:
                    tar.addfile(info, handle)
                files[rel] = stamp
                copied += 1
                place.unlink(missing_ok=True)
            for rel, stamp in _remember(previous, chosen, _layout(roots)).items():
                files.setdefault(rel, stamp)
            removed = [rel for rel in previous if rel not in files and _rel_ok(rel)]
            raw = json.dumps({"version": 1, "files": files, "remove": removed}, ensure_ascii=False).encode()
            info = tarfile.TarInfo(MANIFEST)
            info.size = len(raw)
            tar.addfile(info, io.BytesIO(raw))
    say(f"{copied} en el tar, {skipped} iguales, {len(removed)} para quitar, {len(failed)} sin copiar")
    return {"copied": copied, "skipped": skipped, "removed": len(removed), "failed": failed}


def _manifest_from(path, roots):
    if str(path) == "-":
        if sys.stdin.isatty():
            raise ValueError("Falta el manifiesto")
        raw = sys.stdin.buffer.read(32_000_001)
    else:
        path = Path(path).resolve()
        if any(path == root or root in path.parents for root in roots):
            raise ValueError("El manifiesto tiene que estar fuera del material")
        try:
            if path.is_symlink() or not path.is_file() or path.stat().st_size > 32_000_000:
                raise ValueError("El manifiesto no se puede leer")
            raw = path.read_bytes()
        except OSError as error:
            raise ValueError("El manifiesto no se puede leer") from error
    if len(raw) > 32_000_000:
        raise ValueError("El manifiesto no se puede leer")
    try:
        data = json.loads(raw.decode("utf-8"))
    except (UnicodeError, ValueError) as error:
        raise ValueError("El manifiesto no se puede leer") from error
    files = data.get("files") if isinstance(data, dict) else None
    if not isinstance(files, dict):
        raise ValueError("El manifiesto no se puede leer")
    return _read_manifest_data(files)


def _read_manifest_data(files):
    clean = {}
    for rel, stamp in files.items():
        if _rel_ok(rel) and isinstance(stamp, list) and len(stamp) == 2 and all(type(n) is int for n in stamp):
            clean[rel] = stamp
    return clean


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    todo = cli.add_subparsers(dest="do", required=True)
    one = todo.add_parser("scan")
    one.add_argument("library", type=Path, nargs="+")
    one.add_argument("--out", type=Path, required=True)
    two = todo.add_parser("topic")
    two.add_argument("catalog", type=Path)
    two.add_argument("query")
    two.add_argument("--out", type=Path, required=True)
    two.add_argument("--lang", choices=("es", "en"))
    two.add_argument("--spine", metavar="NAME", help="course or book that leads the syllabus")
    three = todo.add_parser("gather")
    three.add_argument("topic", type=Path)
    three.add_argument("folder", type=Path)
    four = todo.add_parser("mirror", help="copia de solo texto; el destino - escribe un tar por la salida estándar")
    four.add_argument("library", type=Path, nargs="+")
    four.add_argument("dest", help="carpeta de destino, o - para un tar por la salida estándar")
    four.add_argument("--since", help="manifiesto anterior, fuera de la biblioteca; con destino - solo viaja lo que cambió")
    args = cli.parse_args(argv)
    try:
        if args.do == "scan":
            out = args.out.resolve()
            for root in args.library:
                if not root.is_dir() or root.resolve() in out.parents:
                    cli.error(f"{root}: tiene que ser una carpeta, y el catálogo se guarda fuera de ella")
            known = json.loads(out.read_text(encoding="utf-8"))["items"] if out.is_file() else ()
            found = scan(args.library, known)
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_text(json.dumps(found, ensure_ascii=False), encoding="utf-8")
            print(out, f"{len(found['items'])} fuentes, {len(found['failed'])} sin leer")
        elif args.do == "topic":
            found = topic(json.loads(args.catalog.read_text(encoding="utf-8")), args.query, args.lang, args.spine)
            _outside(args.out, [*found["roots"], *(s["path"] for s in found["sources"])])
            args.out.mkdir(parents=True, exist_ok=True)
            (args.out/"topic.json").write_text(json.dumps(found, ensure_ascii=False, indent=1), encoding="utf-8")
            (args.out/"temario.md").write_text(report(found), encoding="utf-8")
            print(args.out/"temario.md", f"{len(found['sources'])} fuentes, {len(found['syllabus'])} temas")
        elif args.do == "mirror":
            roots = []
            for root in args.library:
                if root.is_symlink() or not root.is_dir():
                    cli.error(f"{root}: tiene que ser una carpeta")
                roots.append(root.resolve())
            if args.dest == "-":
                previous = _manifest_from(args.since, roots) if args.since else {}
                mirror_tar(roots, sys.stdout.buffer, previous, say=lambda *parts: print(*parts, file=sys.stderr))
            else:
                if args.since:
                    cli.error("Con una carpeta de destino el manifiesto es el de esa carpeta")
                mirror(roots, Path(args.dest))
        else:
            print(gather(json.loads(args.topic.read_text(encoding="utf-8")), args.folder), "archivos en", args.folder)
    except ValueError as problem:
        cli.error(str(problem))


if __name__ == "__main__":
    main()
