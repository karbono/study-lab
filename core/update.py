"""New versions of Study Lab, installed from the page.

The container has no access to Docker or to the computer. A version is a signed package that is
unpacked next to the progress and tried apart before it is used. core/start.py runs it, and goes
back to the one before if it does not answer. Courses, progress and keys are not part of it.
"""
import hashlib
import json
import logging
import os
from pathlib import Path
import re
import shutil
import socket
import subprocess
import sys
import tarfile
import tempfile
import threading
import time
import urllib.error
import urllib.request

CODE = Path(__file__).resolve().parents[1]
# The folder with the data: the one of the image, also when a newer version runs from elsewhere.
BASE = Path(os.getenv("STUDY_BASE") or CODE)
PLACE = Path(os.getenv("STUDY_PROGRESS_DIR",BASE/"progress"))/".app"
OFFICIAL = "https://github.com/karbono/study-lab/releases/latest/download"
SOURCE = os.getenv("STUDY_UPDATE_SOURCE") or OFFICIAL
# Whoever publishes signs with the other half of this key.
SIGNER = "study-lab ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIB2EaQNaaUX/0Lqr0PyJn/2whOoRAp4DYiIUvUekb0z+"
RUNTIME = 2  # what the image offers: programs and Python packages. A version may ask for a newer one.
MAX_SIZE,MAX_FILES = 60_000_000,4000
EVERY = 24*3600
RESTART = 75  # code with which the server asks core/start.py to start again
_VERSION = re.compile(r"(\d{1,4})\.(\d{1,4})\.(\d{1,4})")
_lock = threading.Lock()
_state = {"step":"","error":""}


class UpdateError(ValueError):
    """Its text is a code the page explains: offline, signature, runtime, broken, space, busy, latest."""


def number(text):
    m = _VERSION.fullmatch(text) if isinstance(text,str) else None
    return tuple(map(int,m.groups())) if m else (0,0,0)


def version(folder=CODE):
    try:
        text = (Path(folder)/"core"/"VERSION").read_text().strip()
        return text if number(text)!=(0,0,0) else "0.0.0"
    except OSError:
        return "0.0.0"


def _read(name,place=None):
    try:
        data = json.loads(((place or PLACE)/name).read_text())
        return data if isinstance(data,dict) else {}
    except (OSError,ValueError):
        return {}


def _write(name,data,place=None):
    place = place or PLACE
    place.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=place,delete=False) as tmp:
        json.dump(data,tmp,ensure_ascii=False,indent=1)
    os.replace(tmp.name,place/name)


# ---- which version runs ----
def installed(place=None):
    """{version: folder} of what was unpacked from the page."""
    place = place or PLACE
    try:
        found = [d for d in place.iterdir() if number(d.name)!=(0,0,0) and (d/"core"/"server.py").is_file() and version(d)==d.name]
    except OSError:
        return {}
    return {d.name:d for d in found}


def choose(image,place=None):
    """The folder to run. The image wins when it is as new: somebody rebuilt it."""
    wanted,own = _read("current.json",place).get("version"),version(image)
    folder = installed(place).get(wanted)
    return folder if folder and number(wanted)>number(own) else Path(image)


def hop(file):
    """For the orders of the terminal, which start in the image: go on in the version that is running."""
    image = Path(file).resolve().parents[1]
    if os.getenv("STUDY_BASE"):
        return
    folder = choose(image)
    if folder!=image:
        os.environ["STUDY_BASE"] = str(image)
        os.execv(sys.executable,[sys.executable,str(folder/Path(file).resolve().relative_to(image)),*sys.argv[1:]])


# ---- looking for a new one ----
def _get(name,limit):
    if SOURCE.startswith("/"):
        try:
            with open(Path(SOURCE)/name,"rb") as f:
                data = f.read(limit+1)
        except OSError:
            raise UpdateError("offline") from None
    else:
        if not SOURCE.startswith("https://"):
            raise UpdateError("offline")
        try:
            # Nothing about this installation travels: not even its version.
            with urllib.request.urlopen(urllib.request.Request(SOURCE.rstrip("/")+"/"+name,headers={"User-Agent":"study-lab"}),timeout=30) as answer:
                if not answer.url.startswith("https://"):
                    raise UpdateError("offline")
                data = answer.read(limit+1)
        except urllib.error.HTTPError as error:
            raise UpdateError("latest" if error.code==404 else "offline") from None
        except (OSError,ValueError):
            raise UpdateError("offline") from None
    if len(data)>limit:
        raise UpdateError("broken")
    return data


def signed(data,signature,signer=None):
    """Whether our key signed exactly these bytes."""
    with tempfile.TemporaryDirectory() as folder:
        who,sig = Path(folder)/"who",Path(folder)/"sig"
        who.write_text((signer or SIGNER)+"\n")
        sig.write_bytes(signature)
        try:
            return subprocess.run(["ssh-keygen","-Y","verify","-f",str(who),"-I","study-lab","-n","study-lab-release","-s",str(sig)],input=data,capture_output=True,timeout=20).returncode==0
        except (OSError,subprocess.TimeoutExpired):
            return False


def fetch():
    """The description of the latest version, only if it is signed."""
    raw = _get("release.json",200_000)
    if not signed(raw,_get("release.json.sig",5000)):
        raise UpdateError("signature")
    try:
        row = json.loads(raw)
        clean = dict(version=row["version"],date=str(row["date"])[:10],runtime=int(row["runtime"]),sha256=row["sha256"],size=int(row["size"]),notes={k:[str(x)[:300] for x in row["notes"].get(k,[])][:20] for k in ("es","en")})
        if number(clean["version"])==(0,0,0) or not re.fullmatch("[0-9a-f]{64}",clean["sha256"]) or not 0<clean["size"]<=MAX_SIZE:
            raise ValueError()
    except (ValueError,KeyError,TypeError,AttributeError):
        raise UpdateError("broken") from None
    return clean


def enabled():
    return os.getenv("STUDY_UPDATES")!="0"


def allowed():
    """Whether this installation can change its version by itself."""
    if os.getenv("STUDY_LAUNCHER")!="1" or not enabled():
        raise UpdateError("manual")


def check(force=False):
    """Ask once a day, and when somebody presses the button."""
    seen = _read("latest.json")
    if not enabled() or not force and time.time()-seen.get("asked",0)<EVERY:
        return seen
    try:
        seen = dict(fetch(),asked=time.time())
    except UpdateError as error:
        # Without a published version there is nothing to tell. The rest is tried again tomorrow, or with the button.
        seen = dict(seen,asked=time.time())
        _write("latest.json",seen)
        if force and str(error)!="latest":
            raise
        return seen
    _write("latest.json",seen)
    return seen


def private_version(base):
    """A local build label never participates in signed release comparisons."""
    try:
        label = (CODE/"core"/"PRIVATE_VERSION").read_text(encoding="ascii").strip()
    except (OSError, UnicodeError):
        return ""
    return label if re.fullmatch(re.escape(base)+r"\.[1-9][0-9]{0,8}",label) else ""


def private_notes():
    """Optional changelog for a local private build (flat list or grouped sections). Never part of signed releases."""
    try:
        data = json.loads((CODE/"core"/"PRIVATE_NOTES.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeError, ValueError):
        return {}
    if not isinstance(data, dict):
        return {}
    out = {}
    for lang in ("es", "en"):
        raw = data.get(lang)
        if not isinstance(raw, list):
            continue
        sections, flat = [], []
        for entry in raw:
            if isinstance(entry, str) and entry.strip():
                flat.append(entry.strip())
            elif isinstance(entry, dict) and isinstance(entry.get("title"), str) and isinstance(entry.get("items"), list):
                items = [x.strip() for x in entry["items"] if isinstance(x, str) and x.strip()][:12]
                if entry["title"].strip() and items:
                    sections.append({"title": entry["title"].strip(), "items": items})
        if sections:
            out[lang] = sections[:12]
        elif flat:
            out[lang] = flat[:20]
    return out


def status():
    """For the page."""
    seen,now,current = _read("latest.json"),version(),_read("current.json")
    priv = private_version(now)
    new = seen if number(seen.get("version"))>number(now) else None
    older = [v for v in installed() if number(v)<number(now)] if CODE!=BASE else []
    return dict(version=now,privateVersion=priv,privateNotes=private_notes() if priv else {},latest=dict({k:new[k] for k in ("version","date","notes","size")},rebuild=new["runtime"]>RUNTIME) if new else None,asked=seen.get("asked",0),enabled=enabled(),
                automatic=os.getenv("STUDY_LAUNCHER")=="1",previous=max(older,key=number) if older else version(BASE) if CODE!=BASE else "",
                failed=current.get("failed",""),official=SOURCE==OFFICIAL,**_state)


# ---- installing ----
def unpack(raw,folder):
    """Only plain files of the application, and nothing outside its folder."""
    with tempfile.TemporaryFile() as f:
        f.write(raw)
        f.seek(0)
        try:
            with tarfile.open(fileobj=f,mode="r:gz") as tar:
                rows,total = [],0
                for m in tar:
                    total += m.size
                    if not (m.isfile() or m.isdir()) or not re.fullmatch(r"(?:core|providers|examples)(?:/[\w@+.-]+)*",m.name) or ".." in m.name.split("/") or total>4*MAX_SIZE or len(rows)>=MAX_FILES:
                        raise UpdateError("broken")
                    rows.append(m)
                tar.extractall(folder,rows,filter="data")
        except (tarfile.TarError,EOFError,OSError) as error:
            raise UpdateError("space" if isinstance(error,OSError) and error.errno==28 else "broken") from None
    # An edition with courses of its own is not replaced by one without them.
    if any((CODE/"core"/"web"/x).exists() and not (Path(folder)/"core"/"web"/x).exists() for x in ("app.js","logic.js")):
        raise UpdateError("broken")


def tried(folder,seconds=40):
    """Start it apart, with empty data and on another port, and see whether it answers."""
    with tempfile.TemporaryDirectory() as empty, socket.socket() as s:
        s.bind(("127.0.0.1",0))
        port = s.getsockname()[1]
        s.close()
        # What this installation is connected to does not take part in the trial.
        env = {k:v for k,v in os.environ.items() if not k.startswith(("STUDY_","RHCSA_"))}
        env.update(STUDY_BASE=empty,STUDY_API_TOKEN="only-for-this-trial-0000",STUDY_UPDATES="0")
        server = subprocess.Popen([sys.executable,str(Path(folder)/"core"/"server.py"),str(port)],env=env,cwd=empty,stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
        try:
            return answers(port,server,seconds)
        finally:
            server.kill()
            server.wait()


def answers(port,server,seconds,host="127.0.0.1"):
    # This computer answers itself: a proxy of the environment has nothing to do here.
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    end = time.monotonic()+seconds
    while time.monotonic()<end and server.poll() is None:
        try:
            with ask(urllib.request.Request(f"http://{host}:{port}/login.html",headers={"Host":"localhost"}),timeout=3) as r:
                if r.status==200 and server.poll() is None:
                    return True
        except (OSError,ValueError):
            time.sleep(0.4)
    return False


def _step(name,error=""):
    _state.update(step=name,error=error)


def install(done=None):
    """Bring the latest version, check it, try it and leave it ready. `done` starts the application again."""
    allowed()
    if not _lock.acquire(blocking=False):
        raise UpdateError("busy")
    new = None
    try:
        _step("download")
        row = fetch()
        if number(row["version"])<=number(version()):
            raise UpdateError("latest")
        if row["runtime"]>RUNTIME:
            raise UpdateError("runtime")
        PLACE.mkdir(mode=0o700,parents=True,exist_ok=True)
        # What was left by an update that a power cut stopped. Only one runs at a time.
        for left in PLACE.glob(".new-*"):
            shutil.rmtree(left,ignore_errors=True) if left.is_dir() else left.unlink(missing_ok=True)
        if shutil.disk_usage(PLACE).free<row["size"]*6+50_000_000:
            raise UpdateError("space")
        raw = _get("study-lab.tar.gz",MAX_SIZE)
        if len(raw)!=row["size"] or hashlib.sha256(raw).hexdigest()!=row["sha256"]:
            raise UpdateError("broken")
        _step("try")
        new = Path(tempfile.mkdtemp(prefix=".new-",dir=PLACE))
        unpack(raw,new)
        if version(new)!=row["version"] or not tried(new):
            raise UpdateError("broken")
        _step("save")
        _keep(row["version"])
        target = PLACE/row["version"]
        shutil.rmtree(target,ignore_errors=True)
        new.chmod(0o700)
        new.rename(target)
        before = version()
        _write("current.json",dict(version=row["version"],before=before,trial=True))
        for name,folder in installed().items():
            if name not in (row["version"],before):
                shutil.rmtree(folder,ignore_errors=True)
        _step("restart")
        if done:
            done()
    except UpdateError as error:
        _step("",str(error))
        raise
    except OSError:
        _step("","space")
        raise UpdateError("space") from None
    except Exception:  # whatever it is, the page must not wait for ever
        logging.exception("Update")
        _step("","broken")
        raise UpdateError("broken") from None
    finally:
        if new:
            shutil.rmtree(new,ignore_errors=True)
        _lock.release()


def _keep(name):
    """A copy of the progress before changing, in case the new version had to be left."""
    target = PLACE/"before.tar.gz"
    with tempfile.NamedTemporaryFile(dir=PLACE,prefix=".new-",delete=False) as tmp:
        try:
            with tarfile.open(fileobj=tmp,mode="w:gz") as tar:
                for f in sorted(PLACE.parent.glob("*.json")):
                    if f.is_file() and not f.is_symlink():
                        tar.add(f,f.name)
        except BaseException:
            os.unlink(tmp.name)
            raise
    os.replace(tmp.name,target)


def back(done=None):
    """Return to the version before. The progress stays as it is."""
    allowed()
    if not _lock.acquire(blocking=False):
        raise UpdateError("busy")
    try:
        to = status()["previous"]
        if not to:
            raise UpdateError("latest")
        _write("current.json",dict(version=to,before=version(),trial=False))
        _step("restart")
    finally:
        _lock.release()
    if done:
        done()
