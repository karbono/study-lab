"""Portable learning data only. Callers must review free text and distribution rights."""
import ipaddress
import json
import re
from urllib.parse import urlsplit, unquote

import importer
import library
import engine

FORMAT = "study-lab/v1"
MAX_BYTES = 16_000_000
_FIELDS = {
    "chunks": {"id","title","text","source","seconds","url"},
    "lessons": {"title","summary","sources"},
    "cards": {"question","answer","source","kind","alt","ideas"},
    "exercises": {"title","task","answer","kind","alt","ideas","source"},
}
_TOP = {*_FIELDS,"objectives","format","id","title","lang","lab"}
_PRIVATE = re.compile(
    r"(?i)(?:[\w.+-]{1,64}@[\w.-]{1,180}\.[a-z]{2,}|"
    r"(?:^|[\s\x22'(=])(?:/(?:home|users|root|private|mnt|media|srv|opt)/|"
    r"[a-z]:[\\/]|\\\\|~/|\.\./)|"
    r"\bjavascript:|(?:file|sftp|ssh|smb|data):(?:/|text/html|alert\()|"
    r"\b(?:bearer\s+\S+|(?:authorization|cookie|passwd|access[_-]?key)\s*[:=]\s*\S+)|"
    r"<\s*(?:script|iframe|object|embed|svg|html|img)\b|[\x00-\x08\x0b\x0c\x0e-\x1f])"
)
_REF = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def _check_url(value):
    if not engine._safe_url(value) or "\\" in value or any(c.isspace() for c in value):
        raise ValueError("Invalid source URL")
    url = urlsplit(value)
    if _PRIVATE.search(unquote(url.path)) or re.search(
            r"(?i)(?:^|[?&#])(?:session|sessionid|code|credential|jwt|x-amz-[^=]+)=",unquote(value)):
        raise ValueError("Private URL path or credentials")
    host = url.hostname.rstrip(".").lower()
    if (url.username is not None or not host or url.port == 0 or "%" in host
            or host.endswith((".local",".internal",".lan",".localhost",".home.arpa"))):
        raise ValueError("Private URL")
    try:
        addr = ipaddress.ip_address(host)
    except ValueError:
        if "." not in host or host.rsplit(".",1)[1].isdigit():
            raise ValueError("Local URL") from None
    else:
        if not addr.is_global:
            raise ValueError("Private address")


def _here(url,hosts):
    """The reader's own machine, with no credentials that could hide another host."""
    try:
        parts = urlsplit(url)
        return parts.hostname in hosts and parts.username is None and "\\" not in url
    except ValueError:
        return False


def _check_text(value,here=("localhost",)):
    if isinstance(value, dict):
        for v in value.values():
            _check_text(v,here)
    elif isinstance(value,list):
        for item in value:
            _check_text(item,here)
    elif isinstance(value,str):
        decoded = unquote(value)
        if (_PRIVATE.search(decoded) or engine.SECRET.search(decoded)
                or re.search(r"\b(?:10|127(?!\.0\.0\.1\b)|192\.168|172\.(?:1[6-9]|2[0-9]|3[01]))\.(?:[0-9]{1,3}\.){1,2}[0-9]{1,3}\b", decoded)):
            raise ValueError("Remove sensitive or active content before sharing")
        for url in engine.URL.findall(value):
            # Teaching text often shows http://localhost. It reveals nothing about anyone.
            if not _here(url,here):
                _check_url(url)


def _validate(data):
    if not isinstance(data,dict) or set(data)-{"synthesis","labProviders"}!=_TOP or data["format"]!=FORMAT:
        raise ValueError("Unknown course package")
    if len(json.dumps(data,ensure_ascii=False).encode()) > MAX_BYTES:
        raise ValueError("Package too large")
    if data["lab"] not in library.PROVIDERS:
        raise ValueError("Unknown provider")
    for field in library.FIELDS:
        rows = data[field]
        if not isinstance(rows,list) or len(rows) > engine.MAX_CHUNKS:
            raise ValueError("Invalid list")
        if field in _FIELDS and any(not isinstance(row,dict) or set(row)-_FIELDS[field] for row in rows):
            raise ValueError("Unexpected field")
    clean = importer._clean_pack(dict(data,meta={"id":data["id"]}))
    ids = set()
    for chunk in clean["chunks"]:
        ref = chunk["id"]
        if not _REF.fullmatch(ref) or ref in ids or not chunk["text"].strip():
            raise ValueError("Invalid excerpt")
        ids.add(ref)
        if chunk["url"]:
            _check_url(chunk["url"])
        if chunk["seconds"] is not None and not 0 <= chunk["seconds"] <= 2**31-1:
            raise ValueError("Invalid timestamp")
        chunk["source"] = ref
        chunk["url"] = chunk["url"] or ""
    if (any(c["source"] not in ids for c in clean["cards"]) or
            any(not l["sources"] or not set(l["sources"]) <= ids for l in clean["lessons"])):
        raise ValueError("Unresolved references")
    state = clean.pop("synthesis",None)
    _check_text(clean)
    if state:
        _check_text({k:v for k,v in state.items() if k not in ("labs","proposals")})
        # Exercises may mention the learner's own machine. labs.py already limits their URLs to loopback.
        _check_text([state["labs"],state["proposals"]],("localhost","127.0.0.1"))
        clean["synthesis"] = state
    return clean


def export(course):
    """Project the published catalog entry, including additions, into a strict schema."""
    if not isinstance(course,dict) or course.get("status")!="published":
        raise ValueError("Published course required")
    try:
        data = {k:course[k] for k in ("id","title","lang","lab","objectives")}
        if "labProviders" in course:
            data["labProviders"] = course["labProviders"]
        data["format"] = FORMAT
        for field, keys in _FIELDS.items():
            data[field] = [{k:row[k] for k in keys if k in row} for row in course[field]]
        for row in data["chunks"]:
            row["source"] = row["id"]
        if course.get("synthesis") and not course["synthesis"].get("legacy"):
            state = dict(course["synthesis"])
            state.pop("removed",None)
            # File names stay private. Source titles are the visible provenance.
            state = dict(state,decisions={k:v for k,v in state["decisions"].items() if k!="scope"})
            data["synthesis"] = dict(state,sections=[dict({k:v for k,v in s.items() if k!="role"},file="") for s in state["sections"]])
        clean = _validate(data)
        return {"format":FORMAT, **{k:clean[k] for k in (*_TOP,"synthesis","labProviders") if k!="format" and k in clean}}
    except (KeyError,TypeError,AttributeError,RecursionError) as exc:
        raise ValueError("Invalid course") from exc


def draft(package, course_id=None):
    """Never publish automatically or trust imported metadata, code or progress."""
    try:
        clean = _validate(package)
        if (clean.get("synthesis") or {}).get("removed"):
            raise ValueError("Invalid course package")
        if course_id is not None:
            clean["id"] = importer._id(course_id)
            clean["meta"]["id"] = clean["id"]
            clean["meta"]["tracks"] = [clean["id"]]
        return clean
    except (KeyError,TypeError,AttributeError,RecursionError) as exc:
        raise ValueError("Invalid course package") from exc
