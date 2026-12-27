"""One page of the web that somebody pastes. Its text is for studying here: it is not free material, and it is kept with its address."""
from html import escape
from urllib import parse
import http.client
import ipaddress
import re
import socket
import ssl

AGENT = "Mozilla/5.0 (compatible; study-reader/1.0)"
MAX = 4_000_000
_PEOPLE = re.compile(r"(?:^|\.)(?:reddit\.com|redd\.it)$")  # it only shows its texts to people


class PageError(ValueError):
    """Why it could not be read, in one word the page can explain."""


def _address(host):
    """The public address of a server. The one that is checked is the one that is used."""
    try:
        found = [x[4][0] for x in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM)]
    except (OSError,UnicodeError):
        raise PageError("unknown") from None
    if not found or not all(ipaddress.ip_address(x).is_global for x in found):
        raise PageError("private")
    return min(found,key=lambda x:":" in x)  # many home networks have no IPv6


class _Pinned(http.client.HTTPSConnection):
    def connect(self):
        raw = socket.create_connection((_address(self.host),443),self.timeout)
        self.sock = ssl.create_default_context().wrap_socket(raw,server_hostname=self.host)


def clean(url):
    part = parse.urlsplit(str(url or "").strip())
    if part.scheme=="http":
        part = part._replace(scheme="https")
    if part.scheme!="https" or not part.hostname or part.port not in (None,443) or part.username or part.password or len(str(url))>1500 or re.search(r"[\s\x00-\x1f\x7f]",str(url).strip()):
        raise PageError("address")
    return parse.urlunsplit(part._replace(fragment="",path=parse.quote(part.path or "/",safe="/%:@!$&'()*+,;=~-._"),query=parse.quote(part.query,safe="/%:@!$&'()*+,;=~-._?")))


def _get(url,opener=_Pinned):
    for _ in range(4):
        part = parse.urlsplit(url)
        if _PEOPLE.search(part.hostname):
            raise PageError("reddit")
        line = opener(part.hostname,443,timeout=15)
        try:
            line.request("GET",part.path+("?"+part.query if part.query else ""),headers={"User-Agent":AGENT,"Accept":"text/html,text/plain;q=0.8","Accept-Language":"es,en;q=0.7","Accept-Encoding":"identity"})
            reply = line.getresponse()
            if reply.status in (301,302,303,307,308) and (to := reply.getheader("Location")):
                url = clean(parse.urljoin(url,to))
                continue
            if reply.status!=200:
                raise PageError("refused" if reply.status in (401,402,403,406,429,451) else "missing" if reply.status in (404,410) else "down")
            kind = (reply.getheader("Content-Type") or "").lower()
            if not kind.startswith(("text/html","application/xhtml","text/plain")):
                raise PageError("kind")
            raw = reply.read(MAX+1)
            if len(raw)>MAX:
                raise PageError("large")
            named = re.search(r"charset=[\"']?([\w-]+)",kind) or re.search(rb"(?i)<meta[^>]+charset=[\"']?([\w-]+)",raw[:4000])
            named = named[1] if named else "utf-8"
            try:
                return url,kind,raw.decode(named if isinstance(named,str) else named.decode(),"replace")
            except LookupError:
                return url,kind,raw.decode("utf-8","replace")
        except (OSError,http.client.HTTPException):
            raise PageError("down") from None
        finally:
            line.close()
    raise PageError("down")


def read(url,get=_get):
    """(title, address, HTML) of a page with enough text to study."""
    import webpage
    if _PEOPLE.search(parse.urlsplit(clean(url)).hostname):
        raise PageError("reddit")
    url,kind,text = get(clean(url))
    if kind.startswith("text/plain"):
        text = "<title>"+escape(parse.unquote(parse.urlsplit(url).path).strip("/").split("/")[-1] or parse.urlsplit(url).hostname)+"</title><pre>"+escape(text)+"</pre>"
    title = re.search(r"(?is)<title[^>]*>(.*?)</title>",text[:200_000])
    from html import unescape
    name = " ".join(unescape(re.sub(r"<[^>]+>"," ",title[1])).split())[:150] if title else parse.urlsplit(url).hostname
    parts = webpage.sections(name,text) or []
    # Pages that are only a program, or a wall that asks to sign in, have next to nothing inside.
    if sum(len(x) for _,x in parts)<400:
        raise PageError("empty")
    return name,url,text
