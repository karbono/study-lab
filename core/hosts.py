"""What the learner already has in other platforms: enter once, look at the list and take the address.

Every connector only reads names, states and addresses. The identity is confirmed before anything is sent,
the platform is left at the end, and no password is ever kept. Adding a platform is
one row in PLATFORMS and a function that returns rows.
"""
import base64
import hashlib
import hmac
import http.client
import json
import re
import ssl
import tempfile
from pathlib import Path
from urllib.parse import quote, urlsplit
import xml.etree.ElementTree as ET
from xml.sax.saxutils import escape
import xmlrpc.client

import machines

MOST = 2000  # machines of one list
BYTES = 30_000_000


class HostError(machines.MachineError):
    """Codes for the page: address, unreachable, changed, wrong, denied, version, failed, slave, unknown."""


# ---- one connection, to the identity that was confirmed ----
class Link:
    def __init__(self,where,timeout=25):
        self.where,self.timeout,self.head = where,timeout,{}

    def ask(self,method,path,body=None,head=None,good=(200,201)):
        """(headers, body) of an answer. The certificate is looked at before sending anything."""
        plain = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        plain.check_hostname,plain.verify_mode = False,ssl.CERT_NONE  # replaced by the exact fingerprint
        link = http.client.HTTPSConnection(self.where["host"],self.where["port"],timeout=self.timeout,context=plain)
        try:
            link.connect()
            if not hmac.compare_digest(_mark(link),self.where["fingerprint"]):
                raise HostError("changed")
            link.request(method,path,body,{**self.head,**(head or {})})
            answer = link.getresponse()
            raw = answer.read(BYTES+1)
            if len(raw)>BYTES:
                raise HostError("failed")
        except (OSError,http.client.HTTPException):
            raise HostError("unreachable") from None
        finally:
            link.close()
        if answer.status in (401,403):
            raise HostError("wrong" if answer.status==401 else "denied")
        if answer.status==404:
            raise HostError("version")
        if answer.status not in good:
            fault = HostError("failed")
            fault.raw = raw
            raise fault
        return answer.headers,raw

    def json(self,method,path,body=None,head=None):
        got = self.ask(method,path,None if body is None else json.dumps(body),{"Accept":"application/json","Content-Type":"application/json",**(head or {})})[1]
        try:
            return json.loads(got)
        except ValueError:
            raise HostError("version") from None


def _mark(link):
    seen = hashlib.sha256(link.sock.getpeercert(True)).hexdigest().upper()
    return ":".join(seen[i:i+2] for i in range(0,64,2))


def _basic(user,password):
    return {"Authorization":"Basic "+base64.b64encode(f"{user}:{password}".encode()).decode()}


def _xml(raw):
    if b"\0" in raw or b"<!DOCTYPE" in raw.upper() or b"<!ENTITY" in raw.upper():
        raise HostError("failed")
    try:
        return ET.fromstring(raw)
    except (ET.ParseError,LookupError):
        raise HostError("version") from None


def _text(node,name):
    """The text of a child, whatever its namespace."""
    return next((x.text or "" for x in node if x.tag.rsplit("}",1)[-1]==name),"")


# ---- VMware: the same API answers in vCenter and in an ESXi on its own ----
def _soap(link,inner):
    body = ('<?xml version="1.0" encoding="UTF-8"?><soapenv:Envelope xmlns:soapenv="http://schemas.xmlsoap.org/soap/envelope/" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance">'
            f'<soapenv:Body>{inner}</soapenv:Body></soapenv:Envelope>').encode()
    try:
        head,raw = link.ask("POST","/sdk",body,{"Content-Type":"text/xml; charset=utf-8","SOAPAction":"urn:vim25/6.5"})
    except HostError as error:
        said = getattr(error,"raw",b"")
        if b"InvalidLogin" in said:
            raise HostError("wrong") from None
        if b"NoPermission" in said:
            raise HostError("denied") from None
        raise
    if (cookie := head.get("Set-Cookie")):
        link.head["Cookie"] = cookie.split(";")[0]
    return _xml(raw)


def vmware(link,user,password):
    got = _soap(link,'<RetrieveServiceContent xmlns="urn:vim25"><_this type="ServiceInstance">ServiceInstance</_this></RetrieveServiceContent>')
    about = next((x for x in got.iter() if x.tag.endswith("}returnval")),None)
    if about is None:
        raise HostError("version")
    ref = {k:escape(_text(about,k)) for k in ("rootFolder","propertyCollector","viewManager","sessionManager")}
    if not all(ref.values()):
        raise HostError("version")
    _soap(link,f'<Login xmlns="urn:vim25"><_this type="SessionManager">{ref["sessionManager"]}</_this><userName>{escape(user)}</userName><password>{escape(password)}</password></Login>')
    try:
        view = _soap(link,f'<CreateContainerView xmlns="urn:vim25"><_this type="ViewManager">{ref["viewManager"]}</_this><container type="Folder">{ref["rootFolder"]}</container><type>VirtualMachine</type><recursive>true</recursive></CreateContainerView>')
        view = escape(next((x.text or "" for x in view.iter() if x.tag.endswith("}returnval")),""))
        wanted = "".join(f"<pathSet>{x}</pathSet>" for x in ("name","runtime.powerState","guest.ipAddress","guest.net","config.template"))
        page = _soap(link,f'<RetrievePropertiesEx xmlns="urn:vim25"><_this type="PropertyCollector">{ref["propertyCollector"]}</_this><specSet><propSet><type>VirtualMachine</type><all>false</all>{wanted}</propSet>'
                          f'<objectSet><obj type="ContainerView">{view}</obj><skip>true</skip><selectSet xsi:type="TraversalSpec"><name>v</name><type>ContainerView</type><path>view</path><skip>false</skip></selectSet></objectSet></specSet><options><maxObjects>500</maxObjects></options></RetrievePropertiesEx>')
        rows = []
        seen = set()
        for _ in range(MOST):
            for item in (x for x in page.iter() if x.tag.endswith("}objects")):
                has = {_text(p,"name"):next((v for v in p if v.tag.endswith("}val")),None) for p in item if p.tag.endswith("}propSet")}
                value = lambda k: (has[k].text or "") if has.get(k) is not None else ""
                if value("config.template")=="true":
                    continue
                nets = [x.text or "" for x in (has["guest.net"].iter() if has.get("guest.net") is not None else ()) if x.tag.endswith("}ipAddress")]
                rows.append(dict(id=_text(item,"obj"),name=value("name"),on=value("runtime.powerState")=="poweredOn",ips=[value("guest.ipAddress"),*nets]))
            token = next((x.text for x in page.iter() if x.tag.endswith("}token")),None)
            if not token or len(rows)>=MOST:
                return rows
            if token in seen:
                raise HostError("version")
            seen.add(token)
            page = _soap(link,f'<ContinueRetrievePropertiesEx xmlns="urn:vim25"><_this type="PropertyCollector">{ref["propertyCollector"]}</_this><token>{escape(token)}</token></ContinueRetrievePropertiesEx>')
        raise HostError("version")
    finally:
        try:
            _soap(link,f'<Logout xmlns="urn:vim25"><_this type="SessionManager">{ref["sessionManager"]}</_this></Logout>')
        except HostError:
            pass


# ---- Nutanix AHV, in Prism ----
def nutanix(link,user,password):
    link.head = _basic(user,password)
    rows,seen,offset = [],set(),0
    remaining = BYTES
    while len(rows)<MOST:
        _,raw = link.ask("POST","/api/nutanix/v3/vms/list",json.dumps({"kind":"vm","length":250,"offset":offset}),{"Content-Type":"application/json","Accept":"application/json"})
        remaining -= len(raw)
        if remaining<0:
            raise HostError("failed")
        got = json.loads(raw)
        page = got.get("entities") or []
        if not page:
            break
        batch = []
        for x in page:
            status = x.get("status") or {}
            what = status.get("resources") or {}
            batch.append(dict(id=(x.get("metadata") or {}).get("uuid",""),name=status.get("name",""),on=what.get("power_state")=="ON",
                              ips=[a.get("ip","") for n in what.get("nic_list") or [] for a in n.get("ip_endpoint_list") or []]))
        added = 0
        for r in batch:
            # A row without an ID cannot be selected. Detect a repeated page
            # by its machine IDs, even when Prism varies the page metadata.
            if not r["id"] or r["id"] in seen:
                continue
            seen.add(r["id"])
            r["ips"] = machines.reachable(r["ips"][:256])
            rows.append(r)
            added += 1
            if len(rows)>=MOST:
                break
        offset += len(page)
        total = (got.get("metadata") or {}).get("total_matches")
        if not added or (total is not None and offset>=int(total)):
            break
    return rows


# ---- XCP-ng and XenServer ----
def xen(link,user,password):
    def call(name,*args):
        raw = link.ask("POST","/",xmlrpc.client.dumps(args,name).encode(),{"Content-Type":"text/xml"})[1]
        _xml(raw)
        try:
            got = xmlrpc.client.loads(raw)[0][0]
        except (xmlrpc.client.Error,ValueError,IndexError):
            raise HostError("version") from None
        if got.get("Status")!="Success":
            why = str((got.get("ErrorDescription") or [""])[0])
            raise HostError({"SESSION_AUTHENTICATION_FAILED":"wrong","RBAC_PERMISSION_DENIED":"denied","HOST_IS_SLAVE":"slave"}.get(why,"failed"))
        return got.get("Value")
    session = call("session.login_with_password",user,password,"1.0","study-lab")
    try:
        vms,guests = call("VM.get_all_records",session),call("VM_guest_metrics.get_all_records",session)
        return [dict(id=x.get("uuid",""),name=x.get("name_label",""),on=x.get("power_state")=="Running",ips=list((guests.get(x.get("guest_metrics")) or {}).get("networks",{}).values()))
                for x in vms.values() if not (x.get("is_a_template") or x.get("is_control_domain") or x.get("is_a_snapshot"))]
    finally:
        try:
            call("session.logout",session)
        except HostError:
            pass


# ---- oVirt, Oracle Linux Virtualization and Red Hat Virtualization ----
def ovirt(link,user,password):
    link.head = _basic(user,password)
    got = link.json("GET",f"/ovirt-engine/api/vms?follow=reported_devices&max={MOST}",head={"Version":"4"})
    return [dict(id=x.get("id",""),name=x.get("name",""),on=x.get("status")=="up",
                 ips=[i.get("address","") for d in (x.get("reported_devices") or {}).get("reported_device") or [] for i in (d.get("ips") or {}).get("ip") or []])
            for x in got.get("vm") or []]


# Nova and Keystone often use different certificates. Both are selected and
# verified by the learner. Never forward a token to a URL from a response.
def _service(value,port,path):
    if not isinstance(value,str):
        raise HostError("address")
    try:
        parts = urlsplit(value if "://" in value else "https://"+value)
        host = parts.hostname or ""
        port = parts.port if parts.port is not None else 443 if "://" in value else port
    except ValueError:
        raise HostError("address") from None
    if parts.scheme!="https" or parts.username is not None or parts.query or parts.fragment or not machines._HOST.fullmatch(host) or not 1<=port<=65535:
        raise HostError("address")
    base = parts.path.rstrip("/") or path
    if not re.fullmatch(r"(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*){1,8}",base):
        raise HostError("address")
    return dict(host=host,port=port,path=base)


def openstack(link,user,password):
    data = link.where
    domain,project = data["domain"],data["project"]
    if not all(isinstance(v,str) and v.isprintable() and len(v)<=160 for v in (domain,project)):
        raise HostError("project")
    account = dict(name=user,domain=dict(name=domain),password=password)
    identity = dict(methods=["password"],password=dict(user=account))
    scope = dict(project=dict(name=project,domain=dict(name=domain)))
    path = data["path"]+"/auth/tokens"
    headers,_ = link.ask("POST",path,json.dumps(dict(auth=dict(identity=identity,scope=scope))),{"Content-Type":"application/json"})
    token = headers.get("X-Subject-Token")
    if not token:
        raise HostError("version")
    nova = Link(data["compute"])
    nova.head = {"X-Auth-Token":token}
    rows,seen = [],set()
    try:
        while len(rows)<MOST:
            url = nova.where["path"]+"/servers/detail?limit=250"
            if rows:
                url += "&marker="+quote(rows[-1]["id"],safe="")
            got = nova.json("GET",url)
            for x in got["servers"]:
                if x["id"] in seen:
                    raise HostError("version")
                seen.add(x["id"])
                ips = [a.get("addr") for group in (x.get("addresses") or {}).values() for a in group]
                rows.append(dict(id=x["id"],name=x["name"],on=x["status"]=="ACTIVE",ips=ips))
            if not got["servers"] or not any(a.get("rel")=="next" for a in got.get("servers_links",[])):
                break
        return rows
    finally:
        try:
            link.ask("DELETE",path,head={"X-Auth-Token":token,"X-Subject-Token":token},good=(204,))
        except HostError:
            pass


# -EncodedCommand avoids quoting differences between the Windows SSH shells.
HYPERV = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$items = @(Get-VM | ForEach-Object {
  $addresses = @(Get-VMNetworkAdapter -VM $_ | ForEach-Object { $_.IPAddresses })
  [pscustomobject]@{ id=$_.Id.ToString(); name=$_.Name; on=($_.State -eq 'Running'); ips=$addresses }
})
ConvertTo-Json -InputObject ([pscustomobject]@{ machines=$items }) -Depth 5 -Compress
"""


def hyperv(link,user,password):
    m = link.where
    if not re.fullmatch(r"[\w.][\w.@ \\-]{0,127}",user) or not machines._KEY.fullmatch(m["hostkey"]) or machines.fingerprint(m["hostkey"])!=m["fingerprint"]:
        raise HostError("changed")
    order = "powershell.exe -NoProfile -NonInteractive -EncodedCommand "+base64.b64encode(HYPERV.encode("utf-16le")).decode()
    with tempfile.TemporaryDirectory() as d:
        machines._write(Path(d)/"known_hosts","study-hyperv "+m["hostkey"]+"\n")
        done = machines.once(d,dict(m,id="hyperv",user=user),order,password,private=m.get("private"),phrase=m.get("phrase",""))
    if done.returncode:
        raise HostError("denied")
    # Keep an explicit envelope even for empty inventories on Windows PowerShell.
    items = json.loads(done.stdout.lstrip("\ufeff"))["machines"]
    if items is None:
        return []
    if isinstance(items,dict):
        items = [items]
    if not isinstance(items,list):
        raise HostError("version")
    for item in items:
        ips = item.get("ips")
        item["ips"] = [ips] if isinstance(ips,str) else ips or []
    return items


# id: (name, port, user that is usual, connector)
PLATFORMS = {
    "vmware":("VMware vCenter / ESXi",443,"administrator@vsphere.local",vmware),
    "nutanix":("Nutanix",9440,"admin",nutanix),
    "xen":("XCP-ng / XenServer",443,"root",xen),
    "ovirt":("oVirt / OLVM / RHV",443,"admin@internal",ovirt),
    "hyperv":("Microsoft Hyper-V",22,"",hyperv),
    "openstack":("OpenStack",5000,"",openstack),
}


# Entry points for the SSH / local guides, in the same order in every language.
GUIDES = {
    "virtualbox":"VirtualBox","workstation":"VMware Workstation / Fusion","kvm":"KVM / libvirt / Unraid / TrueNAS",
    "wsl":"WSL 2","multipass":"Multipass","utm":"UTM","orb":"OrbStack",
    "docker":"Docker / Podman / LXC / LXD / Incus","kubernetes":"Kubernetes / OpenShift / k3s",
    "aws":"Amazon EC2","azure":"Azure","google":"Google Cloud","hetzner":"Hetzner","digital":"DigitalOcean",
    "oracle":"Oracle Cloud","ovh":"OVHcloud","other":"",
}


def catalogue():
    return [dict(id=k,name=name,port=port,user=user) for k,(name,port,user,_) in PLATFORMS.items()]


# ---- what the page does ----
def _where(body):
    """Address and port, also when the whole address of the page is pasted."""
    kind = body.get("platform")
    if not isinstance(kind,str) or kind not in PLATFORMS:
        raise HostError("unknown")
    host,port = body.get("host"),PLATFORMS[kind][1] if body.get("port") is None else body["port"]
    if not isinstance(host,str) or type(port) is not int:
        raise HostError("address")
    host = host.strip()
    try:
        if "://" in host:
            link = urlsplit(host)
            host,port = link.hostname or "",port if link.port is None else link.port
        elif (pair := re.fullmatch(r"\[?([^\[\]]+?)\]?:(\d{1,5})",host)) and (host.count(":")==1 or host.startswith("[")):
            host,port = pair[1],int(pair[2])
    except ValueError:
        raise HostError("address") from None
    if not machines._HOST.fullmatch(host) or not 1<=port<=65535:
        raise HostError("address")
    return kind,host,port


def find(body):
    """Who answers there. Nothing is sent: the learner compares the identity first."""
    kind,host,port = _where(body)
    if kind=="hyperv":
        return dict(host=host,port=port,**machines.scan(host,port))
    if kind=="openstack":
        auth = _service(body["host"],port,"/v3")
        if body.get("port") is not None and "://" in body["host"] and urlsplit(body["host"]).port is None:
            auth["port"] = port
        nova = _service(body.get("nova"),8774,"/v2.1")
        return dict(**auth,fingerprint=_probe(**auth),compute=dict(**nova,fingerprint=_probe(**nova)))
    return dict(host=host,port=port,fingerprint=_probe(host,port))


def _probe(host,port,path=""):
    plain = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    plain.check_hostname,plain.verify_mode = False,ssl.CERT_NONE
    link = http.client.HTTPSConnection(host,port,timeout=12,context=plain)
    try:
        link.connect()
        return _mark(link)
    except (OSError,http.client.HTTPException):
        raise HostError("unreachable") from None
    finally:
        link.close()


def enter(body):
    """Enter once and list what there is."""
    kind,host,port = _where(body)
    user,password,seen = (body.get(k) if isinstance(body.get(k),str) else "" for k in ("user","password","fingerprint"))
    user = user.strip()
    where = dict(host=host,port=port,fingerprint=seen)
    if kind=="hyperv":
        if not isinstance(body.get("hostkey"),str):
            raise HostError("changed")
        where.update(hostkey=body["hostkey"],private=body.get("private"),phrase=body.get("phrase",""))
    elif not re.fullmatch(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}",seen):
        raise HostError("changed")
    if kind=="openstack":
        nova = body.get("compute")
        if not isinstance(nova,dict) or not isinstance(nova.get("fingerprint"),str) or not re.fullmatch(r"(?:[0-9A-F]{2}:){31}[0-9A-F]{2}",nova["fingerprint"]):
            raise HostError("changed")
        _where(dict(platform=kind,host=nova.get("host"),port=nova.get("port")))
        if type(nova.get("port")) is not int or not 1<=nova["port"]<=65535 or not machines._HOST.fullmatch(nova["host"]):
            raise HostError("address")
        for endpoint in (body,nova):
            if not isinstance(endpoint.get("path"),str) or not re.fullmatch(r"(?:/[a-zA-Z0-9_-][a-zA-Z0-9_.-]*){1,8}",endpoint["path"]):
                raise HostError("address")
        where.update(path=body["path"],compute=nova,domain=body.get("domain") or "Default",project=body.get("project"))
    if not user or len(user)>200 or not user.isprintable() or ":" in user or (not password and not where.get("private")) or len(password)>1000 or not password.isprintable():
        raise HostError("wrong")
    try:
        found = PLATFORMS[kind][3](Link(where),user,password)
        rows = [dict(id=str(x["id"])[:120],name=str(x["name"] or x["id"])[:60],on=bool(x["on"]),ips=machines.reachable(x["ips"])) for x in found[:MOST] if x["id"]]
    except machines.MachineError:
        raise
    except (AttributeError,KeyError,TypeError,ValueError,IndexError,OverflowError,RecursionError):
        raise HostError("version") from None
    rows.sort(key=lambda x:(not x["on"],x["name"].lower()))
    return {"others":rows}


def act(body):
    action = body.get("action")
    if action not in ("find","enter"):
        raise HostError("unknown")
    return (find if action=="find" else enter)(body)
