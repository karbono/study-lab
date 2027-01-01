"""Read-only public folder import. Authentication lives only for the current request."""
import base64
import http.client
from pathlib import Path
import re
import secrets
import shutil
import tempfile
import threading
import time
from urllib.parse import quote, unquote, urlsplit
from xml.etree import ElementTree as ET

import pages
import material_io
import reading

_slots = threading.BoundedSemaphore(2)


def safe(name):
    return (isinstance(name,str) and 0<len(name)<=240 and not name.startswith(".")
            and not re.search(r'[\\/\x00-\x1f\x7f]',name))


class Share:
    def __init__(self, link, password):
        if not isinstance(link,str) or len(link)>1024 or not isinstance(password,str) or len(password)>512:
            raise ValueError()
        url = urlsplit(link.strip())
        match = re.fullmatch(r"((?:/[a-zA-Z0-9_-]+)*?)(?:/index\.php)?/s/([a-zA-Z0-9_-]{6,128})/?",url.path)
        if (url.scheme!="https" or not re.fullmatch(r"[a-zA-Z0-9.-]+(?::443)?",url.netloc)
                or not match or url.fragment or url.query or not url.hostname):
            raise ValueError()
        self.host = url.hostname
        self.root = match[1]+"/public.php/dav/files/"+match[2]+"/"
        self.headers = {"X-Requested-With":"XMLHttpRequest", "Accept-Encoding":"identity"}
        if password:
            self.headers["Authorization"] = "Basic "+base64.b64encode(("anonymous:"+password).encode()).decode()
        self.remaining = 100
        self.files = 0
        self.deadline = time.monotonic()+7000

    def chunks(self, reply):
        while time.monotonic()<self.deadline:
            data = reply.read1(512*1024)
            if not data:
                return
            yield data
        raise ValueError("Transfer timed out")

    def request(self, parts, dest=None):
        if time.monotonic()>=self.deadline or len(parts)>16 or not all(safe(x) for x in parts):
            raise ValueError()
        path = self.root + "/".join(quote(x,safe="") for x in parts)
        conn = pages._Pinned(self.host,443,timeout=25)
        try:
            if dest is None:
                self.remaining -= 1
                if self.remaining<0:
                    raise ValueError()
                conn.request("PROPFIND",path.rstrip("/")+"/",headers={**self.headers,"Depth":"1"})
                reply = conn.getresponse()
                if reply.status!=207:
                    raise ValueError()
                raw = bytearray()
                for chunk in self.chunks(reply):
                    raw.extend(chunk)
                    if len(raw)>4_000_000:
                        raise ValueError()
                return self.entries(bytes(raw),unquote(path).rstrip("/")+"/")
            conn.request("GET",path,headers=self.headers)
            reply = conn.getresponse()
            if reply.status!=200 or "text/html" in (reply.getheader("Content-Type") or "").lower():
                raise ValueError()
            length = reply.getheader("Content-Length")
            limit = min(4*1024**3,self.budget)
            if length and not 0<int(length)<=limit:
                raise ValueError()
            total = 0
            dest.parent.mkdir(parents=True,exist_ok=True)
            with dest.open("xb") as file:
                for data in self.chunks(reply):
                    total += len(data)
                    if total>limit:
                        raise ValueError()
                    material_io.write_chunk(file,data)
            if not total or (length and int(length)!=total):
                raise ValueError()
            self.budget -= total
        finally:
            conn.close()

    def entries(self, raw, prefix):
        if len(raw)>4_000_000 or b"<!" in raw or b"\x00" in raw:
            raise ValueError()
        result = []
        for record in ET.fromstring(raw).findall("{DAV:}response"):
            href = urlsplit(record.findtext("{DAV:}href",""))
            path = unquote(href.path,errors="strict").rstrip("/")
            if not path.startswith(prefix) or (href.hostname and href.hostname!=self.host):
                continue
            name = path[len(prefix):]
            folder = record.find(".//{DAV:}resourcetype/{DAV:}collection") is not None
            if safe(name) and (folder or Path(name).suffix.lower() in reading.FILES):
                result.append(dict(name=name,folder=folder))
            if len(result)>2000:
                raise ValueError()
        return sorted(result,key=lambda x:(not x["folder"],x["name"].casefold()))

    def copy(self, parts, folder, dest):
        if folder:
            for entry in self.request(parts):
                self.copy(parts+[entry["name"]],entry["folder"],dest/entry["name"])
        else:
            self.files += 1
            if self.files>2000 or dest.suffix.lower() not in reading.FILES:
                raise ValueError()
            self.request(parts,dest)


def handle(action, body, progress):
    parts = body.get("parts",[])
    if not isinstance(parts,list) or len(parts)>16 or not all(safe(x) for x in parts):
        raise ValueError()
    share = Share(body.get("link"),body.get("password",""))
    if not _slots.acquire(blocking=False):
        raise ValueError()
    try:
        if action=="browse":
            return dict(items=share.request(parts))
        if action!="import" or not parts or type(body.get("folder")) is not bool:
            raise ValueError()
        dest = progress/".free"
        dest.mkdir(parents=True,exist_ok=True)
        name = "shared-"+secrets.token_hex(12)
        with tempfile.TemporaryDirectory(dir=dest,prefix=".shared-") as tmp:
            share.budget = min(64*1024**3,shutil.disk_usage(dest).free-256*1024**2)
            result = Path(tmp)/"material"
            share.copy(parts,body["folder"],result/parts[-1])
            if not share.files:
                raise ValueError()
            result.rename(dest/name)
        return dict(folder=name)
    except (http.client.HTTPException,ET.ParseError,LookupError) as err:
        raise ValueError() from err
    finally:
        _slots.release()
