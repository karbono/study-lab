"""Reddit with the key of whoever owns this copy. Without it, nothing is asked and the page offers to search there in the browser.

Since November 2025 Reddit only gives keys to applications it has approved by hand. Its texts are not free: title and link."""
from pathlib import Path
from urllib import error, parse, request
import base64
import http.client
import json
import os
import re
import tempfile
import threading
import time

import asked

AGENT = "server:study-lab:1.0 (self-hosted)"
TOKEN = "https://www.reddit.com/api/v1/access_token"
FIND = "https://oauth.reddit.com/search"
_lock = threading.Lock()
_pass = {}  # the pass of an hour that Reddit lends for a key


class RedditError(ValueError):
    """Why it did not work, in one word the page can explain."""


class _Stay(request.HTTPRedirectHandler):
    def redirect_request(self,*args):
        return None


_opener = request.build_opener(_Stay)


def page(topic):
    """Where to look by hand, with the session of the browser."""
    return "https://www.reddit.com/search/?"+parse.urlencode({"q":topic,"type":"posts"})


def load(place):
    try:
        path = Path(place)
        kept = json.loads(path.read_text()) if path.is_file() and not path.is_symlink() else {}
        return kept if kept.get("id") and kept.get("secret") else {}
    except (OSError,ValueError,AttributeError):
        return {}


def _call(url,headers,data=None):
    try:
        with _opener.open(request.Request(url,data=data,headers={"User-Agent":AGENT,**headers}),timeout=12) as reply:
            raw = reply.read(2_000_001)
    except error.HTTPError as problem:
        raise RedditError({401:"key",403:"refused",429:"wait"}.get(problem.code,"down")) from None
    except (OSError,http.client.HTTPException):
        raise RedditError("down") from None
    try:
        return json.loads(raw[:2_000_000])
    except ValueError:
        raise RedditError("down") from None


def _token(ident,secret):
    with _lock:
        kept = _pass.get((ident,secret))
        if kept and kept[1]>time.time():
            return kept[0]
    basic = base64.b64encode(f"{ident}:{secret}".encode()).decode()
    told = _call(TOKEN,{"Authorization":"Basic "+basic,"Content-Type":"application/x-www-form-urlencoded"},b"grant_type=client_credentials")
    token = told.get("access_token") if isinstance(told,dict) else None
    if not isinstance(token,str) or not token:
        raise RedditError("key")
    with _lock:
        _pass.clear()
        _pass[(ident,secret)] = token,time.time()+min(3000,int(told.get("expires_in") or 600)-60)
    return token


def connect(place,ident,secret):
    """Try the key and keep it. It never goes back to the page."""
    ident,secret = str(ident or "").strip(),str(secret or "").strip()
    if not re.fullmatch(r"[\w-]{10,60}",ident) or not re.fullmatch(r"[\w-]{10,80}",secret):
        raise RedditError("shape")
    _token(ident,secret)
    path = Path(place)
    path.parent.mkdir(parents=True,exist_ok=True)
    fd,name = tempfile.mkstemp(dir=path.parent,prefix=".reddit-")  # mode 0600
    try:
        with os.fdopen(fd,"w") as f:
            json.dump(dict(id=ident,secret=secret),f)
        os.replace(name,path)
    finally:
        Path(name).unlink(missing_ok=True)


def forget(place):
    Path(place).unlink(missing_ok=True)
    with _lock:
        _pass.clear()


def search(place,ways,lang="es"):
    kept = load(place)
    if not kept:
        return []
    def ask():
        return _call(FIND+"?"+parse.urlencode({"q":" ".join(ways[0]),"type":"link","sort":"relevance","limit":25,"raw_json":1}),
                     {"Authorization":"Bearer "+_token(kept["id"],kept["secret"])})
    try:
        told = ask()
    except RedditError as problem:
        if str(problem)!="key":
            raise
        with _lock:
            _pass.clear()  # the pass ended before its hour: once more with a new one
        told = ask()
    rows = []
    for x in ((told.get("data") or {}).get("children") or []) if isinstance(told,dict) else []:
        post = x.get("data") if isinstance(x,dict) else None
        if not isinstance(post,dict) or post.get("over_18") or not re.fullmatch(r"/r/[\w-]+/comments/\w+/[^\s?#]*",str(post.get("permalink"))):
            continue
        if asked.share(str(post.get("title")),ways)<.5:
            continue
        rows.append(dict(group="forums",site="reddit",title=" ".join(str(post["title"]).split())[:200],url="https://www.reddit.com"+post["permalink"],author="",licence="",terms="",
                         copy=False,date=time.strftime("%Y",time.gmtime(post["created_utc"])) if isinstance(post.get("created_utc"),(int,float)) else "",note="",excerpt="",stale=False,kind="community",
                         score=int(post.get("score") or 0),accepted=False,why=("Conversación en " if lang=="es" else "Conversation in ")+"r/"+post["permalink"].split("/")[2]+"."))
    return rows[:8]
