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

import devices
import platforms
from machines import MachineError

MODES = ("theory","machine","ssh","vm","container")
_LINUX_CAPS = ("files","network","http","systemd","docker","kubernetes","root","reboot",*platforms.LANGS)
CAPS = _LINUX_CAPS + tuple(k for k in platforms.CAPS if k not in _LINUX_CAPS)
DEFAULT_CAPS = {
    "theory": (),
    "machine": (),
    "ssh": ("files","network","http","systemd"),
    "vm": ("files","network","http","systemd","root","reboot"),
    "container": ("files","network","http"),
}
# Provider names used by course-meta.json and the operator CLI.
PROVIDER_MODE = {"theory":"theory","code":"theory","ssh":"ssh","proxmox":"vm","docker":"container",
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
    # The real fields depend on the platform. _gear_check checks them; the capability is `on`.
    "look": (None,{},{}),
    "query": (None,{},{}),
    # lang decides the capability (bash is files). _program_check checks the fields.
    "program": (None,{},{}),
}

# ---- preparation: what a lab may leave on the machine before it starts ----
# Only these folders, or the exercise folder. Nothing here is executed by the system.
ROOMS = ("/srv","/opt","/var/www","/tmp")
_PROTECTED = re.compile(r"(?i)(sshd?|dbus.*|systemd-.*|network.*|init|sudo|polkit|getty.*|serial-getty.*|tailscaled|wg-quick.*|openvpn.*|zerotier.*|cloudflared.*)(\.(service|socket))?")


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
    "table": (None,{},{}),
}


_DB = re.compile(r"[A-Za-z_][\w$]{0,62}")


def _gear_check(row):
    """A look or a query. The course names data; platforms.command refuses anything that changes state."""
    kind = row.get("type")
    platform = row.get("on")
    if not isinstance(platform,str) or platform not in platforms.PLATFORMS:
        raise ValueError("Unknown capability")
    if kind=="look" and platforms.REACH[platform]=="sql" or kind=="query" and platforms.REACH[platform]!="sql":
        raise ValueError("Unexpected check field")
    allowed = {"id","type","label","hint","on","command","text","absent","line"} if kind=="look" else {"id","type","label","hint","on","sql","database","value","rows","text"}
    if kind=="look" and platform in ("git","tofu"):
        allowed = allowed|{"dir"}
    if set(row)-allowed:
        raise ValueError("Unexpected check field")
    if not isinstance(row.get("id"),str) or not _ID.fullmatch(row["id"]) or row["id"]=="lab":
        raise ValueError("Invalid check ID")
    clean = dict(id=row["id"],type=kind,label=text(row.get("label"),200),hint=text(row.get("hint",""),600,True),on=platform)
    if kind=="look":
        clean["command"] = platforms.command(platform,row.get("command"))
        if "dir" in row:
            clean["dir"] = platforms._folder(row.get("dir"))
        wants = [k for k in ("text","absent","line") if k in row]
    else:
        clean["sql"] = platforms.command(platform,row.get("sql"))
        if "database" in row:
            # In Redis they are numbers.
            if not isinstance(row["database"],str) or not (re.fullmatch(r"[0-9]{1,4}",row["database"]) if row["on"]=="redis" else _DB.fullmatch(row["database"])):
                raise ValueError("Invalid database")
            platforms.own_base(platform,row["database"])
            clean["database"] = row["database"]
        wants = [k for k in ("value","rows","text") if k in row]
    if len(wants)!=1:
        raise ValueError("Unexpected check field")
    if "text" in row:
        clean["text"] = _literal(row["text"])
    if "absent" in row:
        clean["absent"] = _literal(row["absent"])
    if "line" in row:
        line = row["line"]
        if not isinstance(line,list) or not 1<=len(line)<=8:
            raise ValueError("Invalid check")
        clean["line"] = [_literal(w) for w in line]
    if "value" in row:
        clean["value"] = _literal(row["value"])
    if "rows" in row:
        clean["rows"] = _number(0,2000)(row["rows"])
    return clean


def _table_step(row):
    allowed = {"type","on","name","columns","rows"}
    if set(row)-allowed or row.get("on") not in ("postgresql","mysql"):
        raise ValueError("Unexpected preparation field")
    columns,rows = row.get("columns"),row.get("rows") or []
    platforms.table(row["on"],row.get("name"),columns,rows)
    return dict(type="table",on=row["on"],name=row["name"],columns=[[c,t] for c,t in columns],rows=rows)


def _step(row):
    if isinstance(row,dict) and row.get("type")=="table":
        return _table_step(row)
    if not isinstance(row,dict) or not isinstance(row.get("type"),str) or row["type"] not in SETUP:
        raise ValueError("Unknown preparation")
    _,required,optional = SETUP[row["type"]]
    if set(row)-{"type",*required,*optional}:
        raise ValueError("Unexpected preparation field")
    return dict(type=row["type"],**{k:f(row.get(k)) for k,f in {**required,**optional}.items() if k in row or k in required})


_LANGS = ("python","bash","node","go","c","java","julia")
_JAVA = re.compile(r"[A-Za-z_][A-Za-z0-9_]*")


def _program_check(row):
    """Run one program of the learner. The path stays inside the exercise folder."""
    allowed = {"id","type","label","hint","lang","path","args","stdin","stdout"}
    if set(row)-allowed:
        raise ValueError("Unexpected check field")
    if not isinstance(row.get("id"),str) or not _ID.fullmatch(row["id"]) or row["id"]=="lab":
        raise ValueError("Invalid check ID")
    lang = row.get("lang")
    if lang not in _LANGS:
        raise ValueError("Invalid option")
    path = _path(row.get("path"))
    if path.startswith("/"):
        raise ValueError("Invalid lab path")
    if lang=="c" and not path.endswith(".c") or lang=="go" and not path.endswith(".go") or lang=="java" and (not path.endswith(".java") or not _JAVA.fullmatch(Path(path).name[:-5])):
        raise ValueError("Invalid lab path")
    clean = dict(id=row["id"],type="program",label=text(row.get("label"),200),hint=text(row.get("hint",""),600,True),lang=lang,path=path)
    if "args" in row:
        args = row["args"]
        if not isinstance(args,list) or len(args)>12:
            raise ValueError("Invalid arguments")
        for arg in args:
            if not isinstance(arg,str) or len(arg)>200 or _CTRL.search(arg) or "\n" in arg:
                raise ValueError("Invalid arguments")
        clean["args"] = args
    if "stdin" in row:
        clean["stdin"] = text(row["stdin"],4000,True)
    if not isinstance(row.get("stdout"),str) or len(row["stdout"])>4000 or _CTRL.search(row["stdout"]):
        raise ValueError("Invalid lab text")
    clean["stdout"] = row["stdout"]
    return clean


def _check(row):
    if isinstance(row,dict) and row.get("type") in ("look","query"):
        return _gear_check(row)
    if isinstance(row,dict) and row.get("type")=="program":
        return _program_check(row)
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
    def needed(item,table):
        if item["type"] in ("look","query","table"):
            return item["on"]
        if item["type"]=="program":
            return "files" if item["lang"]=="bash" else item["lang"]
        return table[item["type"]][0]
    needs = {*needs,*(needed(c,CHECKS) for c in checks),*(needed(x,SETUP) for x in steps)}-{None}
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
    if set(body)-{"mode","caps","devices",*_CONFIG[mode]}:
        raise ValueError("Unexpected target field")
    caps = body.get("caps",list(DEFAULT_CAPS[mode]))
    # A course with only equipment has no Linux machine. Its capabilities are platform names.
    if not isinstance(caps,list) or any(c not in CAPS for c in caps) or (mode=="theory" and any(c not in platforms.PLATFORMS for c in caps)):
        raise ValueError("Invalid capabilities")
    chosen = {} if body.get("devices") is None else body["devices"]
    if not isinstance(chosen,dict) or any(k not in platforms.PLATFORMS or not isinstance(v,str) or not _ID.fullmatch(v) for k,v in chosen.items()):
        raise ValueError("Invalid devices")
    clean = dict(mode=mode,caps=[c for c in CAPS if c in caps])
    if chosen:
        clean["devices"] = {k:chosen[k] for k in platforms.CAPS if k in chosen}
    rules = {"machine":_ID,"guest":_ALIAS,"context":_ALIAS,"container":_ALIAS,"hostname":_HOST,
             "template":_NAME,"snapshot":_NAME}
    for key in _CONFIG[mode]:
        value = body.get(key,"")
        if not isinstance(value,str) or (value and not rules[key].fullmatch(value)):
            raise ValueError("Invalid "+key)
        clean[key] = value
    needed = {"machine":("machine",),"ssh":("guest","hostname"),"vm":("guest","hostname"),"container":("context","container")}.get(mode,())
    clean["configured"] = all(clean[k] for k in needed) or (mode=="theory" and bool(chosen or any(c in platforms.PLATFORMS for c in caps)))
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


# What an install can add. Equipment that is not installed this way is connected instead.
_INSTALL = {
    "python":"python","node":"node","go":"go","c":"c","java":"java","julia":"julia",
    "docker":"docker","kubernetes":"kubernetes","helm":"kubernetes","frr":"frr",
    "postgresql":"postgresql","mysql":"mariadb","redis":"redis","mongodb":"mongodb",
    "git":"git","tofu":"opentofu","aws":"aws","azure":"azure","gcloud":"gcloud",
}


def machine_caps():
    """Capabilities a Linux machine can have. FortiGate, Cisco and the other equipment are not here."""
    keep = set(_LINUX_CAPS)|{k for k,reach in platforms.REACH.items() if reach=="tool"}|set(platforms.LOCAL)
    return [c for c in CAPS if c in keep]


def remedy(cap):
    """install software, connect that equipment, or create a machine."""
    if cap in _INSTALL:
        return {"do":"install","software":_INSTALL[cap]}
    if cap in platforms.PLATFORMS and platforms.REACH.get(cap) in ("ssh","sql") and cap not in _LINUX_CAPS:
        return {"do":"connect","platform":cap}
    return {"do":"create"}


def availability(lab,config):
    """ready, variant (paper alternative) or unavailable, with the missing capabilities."""
    have = set(config.get("caps") or [])|set(config.get("devices") or {})
    missing = [n for n in lab["needs"] if n not in have]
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


# The program runs as the learner. A check that was started as root has to drop, or it does not run.
STUDENT = r'''student_name() {
  if [ "$(id -u)" != 0 ]; then id -un; return 0; fi
  if [ -n "${SUDO_USER:-}" ] && [ "$SUDO_USER" != root ]; then printf '%s\n' "$SUDO_USER"; return 0; fi
  local who dir
  dir=${STUDY_LAB_DIR:-$HOME/study-lab}
  who=$(stat -c %U -- "$dir" 2>/dev/null || true)
  if [ -n "$who" ] && [ "$who" != root ] && id -- "$who" >/dev/null 2>&1; then printf '%s\n' "$who"; return 0; fi
  if id study >/dev/null 2>&1; then printf '%s\n' study; return 0; fi
  return 1
}'''


# The learner's program, or the one the exercise asks to mend. It reads the system and its tools and writes in the exercise
# folder and in the temporary ones: not in the rest of the home, where the keys are. The kernel holds it (Landlock), and what it
# leaves running ends with it. It is sealed too, because an exercise may bring code, or have brought it in an earlier one: no
# connections, because a socket of Docker or of the session would do for it what it cannot do, no permissions of files, no
# signals, no look at other processes, and only a temporary folder of its own, which goes afterwards. Where the kernel cannot do all that, it only runs if no exercise ever left a file on that machine: what
# the learner wrote from nothing does as much by hand.
_JAIL = """import ctypes,os,platform,resource,shutil,signal,struct,sys,tempfile,time
lib = ctypes.CDLL(None,use_errno=True)
number = lambda *a: lib.syscall(*[x if isinstance(x,bytes) or x is None else ctypes.c_long(x) for x in a])
at = sys.argv.index("--")
def processes():
    for one in filter(str.isdigit,os.listdir("/proc")):
        try:
            with open("/proc/"+one+"/stat") as f: row = f.read().rpartition(")")[2].split()
            yield int(one),int(row[1]),int(row[17]),os.stat("/proc/"+one).st_uid
        except (OSError,ValueError,IndexError): pass
def hold(places):
    version = number(444,None,0,1)
    if version<1: os._exit(1)
    every = (1<<(13 if version<2 else 14 if version<3 else 15))-1
    attr = struct.pack("QQQ",every,0,3) if version>5 else struct.pack("Q",every)
    rules = number(444,attr,len(attr),0)
    for one in places:
        place = os.open(one[2:],os.O_PATH|os.O_CLOEXEC)
        if number(445,rules,1,struct.pack("=Qi",(every if one[0]=="w" else 13)&(every if os.path.isdir(one[2:]) else 1<<14|7),place),0): os._exit(1)
    if lib.prctl(38,1,0,0,0) or number(446,rules,0): os._exit(1)
def seal():
    # socket, io_uring (which could open one), the permissions, owner and attributes of a path, and signals.
    arch,calls = {"x86_64":(0xC000003E,(41,425,90,92,94,260,268,452,188,189,197,198,463,466,62,200,234,129,297,424)),
                  "aarch64":(0xC00000B7,(198,425,53,54,452,5,6,14,15,463,466,129,130,131,138,240,424))}.get(platform.machine(),(0,()))
    if not arch or struct.calcsize("P")!=8: sys.exit(1)
    # A second fence inside the first one: the compiler needed more.
    own = ["w:"+os.environ["TMPDIR"],"r:/proc/self","r:/dev",*("w:/dev/"+x for x in ("null","zero","full","random","urandom")),*("r:/proc/"+x for x in ("sys","cpuinfo","meminfo","stat","loadavg","uptime","version","filesystems"))]
    first = [x for x in os.environ["STUDY_PLACES"].split(chr(10)) if x[2:] not in ("/proc","/run","/tmp","/var/tmp","/dev")]
    hold([("r:"+x[2:] if x.endswith("/.cache") else x) for x in first]+[x for x in own if os.path.exists(x[2:])])
    n = len(calls)
    steps = [(0x20,0,0,4),(0x15,0,n+3,arch),(0x20,0,0,0),(0x35,n+1,0,0x40000000),*((0x15,n-i,0,c) for i,c in enumerate(calls)),(6,0,0,0x7fff0000),(6,0,0,0x5000d)]
    code = ctypes.create_string_buffer(b"".join(struct.pack("=HBBI",*x) for x in steps))
    if lib.prctl(38,1,0,0,0) or lib.prctl(22,2,ctypes.create_string_buffer(struct.pack("@HP",len(steps),ctypes.addressof(code))),0,0): sys.exit(1)
if sys.argv[1]=="seal":
    seal()
    keep = {k:v for k,v in os.environ.items() if k in ("PATH","HOME","USER","LOGNAME","SHELL","LANG","TERM","TZ","TMPDIR","JAVA_TOOL_OPTIONS","GOMEMLIMIT") or k.startswith("LC_")}
    os.execvpe(sys.argv[at+1],sys.argv[at+1:],keep)
if lib.prctl(36,1,0,0,0): sys.exit(1)
with open("/proc/self/cmdline") as f: os.environ["STUDY_SEAL"] = f.read().split(chr(0))[3]
os.environ["STUDY_PLACES"] = chr(10).join(sys.argv[2:at])
def free():
    with open("/proc/meminfo") as f: rows = dict(x.split(":") for x in f)
    left = lambda place: (lambda v: v.f_bavail*v.f_frsize)(os.statvfs(place))
    return left("."),left(tempfile.gettempdir()),int(rows["MemAvailable"].split()[0])*1024
most = sum(x[2] for x in processes() if x[3]==os.getuid())+256
hard = resource.getrlimit(resource.RLIMIT_NPROC)[1]
most = most if hard<0 else min(most,hard)
for one in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT): signal.signal(one,lambda *_: sys.exit(143))
# No program of an exercise needs half a gigabyte of disk, nor the last of the memory.
disk,temp,memory = free()
least = (disk-(1<<29),temp-(1<<29),min(memory//2,1<<27))
os.environ["TMPDIR"] = mine = tempfile.mkdtemp(prefix="study-")
child = os.fork()
if not child:
    try:
        for one in (signal.SIGTERM,signal.SIGHUP,signal.SIGINT): signal.signal(one,signal.SIG_DFL)
        resource.setrlimit(resource.RLIMIT_NPROC,(most,most))
        hold(sys.argv[2:at])
        os.execvp(sys.argv[at+1],sys.argv[at+1:])
    finally: os._exit(127)
end,status = time.monotonic()+150,None
try:
    while status is None and time.monotonic()<end:
        one,how = os.waitpid(-1,os.WNOHANG)
        if one==child: status = how>>8 or (how&127 and 128+(how&127))
        elif not one:
            if any(a<b for a,b in zip(free(),least)): break
            time.sleep(.02)
finally:
    # What it left behind is ours now, wherever it went.
    end = time.monotonic()+10
    while time.monotonic()<end:
        for one,above,_,_ in processes():
            if above==os.getpid(): os.kill(one,signal.SIGKILL)
        try:
            while os.waitpid(-1,os.WNOHANG)[0]: pass
        except ChildProcessError: break
        time.sleep(.01)
    shutil.rmtree(mine,ignore_errors=True)
sys.exit(124 if status is None else status)
"""
_HOLD = r"""hold=(setpriv --no-new-privs); _home=$(getent passwd "$who" | cut -d: -f6); _py="""+shlex.quote(_JAIL)+r"""
_jail=(python3 -I -c "$_py" held)
for _d in /usr /bin /sbin /lib /lib64 /etc /opt /proc /sys /run /snap /var/lib "$_home"/.local "$_home"/.nvm "$_home"/.pyenv "$_home"/.juliaup "$_home"/.julia "$_home"/.sdkman "$_home"/.asdf "$_home"/go; do
  [ -e "$_d" ] && _jail+=("r:$_d"); done
for _d in "$PWD" /tmp /var/tmp /dev "$_home"/.cache; do [ -e "$_d" ] && _jail+=("w:$_d"); done
as "$who" "${hold[@]}" "${_jail[@]}" -- bash -c 'python3 -I -c "$STUDY_SEAL" seal -- true' 2>/dev/null </dev/null && { hold+=("${_jail[@]}" --); held=yes; }"""
# Noted when an exercise brings files, beside the list of what was made: no exercise can write or remove there (ours).
_GIVEN = ".study-lab-given"
_SEAL = '${STUDY_SEAL:+python3 -I -c "$STUDY_SEAL" seal --} '  # the fence is what sets it


def _program_probe(c,given=False):
    """Shell that sets rc and seen. The program's own output is not printed. given: this exercise brings files of its own."""
    q = shlex.quote
    path,args = "./"+c["path"],c.get("args") or []
    files = "ulimit -f 65536 2>/dev/null || true; "
    mem = "ulimit -v 2097152 2>/dev/null || true; "
    # The compiler is of the machine. What is sealed is the program.
    if c["lang"]=="c":
        # No exec: the EXIT trap has to remove the build directory.
        inner = files+mem+'d=$(mktemp -d) || exit 9; trap \'rm -rf "$d"\' EXIT; gcc -O2 -o "$d/p" "$1" && timeout -k 5 20 '+_SEAL+'"$d/p" "${@:2}"'
        launch = "bash -c "+q(inner)+" _ "+q(path)+" "+" ".join(q(a) for a in args)
    elif c["lang"]=="java":
        inner = files+'export JAVA_TOOL_OPTIONS=-Xmx512m; d=$(mktemp -d) || exit 9; trap \'rm -rf "$d"\' EXIT; b=$(basename -- "$1" .java); cp -- "$1" "$d/$b.java" && javac -proc:none -d "$d" "$d/$b.java" && timeout -k 5 20 '+_SEAL+'java -cp "$d" "$b" "${@:2}"'
        launch = "bash -c "+q(inner)+" _ "+q(path)+" "+" ".join(q(a) for a in args)
    elif c["lang"]=="go":
        # The first build on a small machine is slow, and that says nothing about the program.
        inner = files+'d=$(mktemp -d) || exit 9; trap \'rm -rf "$d"\' EXIT; GOMEMLIMIT=256MiB timeout -k 5 90 go build -o "$d/p" "$1" && timeout -k 5 20 '+_SEAL+'"$d/p" "${@:2}"'
        launch = "bash -c "+q(inner)+" _ "+q(path)+" "+" ".join(q(a) for a in args)
    else:
        # -E -s ignores PYTHONPATH and the user site, and still lets the script import its neighbours.
        argv = {"python":["python3","-E","-s"],"bash":["bash","--noprofile","--norc"],
                "node":["env","NODE_OPTIONS=--max-old-space-size=512","node"],
                "julia":["julia","--startup-file=no","--quiet","--heap-size-hint=256M"]}[c["lang"]]
        inner = files+(mem if c["lang"] in ("python","bash") else "")+'timeout -k 5 20 '+_SEAL+'"$@"'
        launch = "bash -c "+q(inner)+" _ "+" ".join(q(a) for a in [*argv,path,*args])
    tool = {"c":"gcc","java":"javac","python":"python3"}.get(c["lang"],c["lang"])
    stdin = q(c.get("stdin",""))
    want = q(c["stdout"])
    # The output goes to a file. A program that backgrounds and keeps a pipe open cannot stall the check.
    return "\n".join([
        'who=$(student_name) || who=',
        'if [ -z "$who" ] || [ "$who" = root ] || [ "$(id -u -- "$who" 2>/dev/null || echo 0)" = 0 ]; then rc=3; seen=no-user',
        # A folder the learner cannot enter says nothing about the program.
        f'elif [ -e {q(path)} ] && ! as "$who" test -r {q(path)}; then rc=3; seen=no-access',
        "else",
        '  code=; _out=$(mktemp) || _out=',
        '  if [ -z "$_out" ]; then rc=3; seen=missing',
        "  else",
        # The program may come from the course: it cannot become root, not even where sudo asks for no password.
        # Where that cannot be promised, it does not run.
        "    if ! setpriv --no-new-privs true 2>/dev/null; then code=nopriv",
        f'    elif ! as "$who" bash -c \'command -v "$1" >/dev/null\' _ {tool}; then code=notool; else',
        "    held=",
        # On a new machine that folder does not exist yet, and Go needs it.
        *(['    as "$who" bash -c \'mkdir -p "$HOME/.cache"\' 2>/dev/null || true'] if c["lang"]=="go" else []),
        _HOLD,
        '    [ -n "$held" ] || '+("" if given else f'{{ [ ! -e /var/lib/study-lab/{_GIVEN} ] && [ ! -e "$_home/{_GIVEN}" ]; }} || ')+"code=given",
        f'    if [ "$code" != given ]; then printf %s {stdin} | as "$who" "${{hold[@]}}" {launch} >"$_out" 2>/dev/null',
        "    code=${PIPESTATUS[1]}; fi; fi",
        '    size=$(wc -c < "$_out" 2>/dev/null || echo 0); body=$(head -c 100000 "$_out" 2>/dev/null | tr -d "\\0" || true)',
        # Bash drops the empty bytes on its own: an output with them is another output.
        '    whole=$(tr -d "\\0" < "$_out" 2>/dev/null | wc -c || echo 0); rm -f "$_out"',
        f'    want=$(printf %s {want})',
        '    got=$(printf \'%s\' "$body" | awk \'{ sub(/[ \\t\\r]+$/, ""); printf "%s\\n", $0 }\'; printf X)',
        '    exp=$(printf \'%s\' "$want" | awk \'{ sub(/[ \\t\\r]+$/, ""); printf "%s\\n", $0 }\'; printf X)',
        '    if [ "$code" = nopriv ]; then rc=3; seen=no-setpriv',
        '    elif [ "$code" = given ]; then rc=3; seen=given',
        '    elif [ "$code" = 124 ]; then rc=1; seen=timeout',
        '    elif [ "$code" = 137 ]; then rc=1; seen=timeout',
        '    elif [ "$code" = notool ]; then rc=3; seen=missing',
        '    elif [ "$size" -gt 100000 ]; then rc=1; seen=too-long',
        '    elif [ "$got" = "$exp" ] && [ "$size" = "$whole" ] && [ "$code" = 0 ]; then rc=0; seen=',
        "    else rc=1; seen=mismatch; fi",
        "  fi",
        "fi",
    ])


def _on_linux(check):
    """Traditional probes, and looks a connected Linux machine can run itself."""
    if check["type"] not in ("look","query"):
        return True
    return platforms.REACH[check["on"]]=="tool" or check["on"] in platforms.LOCAL


def _elsewhere(check,gear):
    return check["type"] in ("look","query") and check["on"] in gear and platforms.REACH[check["on"]]!="tool"


def _mark(ident):
    return (f'printf \'{MARK} %s %s %s\\n\' {ident} "$rc" '
            '"$(printf %s "$seen" | tr -c \'[:alnum:].:*/_-\' \' \' | cut -c1-60)"')


def _gear_probe(c):
    """Bash that sets rc and seen. The answer stays in a variable and is never printed."""
    q = shlex.quote
    if c["type"]=="look":
        body = platforms.shell(c["on"],c["command"],directory=c.get("dir",""))
        if c["on"] in ("git","tofu"):
            # A root checker must not run repo filters or plugins. The learner runs them.
            ask = ('who=$(student_name) || who=; if [ -z "$who" ] || [ "$who" = root ] || [ "$(id -u -- "$who" 2>/dev/null || echo 0)" = 0 ]; then exit 9; fi; '
                   f'as "$who" env GIT_CONFIG_GLOBAL=/dev/null GIT_CONFIG_SYSTEM=/dev/null bash -c {q(body)}')
        else:
            ask = body
    else:
        ask = platforms.shell(c["on"],c["sql"],c.get("database",""))
    # Half an answer cannot prove that something is gone, nor how many rows there are.
    whole = '[ "$code" != 0 ]' if c["type"]=="query" or "absent" in c else '[ "$code" != 0 ] && [ -z "$out" ]'
    # $(…) drops the line ends of the answer, and an empty row is only that. The X keeps them.
    lines = [f'out=$({ask} 2>/dev/null; e=$?; printf X; exit $e); code=$?; out=${{out%X}}' if c["type"]=="query" else f'out=$({ask} 2>/dev/null); code=$?',
             'flat=$(printf \'%s\\n\' "$out" | '+("" if c["on"] in platforms.CASED else "tr '[:upper:]' '[:lower:]' | ")+'tr -s \' \\t\' \' \')',
             f'if [ "$code" = 9 ] || {{ {whole}; }}; then rc=3; seen=no-answer',
             'elif [ "${#out}" -gt 200000 ]; then rc=3; seen=too-long',
             'elif printf \'%s\\n\' "$out" | grep -Eqi \'(^|[^[:alnum:]])(%[[:space:]]*(invalid|incomplete|ambiguous|unknown|authorization|bad)|syntax error|unknown command|unknown action|bad command|invalid (command|input|syntax)|permission denied|command (parse error|fail)|parsing error|unrecognized command|command fail)\'; then rc=3; seen=rejected',
             "else"]
    if c["type"]=="look" and "line" in c:
        words = "\037".join(platforms.flat(w,c["on"]) for w in c["line"])
        lines.append(f'  if printf \'%s\\n\' "$flat" | awk -v words={q(words)} \'{_AWK}\'; then rc=0; seen=; else rc=1; seen=not-there; fi')
    elif c["type"]=="query" and "rows" in c:
        lines.append(f'  n=$(printf \'%s\' "$out" | awk \'END{{print NR+0}}\'); if [ "$n" = {c["rows"]} ]; then rc=0; seen=; else rc=1; seen="$n rows"; fi')
    elif c["type"]=="query" and "value" in c:
        lines.append('  cell=$(printf \'%s\' "$out" | head -n 1 | cut -f1)')
        lines.append(f'  want={q(c["value"])}')
        lines.append('  if [ -z "$out" ]; then rc=1; seen=nothing; elif [ "$cell" = "$want" ] || awk -v a="$cell" -v b="$want" \'function d(x){ gsub(/[^0-9]/,"",x); return length(x) } BEGIN{ exit !(d(a)<16 && d(b)<16 && a ~ /^-?[0-9]+([.][0-9]+)?$/ && b ~ /^-?[0-9]+([.][0-9]+)?$/ && a+0==b+0) }\'; then rc=0; seen=; elif [ -z "$cell" ]; then rc=1; seen=nothing; elif printf \'%s\' "$cell" | grep -Eqx -- "-?[0-9]{1,15}([.][0-9]{1,15})?"; then rc=1; seen=$cell; else rc=1; seen=other-value; fi'.replace("-?[0-9]{1,15}([.][0-9]{1,15})?","-?[0-9]{1,15}([.][0-9]{1,15})?" if platforms.shown(c["sql"]) else "^$"))
    else:
        key = "absent" if "absent" in c else "text"
        want = q(platforms.flat(c[key],c["on"]))
        good = "rc=1; seen=still-there" if key=="absent" else "rc=0; seen="
        bad = "rc=0; seen=" if key=="absent" else "rc=1; seen=not-there"
        lines.append(f'  if printf \'%s\' "$flat" | grep -Fq -- {want}; then {good}; else {bad}; fi')
    lines.append("fi")
    return "\n".join(lines)


_AWK = r"""function boundary(s, p, n,   b, a) { b=(p==1)?"":substr(s,p-1,1); a=(p+n>length(s))?"":substr(s,p+n,1); return (b !~ /[[:alnum:].]/ && a !~ /[[:alnum:]]/ && substr(s,p+n-1,3) !~ /^[0-9][.][0-9]/) }
function findw(s, w,   p, i, n) { n=length(w); if (n==0) return 0; p=1; while (p<=length(s)) { i=index(substr(s,p), w); if (i==0) return 0; i=p+i-1; if (boundary(s,i,n)) return i+n; p=i+1 } return 0 }
BEGIN { n=split(words, want, "\037") }
{ at=1; good=1; for (i=1; i<=n; i++) { nxt=findw(substr($0, at), want[i]); if (nxt==0) { good=0; break } at=at+nxt-1 } if (good) { found=1; exit 0 } }
END { exit found?0:1 }"""


def script(lab,hostname="",gear=()):
    """Read-only bash script. It prints one line per check and changes nothing. What `gear` answers is not asked here."""
    lab = dict(lab,checks=[c for c in lab["checks"] if not _elsewhere(c,gear)])
    # The subshell keeps `exit` from closing the terminal where the learner pastes this.
    lines = ["# Study Lab · "+lab["id"]+" · read-only checks","("]
    if any(c["type"]=="program" for c in lab["checks"]):
        lines[0] += ". It also runs your program, as you, without network and only inside the exercise folder"
    if hostname:
        lines.append(f'if [ "$(hostname)" != {shlex.quote(hostname)} ]; then echo "{MARK} wrong-host"; exit 9; fi')
    lines.append(f'echo "{MARK} lab {lab["id"]}"')
    if any(not c["path"].startswith("/") for c in lab["checks"] if "path" in c) or any(c.get("dir") for c in lab["checks"]):
        # Without the exercise folder nothing can be verified, which is not a failure.
        lines.append(f'cd "${{STUDY_LAB_DIR:-$HOME/study-lab}}" 2>/dev/null || {{ echo "{MARK} no-folder"; exit 8; }}')
    if any("path" in c for c in lab["checks"]):
        lines.append(LOOK)
    if any(c["type"]=="program" or c["type"] in ("look","query") and _on_linux(c) for c in lab["checks"]):
        lines.append(platforms.SHELL)
    if any(c["type"]=="program" or c.get("on") in ("git","tofu") for c in lab["checks"]):
        lines.append(STUDENT)
    for c in lab["checks"]:
        if c["type"] in ("look","query") and not _on_linux(c):
            continue
        if c["type"]=="program":
            lines += ["rc=3; seen=",_program_probe(c,any(s["type"]=="file" for s in lab.get("setup") or [])),_mark(c["id"])]
        elif c["type"] in ("look","query"):
            lines += ["rc=3; seen=",_gear_probe(c),_mark(c["id"])]
        else:
            lines.append(f'rc=3; seen=; {_probe(c)}; {_mark(c["id"])}')
    lines += [f'echo "{MARK} end"',")"]
    return "\n".join(lines)+"\n"


def orders(lab):
    """Read-only orders to type when that equipment is not connected. No secrets."""
    out = []
    for c in lab["checks"]:
        if c["type"]=="look":
            row = dict(id=c["id"],on=c["on"],command=c["command"])
            if c.get("dir"):
                row["dir"] = c["dir"]
            out.append(row)
        elif c["type"]=="query":
            row = dict(id=c["id"],on=c["on"],command=c["sql"])
            if c.get("database"):
                row["database"] = c["database"]
            out.append(row)
    return out


# A preparation may only touch the exercise folder and what an earlier preparation made. Whatever
# the machine already had in /srv, /opt, /var/www or /tmp is left alone, links included.
GUARD = '''if [ "$(id -u)" = 0 ]; then made=/var/lib/study-lab/made; else made=$HOME/.study-lab-made; fi
mkdir -p -- "$(dirname -- "$made")" && touch -- "$made" || exit 8
ours() {
  p=$(readlink -m -- "$(dirname -- "$1")")/$(basename -- "$1")
  case "$p" in */.study-lab-*) why=outside; return 1;; "$here"/*) return 0;; /srv/?*|/opt/?*|/var/www/?*|/tmp/?*) ;; *) why=outside; return 1;; esac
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
    if kind=="table":
        return platforms.shell_table(x["on"],platforms.table(x["on"],x["name"],x["columns"],x["rows"]))
    if "path" in x:
        path = q(x["path"] if x["path"].startswith("/") else "./"+x["path"])
        chmod = f' && chmod {x["mode"]} {path}' if "mode" in x else ""
    if kind=="dir":
        # A folder that was already there serves as it is, but its permissions are not changed.
        there = "" if chmod else f"{{ [ -d {path} ] && [ ! -L {path} ]; }} || "
        return f"{there}{{ ours {path} && mkdir -p -- {path} && [ ! -L {path} ]{chmod}; }}"
    if kind=="file":
        body = base64.b64encode(x["text"].encode()).decode()
        return f"ours {path} && touch -- \"$(dirname -- \"$made\")/{_GIVEN}\" && mkdir -p -- \"$(dirname -- {path})\" && rm -f -- {path} && printf %s {body} | base64 -d > {path}{chmod}"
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
                # Any other one stays, even with the name of the exercise: nothing proves who made it. The page says how to remove it.
                f'if row=$(getent passwd {name}); then case "$row" in *:study-lab-practice:*) userdel -r {name} >/dev/null 2>&1 || ! getent passwd {name} >/dev/null;; *) why=taken; false;; esac; fi')
    if kind=="group":
        return f"getent group {x['name']} >/dev/null || groupadd {x['name']}"
    if kind=="package":
        return "pkg "+q(x["name"])
    verb = {"started":"start","stopped":"stop","enabled":"enable","disabled":"disable"}[x["state"]]
    return f"timeout 60 systemctl {verb} -- {q(x['name'])} >/dev/null 2>&1"


def setup_script(lab,numbers=None):
    """Leaves the starting point of a lab. It stops at the first step that fails.

    numbers are the original 1-based indexes, so a later chunk still points at the full lab.
    """
    chosen = list(enumerate(lab["setup"],1)) if numbers is None else [(n,lab["setup"][n-1]) for n in numbers]
    lines = ["(",f'echo "{MARK} setup {lab["id"]}"','here=${STUDY_LAB_DIR:-$HOME/study-lab}','mkdir -p -- "$here" && cd "$here" && here=$(pwd -P) || exit 8','umask 022',GUARD]
    if any(x["type"]=="table" for _,x in chosen):
        lines.insert(1,platforms.SHELL)
    steps = [(x["type"]=="owner" and not x["path"].startswith("/"),f'why=; {{ {_action(x)}; }} || {{ echo "{MARK} failed {n} $why"; exit 7; }}')
             for n,x in chosen]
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


# A prompt, and only a prompt. A sentence that happens to end with the order does not count.
_PROMPTS = r"(?:PS [A-Za-z]:\\[^>]*>|(?:MariaDB )?\[[^\]\n]{1,80}\] ?[#>$]|[\w.@:~/-]{1,80}(?: ?\([^)\n]{1,40}\))? ?[#>$]|[\w.-]+=[*!]?[#>])"
_PROMPT = re.compile(rf"(?i)^{_PROMPTS}$")
_PROMPTED = re.compile(rf"(?i)^{_PROMPTS}")
_WORD = re.compile(r"\w+\$|[^@:~\s]*/[^@:~\s]*[#>$]")
_PROMPT_START = re.compile(rf"(?i)^{_PROMPTS}\s*\S?")
# The routes a router has chosen: "C>* 10.0.0.0/24 is directly connected".
_ROUTE = re.compile(r"^[A-Za-z]>[*\w]? ?\s*[\da-fA-F:.]+/\d")
_TABLE_FOOT = re.compile(r"(?i)^\s*(?:\(\d+ (?:rows?|filas?)(?: affected)?\)|\d+ rows? in set\b.*|empty set\b.*|\d+ rows? selected\.?|no rows selected\.?)\s*$")


def _prompt_line(line):
    line = line.strip()
    return bool(_PROMPT_START.match(line)) and not _ROUTE.match(line)


def _slice(output,command,whole=False,table=True):
    """Output of the last line whose prompt is followed by this order, up to the next prompt.

    Empty when there is nothing and no other prompt either: the screen was cut and proves nothing.
    whole: the end has to be there, because what is counted or missing may come after the cut.
    """
    want = " ".join(command.split()).rstrip("; ")
    lines = output.splitlines()
    hit = None
    for i,line in enumerate(lines):
        flat = " ".join(line.split()).rstrip("; ")
        if not flat.endswith(want):
            continue
        prefix = flat[:len(flat)-len(want)].strip()
        if prefix and (prefix in "#$>" or _PROMPT.fullmatch(prefix)):
            hit,mine = i,prefix
    if hit is None:
        return None
    # A prompt of a single sign only ends at itself: that sign alone says little on another line.
    bare = len(mine)==1
    body,closed = [],False
    for line in lines[hit+1:]:
        # «precio$ 10» and «Ethernet0/1# up» look like a prompt too: they only are one if the order was typed there.
        if bare and (line.strip()==mine or line.startswith(mine+" ")) or _prompt_line(line) and (not bare and line.strip().startswith(mine[:-1]) or not _WORD.fullmatch(_PROMPTED.match(line.strip())[0].rstrip())):
            closed = True
            break
        body.append(line)
    text = "\n".join(body)
    if whole and not closed and not (table and any(_TABLE_FOOT.match(line) for line in body)):
        return ""
    return text if text.strip() else "\n" if closed else ""


def _is_rule(line):
    text = line.strip()
    return bool(text) and "-" in text and re.fullmatch(r"[+\-| ]+",text)


_BOX = re.compile(r"\s*\+-[-+]*\+\s*")


def _rules(lines):
    """One mark per line: whether it draws the table. A value may also be a dash, so its place counts and not only its look."""
    # The first one that draws says which kind of table it is.
    if _BOX.fullmatch(next((line for line in lines if _is_rule(line)),"")):
        return [bool(_BOX.fullmatch(line)) for line in lines]
    marks,header,top,wait = [],False,False,True
    for n,line in enumerate(lines):
        # Without a header, it is the line on top of it, or the header was left out when copying.
        rule = wait and _is_rule(line) and (header or not top and any(x.strip() and not _TABLE_FOOT.match(x) for x in lines[n+1:]))
        marks.append(bool(rule))
        if _TABLE_FOOT.match(line):
            header,top,wait = False,False,True
        elif rule:
            top,wait = True,not header
        elif line.strip():
            header = True
    return marks


def _cells(line,bars=False):
    raw = line.strip()
    if len(raw)>=2 and raw[0]=="|" and raw[-1]=="|":
        return [c.strip() for c in raw.strip("|").split("|")]
    if bars and "|" in raw:
        return [c.strip() for c in line.split("|")]
    if "\t" in line:
        return [c.strip() for c in line.split("\t")]
    parts = [c for c in re.split(r" {2,}",raw) if c]
    return parts or [raw]


def _parse_rows(text):
    """psql and mysql draw a header and rules. The value row is what follows the header."""
    lines = text.splitlines()
    foot = next((m for m in (re.match(r"\s*\(?(\d+) (?:rows?|filas?)\b",x) for x in lines if _TABLE_FOOT.match(x)) if m),None)
    rows = _table_rows(lines)
    # Fewer or more than the foot says: part of the screen is missing.
    return None if foot and int(foot[1])!=len(rows) else rows


def _table_rows(lines):
    marks = _rules(lines)
    if any(marks):
        pending,data,passed = [],[],False
        # Between bars, the header ends at the second rule. Without rows there is nothing after it.
        first = next(n for n,x in enumerate(lines) if x.strip())
        if sum(marks)>1 and marks[first]:
            lines,marks = lines[first+1:],marks[first+1:]
        for line,rule in zip(lines,marks):
            if rule or _TABLE_FOOT.match(line):
                said = re.match(r"\s*\((\d+) ",line)
                # An empty value is a line without anything. The foot says how many rows there were.
                while pending and not pending[-1].strip() and not (said and int(said[1])==len(pending)):
                    pending.pop()
                if passed and pending:
                    data = pending
                passed,pending = True,[]
                continue
            if passed:
                pending.append(line)
        pending = [x for x in pending if x.strip()]
        if pending:
            data = pending
        # psql draws no bars at the edges.
        bars = any(rule and "+" in line for line,rule in zip(lines,marks))
        return [_cells(line,bars) for line in data]
    return [_cells(line) for line in lines if line.strip() and not _TABLE_FOOT.match(line)]


def _from_gear(check,text):
    if check["type"]=="look":
        return platforms.judge(check,text)
    return platforms.compare(check,_parse_rows(text))


def _transcript(found,output,lab,only_missing):
    hit = False
    order = lambda c:" ".join((c.get("command") or c.get("sql") or "").split()).rstrip("; ")
    asked = {}
    for c in lab["checks"]:
        if c["type"] in ("look","query"):
            asked.setdefault(order(c),set()).add((c["on"],c.get("dir",""),c.get("database","")))
    for c in lab["checks"]:
        if c["type"] not in ("look","query") or (only_missing and c["id"] in found):
            continue
        piece = _slice(output,c.get("command") or c.get("sql"),"absent" in c or "rows" in c,c["type"]=="query")
        if piece is None:
            continue
        # The same order in two places: the screen does not say which one answered.
        found[c["id"]] = ("3","two-places") if len(asked[order(c)])>1 else _from_gear(c,piece) if piece else ("3","no-answer")
        hit = True
    return hit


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
    # On a new machine the exercise folder may not exist yet, and nothing could be looked at.
    empty = "no-folder" if found=={} and MARK+" no-folder" in (x.strip() for x in output.splitlines()) else "not-run"
    if found is None:
        found = {}
        if not _transcript(found,output,lab,False):
            raise ValueError("Output belongs to another lab")
    else:
        _transcript(found,output,lab,True)
    steps = []
    for c in lab["checks"]:
        rc,seen = found.get(c["id"],("3",empty))
        state = {"0":"pass","1":"fail","3":"unverified"}[rc]
        steps.append(dict(id=c["id"],label=c["label"],state=state,seen=seen,hint=c["hint"] if state=="fail" or seen=="no-answer" else ""))
    states = {s["state"] for s in steps}
    result = "failed" if "fail" in states else "passed" if states=={"pass"} else "incomplete"
    return dict(result=result,steps=steps)


def limit(lab):
    # A container check may wait three times 10 s. The page itself gives up after 240 s.
    # The first build of a Go program may take more than a minute.
    return min(220,30+35*len(lab["checks"])+90*any(c.get("lang")=="go" for c in lab["checks"]))


def _gear_ready(config):
    caps = config.get("caps") or []
    return bool(config.get("devices")) or any(c in platforms.PLATFORMS for c in caps)


def _usable(lab,config):
    if (not config["configured"] or config["mode"]=="theory") and not _gear_ready(config):
        raise ValueError("Target not configured")
    if availability(lab,config)["state"]!="ready":
        raise ValueError("Missing capabilities")


def _linux_setup(step,gear):
    if step["type"]!="table":
        return True
    if gear.get(step["on"]):
        return False
    return step["on"] in platforms.LOCAL


def _run_script(lab,config,run,remote,gear=()):
    """The Linux half of a check. Empty when there is no machine to ask."""
    # Connected equipment does not vouch for a machine nobody has set up.
    if not config["configured"]:
        return ""
    if config["mode"]=="machine":
        if remote is None:
            return ""
        output = remote(script(lab,"",gear),limit(lab),"root" in config.get("caps",[]))
        output = output if isinstance(output,str) else ""
        if f"{MARK} lab {lab['id']}" not in output and f"{MARK} wrong-host" not in output:
            output = f"{MARK} lab {lab['id']}\n"
        return output[:MAX_OUTPUT]
    if config["mode"]=="container":
        argv = ["docker","--context",config["context"],"exec","-i",config["container"],"bash","-s"]
        body = script(lab,"",gear)
    elif config["mode"] in ("ssh","vm"):
        argv = ["ssh","-oBatchMode=yes","-oStrictHostKeyChecking=yes","-oForwardAgent=no",
                "-oClearAllForwardings=yes","-oConnectTimeout=8",config["guest"],"bash -s"]
        body = script(lab,config["hostname"],gear)
    else:
        return ""
    try:
        done = run(argv,input=body,capture_output=True,text=True,timeout=limit(lab))
        output = done.stdout[:MAX_OUTPUT]
    except subprocess.TimeoutExpired as e:
        output = e.stdout or ""
        output = (output if isinstance(output,str) else output.decode(errors="replace"))[:MAX_OUTPUT]
    except (OSError,UnicodeError):
        output = ""
    if f"{MARK} lab {lab['id']}" not in output and f"{MARK} wrong-host" not in output:
        output = f"{MARK} lab {lab['id']}\n"
    return output


def _device_answer(folder,gear,check):
    target = (gear or {}).get(check["on"])
    if not target or not folder or platforms.REACH[check["on"]]=="tool":
        return None
    try:
        if check["type"]=="look":
            return platforms.judge(check,devices.look(folder,target,check["command"]))
        return platforms.compare(check,devices.query(folder,target,check["sql"],check.get("database","")))
    except MachineError as error:
        if str(error)=="driver":
            raise
        return "3","no-answer"


def prepare(lab,config,remote,gear=None,folder=None):
    """`remote(script, timeout, root)` runs one of our scripts on the connected machine."""
    gear = gear or {}
    # The equipment this course chose is not here: its tables are not made anywhere else instead.
    lost = next((x for x in lab["setup"] if x["type"]=="table" and x["on"] in (config.get("devices") or {}) and not gear.get(x["on"])),None)
    if lost:
        return dict(ok=False,unverified=True,step=lost)
    if not any(x["type"]=="table" for x in lab["setup"]):
        _usable(lab,config)
        if config["mode"]!="machine" or not config["configured"] or not lab["setup"]:
            raise ValueError("Nothing to prepare")
        return prepared(lab,remote(setup_script(lab),PREPARE_LIMIT,"root" in config["caps"]))
    _usable(lab,config)
    linuxish = [x for x in lab["setup"] if _linux_setup(x,gear)]
    # Before the first step: half a preparation is worse than none.
    if linuxish and (config["mode"]!="machine" or not config["configured"]):
        raise ValueError("Nothing to prepare")
    steps,nums = list(enumerate(lab["setup"],1)),[]
    # Other equipment does not depend on this machine. Its own steps go together: owners are set once, at the end.
    for n,step in steps:
        if step["type"]=="table" and gear.get(step["on"]):
            try:
                devices.fill(folder,gear[step["on"]],platforms.table(step["on"],step["name"],step["columns"],step["rows"]))
            except MachineError as error:
                if str(error)=="driver":
                    raise
                return dict(ok=False,unverified=True,step=step)
        elif _linux_setup(step,gear):
            nums.append(n)
        else:
            return dict(ok=False,unverified=True,step=step)
    return prepared(lab,remote(setup_script(lab,nums),PREPARE_LIMIT,"root" in config["caps"])) if nums else dict(ok=True)


def execute(lab,config,run=subprocess.run,remote=None,gear=None,folder=None):
    """Direct run on a dedicated target. The caller checks authorisation and confirmation."""
    if not any(c["type"] in ("look","query") for c in lab["checks"]):
        _usable(lab,config)
        if not config["configured"] or config["mode"]=="theory":
            raise ValueError("Target not configured")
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
    _usable(lab,config)
    gear = gear or {}
    linux = ""
    # The equipment this course chose is not here: this machine does not answer for it.
    lost = {c["id"] for c in lab["checks"] if c["type"] in ("look","query") and platforms.REACH[c["on"]]!="tool" and c["on"] in (config.get("devices") or {}) and c["on"] not in gear}
    if any(_on_linux(c) and not _elsewhere(c,gear) and c["id"] not in lost for c in lab["checks"]):
        linux = _run_script(dict(lab,checks=[c for c in lab["checks"] if c["id"] not in lost]),config,run,remote,gear)
        if f"{MARK} wrong-host" in linux:
            grade(lab,linux)
    marks = {}
    if linux:
        try:
            graded = grade(lab,linux)
        except ValueError as error:
            if str(error)=="Unexpected host":
                raise
            graded = None
        if graded:
            code = {"pass":"0","fail":"1","unverified":"3"}
            marks = {s["id"]:(code[s["state"]],s["seen"]) for s in graded["steps"]}
    lines = [f"{MARK} lab {lab['id']}"]
    for c in lab["checks"]:
        answered = _device_answer(folder,gear,c) if _elsewhere(c,gear) else None
        rc,seen = ("3","no-answer") if c["id"] in lost else answered if answered else marks.get(c["id"],("3","not-run"))
        lines.append(f"{MARK} {c['id']} {rc}"+(f" {seen}" if seen else " "))
    lines.append(f"{MARK} end")
    return grade(lab,"\n".join(lines)+"\n")
