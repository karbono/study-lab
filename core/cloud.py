"""Portable ZIP backup and WebDAV sync (Nextcloud, ownCloud, Koofr, etc.).

Reuses the closed list of folders from ``backup`` (courses, progress, covers and
added ``.materials`` batches/revisions). Never stores secrets, drafts, access
keys, machines or original source files.
"""
import base64
import hashlib
import ipaddress
import json
import logging
import os
import re
import shutil
import tempfile
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from contextlib import contextmanager
from pathlib import Path

import backup
import machines

ARCHIVE_NAME = "study-lab-backup-latest.zip"
CONFIG_FILE = "cloud.json"
MAX_RESTORE_BYTES = 500 * 1024 * 1024  # compressed download limit
MAX_UNCOMPRESSED_BYTES = 1024 * 1024 * 1024  # total extracted bytes limit
MAX_MEMBER_BYTES = backup.BIG
MAX_ARCHIVE_FILES = 25_000
_LOCAL_HOSTS = {"localhost", "127.0.0.1", "::1"}
_DAV_TIMEOUT = 120
_lock = threading.Lock()


class CloudError(machines.MachineError):
    """Codes for the UI: url, insecure, login, unreachable, empty, invalid, nothing, busy, failed."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_OPENER = urllib.request.build_opener(_NoRedirect)


def _home(folder):
    return machines._folder(folder)


def _config_path(folder):
    return Path(folder) / CONFIG_FILE


def load(folder):
    try:
        data = json.loads(_config_path(folder).read_text(encoding="utf-8"))
        if not isinstance(data, dict) or not isinstance(data.get("url"), str):
            return None
        return data
    except (OSError, ValueError):
        return None


def _save(folder, data):
    machines._write(_home(folder) / CONFIG_FILE, json.dumps(data, indent=1) + "\n")


@contextmanager
def _alone():
    if not _lock.acquire(blocking=False):
        raise CloudError("busy")
    try:
        yield
    finally:
        _lock.release()


def _is_loopback(host):
    if host.lower() in _LOCAL_HOSTS:
        return True
    try:
        return ipaddress.ip_address(host).is_loopback
    except ValueError:
        return False


def parse_url(raw):
    """Validate and normalize a WebDAV folder URL. Rejects embedded credentials and non-HTTPS (except loopback)."""
    if not isinstance(raw, str):
        raise CloudError("url")
    text = raw.strip()
    if not text or len(text) > 500:
        raise CloudError("url")
    try:
        parsed = urllib.parse.urlsplit(text)
    except ValueError:
        raise CloudError("url")
    scheme = (parsed.scheme or "").lower()
    if scheme not in ("http", "https"):
        raise CloudError("url")
    if parsed.username or parsed.password:
        raise CloudError("url")
    if parsed.query or parsed.fragment:
        raise CloudError("url")
    host = (parsed.hostname or "").lower()
    if not host:
        raise CloudError("url")
    if scheme == "http" and not _is_loopback(host):
        raise CloudError("insecure")
    try:
        port = parsed.port
    except ValueError:
        raise CloudError("url")
    if port is not None and not (1 <= port <= 65535):
        raise CloudError("url")
    path = parsed.path or "/"
    if ".." in path.split("/"):
        raise CloudError("url")
    if not path.endswith("/"):
        path += "/"
    netloc = parsed.netloc
    return urllib.parse.urlunsplit((scheme, netloc, path, "", ""))


def _auth_header(user, password):
    token = f"{user}:{password}".encode("utf-8")
    return "Basic " + base64.b64encode(token).decode("ascii")


def _request(url, method, user, password, data=None, headers=None, timeout=_DAV_TIMEOUT):
    req_headers = {"Authorization": _auth_header(user, password), "User-Agent": "Study-Lab-Backup"}
    if headers:
        req_headers.update(headers)
    req = urllib.request.Request(url, data=data, headers=req_headers, method=method)
    try:
        return _OPENER.open(req, timeout=timeout)
    except urllib.error.HTTPError as e:
        code = e.code
        e.close()
        if code in (401, 403):
            raise CloudError("login") from None
        if code == 404:
            raise CloudError("empty") from None
        if 300 <= code < 400:
            raise CloudError("url") from None
        raise CloudError("failed") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise CloudError("unreachable") from None


def _ensure_folder(base_url, user, password):
    """Create the target WebDAV folder if it does not exist yet (ignores 201/405/409 when already present)."""
    req = urllib.request.Request(
        base_url,
        headers={"Authorization": _auth_header(user, password), "User-Agent": "Study-Lab-Backup"},
        method="MKCOL",
    )
    try:
        with _OPENER.open(req, timeout=30):
            return
    except urllib.error.HTTPError as e:
        code = e.code
        e.close()
        if code in (200, 201, 204, 301, 405):
            return
        if code in (401, 403):
            raise CloudError("login") from None
        if code == 409:
            raise CloudError("url") from None
        raise CloudError("failed") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise CloudError("unreachable") from None


def collect(places):
    """Gather backup files respecting catalog deletions. Returns (found, leaving)."""
    import catalog as registry

    version = registry.deletion_version()
    deleted = registry.erased()
    found = backup._gather(*places)
    if registry.deletion_version() != version:
        raise CloudError("busy")
    leaving = {k for k, left in deleted.items() if left}
    found = {name: path for name, path in found.items() if backup._owner(name) not in leaving}
    return found, leaving


def build_archive(places, dest_path=None):
    """Create a portable ZIP of courses, progress, covers and added materials.

    Returns ``(path, files_count, skipped_list)``. Caller owns ``path`` and should unlink it.
    """
    found, _ = collect(places)
    if not found:
        raise CloudError("nothing")
    skipped = []
    included = []
    total_bytes = 0
    for name, path in sorted(found.items()):
        try:
            size = path.stat().st_size
        except OSError:
            continue
        if size > MAX_MEMBER_BYTES:
            skipped.append(name)
            continue
        included.append((name, path))
        total_bytes += size
    if not included:
        raise CloudError("nothing")
    if total_bytes > MAX_UNCOMPRESSED_BYTES:
        raise CloudError("large")

    if dest_path is None:
        fd, raw_path = tempfile.mkstemp(prefix="study-lab-export-", suffix=".zip")
        os.close(fd)
        target = Path(raw_path)
    else:
        target = Path(dest_path)

    manifest = {
        "format": 1,
        "created": int(time.time()),
        "files": len(included),
        "skipped": skipped[:50],
    }
    try:
        with zipfile.ZipFile(target, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("study-lab.json", json.dumps(manifest, indent=1) + "\n")
            zf.writestr("README.md", backup.README)
            for name, path in included:
                zf.write(path, arcname=name)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    return target, len(included), skipped[:20]


def _allowed_member(name):
    """Return True if an archive member path belongs to the closed allowlist."""
    if not name or "\\" in name or name.startswith("/") or "\x00" in name:
        return False
    raw_parts = name.split("/")
    if any(p in ("", ".", "..") for p in raw_parts):
        return False
    parts = tuple(raw_parts)
    if parts[0] == "courses" and len(parts) >= 3:
        ident = parts[1]
        if not backup.ID.fullmatch(ident):
            return False
        rest = parts[2:]
        if any(x.startswith(".") for x in rest) and not backup._added(rest):
            return False
        return not name.endswith(".lock")
    if parts[0] == "progress" and len(parts) == 2:
        p = Path(parts[1])
        return p.suffix == ".json" and bool(backup.ID.fullmatch(p.stem))
    if parts[0] == "covers" and len(parts) == 3:
        ident, fname = parts[1], parts[2]
        return bool(backup.ID.fullmatch(ident)) and (fname == "cover.json" or bool(backup.pictures.NAME.fullmatch(fname)))
    return False


def _is_symlink_info(info):
    return (info.external_attr >> 16) & 0o170000 == 0o120000


def restore_archive(zip_path, places, welcome):
    """Restore missing courses, progress and covers from a Study Lab backup ZIP.

    Existing courses/files are never overwritten. Retired or erased courses are skipped.
    Returns ``(brought, kept)``.
    """
    import catalog as registry

    courses, progress, covers = places
    gone = registry.erased()
    try:
        zf = zipfile.ZipFile(zip_path, "r")
    except (zipfile.BadZipFile, OSError):
        raise CloudError("invalid") from None

    with zf:
        names = zf.namelist()
        if "study-lab.json" not in names:
            raise CloudError("invalid")
        if len(names) > MAX_ARCHIVE_FILES:
            raise CloudError("invalid")
        infos = []
        total_uncompressed = 0
        for info in zf.infolist():
            if info.is_dir() or _is_symlink_info(info):
                continue
            if not _allowed_member(info.filename):
                continue
            if info.file_size > MAX_MEMBER_BYTES:
                continue
            total_uncompressed += info.file_size
            if total_uncompressed > MAX_UNCOMPRESSED_BYTES:
                raise CloudError("invalid")
            owner = backup._owner(info.filename)
            if registry.is_retired(owner) or owner in gone:
                continue
            infos.append(info)

        course_ids = sorted({info.filename.split("/")[1] for info in infos if info.filename.startswith("courses/")})
        brought, kept = [], []
        extracted = 0
        for ident in course_ids:
            if (courses / ident).exists():
                kept.append(ident)
                continue
            # Always a new folder: nothing that was already there is removed.
            temporary = Path(tempfile.mkdtemp(prefix=f".restore-{ident}-", dir=courses))
            try:
                temporary.chmod(0o755)
                base_res = temporary.resolve()
                for info in infos:
                    if info.filename.startswith(f"courses/{ident}/"):
                        parts = info.filename.split("/")[2:]
                        to = temporary.joinpath(*parts)
                        if not to.resolve().is_relative_to(base_res):
                            raise CloudError("invalid")
                        to.parent.mkdir(parents=True, exist_ok=True)
                        extracted = _extract_bounded(zf, info, to, extracted)
                os.replace(temporary, courses / ident)
                brought.append(ident)
            except Exception:
                shutil.rmtree(temporary, ignore_errors=True)
                raise

        for info in infos:
            if info.filename.startswith("progress/"):
                fname = info.filename.split("/")[1]
                to = progress / fname
                if not to.exists():
                    progress.mkdir(mode=0o700, parents=True, exist_ok=True)
                    if not to.resolve().is_relative_to(progress.resolve()):
                        raise CloudError("invalid")
                    extracted = _extract_atomic(zf, info, to, extracted)
            elif info.filename.startswith("covers/"):
                parts = info.filename.split("/")[1:]
                to = covers.joinpath(*parts)
                if not to.exists() and not to.parent.is_symlink():
                    covers.mkdir(mode=0o700, parents=True, exist_ok=True)
                    if not to.resolve().is_relative_to(covers.resolve()):
                        raise CloudError("invalid")
                    to.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                    extracted = _extract_atomic(zf, info, to, extracted)

        for ident in brought:
            if welcome:
                welcome(ident)
        return brought, kept


def _extract_bounded(zf, info, to, extracted):
    with zf.open(info, "r") as src, open(to, "wb") as dst:
        while True:
            chunk = src.read(65536)
            if not chunk:
                break
            extracted += len(chunk)
            if extracted > MAX_UNCOMPRESSED_BYTES:
                raise CloudError("invalid")
            dst.write(chunk)
    return extracted


def _extract_atomic(zf, info, to, extracted=0):
    tmp = to.with_name("." + to.name + ".restore")
    try:
        extracted = _extract_bounded(zf, info, tmp, extracted)
        os.replace(tmp, to)
        return extracted
    except Exception:
        tmp.unlink(missing_ok=True)
        raise


def _check_access(url, user, password):
    """Verify credentials and reachability with a lightweight PROPFIND/GET against the folder."""
    req = urllib.request.Request(
        url,
        headers={
            "Authorization": _auth_header(user, password),
            "Depth": "0",
            "User-Agent": "Study-Lab-Backup",
        },
        method="PROPFIND",
    )
    try:
        with _OPENER.open(req, timeout=20):
            return
    except urllib.error.HTTPError as e:
        code = e.code
        e.close()
        if code in (200, 207):
            return
        if code == 404:
            # Folder may not exist yet; MKCOL will create it on save.
            _ensure_folder(url, user, password)
            return
        if code in (401, 403):
            raise CloudError("login") from None
        if code == 405:
            return
        if 300 <= code < 400:
            raise CloudError("url") from None
        raise CloudError("failed") from None
    except (urllib.error.URLError, TimeoutError, OSError):
        raise CloudError("unreachable") from None


def connect(folder, url, user, password):
    clean_url = parse_url(url)
    user = (user or "").strip()
    old = load(folder)
    if not password and old and old.get("url") == clean_url and old.get("user") == user:
        password = old.get("password", "")
    if not user or not password or len(user) > 200 or len(password) > 500:
        raise CloudError("login")
    with _alone():
        _check_access(clean_url, user, password)
        same = bool(old) and old.get("url") == clean_url and old.get("user") == user
        _save(folder, {
            "url": clean_url,
            "user": user,
            "password": password,
            "on": bool(old.get("on")) if same else False,
            "last": old.get("last", 0) if same else 0,
            "error": "",
            "files": old.get("files", 0) if same else 0,
            "skipped": old.get("skipped", []) if same else [],
        })


def save(folder, places):
    with _alone():
        c = load(folder)
        if not c:
            raise CloudError("url")
        tmp = None
        try:
            tmp, count, skipped = build_archive(places)
            if skipped:
                raise CloudError("large")
            if tmp.stat().st_size > MAX_RESTORE_BYTES or count + 2 > MAX_ARCHIVE_FILES:
                raise CloudError("large")
            _ensure_folder(c["url"], c["user"], c["password"])
            target_url = urllib.parse.urljoin(c["url"], ARCHIVE_NAME)
            size = tmp.stat().st_size
            with open(tmp, "rb") as data, _request(
                target_url,
                "PUT",
                c["user"],
                c["password"],
                data=data,
                headers={"Content-Type": "application/zip", "Content-Length": str(size)},
            ):
                pass
            _save(folder, dict(c, last=int(time.time()), error="", files=count, skipped=skipped))
        except Exception as e:
            code = str(e) if isinstance(e, CloudError) else "failed"
            _save(folder, dict(c, error=code))
            raise
        finally:
            if tmp is not None:
                tmp.unlink(missing_ok=True)


def restore(folder, places, welcome):
    with _alone():
        c = load(folder)
        if not c:
            raise CloudError("url")
        target_url = urllib.parse.urljoin(c["url"], ARCHIVE_NAME)
        fd, raw_tmp = tempfile.mkstemp(prefix="study-lab-restore-", suffix=".zip")
        os.close(fd)
        tmp = Path(raw_tmp)
        try:
            with _request(target_url, "GET", c["user"], c["password"]) as resp:
                total = 0
                with open(tmp, "wb") as dst:
                    while True:
                        chunk = resp.read(65536)
                        if not chunk:
                            break
                        total += len(chunk)
                        if total > MAX_RESTORE_BYTES:
                            raise CloudError("invalid")
                        dst.write(chunk)
            brought, kept = restore_archive(tmp, places, welcome)
            _save(folder, dict(c, last=int(time.time()), error=""))
            return brought, kept
        except Exception as e:
            code = str(e) if isinstance(e, CloudError) else "failed"
            _save(folder, dict(c, error=code))
            raise
        finally:
            tmp.unlink(missing_ok=True)


def _sync_dir():
    # Only the operator can choose the destination. Never accept a path over HTTP.
    path = Path(os.getenv("STUDY_SYNC_DIR", ""))
    if path.is_absolute() and path.is_dir() and not path.is_symlink():
        return path.resolve()


def _sync_status(folder, *, internal=False):
    dest = _sync_dir()
    if not dest:
        return {}
    try:
        cfg = json.loads((Path(folder)/"sync-folder.json").read_text())
        if cfg.get("dir") == str(dest):
            return {**({"digest":cfg.get("digest",""),"content":cfg.get("content","")} if internal else {}), "on":bool(cfg.get("on")), "last":cfg.get("last",0), "files":cfg.get("files",0),
                    "error":cfg.get("error","")}
    except (OSError,ValueError,AttributeError):
        pass
    return {"on":False, "last":0}


def _zip_digest(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size>MAX_RESTORE_BYTES:
        raise CloudError("occupied")
    with path.open("rb") as stream:
        return hashlib.file_digest(stream,"sha256").hexdigest()


def _zip_content(path):
    """What the copy holds, whatever the time it was made."""
    with zipfile.ZipFile(path) as zf:
        rows = [[x.filename,x.CRC,x.file_size] for x in zf.infolist() if x.filename!="study-lab.json"]
    return hashlib.sha256(json.dumps(sorted(rows)).encode()).hexdigest()


def _place_first(path,target):
    """Never overwrite: an unexpected remote file appearing during the first copy must win."""
    try:
        os.link(path,target)
        return
    except FileExistsError:
        raise
    except OSError:
        pass  # network and cloud folders often have no hard links
    out = target.open("xb")
    try:
        with out, path.open("rb") as source:
            shutil.copyfileobj(source,out)
    except BaseException:  # also a full disk noticed when closing: this half copy is ours
        target.unlink(missing_ok=True)
        raise


def _clear_leftovers(dest):
    """Half copies of a process that was killed."""
    for path in dest.glob(".study-lab-copy-*"):
        if path.is_file() and not path.is_symlink() and time.time()-path.stat().st_mtime>3600:
            path.unlink(missing_ok=True)


def sync_folder(folder, places, on=None, *, automatic=False):
    """Atomically refresh one ZIP in a dedicated, externally synced directory."""
    with _alone():
        dest = _sync_dir()
        cfg = _sync_status(folder,internal=True)
        if automatic and not cfg.get("on"):
            return
        if not dest or any(dest.is_relative_to(path.resolve()) for path in places):
            raise CloudError("invalid")
        config = _home(folder)/"sync-folder.json"
        def record(**changes):
            machines._write(config,json.dumps(dict(cfg,dir=str(dest),**changes))+"\n")
        if on is False:
            record(on=False)
            return
        target = dest/"study-lab.zip"
        try:
            if target.is_symlink() or (target.exists() and not cfg.get("last")):
                raise CloudError("occupied")
            _clear_leftovers(dest)
            with tempfile.NamedTemporaryFile(dir=dest,prefix=".study-lab-copy-",delete=False) as tmp:
                path = Path(tmp.name)
            try:
                _,count,skipped = build_archive(places,path)
                if skipped or path.stat().st_size>MAX_RESTORE_BYTES or count+2>MAX_ARCHIVE_FILES:
                    raise CloudError("large")
                digest,content = _zip_digest(path),_zip_content(path)
                if target.exists():
                    if _zip_digest(target) != cfg.get("digest"):
                        raise CloudError("occupied")
                    if content == cfg.get("content"):
                        digest = cfg["digest"]  # nothing new: do not upload the same again
                    else:
                        os.replace(path,target)
                else:
                    _place_first(path,target)
            finally:
                path.unlink(missing_ok=True)
            record(digest=digest,content=content,last=int(time.time()),files=count,error="",on=cfg["on"] if on is None else on)
        except (OSError,CloudError) as error:
            record(error=str(error) if isinstance(error,CloudError) else "failed")
            raise


def status(folder):
    return dict(_webdav_status(folder),sync=_sync_status(folder))


def _webdav_status(folder):
    c = load(folder)
    if not c:
        return {"connected": False, "busy": _lock.locked()}
    return {
        "connected": True,
        "url": c.get("url", ""),
        "user": c.get("user", ""),
        "hasPassword": bool(c.get("password")),
        "on": bool(c.get("on")),
        "last": c.get("last", 0),
        "error": c.get("error", ""),
        "files": c.get("files", 0),
        "skipped": c.get("skipped", []),
        "busy": _lock.locked(),
    }


def act(folder, places, body, welcome):
    action = body.get("action")
    if action == "sync-folder":
        if "on" in body and type(body["on"]) is not bool:
            raise CloudError("invalid")
        sync_folder(folder,places,body.get("on"))
    elif action == "connect":
        connect(folder, body.get("url"), body.get("user"), body.get("password"))
    elif action == "save":
        save(folder, places)
    elif action == "restore":
        brought, kept = restore(folder, places, welcome)
        return dict(status(folder), brought=brought, kept=kept)
    elif action == "toggle":
        with _alone():
            c = load(folder)
            if not c:
                raise CloudError("url")
            _save(folder, dict(c, on=bool(body.get("on"))))
    elif action == "forget":
        with _alone():
            _config_path(folder).unlink(missing_ok=True)
    else:
        raise CloudError("failed")
    return status(folder)


def watch(folder, places, every=backup.EVERY):
    """Keep the WebDAV copy up to date while the app runs."""
    def loop():
        while True:
            time.sleep(every)
            try:
                sync_folder(folder,places,automatic=True)
            except Exception:
                logging.exception("Synced folder backup")
            try:
                if (load(folder) or {}).get("on"):
                    save(folder, places)
            except CloudError as e:
                logging.warning("Cloud backup: %s", e)
            except Exception:
                import reports
                reports.failure("cloud")
                logging.exception("Cloud backup")
    threading.Thread(target=loop, daemon=True).start()
