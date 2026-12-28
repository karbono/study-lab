"""A copy of the courses, the progress and the notes in a private Git repository of the learner.

The app makes one more SSH key, only for this. It never uploads its access key, its machines,
drafts or the original material, and it refuses to push to a repository anyone can read.
"""
import json
import logging
import os
import re
import shutil
import subprocess
import threading
import time
from contextlib import contextmanager
from pathlib import Path

import covers as pictures
import machines

ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
_PART = r"[A-Za-z0-9_~][\w.~-]*"
_URLS = (re.compile(rf"(?:https?|ssh)://(?:(?P<user>[a-z_][a-z0-9_-]*)@)?(?P<host>[^/:@\s]+)(?::(?P<port>\d+))?/(?P<path>{_PART}(?:/{_PART})+)/?"),
         re.compile(rf"(?P<user>[a-z_][a-z0-9_-]*)@(?P<host>[^/:@\s]+):(?P<path>{_PART}(?:/{_PART})+)/?"))
# Identities the big sites publish. Any other one is shown for the learner to compare.
KNOWN = {"github.com":"SHA256:+DiY3wvvV6TuJJhbpZisF/zLDA0zPMSvHdkr4UvCOqU"}
SITES = ("github.com","gitlab.com","codeberg.org","bitbucket.org")
BIG = 45_000_000  # sites refuse files over 100 MB
EVERY = 1800
FOLDERS = ("courses","progress","covers")
README = """# Study Lab

Private copy of my courses, progress and notes, kept by Study Lab.
Copia privada de mis cursos, mi progreso y mis notas, hecha por Study Lab.

Keep this repository private: it holds the text of your material.
Mantén este repositorio privado: contiene el texto de tu material.
"""
lock = threading.Lock()


class BackupError(machines.MachineError):
    """Codes for the page: url, unreachable, changed, login, readonly, public, other, content, empty, nogit, unknown, busy, unsure, nothing, failed."""


def _home(folder):
    return machines._folder(folder)


def load(folder):
    try:
        data = json.loads((Path(folder)/"backup.json").read_text())
        if not isinstance(data,dict) or not isinstance(data.get("host"),str):
            return None
        data.setdefault("remote",f'ssh://{data["user"]}@{data["host"]}:{data["port"]}/{data["path"]}.git')
        return data
    except (OSError,ValueError,KeyError):
        return None


def _save(folder,data):
    machines._write(_home(folder)/"backup.json",json.dumps(data,indent=1)+"\n")


def parse(url):
    """The address people copy from the browser or from the clone button."""
    m = next((m for rule in _URLS if isinstance(url,str) and len(url)<300 and (m := rule.fullmatch(url.strip()))),None)
    if not m or not machines._HOST.fullmatch(m["host"]):
        raise BackupError("url")
    web = url.strip().startswith("http")
    port = int((not web and m.groupdict().get("port")) or 22)
    path = m["path"].removesuffix(".git")
    if not 1<=port<=65535 or ".." in path or path.endswith("/"):
        raise BackupError("url")
    user,host = (not web and m["user"]) or "git",m["host"].lower()
    # Over SSH the path is used as it was written: without a scheme it starts at the home of that user.
    remote = (f"{user}@{host}:{m['path']}" if not web and "://" not in url else
              f"ssh://{user}@{host}:{port}/{m['path'] if not web else path+'.git'}")
    return dict(user=user,host=host,port=port,path=path,remote=remote)


def _visibility(c):
    """public, private or unknown: what somebody without an account gets."""
    env = {"PATH":os.environ.get("PATH",""),"LC_ALL":"C","GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_GLOBAL":"/dev/null","GIT_CONFIG_NOSYSTEM":"1"}
    try:
        done = subprocess.run(["git","-c","http.followRedirects=false","ls-remote",f'https://{c["host"]}/{c["path"]}.git'],env=env,cwd="/",stdin=subprocess.DEVNULL,capture_output=True,text=True,errors="replace",timeout=20)
    except (OSError,subprocess.TimeoutExpired):
        return "unknown"
    if done.returncode==0:
        return "public"
    # The big sites may also say it does not exist. Anywhere else that proves nothing: the page may live in another address.
    asks = r"could not read (Username|Password)|Authentication failed|terminal prompts disabled"+("|not found|returned error: 40[14]" if c["host"] in SITES else "")
    return "private" if re.search(asks,done.stderr) else "unknown"


def _guard(c):
    """Whether it is known to be private. A server without a web cannot be asked: then the learner has to say so."""
    seen = _visibility(c)
    if seen=="public":
        raise BackupError("public")
    if seen=="unknown" and (c.get("checked") or c["host"] in SITES):
        raise BackupError("unreachable")
    return seen=="private"


def _git(folder,c,*args,timeout=180):
    home = _home(folder)
    option = machines._option
    ssh = ["ssh","-F","none","-oBatchMode=yes","-oIdentitiesOnly=yes",f"-oIdentityFile={option(home/'id_ed25519')}",
           "-oStrictHostKeyChecking=yes",f"-oUserKnownHostsFile={option(home/'known_hosts')}","-oGlobalKnownHostsFile=none","-oHostKeyAlias=study-backup",
           f'-oHostKeyAlgorithms={machines.algorithms(c["hostkey"])}',"-oCheckHostIP=no","-oUpdateHostKeys=no","-oForwardAgent=no","-oConnectTimeout=10"]
    env = {"PATH":os.environ.get("PATH",""),"HOME":str(home),"LC_ALL":"C","GIT_TERMINAL_PROMPT":"0","GIT_CONFIG_GLOBAL":"/dev/null","GIT_CONFIG_NOSYSTEM":"1",
           "GIT_SSH_COMMAND":machines.shlex.join(ssh),"GIT_SSH_VARIANT":"ssh","GIT_ALLOW_PROTOCOL":"ssh"}
    for who in ("AUTHOR","COMMITTER"):
        env |= {f"GIT_{who}_NAME":"Study Lab",f"GIT_{who}_EMAIL":"study-lab@localhost"}
    try:
        done = subprocess.run(["git","-c","core.hooksPath=/dev/null","-c","core.symlinks=false","-c","core.autocrlf=false","-c","gc.auto=200","-C",str(home/"repo"),*args],
                              env=env,stdin=subprocess.DEVNULL,capture_output=True,text=True,errors="replace",timeout=timeout)
    except FileNotFoundError:
        raise BackupError("nogit") from None
    except subprocess.TimeoutExpired:
        raise BackupError("unreachable") from None
    if done.returncode:
        text = done.stderr
        for code,rule in (("changed","Host key verification failed|HOST IDENTIFICATION|no matching host key"),
                          ("readonly","(?i)read.only|not allowed to push|protected branch|denied to deploy|write access.*not granted"),
                          ("login","(?i)Permission denied|not found|does not exist|not appear to be a git|access rights"),
                          ("unreachable","(?i)Could not resolve|timed out|refused|unreachable|Connection closed|hung up")):
            if re.search(rule,text):
                raise BackupError(code)
        logging.warning("Backup: git %s: %s",args[0],text[:300])
        raise BackupError("failed")
    return done.stdout


def _remote(folder,c):
    """Bring what the repository has. Returns its commit, or nothing if it is empty."""
    repo = _home(folder)/"repo"
    if not (repo/".git").is_dir():
        repo.mkdir(exist_ok=True)
        _git(folder,c,"init","-q","-b","main")
    url = c["remote"]
    heads = [x.split("\t") for x in _git(folder,c,"ls-remote","--symref",url,"HEAD","refs/heads/*",timeout=40).splitlines()]
    if not any(len(x)==2 and x[1].startswith("refs/heads/") for x in heads):
        return None,"main"
    names = [x[1].removeprefix("refs/heads/") for x in heads if x[1].startswith("refs/heads/") and not x[0].startswith("ref:")]
    first = next((x[0].removeprefix("ref: refs/heads/") for x in heads if x[0].startswith("ref: refs/heads/")),names[0])
    branch = first if first in names else names[0]
    _git(folder,c,"fetch","-q","--no-tags",url,"+refs/heads/"+branch+":refs/remotes/copy")
    return _git(folder,c,"rev-parse","refs/remotes/copy").strip(),branch


def _head(folder,c):
    try:
        return _git(folder,c,"rev-parse","--verify","-q","HEAD").strip()
    except BackupError as e:
        if str(e)=="nogit":
            raise
        return None


def _includes(folder,c,old,new):
    try:
        _git(folder,c,"merge-base","--is-ancestor",old,new)
        return True
    except BackupError:
        return False


def _plain(path):
    return path.is_file() and not path.is_symlink()


def _added(parts):
    """What was added to a course after publishing it, and its reviews. The rest of the hidden files stay out."""
    return len(parts)==2 and parts[0]==".materials" and re.fullmatch(r"(?:batch|revision)-\d+-[0-9a-f]+\.json",parts[1])


def _gather(courses,progress,covers):
    """{place in the copy: file}. A closed list of places, so secrets cannot slip in."""
    found = {}
    for folder in sorted(courses.iterdir()) if courses.is_dir() else ():
        if ID.fullmatch(folder.name) and folder.is_dir() and not folder.is_symlink():
            for path in sorted(folder.rglob("*")):
                parts = path.relative_to(folder).parts
                if _plain(path) and (_added(parts) or not any(x.startswith(".") for x in parts)) and path.suffix!=".lock" and not any(p.is_symlink() for p in path.parents if p!=folder and folder in p.parents):
                    found["/".join(("courses",folder.name,*parts))] = path
    for path in sorted(progress.glob("*.json")) if progress.is_dir() else ():
        if ID.fullmatch(path.stem) and _plain(path):
            found["progress/"+path.name] = path
    # Each course has a folder with its pictures and the one that was chosen.
    for folder in sorted(covers.iterdir()) if covers.is_dir() else ():
        if ID.fullmatch(folder.name) and folder.is_dir() and not folder.is_symlink():
            for path in sorted(folder.iterdir()):
                if (path.name=="cover.json" or pictures.NAME.fullmatch(path.name)) and _plain(path):
                    found[f"covers/{folder.name}/{path.name}"] = path
    return found


def _owner(name):
    """The course a place of the copy belongs to."""
    return name.split("/")[1].removesuffix(".json")


def connect(folder,url):
    """First step: which site it is and the key to leave there."""
    if not shutil.which("git"):
        raise BackupError("nogit")
    c = parse(url)
    c["checked"] = _guard(c)
    try:
        c |= machines.scan(c["host"],c["port"])
    except machines.MachineError:
        raise BackupError("unreachable") from None
    if KNOWN.get(c["host"],c["fingerprint"])!=c["fingerprint"]:
        raise BackupError("changed")
    with _alone():
        old = load(folder)
        if old and (old["host"],old["path"])==(c["host"],c["path"]):
            c |= {k:old[k] for k in ("restoring","files","sure") if k in old and (k!="sure" or old["remote"]==c["remote"])}
        else:
            shutil.rmtree(_home(folder)/"repo",ignore_errors=True)
        machines.public_key(folder)
        machines._write(_home(folder)/"known_hosts",f'study-backup {c["hostkey"]}\n')
        _save(folder,dict(c,on=False,last=0,error=""))


@contextmanager
def _alone():
    if not lock.acquire(blocking=False):
        raise BackupError("busy")
    try:
        yield
    finally:
        lock.release()


def save(folder,places,sure=False):
    """Copy what changed and push it. It never forces: another copy is never overwritten."""
    c = load(folder)
    if not c:
        raise BackupError("unknown")
    with _alone():
        try:
            c["checked"] = _guard(c)
            c["sure"] = bool(sure or c.get("sure"))
            if not c["checked"] and not c["sure"]:
                raise BackupError("unsure")
            if c.get("restoring"):
                raise BackupError("half")  # part of the copy is still only there
            _upload(folder,c,places)
        except Exception as e:
            _save(folder,dict(c,error=str(e) if isinstance(e,machines.MachineError) else "failed"))
            raise


def _upload(folder,c,places):
    import catalog as registry
    version = registry.deletion_version()
    deleted = registry.erased()
    found = _gather(*places)
    if registry.deletion_version()!=version:
        raise BackupError("busy")  # the names alone cannot detect reuse during the scan
    # What is being deleted, or was while the files were listed, is not copied again.
    leaving = {k for k,left in deleted.items() if left}
    # An earlier deletion of a name now in use cannot authorise an empty copy.
    confirmed = deleted.keys()-registry.metadata.keys()
    found = {name:path for name,path in found.items() if _owner(name) not in leaving}
    if not found and c.get("files") and not (_head(folder,c) and all(_owner(x) in confirmed for x in
            _git(folder,c,"ls-tree","-r","-z","--name-only",_head(folder,c),"--",*FOLDERS).split("\0") if x)):
        raise BackupError("nothing")  # a disk that is not there must not empty the copy
    (_home(folder)/"repo/.git/index.lock").unlink(missing_ok=True)  # left by a save that was cut short
    there,branch = _remote(folder,c)
    head,repo = _head(folder,c),_home(folder)/"repo"
    if there and not (head and _includes(folder,c,there,head)):
        files = [x for x in _git(folder,c,"ls-tree","--name-only",there).split("\n") if x]
        if "study-lab.json" in files:
            raise BackupError("other")  # a copy made by another installation
        if not all(re.match(r"(?i)(readme|licen[sc]e|\.gitignore|\.gitattributes)",x) for x in files):
            raise BackupError("content")
        _git(folder,c,"reset","-q","--hard",there)  # a new repository with its first README
        head = there
    skipped = [name for name,path in found.items() if path.stat().st_size>BIG]
    for name in FOLDERS:
        shutil.rmtree(repo/name,ignore_errors=True)
    for name,path in found.items():
        (repo/name).parent.mkdir(parents=True,exist_ok=True)
        if name not in skipped:
            shutil.copyfile(path,repo/name)
        elif head and _git(folder,c,"ls-tree","--name-only",head,"--",name).strip():
            _git(folder,c,"checkout","-q",head,"--",name)  # its last version that fitted stays in the copy
    (repo/"study-lab.json").write_text('{"format":1}\n')
    if not (repo/"README.md").exists():
        (repo/"README.md").write_text(README)
    _git(folder,c,"add","-A","-f","--","study-lab.json","README.md",*(x for x in FOLDERS if (repo/x).is_dir()))
    _git(folder,c,"add","-u")
    if _git(folder,c,"status","--porcelain","--untracked-files=no").strip():
        _git(folder,c,"commit","-q","-m",time.strftime("Study Lab %Y-%m-%d %H:%M"))
    if _head(folder,c)!=there:
        _git(folder,c,"push","-q",c["remote"],"HEAD:refs/heads/"+branch,timeout=600)
    _save(folder,dict(c,on=True,last=int(time.time()),error="",files=len(found)-len(skipped),skipped=skipped[:20]))
    registry.forget_gone(deleted.keys()-leaving,version)


def restore(folder,places,welcome):
    """Bring back what is missing here. What already exists is never replaced. Returns (brought, kept)."""
    c = load(folder)
    if not c:
        raise BackupError("unknown")
    with _alone():
        there,_ = _remote(folder,c)
        if not there or "study-lab.json" not in _git(folder,c,"ls-tree","--name-only",there).split("\n"):
            raise BackupError("empty")
        _save(folder,dict(c,restoring=True))  # until it ends, nothing is uploaded from here
        _git(folder,c,"reset","-q","--hard",there)
        repo = _home(folder)/"repo"
        courses,progress,covers = places
        brought,kept = [],[]
        # The same closed list of places decides what may come in.
        found = _gather(repo/"courses",repo/"progress",repo/"covers")
        import catalog as registry
        # Set aside or deleted on purpose: a saved copy must not bring it back, nor what it had.
        gone = registry.erased()
        out = {name for name in found if registry.is_retired(_owner(name)) or _owner(name) in gone}
        found = {name:path for name,path in found.items() if name not in out}
        for ident in sorted({name.split("/")[1] for name in found if name.startswith("courses/")}):
            if (courses/ident).exists():
                kept.append(ident)
                continue
            temporary = courses/(".restore-"+ident)
            shutil.rmtree(temporary,ignore_errors=True)
            for name,path in found.items():
                if name.startswith(f"courses/{ident}/"):
                    to = temporary/name.split("/",2)[2]
                    to.parent.mkdir(parents=True,exist_ok=True)
                    shutil.copyfile(path,to)
            os.replace(temporary,courses/ident)
            brought.append(ident)
        for name,path in found.items():
            if name.startswith("progress/") and not (progress/path.name).exists():
                progress.mkdir(mode=0o700,parents=True,exist_ok=True)
                machines._write(progress/path.name,"") if path.stat().st_size==0 else _bring(path,progress/path.name)
            elif name.startswith("covers/"):
                to = covers/name.partition("/")[2]
                if not to.exists() and not to.parent.is_symlink():
                    covers.mkdir(mode=0o700,parents=True,exist_ok=True)
                    to.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
                    _bring(path,to)
        for ident in brought:
            welcome(ident)
        _save(folder,dict(c,on=True,last=int(time.time()),error="",restoring=False))
        return brought,kept


def _bring(path,to):
    temporary = to.with_name("."+to.name+".restore")
    shutil.copyfile(path,temporary)
    os.replace(temporary,to)


def status(folder):
    c = load(folder)
    out = {"available":bool(shutil.which("git")),"connected":bool(c)}
    if c:
        key = machines.public_key(folder)+" study-lab-backup"
        out |= {k:c.get(k) for k in ("host","path","fingerprint","on","last","error","files","skipped","checked","sure")}
        out |= {"key":key,"known":c["fingerprint"]==KNOWN.get(c["host"]),"busy":lock.locked(),
                "settings":f'https://github.com/{c["path"]}/settings/keys/new' if c["host"]=="github.com" else ""}
    return out


def act(folder,places,body,welcome):
    action = body.get("action")
    if action=="connect":
        connect(folder,body.get("url"))
    elif action=="save":
        save(folder,places,body.get("sure") is True)
    elif action=="restore":
        brought,kept = restore(folder,places,welcome)
        return dict(status(folder),brought=brought,kept=kept)
    elif action=="forget":
        with _alone():
            for name in ("backup.json","known_hosts"):
                (Path(folder)/name).unlink(missing_ok=True)
            shutil.rmtree(Path(folder)/"repo",ignore_errors=True)
    else:
        raise BackupError("unknown")
    return status(folder)


def watch(folder,places,every=EVERY):
    """Keep the copy up to date while the app runs."""
    def loop():
        while True:
            time.sleep(every)
            try:
                if (load(folder) or {}).get("on"):
                    save(folder,places)
            except BackupError as e:
                logging.warning("Backup: %s",e)
            except Exception:
                import reports
                reports.failure("backup")
                logging.exception("Backup")
    threading.Thread(target=loop,daemon=True).start()
