"""Turn a saved web page into titled sections, keeping its lists, tables and commands."""
import re
from html.parser import HTMLParser

HEADINGS = {"h1","h2","h3","h4"}
# Menus, scripts and buttons are not part of the lesson. The page title repeats the first heading.
SKIP = {"script","style","noscript","template","svg","nav","footer","button","title"}
BLOCKS = {"p","div","section","article","main","header","aside","blockquote","ul","ol","li","dl","dt","table",
          "tr","caption","figure","figcaption","details","summary","hr","h5","h6","form","fieldset","body"}
# Parts of a recipe. They mean nothing without the title above them.
LABEL = re.compile(r"(?i)^(?:problema?|enunciado|planteamiento|soluci[oó]n|solution|debate|discusi[oó]n|discussion|comentarios?|ver tambi[eé]n|see also|answer|respuesta)$")
CODE = {"code","kbd","samp","tt"}
_ANCHOR = re.compile(r"(?i)\b(?:headerlink|permalink|header-?anchor|anchor-?link)\b")
_NUMBERS = re.compile(r"(?i)lineno|line-numbers-rows|gutter")
_INLINE = re.compile("\1([^\1\2]*)\2")
_LANG = re.compile(r"(?i)\b(?:language|lang|highlight-source|highlight)-([a-z][\w+-]{0,19})")


class _Page(HTMLParser):
    def __init__(self,name,only_main):
        super().__init__(convert_charrefs=True)
        self.only_main = self.quiet = only_main
        self.sections = [(name,[])]
        self.level,self.above = 0,[]  # titles that contain the current one
        self.text,self.kind,self.mark = [],"",""
        self.skip,self.depth = "",0
        self.heading = self.pre = self.glue = False
        self.lists,self.rows,self.hint,self.link = [],0,"",None

    def flush(self,force=False):
        """Close the current paragraph, list item, row or title."""
        text = "\n".join(filter(None,(" ".join(x.split()) for x in "".join(self.text).split("\n"))))
        if self.glue and text.endswith(":") and not force:
            return  # A term waits for its definition.
        self.text,self.glue,self.link = [],False,None
        if self.heading:
            self.heading = False
            if text := " ".join(re.sub("[\1\2]","",text).split()):
                self.above = [x for x in self.above if x[0]<self.level]
                # "Problem" or "Solution" says nothing without the title it belongs to.
                name = f"{self.above[-1][1]} › {text}" if self.above and LABEL.match(text) else text
                self.above.append((self.level,text))
                self.sections.append((name,[]))
            return
        # Commands inside a sentence keep the marks that notes use for them.
        text = _INLINE.sub(lambda m:m[1] if not m[1].strip() or re.search("[`\n]",m[1]) else "`"+m[1].strip()+"`",text)
        if text := re.sub("[\1\2]","",text):
            # A paragraph that looks like a code fence would swallow what follows.
            text = re.sub(r"(?m)^(```|~~~)",r" \1",text)
            self.sections[-1][1].append((self.kind,self.mark+text))
            self.kind,self.mark,self.hint = "row" if self.rows else "","",""

    def handle_starttag(self,tag,attrs):
        if self.skip:
            self.depth += tag==self.skip
            return
        if self.quiet:
            self.quiet = tag!="main"
            return
        style = dict(attrs).get("class") or ""
        if tag in SKIP:
            self.skip,self.depth = tag,1
        elif tag=="a":
            self.link = len(self.text) if _ANCHOR.search(style) else None
        elif self.pre:
            if tag=="br":
                self.text.append("\n")
            elif tag=="code":
                self.hint = (self.hint+" "+style)[-300:]
        elif tag in HEADINGS:
            self.flush(True)
            self.heading,self.kind,self.mark = True,"",""
            self.level = int(tag[1])
        elif tag=="pre":
            self.flush(True)
            self.pre,self.hint = True,self.hint+" "+style
        elif tag=="br":
            self.text.append("\n")
        elif tag in ("td","th"):
            self.hint = style
            if "".join(self.text).strip():
                self.text.append(" | ")
        elif tag=="dd":
            if "".join(self.text).strip():
                self.text.append(": ")
                self.glue = True
        elif tag in CODE:
            self.text.append("\1")
        elif tag in BLOCKS:
            self.hint = (self.hint+" "+style)[-300:] if style else self.hint
            titled = self.heading and (tag=="div" or not "".join(self.text).strip())
            if tag in ("p","div") and (self.rows or titled):
                self.text.append(" ")
                return
            self.flush()
            if tag in ("ul","ol"):
                self.lists.append(0 if tag=="ol" else None)
            elif tag=="li":
                self.kind,self.mark = "item","- "
                if self.lists and self.lists[-1] is not None:
                    self.lists[-1] += 1
                    self.mark = f"{self.lists[-1]}. "
            elif tag=="tr":
                self.rows += 1
                self.kind,self.mark = "row",""

    def handle_endtag(self,tag):
        if self.skip:
            self.depth -= tag==self.skip
            if not self.depth:
                self.skip = ""
        elif self.quiet:
            return
        elif tag=="main" and self.only_main:
            self.code() if self.pre else self.flush(True)
            self.quiet = True
        elif tag=="a":
            # The "#" beside a title is a link to itself. A link that holds the title stays.
            if self.link is not None and not re.search(r"\w","".join(self.text[self.link:])):
                del self.text[self.link:]
            self.link = None
        elif self.pre:
            if tag=="pre":
                self.code()
        elif tag in HEADINGS:
            self.flush(True)
        elif tag in CODE:
            self.text.append("\2")
        elif tag in BLOCKS or tag=="dd":
            if tag in ("p","div") and (self.rows or self.heading):
                self.text.append(" ")
                return
            if tag!="dt":
                self.flush()
            if tag in ("ul","ol") and self.lists:
                self.lists.pop()
            elif tag=="tr":
                self.rows = max(0,self.rows-1)
            if tag in ("li","tr"):
                self.kind,self.mark = "",""

    def handle_data(self,data):
        if not self.skip and not self.quiet:
            self.text.append(data if self.pre else re.sub(r"\s+"," ",data))

    def code(self):
        text = "".join(self.text).replace("\r\n","\n").replace("\xa0"," ").strip("\n").rstrip()
        numbers,lang = _NUMBERS.search(self.hint) and not re.search(r"[^\d\s]",text),_LANG.search(self.hint)
        self.text,self.pre,self.hint = [],False,""
        if not text.strip() or numbers:
            return
        fence = "```"
        if fence in text:
            fence,text = "~~~",re.sub(r"(?m)^~~~"," ~~~",text)
        lang = lang[1].lower() if lang and lang[1].lower() not in ("default","none","text") else ""
        self.sections[-1][1].append(("code",f"{fence}{lang}\n{text}\n{fence}"))


_CODE = re.compile(r"\{\{([<%])\s*(/?)\s*([\w-]+)(.*?)\1?/?\s*[>%]\}\}",re.S)


_NEW = re.compile(r"\s*(?:[-*+]\s|\d+[.)]\s|#|\||>|<|:\s|[-=*_]{3,}\s*$)")
_LEAN = re.compile(r"(`[^`\n]*`)|(?<![\w*/])([*_])(?=\S)([^*_`\n]+)(?<=\S)\2(?![\w*])")


def _flow(text):
    """One line for each paragraph. The page cuts them at a fixed width, which means nothing. Code goes between fences, never indented."""
    out,code,fence,open_,inside,pad = [],set(),"",False,0,0
    lines = text.split("\n")
    spaced = lambda x:re.sub(r"^ *\t[ \t]*",lambda m:m[0].expandtabs(4),x)

    def keep(line):
        code.add(len(out))
        out.append(line)

    n = 0
    while n<len(lines):
        line,n = lines[n],n+1
        mark = re.match(r"(\s*)(```+|~~~+)",line)
        if fence or mark:
            if not fence:
                pad = len(mark[1])
            closes = fence and mark and mark[2].startswith(fence) and not line[mark.end():].strip()
            keep(re.sub(rf"^\s{{0,{pad}}}","",line))
            fence = "" if closes else fence or mark[2]
            open_ = False
            continue
        line = spaced(line)
        # How far the text of a list item starts. Code inside it needs four spaces more.
        item = re.match(r"( *)(?:[-*+]|\d+[.)]) +",line)
        if line.strip() and (not line[0].isspace() or item and len(item[1])<inside+4):
            inside = item.end() if item else 0
        deep = re.compile(rf" {{{inside+4},}}\S")
        if not open_ and deep.match(line) and (inside or not _NEW.match(line)):
            block = [line]
            while n<len(lines) and (not lines[n].strip() or deep.match(spaced(lines[n]))):
                block.append(spaced(lines[n]))
                n += 1
            while not block[-1].strip():
                block.pop()
                n -= 1
            cut = min(len(x)-len(x.lstrip()) for x in block if x.strip())
            for x in ["```",*(x[cut:] for x in block),"```"]:
                keep(x)
            continue
        if open_ and line.strip() and not _NEW.match(line):
            out[-1] += " "+line.strip()
        else:
            out.append(line)
        # Two spaces or a bar at the end ask for a new line.
        open_ = bool(line.strip()) and not re.match(r"\s*(?:#|\||<|[-=*_]{3,}\s*$)",line) and not line.endswith(("  ","\\"))
    return "\n".join(x if n in code else _words(x) for n,x in enumerate(out))



def _words(line):
    line = _LEAN.sub(lambda m:m[1] or m[3],line)
    line = re.sub(r"\[!\[[^\]\n]*\]\([^)\n]*\)\]\([^)\n]*\)|!\[[^\]\n]*\]\([^)\n]*\)","",line)
    # Links inside the site lead nowhere here. Their words stay.
    line = re.sub(r"(`[^`\n]*`)|\[([^\]\n]+)\]\((?!https?:)[^)\s]*(?:\s+\"[^\"]*\")?\)",lambda m:m[1] or m[2],line)
    return re.sub(r"^(#{1,6} .*?)\s*\{#[^}\n]*\}\s*$",r"\1",line)


def page(text):
    """(title, text) of a Markdown page written for a site generator, or (None, text). Its marks are for the site, not for the reader."""
    head = re.match(r"\ufeff?(---|\+\+\+)[ \t]*\r?\n(.*?)\r?\n\1[ \t]*(?:\r?\n|$)",text,re.S)
    title = head and re.search(r"(?m)^title\s*[:=]\s*(.+?)\s*$",head[2])
    if not title:
        return None,text
    name = " ".join(re.sub(r"^(['\"])(.*)\1$",r"\2",title[1]).replace("_","").replace("*","").split())[:100]
    body = re.sub(r"(?ms)(^[ \t]*(```|~~~).*?^[ \t]*\2[ \t]*$)|<!--.*?-->|\{\{[<%]\s*comment\s*[>%]\}\}.*?\{\{[<%]\s*/comment\s*[>%]\}\}",lambda m:m[1] or "",text[head.end():].replace("\r\n","\n"))
    def said(m):
        shut,kind,rest = m[2],m[3].lower(),m[4]
        if shut:
            return ""
        label = re.search(r"\b(?:text|name|title|caption)\s*=\s*\"([^\"]*)\"",rest)
        if kind in ("skew","param"):
            return "X.Y"  # The version of the day, which only the site knows.
        if kind=="heading":
            return {"whatsnext":"Next","prerequisites":"Before you begin","objectives":"Objectives","cleanup":"Clean up"}.get(rest.strip(" \"'"),rest.strip(" \"'"))
        if kind=="tab" and label:
            return "**"+label[1]+"**"
        return label[1] if label and kind.endswith("tooltip") else ""
    body = _CODE.sub(said,body)
    return name or None,re.sub(r"\n{3,}","\n\n",_flow(body)).strip()


def shorten(title,limit):
    """A long title loses its end, but keeps the label that says which part it is."""
    name,mark,label = title.rpartition(" › ")
    return title if len(title)<=limit else name[:max(0,limit-len(mark+label))]+mark+label if mark and len(label)<30 else title[:limit]


def _join(blocks):
    out,last = "",""
    for kind,text in blocks:
        out += ("" if not out else "\n" if kind==last and kind in ("item","row") else "\n\n")+text
        last = kind
    return out


def sections(name,text):
    """[(title, text)] in page order, or None when the page is too broken to tell its parts apart."""
    whole = False
    # Menus around the main content are left out when the page marks it.
    for only_main in (True,False) if re.search(r"(?i)<main\b",text) else (False,):
        page = _Page(name,only_main)
        page.feed(text)
        page.close()
        whole = not page.skip
        if not whole:
            continue
        page.code() if page.pre else page.flush(True)
        found = [(shorten(title,160),_join(blocks)) for title,blocks in page.sections if blocks]
        if found:
            return found
    return [] if whole else None
