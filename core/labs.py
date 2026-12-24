"""Per-course practice targets, capabilities and state checks.

Courses only declare data. Every check maps to a fixed, read-only probe and every
preparation step to a fixed action inside a few practice folders, so a course can never
carry commands. A connected machine runs both. Without one, the learner runs the
generated script and pastes the output.
"""
import base64
import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile

MODES = ("theory","machine","ssh","vm","container")
CAPS = ("files","network","http","systemd","docker","kubernetes","root","reboot")
DEFAULT_CAPS = {
    "theory": (),
    "machine": (),
    "ssh": ("files","network","http","systemd"),
    "vm": ("files","network","http","systemd","root","reboot"),
    "container": ("files","network","http"),
}
# Provider names used by course-meta.json and the operator CLI.
PROVIDER_MODE = {"theory":"theory","ssh":"ssh","proxmox":"vm","docker":"container",
                 "kubernetes":"theory","openshift":"theory"}
KINDS = ("exercise","incident","project")
_ID = re.compile(r"[a-z0-9][a-z0-9_-]{0,62}")
_ALIAS = re.compile(r"study-[a-z0-9][a-z0-9.-]{0,60}")
_HOST = re.compile(r"[A-Za-z0-9][A-Za-z0-9.-]{0,62}")
_PATH = re.compile(r"/?[\w@+-][\w.@+-]*(?:/[\w@+.-]+)*")
_NAME = re.compile(r"[A-Za-z0-9][\w.@-]{0,80}")
_URL = re.compile(r"https?://(?:127\.0\.0\.1|localhost)(?::([0-9]{1,5}))?(?:/[A-Za-z0-9._~/?=&%+,:-]*)?")
_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CONFIG = {"theory":set(), "machine":{"machine"}, "ssh":{"guest","hostname"},
           "vm":{"guest","hostname","template","snapshot"}, "container":{"context","container"}}
MARK = "@@STUDY"
MAX_OUTPUT = 64_000


def text(value, limit=4000, empty=False):
    if not isinstance(value,str) or len(value)>limit or _CTRL.search(value) or not (empty or value.strip()):
        raise ValueError("Invalid lab text")
    return value.strip()


def _path(value):
    if not isinstance(value,str) or len(value)>200 or not _PATH.fullmatch(value) or ".." in value.split("/"):
        raise ValueError("Invalid lab path")
    return value


def _name(value):
    if not isinstance(value,str) or not _NAME.fullmatch(value):
        raise ValueError("Invalid lab name")
    return value


def _port(value):
    if type(value) is not int or not 1<=value<=65535:
        raise ValueError("Invalid port")
    return value


def _url(value):
    # Loopback only. A course must not turn the target into a network scanner. The strict
    # pattern leaves no room for credentials or for the {a,b} and [1-9] lists curl expands.
    m = _URL.fullmatch(value) if isinstance(value,str) and len(value)<=300 else None
    if not m or (m[1] and not 1<=int(m[1])<=65535):
        raise ValueError("Lab URLs must be loopback")
    return value


def _choice(*options):
    def check(value):
        if value not in options:
            raise ValueError("Invalid option")
        return value
    return check


def _status(value):
    if type(value) is not int or not 100<=value<=599:
        raise ValueError("Invalid status")
    return value


def _mode(value):
    if not isinstance(value,str) or not re.fullmatch("[0-7]{3,4}",value):
        raise ValueError("Invalid mode")
    return value


def _literal(value):
    value = text(value,200)
    if "\n" in value:
        raise ValueError("One line only")
    return value


def _pattern(rule,name):
    def check(value):
        if not isinstance(value,str) or not re.fullmatch(rule,value):
            raise ValueError("Invalid "+name)
        return value
    return check


def _number(low,high):
    def check(value):
        if type(value) is not int or not low<=value<=high:
            raise ValueError("Invalid number")
        return value
    return check


_user = _pattern(r"[a-z_][a-z0-9_-]{0,31}","user")
# apt reads a final - as "remove it".
_package = _pattern(r"[A-Za-z0-9](?:[A-Za-z0-9.+_-]{0,79}[A-Za-z0-9+])?","package")
_unit = _pattern(r"[A-Za-z0-9][\w.@-]{0,80}\.target","target")


# type -> (needed capability, required fields, optional fields)
CHECKS = {
    "path": ("files",{"path":_path,"kind":_choice("file","dir","link")},{}),
    "mode": ("files",{"path":_path,"mode":_mode},{}),
    "contains": ("files",{"path":_path,"text":_literal},{}),
    "absent": ("files",{"path":_path,"text":_literal},{}),
    "link": ("files",{"path":_path,"target":_path},{}),
    "service": ("systemd",{"name":_name,"state":_choice("active","enabled")},{}),
    "port": ("network",{"port":_port,"scope":_choice("any","all-interfaces")},{}),
    "http": ("http",{"url":_url,"status":_status},{"text":_literal}),
    "container": ("docker",{"name":_name,"state":_choice("running","healthy")},{"volume":_name}),
    "owner": ("files",{"path":_path},{"owner":_user,"group":_user}),
    "user": ("files",{"name":_user},{"uid":_number(0,2**31),"shell":_path,"member":_user}),
    "group": ("files",{"name":_user},{"gid":_number(0,2**31)}),
    "package": ("files",{"name":_package},{}),
    "hostname": ("files",{"value":_pattern(r"[A-Za-z0-9][A-Za-z0-9.-]{0,120}","hostname")},{}),
    "sysctl": ("files",{"name":_pattern(r"[a-z0-9_]+(?:[.][a-z0-9_-]+){1,8}","sysctl"),"value":_literal},{}),
    "mount": ("files",{"path":_path},{"fstype":_pattern("[a-z0-9.]{2,12}","type"),"boot":_choice("yes")}),
    "swap": ("files",{"min_mb":_number(1,1_000_000)},{}),
    "timezone": ("systemd",{"value":_pattern(r"[A-Za-z0-9_+-]+(?:/[A-Za-z0-9_+-]+){0,2}","zone")},{}),
    "target": ("systemd",{"name":_unit},{}),
    "selinux": ("root",{"state":_choice("Enforcing","Permissive")},{}),
    "context": ("root",{"path":_path,"setype":_user},{}),
    "firewall": ("root",{"value":_pattern(r"[a-z0-9-]{2,40}|[0-9]{1,5}/(?:tcp|udp)","rule")},{}),
    "volume": ("root",{"group":_name,"name":_name},{"min_mb":_number(1,10**8),"max_mb":_number(1,10**8)}),
    "cron": ("root",{"user":_user,"text":_literal},{}),
    "manual": (None,{},{}),
}

# ---- preparation: what a lab may leave on the machine before it starts ----
# Only these folders, or the exercise folder. Nothing here is executed by the system.
ROOMS = ("/srv","/opt","/var/www","/tmp")
_PROTECTED = re.compile(r"(?i)(sshd?|dbus.*|systemd-.*|network.*|init|sudo|polkit)(\.(service|socket))?")


def _room(value):
    value = _path(value)
    if value.startswith("/") and not any(value.startswith(x+"/") for x in ROOMS):
        raise ValueError("Preparation outside the practice folders")
    return value


def _daemon(value):
    # Targets, mounts and the like could switch the machine off.
    if _PROTECTED.fullmatch(_name(value)) or re.search(r"\.(?!service$|socket$|timer$)[a-z]+$",value):
        raise ValueError("Protected service")
    return value


def _content(value):
    return text(value,8000,True) and value


SETUP = {
    "dir": ("files",{"path":_room},{"mode":_mode}),
    "file": ("files",{"path":_room,"text":_content},{"mode":_mode}),
    "link": ("files",{"path":_room,"target":_room},{}),
    "remove": ("files",{"path":_room},{}),
    "owner": ("root",{"path":_room,"owner":_user},{"group":_user}),
    "user": ("root",{"name":_user,"state":_choice("present","absent")},{}),
    "group": ("root",{"name":_user},{}),
    "package": ("root",{"name":_package},{}),
    "service": ("systemd",{"name":_daemon,"state":_choice("started","stopped","enabled","disabled")},{}),
}


def _step(row):
    if not isinstance(row,dict) or not isinstance(row.get("type"),str) or row["type"] not in SETUP:
        raise ValueError("Unknown preparation")
    _,required,optional = SETUP[row["type"]]
    if set(row)-{"type",*required,*optional}:
        raise ValueError("Unexpected preparation field")
    return dict(type=row["type"],**{k:f(row.get(k)) for k,f in {**required,**optional}.items() if k in row or k in required})


def _check(row):
    if not isinstance(row,dict) or not isinstance(row.get("type"),str) or row["type"] not in CHECKS:
        raise ValueError("Unknown check")
    _,required,optional = CHECKS[row["type"]]
    if set(row)-{"id","type","label","hint",*required,*optional}:
        raise ValueError("Unexpected check field")
    if not isinstance(row.get("id"),str) or not _ID.fullmatch(row["id"]) or row["id"]=="lab":
        raise ValueError("Invalid check ID")  # "@@STUDY lab" opens a block
    clean = dict(id=row["id"],type=row["type"],label=text(row.get("label"),200),
                 hint=text(row.get("hint",""),600,True))
    for key,validate in {**required,**optional}.items():
        if key in row or key in required:
            clean[key] = validate(row.get(key))
    return clean


FIELDS = {"id","unit","kind","title","level","minutes","statement","tasks","needs","hints","setup","checks",
          "solution","rollback","variant","sources","origin"}


def validate(row):
    """Whitelist one exercise, incident or project."""
    if not isinstance(row,dict) or set(row)-FIELDS:
        raise ValueError("Unexpected lab field")
    if not isinstance(row.get("id"),str) or not _ID.fullmatch(row["id"]) or row.get("kind") not in KINDS:
        raise ValueError("Invalid lab")
    def strings(key,limit,size):
        values = row.get(key,[])
        if not isinstance(values,list) or len(values)>limit:
            raise ValueError("Invalid lab list")
        return [text(v,size) for v in values]
    checks = row.get("checks",[])
    if not isinstance(checks,list) or len(checks)>20:
        raise ValueError("Invalid checks")
    checks = [_check(c) for c in checks]
    if len({c["id"] for c in checks})!=len(checks):
        raise ValueError("Repeated check")
    needs = row.get("needs",[])
    if not isinstance(needs,list) or any(n not in CAPS for n in needs):
        raise ValueError("Unknown capability")
    steps = row.get("setup",[])
    if not isinstance(steps,list) or len(steps)>30:
        raise ValueError("Invalid preparation")
    steps = [_step(x) for x in steps]
    needs = {*needs,*(CHECKS[c["type"]][0] for c in checks),*(SETUP[x["type"]][0] for x in steps)}-{None}
    if any(x["type"]=="service" for x in steps):
        needs.add("root")
    level,minutes = row.get("level",1),row.get("minutes",20)
    if type(level) is not int or level not in (1,2,3) or type(minutes) is not int or not 1<=minutes<=600:
        raise ValueError("Invalid level or time")
    unit = row.get("unit","")
    if not isinstance(unit,str) or (unit and not _ID.fullmatch(unit)):
        raise ValueError("Invalid unit")
    return dict(id=row["id"],unit=unit,kind=row["kind"],title=text(row.get("title"),160),level=level,minutes=minutes,
                statement=text(row.get("statement"),4000),tasks=strings("tasks",12,600),
                needs=[c for c in CAPS if c in needs],hints=strings("hints",8,600),setup=steps,checks=checks,
                solution=text(row.get("solution",""),8000,True),rollback=text(row.get("rollback",""),2000,True),
                variant=text(row.get("variant",""),4000,True),sources=strings("sources",40,128),
                origin=_choice("source","manifest","ai")(row.get("origin","manifest")))


# ---- target configuration, private to this installation ----
def default(provider):
    mode = PROVIDER_MODE.get(provider,"theory")
    return {"mode":mode,"caps":list(DEFAULT_CAPS[mode]),"configured":mode=="theory"}


def configure(body):
    """No secrets: SSH aliases and contexts live in the operator's own configuration."""
    if not isinstance(body,dict) or body.get("mode") not in MODES:
        raise ValueError("Invalid mode")
    mode = body["mode"]
    if set(body)-{"mode","caps",*_CONFIG[mode]}:
        raise ValueError("Unexpected target field")
    caps = body.get("caps",list(DEFAULT_CAPS[mode]))
    if not isinstance(caps,list) or any(c not in CAPS for c in caps) or (mode=="theory" and caps):
        raise ValueError("Invalid capabilities")
    clean = dict(mode=mode,caps=[c for c in CAPS if c in caps])
    rules = {"machine":_ID,"guest":_ALIAS,"context":_ALIAS,"container":_ALIAS,"hostname":_HOST,
             "template":_NAME,"snapshot":_NAME}
    for key in _CONFIG[mode]:
        value = body.get(key,"")
        if not isinstance(value,str) or (value and not rules[key].fullmatch(value)):
            raise ValueError("Invalid "+key)
        clean[key] = value
    needed = {"machine":("machine",),"ssh":("guest","hostname"),"vm":("guest","hostname"),"container":("context","container")}.get(mode,())
    clean["configured"] = all(clean[k] for k in needed)
    return clean


def _file(folder,course):
    if not isinstance(course,str) or not _ID.fullmatch(course):
        raise ValueError("Invalid course")
    return Path(folder)/(course+".json")


def load(folder,course,provider):
    path = _file(folder,course)
    try:
        if path.is_symlink():
            raise ValueError()
        saved = json.loads(path.read_text())
        saved.pop("configured",None)
        return configure(saved)
    except (OSError,ValueError,AttributeError,TypeError):
        return default(provider)


def save(folder,course,body):
    clean = configure(body)
    path = _file(folder,course)
    path.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile("w",dir=path.parent,delete=False) as tmp:
        try:
            json.dump(clean,tmp)
            tmp.flush()
            os.replace(tmp.name,path)
        except OSError:
            Path(tmp.name).unlink(missing_ok=True)
            raise
    return clean


def availability(lab,config):
    """ready, variant (paper alternative) or unavailable, with the missing capabilities."""
    missing = [n for n in lab["needs"] if n not in config["caps"]]
    return {"state":"ready" if not missing else "variant" if lab["variant"] else "unavailable","missing":missing}


# ---- probes ----
# 0 exists, 1 missing, 3 a parent folder hides it from this user.
LOOK = '''look() {
  if [ -e "$1" ] || [ -L "$1" ]; then return 0; fi
  d=$1
  while [ "$d" != / ] && [ "$d" != . ]; do
    d=$(dirname -- "$d")
    if [ -e "$d" ]; then if [ -d "$d" ] && [ ! -x "$d" ]; then return 3; else return 1; fi; fi
  done
  return 1
}'''
MAX_READ = 5_000_000


def _probe(c):
    """Shell that sets rc (0 met, 1 not met, 3 cannot verify) and seen (observed value)."""
    q = shlex.quote
    kind = c["type"]
    if kind in ("path","mode","contains","absent","link","owner"):
        path = q(c["path"] if c["path"].startswith("/") else "./"+c["path"])
        gone = f'look {path}; rc=$?; if [ $rc = 1 ]; then seen=missing; elif [ $rc = 3 ]; then seen=no-access; '
    if kind=="path":
        flag = {"file":"f","dir":"d","link":"L"}[c["kind"]]
        return gone+f'elif [ -{flag} {path} ]; then rc=0; else rc=1; seen=other-type; fi'
    if kind=="mode":
        want = c["mode"].lstrip("0") or "0"
        return gone+f'else seen=$(stat -Lc %a {path}); [ "$seen" = {want} ]; rc=$?; fi'
    if kind in ("contains","absent"):
        # An unreadable, endless or huge file is not evidence, for either check.
        good,bad = (0,1) if kind=="contains" else (1,0)
        return gone+(f'elif [ ! -f {path} ]; then rc=3; seen=not-a-file; elif [ ! -r {path} ]; then rc=3; seen=unreadable; '
                     f'elif [ "$(stat -Lc %s {path})" -gt {MAX_READ} ]; then rc=3; seen=too-big; else timeout 10 grep -Fq -- {q(c["text"])} {path}; '
                     f'case $? in {good}) rc=0;; {bad}) rc=1;; *) rc=3;; esac; fi')
    if kind=="link":
        # The same destination written as an absolute path is just as good.
        target = q(c["target"].rstrip("/"))
        return (gone+f'elif [ ! -L {path} ]; then rc=1; seen=not-a-link; else seen=$(readlink {path}); '
                f'real=$(readlink -f {path}); if [ "${{seen%/}}" = {target} ] || {{ [ -n "$real" ] && '
                f'[ "$real" = "$(cd "$(dirname {path})" && readlink -f -- {target})" ]; }}; then rc=0; else rc=1; fi; fi')
    if kind=="owner":
        want = " && ".join(f'[ "$(stat -Lc %{flag} {path})" = {q(c[key])} ]' for key,flag in (("owner","U"),("group","G")) if key in c) or "true"
        return gone+f'else seen=$(stat -Lc %U:%G {path}); if {want}; then rc=0; else rc=1; fi; fi'
    if kind=="user":
        tests = [f'[ "$(printf %s "$row" | cut -d: -f3)" = {c["uid"]} ]' if "uid" in c else "",
                 f'[ "$(printf %s "$row" | cut -d: -f7)" = {q(c["shell"])} ]' if "shell" in c else "",
                 f'id -nG -- {q(c["name"])} | tr " " "\n" | grep -qxF -- {q(c["member"])}' if "member" in c else ""]
        return (f'row=$(getent passwd {q(c["name"])}); if [ -z "$row" ]; then rc=1; seen=missing; else seen=$(printf %s "$row" | cut -d: -f3,7); '
                f'if {" && ".join(x for x in tests if x) or "true"}; then rc=0; else rc=1; fi; fi')
    if kind=="group":
        test = f'[ "$seen" = {c["gid"]} ]' if "gid" in c else "true"
        return f'row=$(getent group {q(c["name"])}); if [ -z "$row" ]; then rc=1; seen=missing; else seen=$(printf %s "$row" | cut -d: -f3); if {test}; then rc=0; else rc=1; fi; fi'
    if kind=="package":
        name = q(c["name"])
        return (f'if command -v rpm >/dev/null && [ ! -e /etc/debian_version ]; then seen=$(rpm -q -- {name} 2>/dev/null) && rc=0 || {{ rc=1; seen=missing; }}; '
                f"elif command -v dpkg-query >/dev/null; then seen=$(dpkg-query -W -f '${{db:Status-Status}}' -- {name} 2>/dev/null); if [ \"$seen\" = installed ]; then rc=0; else rc=1; fi; else seen=no-packages; fi")
    if kind=="hostname":
        return f'seen=$(uname -n); if [ "$seen" = {q(c["value"])} ]; then rc=0; else rc=1; fi'
    if kind=="sysctl":
        path = q("/proc/sys/"+c["name"].replace(".","/"))
        return f'if seen=$(cat {path} 2>/dev/null | tr -s "\t " " "); [ -n "$seen" ]; then if [ "$seen" = {q(" ".join(c["value"].split()))} ]; then rc=0; else rc=1; fi; fi'
    if kind=="mount":
        path = q(c["path"] if c["path"].startswith("/") else "/"+c["path"])
        fs = f' && [ "$seen" = {q(c["fstype"])} ]' if "fstype" in c else ""
        boot = f' && {{ findmnt -s -n -- {path} >/dev/null || systemctl is-enabled "$(systemd-escape -p --suffix=mount {path})" >/dev/null 2>&1; }}' if "boot" in c else ""
        return (f'if ! command -v findmnt >/dev/null; then seen=no-findmnt; elif seen=$(findmnt -n -o FSTYPE -M {path} | tail -1); [ -z "$seen" ]; then rc=1; seen=not-mounted; '
                f'elif true{fs}{boot}; then rc=0; else rc=1; fi')
    if kind=="swap":
        return f"seen=$(awk 'NR>1{{s+=$3}}END{{print int((s+4)/1024)}}' /proc/swaps); if [ \"$seen\" -ge {c['min_mb']} ]; then rc=0; else rc=1; fi"
    if kind=="timezone":
        return f'seen=$(readlink -f /etc/localtime); seen=${{seen#*/zoneinfo/}}; if [ "$seen" = {q(c["value"])} ]; then rc=0; else rc=1; fi'
    if kind=="target":
        return f'seen=$(timeout 10 systemctl get-default 2>/dev/null); case "$seen" in {c["name"]}) rc=0;; "") seen=no-answer;; *) rc=1;; esac'
    if kind=="selinux":
        return f'if ! seen=$(getenforce 2>/dev/null); then seen=no-selinux; elif [ "$seen" = {c["state"]} ]; then rc=0; else rc=1; fi'
    if kind=="context":
        path = q(c["path"] if c["path"].startswith("/") else "./"+c["path"])
        return f'if ! getenforce >/dev/null 2>&1; then seen=no-selinux; elif [ ! -e {path} ]; then rc=1; seen=missing; else seen=$(stat -c %C {path} | cut -d: -f3); if [ "$seen" = {q(c["setype"])} ]; then rc=0; else rc=1; fi; fi'
    if kind=="firewall":
        what = f'--query-{"port" if "/" in c["value"] else "service"}={c["value"]}'
        return (f'if ! timeout 10 firewall-cmd --state >/dev/null 2>&1; then seen=no-firewalld; else now=$(timeout 10 firewall-cmd {what} 2>/dev/null); '
                f'boot=$(timeout 10 firewall-cmd --permanent {what} 2>/dev/null); seen="now:$now boot:$boot"; if [ "$now$boot" = yesyes ]; then rc=0; else rc=1; fi; fi')
    if kind=="volume":
        size = "".join(f' && [ "$seen" -{op} {c[key]} ]' for key,op in (("min_mb","ge"),("max_mb","le")) if key in c)
        return (f'if ! command -v lvs >/dev/null; then seen=no-lvm; else seen=$(lvs --noheadings --units m --nosuffix -o lv_size {q(c["group"]+"/"+c["name"])} 2>/dev/null | tr -d " " | cut -d. -f1); '
                f'if [ -z "$seen" ]; then rc=1; seen=missing; elif true{size}; then rc=0; else rc=1; fi; fi')
    if kind=="cron":
        return f'if ! command -v crontab >/dev/null; then seen=no-crontab; elif crontab -l -u {q(c["user"])} 2>/dev/null | grep -v "^ *#" | grep -Fq -- {q(c["text"])}; then rc=0; else rc=1; seen=missing; fi'
    if kind=="service":
        return (f'if ! command -v systemctl >/dev/null; then rc=3; seen=no-systemd; else '
                f'seen=$(timeout 10 systemctl is-{c["state"]} -- {q(c["name"])} 2>/dev/null); '
                f'case "$seen" in {c["state"]}) rc=0;; "") rc=3; seen=no-answer;; *) rc=1;; esac; fi')
    if kind=="port":
        wide = r'^(0\.0\.0\.0|\*|\[::\])$' if c["scope"]=="all-interfaces" else "."
        return (f'if ! out=$(ss -ltnH 2>/dev/null); then rc=3; seen=no-ss; else '
                f'''seen=$(printf '%s\\n' "$out" | awk '{{print $4}}' | sed -n 's/:{c["port"]}$//p' | sort -u | tr '\\n' ' '); '''
                f'''printf '%s' "$seen" | tr ' ' '\\n' | grep -Eq '{wide}'; rc=$?; fi''')
    if kind=="http":
        # -q ignores ~/.curlrc and -g switches off URL lists, so one check is one local request.
        test = f'printf "%s" "${{out%$nl*}}" | grep -Fq -- {q(c["text"])}' if c.get("text") else "true"
        return (f'if ! command -v curl >/dev/null; then rc=3; seen=no-curl; else nl=$\'\\n\'; '
                f'out=$(curl -q -g -sS --noproxy "*" --max-redirs 0 -m 5 --max-filesize 1000000 -w "\\n%{{http_code}}" {q(c["url"])} 2>/dev/null); '
                f'code=$?; seen=${{out##*$nl}}; case $code in 0) if [ "$seen" = {c["status"]} ] && {test}; then rc=0; else rc=1; fi;; '
                f'7|28|52|56) rc=1;; *) rc=3; seen=curl-$code;; esac; fi')
    if kind=="container":
        field = "{{.State.Running}}" if c["state"]=="running" else "{{if .State.Health}}{{.State.Health.Status}}{{else}}no-healthcheck{{end}}"
        want = "true" if c["state"]=="running" else "healthy"
        volume = (f'if [ $rc = 0 ]; then if ! vols=$(timeout 10 docker inspect --type container -f {q("{{range .Mounts}}{{.Name}} {{end}}")} {q(c["name"])} 2>/dev/null); '
                  f'then rc=3; seen=no-answer; else case " $vols " in *{q(" "+c.get("volume","")+" ")}*) ;; *) rc=1; seen=no-volume;; esac; fi; fi; ')
        return (f'if ! timeout 10 docker info >/dev/null 2>&1; then rc=3; seen=no-docker; else '
                f'seen=$(timeout 10 docker inspect --type container -f {q(field)} {q(c["name"])} 2>/dev/null); '
                f'if [ $? = 124 ]; then rc=3; seen=timeout; else [ "$seen" = {want} ]; rc=$?; fi; '+(volume if c.get("volume") else "")+'fi')
    return "rc=3; seen=manual"


def script(lab,hostname=""):
    """Read-only bash script. It prints one line per check and changes nothing."""
    # The subshell keeps `exit` from closing the terminal where the learner pastes this.
    lines = ["# Study Lab · "+lab["id"]+" · read-only checks","("]
    if hostname:
        lines.append(f'if [ "$(hostname)" != {shlex.quote(hostname)} ]; then echo "{MARK} wrong-host"; exit 9; fi')
    lines.append(f'echo "{MARK} lab {lab["id"]}"')
    if any(not c["path"].startswith("/") for c in lab["checks"] if "path" in c):
        # Without the exercise folder nothing can be verified, which is not a failure.
        lines.append(f'cd "${{STUDY_LAB_DIR:-$HOME/study-lab}}" 2>/dev/null || {{ echo "{MARK} no-folder"; exit 8; }}')
    if any("path" in c for c in lab["checks"]):
        lines.append(LOOK)
    for c in lab["checks"]:
        lines.append(f'rc=3; seen=; {_probe(c)}; printf \'{MARK} %s %s %s\\n\' {c["id"]} "$rc" '
                     '"$(printf %s "$seen" | tr -c \'[:alnum:].:*/_-\' \' \' | cut -c1-60)"')
    lines += [f'echo "{MARK} end"',")"]
    return "\n".join(lines)+"\n"


# A preparation may only touch the exercise folder and what an earlier preparation made. Whatever
# the machine already had in /srv, /opt, /var/www or /tmp is left alone, links included.
GUARD = '''if [ "$(id -u)" = 0 ]; then made=/var/lib/study-lab/made; else made=$HOME/.study-lab-made; fi
mkdir -p -- "$(dirname -- "$made")" && touch -- "$made" || exit 8
ours() {
  p=$(readlink -m -- "$(dirname -- "$1")")/$(basename -- "$1")
  case "$p" in "$here"/*) return 0;; /srv/?*|/opt/?*|/var/www/?*|/tmp/?*) ;; *) why=outside; return 1;; esac
  q=$p
  while [ "$q" != / ]; do ! grep -qxF -- "$q" "$made" || return 0; q=$(dirname -- "$q"); done
  if [ -e "$p" ] || [ -L "$p" ]; then why=taken; return 1; fi
  q=$p
  while d=$(dirname -- "$q"); do case "$d" in /srv|/opt|/var/www|/tmp) break;; esac; [ ! -e "$d" ] || break; q=$d; done
  printf '%s\\n' "$q" >> "$made"
}
pkg() {
  if command -v dnf >/dev/null; then rpm -q -- "$1" >/dev/null 2>&1 || timeout 400 dnf -y -q install -- "$1" >/dev/null 2>&1
  elif command -v apt-get >/dev/null; then [ "$(dpkg-query -W -f '${db:Status-Status}' -- "$1" 2>/dev/null)" = installed ] || { timeout 120 apt-get -qq update; DEBIAN_FRONTEND=noninteractive timeout 400 apt-get -y -qq install -- "$1"; } >/dev/null 2>&1
  else return 1; fi
}'''
PREPARE_LIMIT = 600


def _action(x):
    q = shlex.quote
    kind = x["type"]
    if "path" in x:
        path = q(x["path"] if x["path"].startswith("/") else "./"+x["path"])
        chmod = f' && chmod {x["mode"]} {path}' if "mode" in x else ""
    if kind=="dir":
        # A folder that was already there serves as it is, but its permissions are not changed.
        there = "" if chmod else f"{{ [ -d {path} ] && [ ! -L {path} ]; }} || "
        return f"{there}{{ ours {path} && mkdir -p -- {path} && [ ! -L {path} ]{chmod}; }}"
    if kind=="file":
        body = base64.b64encode(x["text"].encode()).decode()
        return f"ours {path} && mkdir -p -- \"$(dirname -- {path})\" && rm -f -- {path} && printf %s {body} | base64 -d > {path}{chmod}"
    if kind=="link":
        return f"ours {path} && mkdir -p -- \"$(dirname -- {path})\" && ln -sfn -- {q(x['target'])} {path}"
    if kind=="remove":
        # A free place is noted too: the learner will put the answer there, and preparing again has to clean it.
        return f"ours {path} && rm -rf --one-file-system -- {path}"
    if kind=="owner":
        return f"{{ [ -e {path} ] || [ -L {path} ]; }} && ours {path} && chown -h {x['owner']}{':'+x['group'] if 'group' in x else ''} {path}"
    if kind=="user":
        name = x["name"]
        # Only users made by a preparation can be removed by another one.
        return (f"getent passwd {name} >/dev/null || useradd -m -s /bin/bash -c study-lab-practice {name}" if x["state"]=="present" else
                f'if row=$(getent passwd {name}); then case "$row" in *:study-lab-practice:*) userdel -r {name} >/dev/null 2>&1 || ! getent passwd {name} >/dev/null;; *) echo "not ours: {name}"; false;; esac; fi')
    if kind=="group":
        return f"getent group {x['name']} >/dev/null || groupadd {x['name']}"
    if kind=="package":
        return "pkg "+q(x["name"])
    verb = {"started":"start","stopped":"stop","enabled":"enable","disabled":"disable"}[x["state"]]
    return f"timeout 60 systemctl {verb} -- {q(x['name'])} >/dev/null 2>&1"


def setup_script(lab):
    """Leaves the starting point of a lab. It stops at the first step that fails."""
    lines = ["(",f'echo "{MARK} setup {lab["id"]}"','here=${STUDY_LAB_DIR:-$HOME/study-lab}','mkdir -p -- "$here" && cd "$here" && here=$(pwd -P) || exit 8','umask 022',GUARD]
    steps = [(x["type"]=="owner" and not x["path"].startswith("/"),f'why=; {{ {_action(x)}; }} || {{ echo "{MARK} failed {n} $why"; exit 7; }}')
             for n,x in enumerate(lab["setup"],1)]
    # Whatever root created in the exercise folder belongs to its learner, except the owners the lab asks for.
    lines += [*(x for last,x in steps if not last),'[ "$(id -u)" != 0 ] || chown -Rh --reference="$HOME" -- "$here"',
              *(x for last,x in steps if last),f'echo "{MARK} ready"',")"]
    return "\n".join(lines)+"\n"


def prepared(lab,output):
    """{ok, step, taken}: which declared step failed, and whether something of the learner was in its place."""
    if f"{MARK} ready" in output.splitlines():
        return dict(ok=True)
    m = re.search(rf"^{MARK} failed (\d{{1,2}})(?: (\w*))?$",output,re.M)
    return dict(ok=False,step=lab["setup"][int(m[1])-1] if m and 0<int(m[1])<=len(lab["setup"]) else None,taken=bool(m and m[2]=="taken"))


def grade(lab,output):
    """Assess the resulting state. A probe that could not run is never a failure."""
    if not isinstance(output,str) or len(output)>MAX_OUTPUT:
        raise ValueError("Invalid output")
    found,block,elsewhere = None,None,False
    for line in output.splitlines():
        line = line.strip()
        if line.startswith(MARK+" lab "):
            # Pasting the terminal history is fine: the last run of this lab counts, the others do not.
            block = {} if line==f"{MARK} lab {lab['id']}" else None
            if block is not None:
                found,elsewhere = block,False
        elif line==MARK+" wrong-host":
            found,block,elsewhere = None,None,True
        elif line==MARK+" end":
            block = None
        elif block is not None:
            m = re.fullmatch(MARK+r" ([a-z0-9][a-z0-9_-]{0,62}) ([013])(?: (.*))?",line)
            if m:
                block[m[1]] = (m[2],(m[3] or "").strip()[:60])
    if elsewhere:
        raise ValueError("Unexpected host")
    if found is None:
        raise ValueError("Output belongs to another lab")
    steps = []
    for c in lab["checks"]:
        rc,seen = found.get(c["id"],("3","not-run"))
        state = {"0":"pass","1":"fail","3":"unverified"}[rc]
        steps.append(dict(id=c["id"],label=c["label"],state=state,seen=seen,hint=c["hint"] if state=="fail" else ""))
    states = {s["state"] for s in steps}
    result = "failed" if "fail" in states else "passed" if states=={"pass"} else "incomplete"
    return dict(result=result,steps=steps)


def limit(lab):
    # A container check may wait three times 10 s. The page itself gives up after 240 s.
    return min(220,30+35*len(lab["checks"]))


def _usable(lab,config):
    if not config["configured"] or config["mode"]=="theory":
        raise ValueError("Target not configured")
    if availability(lab,config)["state"]!="ready":
        raise ValueError("Missing capabilities")


def prepare(lab,config,remote):
    """`remote(script, timeout, root)` runs one of our scripts on the connected machine."""
    _usable(lab,config)
    if config["mode"]!="machine" or not lab["setup"]:
        raise ValueError("Nothing to prepare")
    return prepared(lab,remote(setup_script(lab),PREPARE_LIMIT,"root" in config["caps"]))


def execute(lab,config,run=subprocess.run,remote=None):
    """Direct run on a dedicated target. The caller checks authorisation and confirmation."""
    _usable(lab,config)
    if config["mode"]=="machine":
        output = remote(script(lab),limit(lab),"root" in config["caps"])[:MAX_OUTPUT]
        return grade(lab,output if f"{MARK} lab {lab['id']}" in output else f"{MARK} lab {lab['id']}\n")
    if config["mode"]=="container":
        argv = ["docker","--context",config["context"],"exec","-i",config["container"],"bash","-s"]
        body = script(lab)
    else:
        argv = ["ssh","-oBatchMode=yes","-oStrictHostKeyChecking=yes","-oForwardAgent=no",
                "-oClearAllForwardings=yes","-oConnectTimeout=8",config["guest"],"bash -s"]
        body = script(lab,config["hostname"])
    try:
        done = run(argv,input=body,capture_output=True,text=True,timeout=limit(lab))
        output = done.stdout[:MAX_OUTPUT]
    except subprocess.TimeoutExpired as e:
        # What was checked before the limit still counts. The rest stays unverified.
        output = e.stdout or ""
        output = (output if isinstance(output,str) else output.decode(errors="replace"))[:MAX_OUTPUT]
    except (OSError,UnicodeError):
        output = ""
    if f"{MARK} lab {lab['id']}" not in output and f"{MARK} wrong-host" not in output:
        # Unreachable target: nothing was verified, so nothing failed.
        output = f"{MARK} lab {lab['id']}\n"
    return grade(lab,output)
