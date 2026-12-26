"""Forums. Text is kept only when the site says it may be copied, with the author and the licence.

Reddit is not called: its API wants an approved account. Hacker News is title and link.
A vendor forum without a keyless API is skipped, not scraped.
"""
from datetime import datetime, timezone
from html import unescape
import http.client
import json
import re
import zlib
from urllib import error, parse, request
from urllib.parse import urlsplit

AGENT = "study-lab-community/1.0"
STALE = 5 * 365 * 24 * 3600
CC = ("CC BY-SA 4.0", "https://creativecommons.org/licenses/by-sa/4.0/")
STACK = {
    "stackoverflow": "stackoverflow.com",
    "serverfault": "serverfault.com",
    "unix": "unix.stackexchange.com",
    "superuser": "superuser.com",
    "dba": "dba.stackexchange.com",
    "networkengineering": "networkengineering.stackexchange.com",
    "askubuntu": "askubuntu.com",
}
ALLOW = frozenset({"api.stackexchange.com", "hn.algolia.com", "news.ycombinator.com", *STACK.values()})
_OLD = re.compile(r"(?i)\b(?:ubuntu\s+1[0-4]|python\s*2(?:\.\d)?|centos\s*[56]|debian\s*[6-8])\b")
_WORD = re.compile(r"[a-z0-9]{3,}")


def sites_for(topic):
    """At most two sites, so a search does not spend the daily quota."""
    words = set(_WORD.findall(str(topic or "").casefold()))
    if words & {"sql", "postgres", "postgresql", "mysql", "database"}:
        return ("dba", "serverfault")
    if words & {"firewall", "bgp", "ospf", "vlan", "routing", "fortigate", "fortios"}:
        return ("networkengineering", "serverfault")
    if words & {"python", "rust", "javascript", "java", "django"}:
        return ("stackoverflow", "serverfault")
    return ("serverfault", "unix")


def _host(url):
    return (urlsplit(str(url or "")).hostname or "").lower()


def copy_ok(url):
    return _host(url) in ALLOW and urlsplit(str(url)).scheme == "https"


def may_copy(url):
    """Hacker News can be asked, but its texts have no free licence."""
    return copy_ok(url) and _host(url) in STACK.values()


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not copy_ok(newurl):
            raise ValueError("Unexpected address")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


_opener = request.build_opener(_NoRedirect)


def _fetch(url):
    if not copy_ok(url) and _host(url) not in ALLOW:
        raise ValueError("Unexpected address")
    if urlsplit(url).scheme != "https" or _host(url) not in ALLOW:
        raise ValueError("Unexpected address")
    try:
        with _opener.open(request.Request(url, headers={"User-Agent": AGENT, "Accept": "application/json", "Accept-Encoding": "identity"}), timeout=15) as reply:
            raw = reply.read(1_000_001)
            status = reply.status
            # Stack Exchange may compress its answers without being asked.
            if reply.headers.get("Content-Encoding") == "gzip" or raw[:2] == b"\x1f\x8b":
                raw = zlib.decompressobj(31).decompress(raw, 1_000_001)
    except error.HTTPError as problem:
        return problem.code, {}
    except (http.client.HTTPException, zlib.error):
        raise ValueError("Unreadable answer") from None
    if len(raw) > 1_000_000:
        raise ValueError("Too large")
    return status, json.loads(raw.decode("utf-8", "replace"))


def _year(value, now):
    if isinstance(value, (int, float)) and value > 10**9:
        return datetime.fromtimestamp(value, timezone.utc).year
    if isinstance(value, str) and len(value) >= 4 and value[:4].isdigit():
        return int(value[:4])
    return datetime.fromtimestamp(now, timezone.utc).year


def _stale(item, now):
    created = item.get("creation_date") or 0
    if isinstance(created, (int, float)) and created and now - created > STALE:
        return True
    title = str(item.get("title") or "")
    return bool(_OLD.search(title))


def _plain(value):
    text = re.sub(r"(?s)<[^>]+>", " ", str(value or ""))
    return re.sub(r"\s+", " ", unescape(text)).strip()


def _cc(licence):
    """Only the two versions that are known. Without a licence, or with another one, there is just the link."""
    return {"CC BY-SA 3.0": ("CC BY-SA 3.0", "https://creativecommons.org/licenses/by-sa/3.0/"), CC[0]: CC}.get(str(licence or "").strip(), ("", ""))



def _authored(item, now, link):
    """Copy the text only with an author. The excerpts API often has neither link nor owner."""
    owner = item.get("owner") if isinstance(item.get("owner"), dict) else {}
    author = unescape(str(owner.get("display_name") or ""))[:120]
    licence, terms = _cc(item.get("content_license"))
    copy = bool(author and licence)
    note = ("Respuesta de la comunidad, con licencia " + licence + "." if copy
            else "Falta el autor o la licencia. No se copia el texto.")
    stale = _stale(item, now)
    if stale:
        note += " Respuesta antigua."
    answer_id = item.get("answer_id") if isinstance(item.get("answer_id"), int) else None
    return {
        "group": "forums", "site": "stackexchange", "title": (_plain(item.get("title")) or link)[:200],
        "url": link, "author": author if copy else "",
        "licence": licence if copy else "", "terms": terms if copy else "", "copy": copy,
        "date": str(_year(item.get("creation_date"), now)),
        "note": note, "excerpt": _plain(item.get("body") or item.get("excerpt"))[:8000] if copy else "",
        "stale": stale, "kind": "community", "score": int(item.get("score") or 0),
        "accepted": bool(item.get("is_accepted")), "answer_id": answer_id,
        "why": "Una duda frecuente en el foro, no una fuente oficial.",
    }


def _excerpt_rows(site, payload, now):
    host = STACK.get(site)
    if not host or not isinstance(payload, dict):
        return []
    rows = []
    for item in payload.get("items") or []:
        if not isinstance(item, dict):
            continue
        kind = item.get("item_type")
        if kind == "question":
            number = item.get("question_id")
            if not isinstance(number, int):
                continue
            link = f"https://{host}/questions/{number}"
            rows.append({
                "group": "forums", "site": "stackexchange", "title": (_plain(item.get("title")) or link)[:200],
                "url": link, "author": "", "licence": "", "terms": "", "copy": False,
                "date": str(_year(item.get("creation_date"), now)),
                "note": "Pregunta del foro. Solo el enlace.", "excerpt": "", "stale": _stale(item, now),
                "kind": "community", "score": int(item.get("score") or 0), "accepted": False, "answer_id": None,
                "why": "Una duda en el foro. Solo el enlace.",
            })
            continue
        if kind not in (None, "answer"):
            continue
        link = str(item.get("link") or "")
        number = item.get("answer_id")
        if not link and isinstance(number, int):
            link = f"https://{host}/a/{number}"
        if copy_ok(link):
            rows.append(_authored(item, now, link))
    return rows


def _fill_authors(site, rows, transport, notices, now):
    """One more call. The excerpts route has the words, and the answers route has the author."""
    pending = [row for row in rows if row.get("answer_id") and not row.get("copy")]
    if not pending:
        return False
    url = "https://api.stackexchange.com/2.3/answers/" + ";".join(str(row["answer_id"]) for row in pending)
    url += "?" + parse.urlencode({"site": site, "filter": "withbody"})
    try:
        status, payload = transport(url)
    except (OSError, ValueError, TypeError):
        notices.append(site + " no ha dado el autor. No se copia el texto.")
        return False
    if status != 200 or not isinstance(payload, dict):
        notices.append(site + " no ha dado el autor. No se copia el texto.")
        return False
    halted = False
    if payload.get("quota_remaining") == 0:
        notices.append("Se ha agotado el cupo diario de Stack Exchange.")
        halted = True
    if payload.get("backoff"):
        notices.append("Stack Exchange pide esperar. No se siguen más sitios.")
        halted = True
    found = {item.get("answer_id"): item for item in payload.get("items") or [] if isinstance(item, dict)}
    for row in pending:
        detail = found.get(row["answer_id"])
        if not detail:
            continue
        owner = detail.get("owner") if isinstance(detail.get("owner"), dict) else {}
        author = unescape(str(owner.get("display_name") or ""))[:120]
        licence, terms = _cc(detail.get("content_license") or "")
        if not author or not licence:
            continue
        note = "Respuesta de la comunidad, con licencia " + licence + "."
        stale = row["stale"] or _stale(detail, now)
        if stale:
            note += " Respuesta antigua."
        row.update(author=author, licence=licence, terms=terms, copy=True, stale=stale, note=note,
                   excerpt=_plain(detail.get("body") or "")[:8000],
                   score=int(detail.get("score") or row["score"]), accepted=bool(detail.get("is_accepted")))
    return halted


def _hn(hit):
    if not isinstance(hit, dict) or not hit.get("objectID") or not hit.get("title"):
        return None
    ident = str(hit["objectID"])
    if not ident.isdigit():
        return None
    return {
        "group": "forums", "site": "hackernews", "title": str(hit["title"])[:200],
        "url": "https://news.ycombinator.com/item?id=" + ident,
        "author": str(hit.get("author") or "")[:120], "licence": "", "terms": "", "copy": False,
        "date": str(hit.get("created_at") or "")[:4],
        "note": "Solo título y enlace. La API no da permiso para copiar el texto.",
        "excerpt": "", "stale": False, "kind": "community", "score": int(hit.get("points") or 0),
        "accepted": False, "why": "Una conversación en Hacker News. Solo el enlace.",
    }


def search(topic, *, transport=None, now=None, sites=None):
    """Recorded answers when transport is passed. The default client is the only one that uses the network."""
    if not isinstance(topic, str) or not topic.strip() or len(topic) > 80:
        raise ValueError("Invalid search")
    transport = transport or _fetch
    now = time_now() if now is None else now
    notices = [
        "Reddit pide una cuenta aprobada. No se consulta.",
        "Sin una API pública sin clave no se consulta el foro del fabricante.",
    ]
    rows, stop = [], False
    for site in (sites or sites_for(topic))[:2]:
        if stop or site not in STACK:
            continue
        url = "https://api.stackexchange.com/2.3/search/excerpts?" + parse.urlencode({
            "order": "desc", "sort": "relevance", "q": topic, "site": site, "pagesize": "8",
        })
        try:
            status, payload = transport(url)
        except (OSError, ValueError, TypeError):
            notices.append(site + " no responde.")
            continue
        if status != 200 or not isinstance(payload, dict):
            notices.append(site + " no responde.")
            continue
        if payload.get("quota_remaining") == 0:
            notices.append("Se ha agotado el cupo diario de Stack Exchange.")
            stop = True
        if payload.get("backoff"):
            notices.append("Stack Exchange pide esperar. No se siguen más sitios.")
            stop = True
        batch = _excerpt_rows(site, payload, now)
        if not stop:
            stop = _fill_authors(site, batch, transport, notices, now)
        rows.extend(batch)
    hn_url = "https://hn.algolia.com/api/v1/search?" + parse.urlencode({
        "query": topic, "tags": "story", "hitsPerPage": "5",
    })
    try:
        status, payload = transport(hn_url)
        if status == 200 and isinstance(payload, dict):
            for hit in (payload.get("hits") or [])[:5]:
                row = _hn(hit)
                if row:
                    rows.append(row)
        else:
            notices.append("Hacker News no responde.")
    except (OSError, ValueError, TypeError):
        notices.append("Hacker News no responde.")
    rows.sort(key=lambda row: (not row.get("accepted"), -int(row.get("score") or 0)))
    for row in rows:
        row.pop("answer_id", None)
    return {"rows": rows[:12], "notices": notices}


def time_now():
    return datetime.now(timezone.utc).timestamp()
