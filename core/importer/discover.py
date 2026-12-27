"""Look for free material and bring what somebody chooses. Only open catalogues that state the licence.

Searching sends the typed words and nothing else. Bringing asks the catalogue again for the licence, writes to a new
folder of the app and keeps author, licence and address with each source. Nothing is added to a course here."""
from html import escape, unescape
from pathlib import Path
import concurrent.futures
import http.client
import json
import logging
import re
import secrets
import shutil
import tempfile
import threading
import time
import zipfile
from urllib import error, parse, request

import asked
import engine
import official
import quality

SITES = {"archive":"Internet Archive","wikipedia":"Wikipedia","wikibooks":"Wikibooks","wikiversity":"Wikiversity","github":"GitHub","peertube":"PeerTube"}
HOSTS = ("archive.org","wikipedia.org","wikibooks.org","wikiversity.org","api.github.com","raw.githubusercontent.com","sepiasearch.org")
AGENT = "free-material-finder/1.0"  # says nothing about who asks
MAX_REPLY = 8_000_000
MAX_FILE = 80_000_000
MAX_TOTAL = 300_000_000
MAX_PICKS = 10
MAX_PAGES = 200
PER_CALL = 10
MARK = "study-page"
MAX_DOCS = 300
SPARE = 1_000_000_000     # disk space that is never used
ORIGIN = "course.json"
LANGS = {"es":("spa","es","spanish","español"),"en":("eng","en","english")}
_CC = re.compile(r"creativecommons\.org/(?:licenses|publicdomain)/([a-z-]+)(?:/(\d\.\d))?",re.I)
_GIT = {"cc-by-4.0":("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"),"cc-by-sa-4.0":("CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/"),
        "cc0-1.0":("CC0 1.0","https://creativecommons.org/publicdomain/zero/1.0/")}
# Official documentation comes with the licence of its project. These allow a copy that keeps the author.
_OPEN = {**_GIT,"apache-2.0":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),"mit":("MIT","https://opensource.org/license/mit"),
         "bsd-2-clause":("BSD-2-Clause","https://opensource.org/license/bsd-2-clause"),"mpl-2.0":("MPL-2.0","https://www.mozilla.org/MPL/2.0/"),
         "gpl-3.0":("GPL-3.0","https://www.gnu.org/licenses/gpl-3.0.html")}
_REF = {"archive":re.compile(r"[\w.-]{2,120}"),"wikipedia":re.compile(r"(es|en):[^#<>\[\]|{}\x00-\x1f]{1,200}"),"wikibooks":re.compile(r"(es|en):[^#<>\[\]|{}\x00-\x1f]{1,200}"),
        "wikiversity":re.compile(r"(es|en):[^#<>\[\]|{}\x00-\x1f]{1,200}"),"github":re.compile(r"[\w.-]{1,60}/[\w.-]{1,100}"),
        "peertube":re.compile(r"[0-9a-f-]{36}")}
_DOC = re.compile(r"(?i)\.(?:md|markdown|rst|txt|pdf|epub)$")
_NOISE = re.compile(r"(?i)(?:^|/)(?:\.|node_modules/|vendor/|themes?/|(?:license|licence|contributing|code[_-]of[_-]conduct|changelog|security|governance|maintainers|owners)\b)")
# Pages about the site or the project, not about the subject.
_ASIDE = re.compile(r"(?i)(?:^|/)(?:archetypes|templates?|layouts|blog|_posts|community|contribute|glossary|release-?notes|update-imported-docs)/|(?:^|/)(?:_search|sitemap)(?:[._-][a-z]{2})?\.[a-z]+$|^readme(?:[._-][a-z]{2})?\.[a-z]+$")
# In many courses each lesson is the front page of its folder. A tiny one only lists what the folder has.
_FRONT = re.compile(r"(?i)(?:^|/)(?:readme|_?index)(?:[._-][a-z]{2})?\.[a-z]+$")
_SAMPLE = re.compile(r"\{\{[<%]\s*(?:code_sample|codenew|code)\s[^}]*?file=\"([\w./-]{1,200})\"[^}]*\}\}")
_LOCALE = re.compile(r"(?:^|/)(?:content|docs|i18n|translations|locales?)/([a-z]{2}(?:[-_][A-Za-z]{2})?)/")
# Copies of paid courses are often uploaded with a free licence that is not theirs to give.
_PAID = re.compile(r"(?i)\b(?:udemy|coursera|pluralsight|lynda\.com|linkedin learning|skillshare|packt(?:pub)?|cbt ?nuggets|a cloud guru|acloudguru|masterclass|domestika|platzi|kodekloud|whizlabs|crehana)\b")
# Words that say what kind of thing it is, not what it is about.
_COMMON = re.compile(r"(?i)(?:introducci[oó]n|introduction|cursos?|courses?|tutorial(?:es|s)?|gu[ií]as?|guides?|manual(?:es|s)?|libros?|books?|apuntes|notes|b[aá]sico|basics?|avanzado|advanced|aprender|learn(?:ing)?|gratis|free|de|del|la|el|los|las|en|para|sobre|the|an?|of|to|for|and|y|con|with)")
# What the encyclopaedia adds to the name of a subject when its page is about the subject.
_GENERAL = frozenset("history historia outline anexo glossary glosario science ciencia music musica language idioma lengua cuisine gastronomia theory teoria technique tecnica programming programacion software computing informatica art arte ancient antigua modern moderna".split())
_TEACHES = re.compile(r"(?i)\b(?:learn\w*|aprend\w+|lessons?|lecci\w+|courses?|cursos?|grammar|gram[aá]tica|vocabular\w+|phrase\w*|frases|pronunci\w+|conversa\w+|dictionar\w+|diccionario|m[eé]todo|method|exercises|ejercicios|for beginners|principiantes|primer|verbs?|verbos?|speak\w*|hablar|textbook|workbook|manual|guide|gu[ií]a|tutorial)\b")
lock = threading.Lock()
job = None
_few = threading.BoundedSemaphore(3)  # Wikimedia asks for no more than three requests at once
_kept,KEEP = {},24*3600               # what it answered to a search is good for a day


class _Redirects(request.HTTPRedirectHandler):
    def redirect_request(self,req,fp,code,msg,headers,newurl):
        _allowed(newurl)
        return super().redirect_request(req,fp,code,msg,headers,newurl)


_opener = request.build_opener(_Redirects)


def _allowed(url):
    part = parse.urlsplit(url)
    host = (part.hostname or "").lower()
    if part.scheme!="https" or part.port not in (None,443) or part.username or not any(host==h or host.endswith("."+h) for h in HOSTS):
        raise ValueError("Unexpected address")


def _get(url,limit=MAX_REPLY,timeout=15,data=None,tries=2,patience=8):
    """Bytes of one public address. A reply over the limit is refused, not cut."""
    _allowed(url)
    for left in reversed(range(tries)):
        try:
            with _opener.open(request.Request(url,data=data,headers={"User-Agent":AGENT,"Accept":"*/*"}),timeout=timeout) as reply:
                raw = reply.read(limit+1)
            break
        except http.client.HTTPException as problem:
            raise OSError("Answer cut short") from problem
        except error.HTTPError as problem:
            wait = (problem.headers or {}).get("Retry-After","")
            # The site asks to slow down. Somebody looking at the page is told, instead of waiting that long.
            if problem.code not in (429,503) or not left or wait and (not wait.isdecimal() or len(wait)>5 or int(wait)>patience):
                raise
            time.sleep(min(patience,int(wait) if wait.isdecimal() else 5))
    if len(raw)>limit:
        raise ValueError("Too large")
    return raw


def _wikimedia(url,**query):
    """One search there. Asking twice for the same thing spends the few requests it allows."""
    full = url+"?"+parse.urlencode(query)
    with lock:
        when,kept = _kept.get(full,(0,None))
    if kept and time.time()-when<KEEP:
        return kept
    with _few:
        kept = json.loads(_get(full,tries=2,patience=5))
    with lock:
        if len(_kept)>300:
            _kept.clear()
        _kept[full] = time.time(),kept
    return kept


def _json(url,**query):
    return json.loads(_get(url+("?"+parse.urlencode(query,doseq=True) if query else "")))


def _line(value,limit=200):
    """One clean line from a field that may be a list, HTML or missing."""
    if isinstance(value,list):
        value = ", ".join(str(v) for v in value[:4])
    text = re.sub(r"[\x00-\x1f\x7f\xad]+"," ",unescape(re.sub(r"<[^>]*>"," ",str(value or ""))))
    return " ".join(text.split())[:limit]


_COPIED = re.compile(r"(?i)\[(?:epl|ocr|epub)\b|\bepub ?libre\b|\blectulandia\b|\bz-?lib(?:rary)?\b|\blibgen\b|\bpdfdrive\b|\bPDF Room\b")


def _paid(x,book=True):
    # A book of the last decades given up by nobody knows whom is a copy, whatever its page says.
    if _COPIED.search(_line(x.get("title"),400)+" "+_line(x.get("identifier"))) or book and "publicdomain" in _line(x.get("licenseurl")) and re.match(r"(?:19[6-9]|20)\d",_line(x.get("year"))):
        return True
    return bool(_PAID.search(" ".join(_line(x.get(k),4000) for k in ("identifier","title","name","creator","description","subject"))))


def licence(url):
    """("CC BY-SA 4.0", address) for the licences that allow this use, or None."""
    m = _CC.search(str(url or ""))
    if not m:
        return None
    kind,version = m[1].lower(),m[2] or ""
    if kind in ("zero","mark","publicdomain"):
        name = {"zero":"CC0","mark":"Public domain","publicdomain":"Public domain"}[kind]
        return (name,"https://creativecommons.org/publicdomain/"+("zero/1.0/" if kind=="zero" else "mark/1.0/"))
    if kind not in ("by","by-sa","by-nc","by-nd","by-nc-sa","by-nc-nd"):
        return None
    version = version or "4.0"
    return f"CC {kind.upper()} {version}",f"https://creativecommons.org/licenses/{kind}/{version}/"


def _lang(value):
    value = _line(value).lower()
    return next((k for k,names in LANGS.items() if value in names or value[:2]==k and len(value)<=5),"other" if value and value not in ("und","unknown") else "")


def _row(site,ref,title,url,rights,author="",kind="book",lang="",note="",year=""):
    return dict(site=site,where=SITES[site],ref=ref,title=_line(title) or ref,url=url,licence=rights[0],terms=rights[1],author=_line(author,120),kind=kind,lang=lang,
                note=_line(note,240),year=_line(year,4))


# ---- one search per catalogue ----
def _archive(words,lang):
    field = " AND ".join(f'(title:"{w}" OR subject:"{w}")' for w in words)
    spoken = " OR ".join(f"language:{n}" for n in LANGS[lang])
    out = []
    for media,also in (("texts",f" AND ({spoken})"),("movies","")):
        found = _json("https://archive.org/advancedsearch.php",q=f"{field} AND licenseurl:*creativecommons* AND mediatype:{media}{also}",
                      **{"fl[]":["identifier","title","licenseurl","creator","language","year","description","subject"],"sort[]":"downloads desc"},rows=8,output="json")
        for x in found["response"]["docs"]:
            if (rights := licence(_line(x.get("licenseurl")))) and not _paid(x,media=="texts"):
                out.append(_row("archive",x["identifier"],x.get("title"),"https://archive.org/details/"+parse.quote(x["identifier"]),rights,x.get("creator"),
                                "book" if media=="texts" else "video",_lang(x.get("language")),x.get("description"),x.get("year")))
    return out


def _alone(page,book,words):
    """Whether a page of a book about something else is about this. "Unattended cooking and teenagers" is not, nor is the lesson on guitars of a book to learn Spanish."""
    import themes
    speaks = lambda text: any(themes.field_of(w)=="languages" for w in re.findall(r"[^\W\d_]{4,}",asked.fold(text)))
    if speaks(book) and not speaks(" ".join(words)):
        return False
    if re.match(r"(?i)(?:recetas|recipes)/",page):
        return True
    leaf = re.sub(r"[^\w\s]"," ",page.split("/")[-1]).split()
    more = [w for w in leaf if len(w)>3 and not any(asked.says(w,mine) for mine in words) and asked.fold(w) not in _GENERAL and not _COMMON.fullmatch(w)]
    return len(more)<2 and not re.match(r"(?i)(?:chapter|cap[ií]tulo|unit|unidad)\s+\d",page.split("/")[-1])


def _wiki(site):
    kind = {"wikiversity":"course","wikipedia":"article"}.get(site,"book")
    def search(words,lang):
        # An encyclopaedia is asked for the pages with every word. A library, for the titles with the first one: "Pan casero" is about "pan con queso".
        # The recipes of the English cookbook are kept apart from the rest of its books.
        found = _wikimedia(f"https://{lang}.{site}.org/w/api.php",action="query",list="search",srsearch=" ".join(words) if site=="wikipedia" else "intitle:"+words[0],srlimit=50,format="json",
                           **({"srnamespace":"0|102"} if (site,lang)==("wikibooks","en") else {}))
        out,seen = [],set()
        for x in found["query"]["search"]:
            # The whole book when the book is about it. When only one page is, as a recipe of a cookbook, that page.
            if re.search(r"(?i)\b(?:puede referirse|puede hacer referencia|may (?:also )?refer to)\b",_line(x.get("snippet"))) or re.search(r"\((?:desambiguaci[oó]n|disambiguation)\)",x["title"]):
                continue  # a list of other pages
            title = x["title"].removeprefix("Cookbook:")
            book,_,page = title.partition("/") if site!="wikipedia" else (title,"","")
            whole = not page or asked.share(book,[words])>0
            if not whole and (not asked.share(page.split("/")[-1],[words]) or not quality.chapter(page,book) or site in ("wikibooks","wikiversity") and not _alone(page,book,words)):
                continue
            name = book if whole and title==x["title"] else x["title"]
            if name in seen or len(seen)==(4 if site=="wikipedia" else 12):
                continue
            seen.add(name)
            label = page.split("/")[-1]+" · "+book if not whole else book+" · Cookbook" if title!=x["title"] else name
            out.append(_row(site,f"{lang}:{name}",label,f"https://{lang}.{site}.org/wiki/"+parse.quote(name.replace(" ","_"),safe="/:(),'"),
                            ("CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/"),SITES[site],kind,lang,x.get("snippet")))
        return out
    return search


def _github(words,lang):
    found = _json("https://api.github.com/search/repositories",q=" ".join([*words,"in:name,description,topics",*("license:"+k for k in _GIT)]),sort="stars",per_page=10)
    def about(x):
        # The search also matches loose pieces of words. What counts is what the project says about itself.
        said = " ".join([x["full_name"],str(x.get("description") or ""),*x.get("topics",[])])
        return asked.share(said,[words])==1
    return [_row("github",x["full_name"],x["full_name"],"https://github.com/"+x["full_name"],_GIT[x["license"]["key"]],x["owner"]["login"],"docs","",x.get("description"),x.get("pushed_at"))
            for x in found["items"] if (x.get("license") or {}).get("key") in _GIT and not x.get("fork") and about(x)][:8]


def _peertube(words,lang):
    return _peertube_rows(_json("https://sepiasearch.org/api/v1/search/videos",search=" ".join(words),count=20,sort="-match")["data"])[:8]


def _peertube_rows(found):
    out = []
    for x in found:
        label = (x.get("licence") or {}).get("label") or ""
        m = re.search(r"CC (BY(?:-NC)?(?:-SA|-ND)?) ?(\d\.\d)?|(CC0|Public Domain)",label,re.I)
        if not m or not re.fullmatch(r"https://[^\s\x00-\x1f\x7f]+",str(x.get("url",""))) or _paid(x):
            continue
        rights = licence("creativecommons.org/publicdomain/"+("zero" if "0" in m[3] else "mark")) if m[3] else licence(f"creativecommons.org/licenses/{m[1].lower()}/{m[2] or '4.0'}")
        out.append(_row("peertube",x["uuid"],x.get("name"),x["url"],rights,(x.get("channel") or {}).get("displayName"),"video",_lang((x.get("language") or {}).get("id")),x.get("description"),x.get("publishedAt")))
    return out


SEARCH = {"archive":_archive,"wikipedia":_wiki("wikipedia"),"wikibooks":_wiki("wikibooks"),"wikiversity":_wiki("wikiversity"),"github":_github,"peertube":_peertube}


def _words(text):
    if not isinstance(text,str) or len(text)>80 or engine.SECRET.search(text):
        raise ValueError("Invalid search")
    words = re.findall(r"[\w+#.-]{2,30}",text)[:6]
    if not words:
        raise ValueError("Invalid search")
    return words


def _entries(titles):
    return _wikimedia("https://es.wikipedia.org/w/api.php",action="query",titles="|".join(titles),prop="langlinks|pageprops",
                      ppprop="disambiguation",lllang="en",lllimit=50,redirects=1,format="json",formatversion=2)


def fields(words):
    """What the encyclopaedia files each word under: "macrame" under textile arts, "istio" under software."""
    import themes
    names = {w[:1].upper()+w[1:]:w for w in words[:8]}
    out = {}
    for code in ("es","en"):
        ask = [k for k,w in names.items() if not out.get(w)]
        if not ask:
            break
        found = _wikimedia(f"https://{code}.wikipedia.org/w/api.php",action="query",titles="|".join(ask),prop="categories|description|pageprops",clshow="!hidden",cllimit=100,
                           ppprop="disambiguation",redirects=1,format="json",formatversion=2)["query"]
        moved = {x["to"]:x["from"] for k in ("normalized","redirects") for x in found.get(k,[])}
        for page in found.get("pages",[]):
            word = names.get(page["title"]) or names.get(moved.get(page["title"],""))
            if word and not page.get("missing") and "disambiguation" not in (page.get("pageprops") or {}):
                out[word] = themes.guess(" ".join([str(page.get("description") or ""),*(c["title"].partition(":")[2] for c in page.get("categories",[]))]))
    return {w:f for w,f in out.items() if f}


def ways(text,lang="es"):
    """The subject as it was written, and in English when it was written in Spanish."""
    _words(text)
    core = [w for w in asked.subject(text) if not _COMMON.fullmatch(w)] or asked.subject(text)
    also = []
    if lang=="es":
        import themes
        if ready := themes.in_english(core):
            return [core,ready]
        try:
            also = asked.english(text,core,_entries)
        except (OSError,ValueError,KeyError,TypeError,AttributeError):
            logging.warning("No translation of the search")
    return [core,*also]


def search(text,lang="es",said=None):
    """Results in the language of the course first. A catalogue that fails is named, not hidden."""
    lang = lang if lang in LANGS else "en"
    said = said or ways(text,lang)
    core,also = said[0],said[1:]
    answers,failed,busy,wiki = {},set(),set(),("wikipedia","wikibooks","wikiversity")
    def ask(plans):
        with concurrent.futures.ThreadPoolExecutor(8) as pool:
            for plan,found in {p:pool.submit(SEARCH[p[0]],list(p[1]),p[2]) for p in plans}.items():
                try:
                    answers[plan] = found.result()
                except error.HTTPError as problem:
                    (busy if problem.code in (403,429,503) else failed).add(plan[0])
                except (OSError,ValueError,KeyError,TypeError,AttributeError,error.URLError):
                    logging.warning("No answer from %s",plan[0])
                    failed.add(plan[0])
    unwanted = asked.excluded(text)
    noise = re.compile(r"[■█▶★◆∀∈]")
    import themes
    fields = {f for w in core if (f := themes.field_of(w)) and f!="it"}
    # "Historia de Roma" is about Rome: the history of anything else is not it.
    own = [w for w in core if asked.fold(w) not in _GENERAL] or core
    primary = [*own[:1],*themes.in_english(own[:1])] if lang=="es" else own[-1:]
    # A medium or a scripting language can stand alone when the full phrase is too narrow.
    anchor = core[0] if len(core)>1 and asked.fold(core[1]) in ("scripting","painting","programming") else ""
    if anchor:
        primary = [anchor,*themes.in_english([anchor])]
    def about(x):
        if any(asked.says(x["title"],w) for w in unwanted):
            return 0
        head = x["title"]
        if x["site"]=="github" or x["site"] not in wiki and asked.share(head,said[:2]):
            head += " "+re.split(r"[.!?]\s",x["note"],maxsplit=1)[0]
        share = asked.share(head,said[:2])
        if len(core)>1 and share<1 and not any(asked.says(head if x["site"]=="github" else x["title"],w) for w in primary):
            return 0
        return share
    def rows():
        lists,seen = list(answers.values()),{}
        for n in range(max(map(len,lists),default=0)):
            for x in lists:
                if n<len(x):
                    seen.setdefault((x[n]["site"],x[n]["ref"]),x[n])
        words = [w for way in said for w in way]
        def useful(x):
            if noise.search(x["title"]) or not quality.useful(x,query=text):
                return False
            # "Kiplinger Personal Finance" is a magazine: the page of a subject has no more words than the subject.
            if x["site"]=="wikipedia" and any(len(w)>3 and not any(asked.says(w,mine) for mine in words) for w in re.sub(r"\(.*?\)|[^\w\s]"," ",x["title"]).split() if asked.fold(w) not in _GENERAL and not _COMMON.fullmatch(w)):
                return False
            # "English" in a title is nearly always the language of the film or of the translation, not what it teaches.
            if fields=={"languages"} and x["site"] in ("archive","peertube","github") and not _TEACHES.search(x["title"]):
                return False
            if anchor and about(x)<1:
                return quality.level(x)>=3 and any(asked.says(x["title"],w) for w in primary) and about(x)>0
            if fields and x["site"] not in wiki:
                prose = x["title"] if x["site"]=="peertube" else quality.text_of(x)
                if not themes.speaks(prose,fields,words) and not (quality.lesson(x["title"]) and asked.share(x["title"],said[:2])==1):
                    return False
            # A cookbook can cover bread without also covering cheese.
            threshold = .49 if x["site"] in wiki else .4 if x["site"]=="archive" and x["kind"]=="book" else .99
            return about(x)>threshold
        return [x for x in seen.values() if useful(x)]
    foreign = also[0] if also else core
    plans = {(k,tuple(core),lang) for k in SEARCH}|({(k,tuple(foreign),"en") for k in (SEARCH if also else wiki)} if lang!="en" else set())
    ask(sorted(plans))
    if anchor and sum(about(x)==1 for x in rows())<3:
        broader = {(k,(w,),l) for w,l in [(anchor,lang),*((w,"en") for w in primary[1:])]
                   for k in SEARCH if k not in failed and k not in busy}
        ask(sorted(broader-plans))
    elif not anchor and len(rows())<5:
        # Few books are about everything that was written at once. The first word of the subject alone, and the sure part of the English.
        looser = {(k,(w[0],),l) for w,l in [(core,lang),*((x,"en") for x in also)] if len(w)>1 for k in ("archive",) if k not in failed and k not in busy}
        ask(sorted(looser-plans))
    def rank(x):
        # A book or a recipe about half of the subject teaches more than an encyclopaedia entry about all of it.
        return (x["site"]=="wikipedia",about(x)<1,-quality.level(x),-about(x),x["lang"]!=lang)
    out,titles,partly = [],set(),0
    candidates = sorted(rows(),key=rank)
    if anchor:
        exact = [x for x in candidates if about(x)==1]
        candidates = exact if len(exact)>=3 else exact+[x for x in candidates if about(x)<1]
    for x in candidates:
        # The same bulletin year after year, and long lists of old books that share one word.
        if (x["site"],x["lang"],asked.fold(x["title"])) in titles or not anchor and x["site"]=="archive" and about(x)<1 and (partly>3 or x["lang"]!=lang):
            continue
        titles.add((x["site"],x["lang"],asked.fold(x["title"])))
        partly += x["site"]=="archive" and about(x)<1
        out.append(x)
    notices = []
    if len(core)>1 and not any(about(x)==1 for x in out):
        # When somebody did not answer, it is not known whether there is something.
        notices.append((f"De momento, nada específico sobre «{text}»." if failed or busy else f"No hay material libre específico sobre «{text}».") if lang=="es"
                       else f"Nothing specifically on “{text}” so far." if failed or busy else f"No free material specifically on “{text}”.")
    return dict(results=quality.limited(out,3 if notices and not anchor else 8),notices=notices,failed=[SITES[k] for k in SEARCH if k in failed],busy=[SITES[k] for k in SEARCH if k in busy],sites=list(SITES.values()))


# ---- bringing what was chosen ----
def _name(text,limit=70):
    return re.sub(r"\s+"," ",re.sub(r"[^\w .,()&+-]"," ",text)).strip(" .")[:limit].strip() or "material"


def _link(folder,row):
    (folder/"enlace.url").write_text("[InternetShortcut]\nURL="+row["url"]+"\n",encoding="utf-8")


def _take_archive(ref,folder,room):
    data = _json("https://archive.org/metadata/"+parse.quote(ref))
    meta = data["metadata"]
    rights = licence(_line(meta.get("licenseurl")))
    if not rights or _paid(meta,meta.get("mediatype")!="movies"):
        raise ValueError("No free licence")
    video = meta.get("mediatype")=="movies"
    row = _row("archive",ref,meta.get("title"),"https://archive.org/details/"+parse.quote(ref),rights,meta.get("creator"),"video" if video else "book",_lang(meta.get("language")),"",meta.get("year") or meta.get("date"))
    files = [f for f in data["files"] if f.get("private")!="true" and str(f.get("size","")).isdecimal() and 0<int(f["size"])<=min(MAX_FILE,room)]
    # One edition is enough: the one that keeps titles and lists best. Videos bring their words, not the picture.
    for end in ((".vtt",".srt") if video else (".epub",".pdf",".html",".md",".txt")):
        found = sorted((f for f in files if f["name"].lower().endswith(end) and not re.search(r"_(?:text|djvu)\.(?:pdf|txt)$",f["name"])),key=lambda f:-int(f["size"]))
        for f in found[:12 if video else 6]:
            raw = _get(f"https://archive.org/download/{parse.quote(ref)}/{parse.quote(f['name'])}",min(MAX_FILE,room),60)
            room -= len(raw)
            (folder/(_name(Path(f["name"]).stem)+end)).write_bytes(raw)
            if room<=0:
                break
        if found:
            break
    else:
        _link(folder,row)
    return row


def _take_wiki(site):
    def take(ref,folder,room):
        code,_,name = ref.partition(":")
        api = f"https://{code}.{site}.org/w/api.php"
        info = _wikimedia(api,action="query",meta="siteinfo",siprop="rightsinfo",format="json")["query"]["rightsinfo"]
        rights = licence(info.get("url"))
        if not rights:
            raise ValueError("No free licence")
        # The order of the links in the first page is the order of the book.
        first = _json(api,action="parse",page=name,prop="text",redirects=1,format="json",formatversion=2)["parse"]
        # An article or one recipe is a single page. Only a whole book has chapters to ask for.
        alone = site=="wikipedia" or "/" in name or name.startswith("Cookbook:")
        listed = {"query":{"prefixsearch":[]}} if alone else _json(api,action="query",list="prefixsearch",pssearch=name+"/",pslimit=500,format="json")
        label = name.removeprefix("Cookbook:").split("/")[-1]
        pages = [x["title"] for x in listed["query"]["prefixsearch"] if x["title"].startswith(name+"/")]
        spot = {t:first["text"].find('title="'+escape(t)) for t in pages}
        pages.sort(key=lambda t:(spot[t]<0,spot[t]))
        total,pages = len(pages)+("continue" in listed),pages[:MAX_PAGES]
        parts = [f"<h1>{escape(label)}</h1>{first['text']}"]
        for n in range(0,len(pages),PER_CALL):
            # The site puts several pages together in one answer, which spares it one request for each.
            ask = "\n".join(f'<div class="{MARK}">{n+k}</div>\n{{{{:{t}}}}}\n' for k,t in enumerate(pages[n:n+PER_CALL]))
            html = json.loads(_get(api,data=parse.urlencode(dict(action="parse",text=ask,contentmodel="wikitext",prop="text",disableeditsection=1,disablelimitreport=1,format="json",formatversion=2)).encode()))["parse"]["text"]
            found = re.split(rf'<div class="{MARK}">\d+</div>',html)[1:]
            if len(found)!=len(pages[n:n+PER_CALL]):
                raise ValueError("Incomplete book")
            for t,x in zip(pages[n:n+PER_CALL],found):
                # Past its limit the site leaves a link in the place of the page.
                if _line(x,1000).casefold()==t.casefold():
                    x = _json(api,action="parse",page=t,prop="text",redirects=1,format="json",formatversion=2)["parse"]["text"]
                parts.append(f"<h1>{escape(t.split('/',1)[1])}</h1>{x}")
        if sum(len(x.encode()) for x in parts)>room:
            raise ValueError("Too large")
        # One book with its chapters, which the importer already reads as such. Loose pages would lose that.
        with zipfile.ZipFile(folder/(_name(label)+".epub"),"x",zipfile.ZIP_DEFLATED) as book:
            for n,(title,text) in enumerate(zip([name,*pages],parts)):
                book.writestr(f"{n:03d} - {_name(title.split('/',1)[-1])}.html",text)
        return dict(_row(site,ref,label,f"https://{code}.{site}.org/wiki/"+parse.quote(name.replace(" ","_"),safe="/:(),'"),rights,SITES[site],"article" if site=="wikipedia" else "book",code),left=total-len(pages))
    return take


def _take_github(ref,folder,room,lang="es"):
    repo = _json("https://api.github.com/repos/"+ref)
    rights = (_OPEN if ref in official.REPOS else _GIT).get((repo.get("license") or {}).get("key"))
    if not rights or repo.get("private"):
        raise ValueError("No free licence")
    branch = repo["default_branch"]
    tree = _json(f"https://api.github.com/repos/{ref}/git/trees/{parse.quote(branch,safe='')}",recursive=1)
    docs = [x for x in tree["tree"] if x["type"]=="blob" and _DOC.search(x["path"]) and not _NOISE.search(x["path"])]
    # A translated site repeats everything once per language.
    spoken = {m[1][:2] for x in docs if (m := _LOCALE.search(x["path"]))}
    if len(spoken)>1:
        want = lang if lang in spoken else "en"
        docs = [x for x in docs if not (m := _LOCALE.search(x["path"])) or m[1][:2]==want]
    docs = [x for x in docs if not _ASIDE.search(x["path"]) and not (_FRONT.search(x["path"]) and x.get("size",0)<800)] or docs
    docs.sort(key=lambda x:(x["path"].count("/")>0 and not re.search(r"(?i)doc|book|course|curso|lesson|content|guide|tutorial",x["path"]),[(int(p) if p.isdecimal() else 0,p) for p in re.split(r"(\d+)",x["path"])]))
    if not docs:
        raise ValueError("Nothing to read")
    # The sizes are known, so what does not fit is left out before asking for it.
    chosen = []
    for x in docs:
        if len(chosen)<MAX_DOCS and x.get("size",0)<=min(MAX_FILE,room):
            room -= x.get("size",0)
            chosen.append(x)
    if not chosen:
        raise ValueError("Too large")
    # Examples kept in their own file, which the page only names.
    samples = {}
    for x in tree["tree"]:
        if x["type"]=="blob" and x.get("size",0)<40_000 and (m := re.search(r"(?:^|/)examples/(.+)$",x["path"])):
            place = _LOCALE.search(x["path"])
            if m[1] not in samples or place and place[1][:2]==lang:
                samples[m[1]] = x
    def bring(x):
        return _get(f"https://raw.githubusercontent.com/{ref}/{parse.quote(branch,safe='')}/{parse.quote(x['path'])}",x.get("size",0)+1000)
    got,spare = {},[min(room,MAX_REPLY)]
    def example(m):
        x = samples.get(m[1])
        if not x or m[1] not in got and len(got)>=MAX_DOCS:
            return m[0]
        try:
            if m[1] not in got:
                got[m[1]] = bring(x).decode("utf-8","replace").strip()
        except OSError:
            got[m[1]] = ""
        spare[0] -= len(got[m[1]])
        return f"```{Path(m[1]).suffix[1:]}\n{got[m[1]]}\n```" if got[m[1]] and spare[0]>0 else m[0]
    def one(x):
        path = Path(x["path"])
        try:
            raw = bring(x)
        except OSError:
            return False
        if path.suffix.lower() in (".md",".markdown") and re.search(rb"\{\{[<%]\s*code",raw):
            raw = _SAMPLE.sub(example,raw.decode("utf-8","replace")).encode()
        place = folder.joinpath(*(_name(p) for p in path.parts[:-1][:6]))
        place.mkdir(parents=True,exist_ok=True)
        (place/(_name(path.stem)+path.suffix.lower().replace(".markdown",".md"))).write_bytes(raw)
        return True
    with concurrent.futures.ThreadPoolExecutor(4) as pool:
        saved = sum(pool.map(one,chosen))
    if not saved:
        raise OSError("No answer")
    row = _row("github",ref,repo["full_name"],"https://github.com/"+ref,rights,repo["owner"]["login"],"docs","",repo.get("description"),repo.get("pushed_at"))
    return dict(row,left=max(len(docs)-saved,int(tree.get("truncated") is True)))


def _take_peertube(ref,folder,room):
    found = _json("https://sepiasearch.org/api/v1/search/videos",**{"uuids[]":ref})["data"]
    x = next(x for x in found if x["uuid"]==ref)
    # The video lives in somebody's own server, so only the link is kept.
    row = next((r for r in _peertube_rows([x])),None)
    if not row:
        raise ValueError("No free licence")
    _link(folder,row)
    return row


TAKE = {"archive":_take_archive,"wikipedia":_take_wiki("wikipedia"),"wikibooks":_take_wiki("wikibooks"),"wikiversity":_take_wiki("wikiversity"),"github":_take_github,"peertube":_take_peertube}


def _picks(body):
    picks = body.get("picks")
    if not isinstance(picks,list) or not 1<=len(picks)<=MAX_PICKS:
        raise ValueError("Choose between 1 and 10")
    out = []
    for x in picks:
        site,ref = (x.get("site"),x.get("ref")) if isinstance(x,dict) else (None,None)
        if site not in TAKE or not isinstance(ref,str) or not _REF[site].fullmatch(ref) or ".." in ref:
            raise ValueError("Unknown source")
        out.append((site,ref))
    return list(dict.fromkeys(out))


def credits(folder):
    """Author, licence and address of the sources of a folder that say them."""
    path = Path(folder)/ORIGIN
    try:
        if path.is_symlink() or path.stat().st_size>1_000_000:
            return []
        rows = json.loads(path.read_text(encoding="utf-8")).get("sources",{}).values()
        return clean([x for x in rows if isinstance(x,dict) and x.get("licence")])
    except (OSError,ValueError,AttributeError,TypeError,RecursionError):
        return []


def clean(rows):
    """Only plain lines and web addresses, whoever wrote the file."""
    out = {}
    for x in rows if isinstance(rows,list) else []:
        if isinstance(x,dict) and str(x.get("url","")).startswith("https://"):
            row = {k:_line(x.get(k),500 if k in ("url","terms") else 200) for k in ("title","author","licence","terms","url")}
            for tail in (row["licence"],row["author"]):
                row["title"] = row["title"].removesuffix(" · "+tail)
            out[row["url"]] = dict(row,terms=row["terms"] if row["terms"].startswith("https://") else "")
    return list(out.values())[:200]


def collect(place,body,taken=()):
    """Start bringing the chosen sources. The answer is a job that status() describes. taken: names already in use."""
    global job
    _words(body.get("text"))  # it has to say something
    picks,name = _picks(body),_name(asked.short(body["text"]),50)
    place = Path(place)
    place.mkdir(mode=0o700,parents=True,exist_ok=True)
    if place.is_symlink():
        raise ValueError("Invalid folder")
    lang = body.get("lang") if body.get("lang") in LANGS else "en"
    with lock:
        if job and job["state"]=="working":
            raise ValueError("Already working")
        job = dict(key=secrets.token_hex(8),state="working",done=0,total=len(picks),folder="",brought=[],failed=[],error="")
    threading.Thread(target=_work,args=(job,place,name,picks,lang,set(taken)),daemon=True).start()
    return status()


def status():
    with lock:
        return dict(job=dict(job) if job else None)


def _work(mine,place,name,picks,lang,taken):
    def tell(**values):
        with lock:
            mine.update(values)
    # How it ended is told once its temporary folder is gone.
    end = {}
    try:
        with tempfile.TemporaryDirectory(dir=place,prefix=".free-",ignore_cleanup_errors=True) as work:
            root,declared,room = Path(work)/"result",{},min(MAX_TOTAL,shutil.disk_usage(place).free-SPARE)
            root.mkdir()
            if room<=0:
                end.update(state="failed",error="No space")
                return
            for n,(site,ref) in enumerate(picks):
                part = root/f"part-{n}"
                part.mkdir()
                try:
                    row = TAKE[site](ref,part,room,**(dict(lang=lang) if site=="github" else {}))
                    label,k = _name(row["title"]),2
                    while label in declared:
                        label,k = f"{_name(row['title'])} ({k})",k+1
                    part.rename(root/label)
                    credit = " · ".join(x for x in (row["title"],row["author"],row["licence"]) if x)
                    declared[label] = dict(title=credit[:160],kind="book" if row["kind"] in ("book","article") else "unknown",date=row["year"] if re.fullmatch(r"\d{4}",row["year"]) else "",
                                           author=row["author"],licence=row["licence"],terms=row["terms"],url=row["url"])
                    room -= sum(f.stat().st_size for f in (root/label).rglob("*") if f.is_file())
                    tell(brought=[*mine["brought"],dict(title=row["title"],left=row.get("left",0))])
                except (OSError,ValueError,KeyError,TypeError,AttributeError,StopIteration,error.URLError) as problem:
                    logging.warning("Could not bring one source from %s: %s",site,type(problem).__name__)
                    shutil.rmtree(part,ignore_errors=True)
                    tell(failed=[*mine["failed"],ref.partition(":")[2] or ref])
                tell(done=n+1)
            if not declared:
                end.update(state="failed",error="Nothing brought")
                return
            (root/ORIGIN).write_text(json.dumps(dict(sources=declared),ensure_ascii=False,indent=1),encoding="utf-8")
            folder,k = "Libre - "+name if lang=="es" else "Free - "+name,2
            base = folder
            while folder in taken or (place/folder).exists():
                folder,k = f"{base} ({k})",k+1
            root.rename(place/folder)
            end.update(state="done",folder=folder)
    except Exception:
        logging.exception("Free material")
        end = dict(state="failed",error="Could not save")
    finally:
        tell(**end)
