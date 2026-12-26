"""Practice machines from the terminal. The same as the page does, for those who prefer it.

  ./study systems                         what can be installed
  ./study software
  ./study list                            your machines
  ./study create lab1 --system debian-13 --software docker,nginx
  ./study create db --system rocky-10 --software postgresql --packages "htop jq" --memory 4096 --disk 32
  ./study create web --on vagrant         on this computer instead of on your Proxmox
  ./study install lab1 --software redis   on any connected machine
  ./study start | stop | clean | keep | delete lab1
  ./study isos                            installers your Proxmox has
  ./study create r1 --iso rhel-10         install from one of them
  ./study connect 192.0.2.10              a machine you already have
  ./study proxmox                         paste the line of vm/proxmox.sh
  ./study device platforms
  ./study device add r1 --platform cisco-ios --host 192.0.2.10
  ./study device list | test | remove r1
"""
import argparse
import getpass
import json
import os
import re
from pathlib import Path
import sys
import time

import devices
import update

update.hop(__file__)
import machines
import platforms
import proxmox
import software

FOLDER = Path(os.getenv("STUDY_PROGRESS_DIR",update.BASE/"progress"))/".machines"
STEPS = {"download":"Downloading","make":"Making the machine","start":"Starting it","install":"Installing the system (10 to 20 minutes)","connect":"Waiting for it to answer","tools":"Installing the tools",
         "software":"Installing","snapshot":"Saving its clean state","stop":"Switching it off","clean":"Going back to the clean state","delete":"Deleting it"}
WHY = {"line":"Connect your Proxmox first: run vm/proxmox.sh there, and then «./study proxmox» here.","unreachable":"It does not answer.","changed":"It is not the machine that was confirmed. Nothing was touched.","login":"It does not let Study Lab in.",
       "denied":"Proxmox does not give permission. Run vm/proxmox.sh again and paste the new line.","cpu":"That system needs a newer processor. Choose version 9, Debian or Ubuntu.","image":"That system could not be downloaded, or it is not in the list.",
       "full":"There are too many machines. Delete one first.","unknown":"There is no machine with that name.","busy":"Something else is being done. Wait for it to end.","failed":"Proxmox could not do it. The reason is in its list of tasks.",
       "silent":"It did not give an address in time. Does your network have DHCP?","tools":"It could not install its tools. Does it reach the internet?","software":"Check the names. «./study software» shows the list.","install":"That software could not be installed:",
       "noroot":"Study Lab is not an administrator of that machine.","nosystemd":"That needs a virtual machine: the included container has no services.","reset":"It has no clean state to go back to.","off":"This server is set not to run anything on other machines (STUDY_ENABLE_CHECKS=0).","rival":"Nginx and Apache want the same port. Choose one.","byhand":"That installer asks questions. Create the machine without software and add it later with ./study install.","host":"Check the name and the sizes.","template":"Run vm/proxmox.sh again.",
       "retype":"The saved password was for another identity or another user of this equipment. If you know why it changed, type it again.","store":"The list of equipment cannot be read or written, so nothing was changed. Check the disk, or restore a copy.","plain":"That server does not encrypt the connection, and it is outside your network. The password was not sent. Use a VPN, or turn TLS on there.",
       "driver":"The database connector is not installed on this server.","platform":"That platform is not in the list. «./study device platforms» shows it.","query":"That order is not allowed."}


def say(*parts):
    print(*parts,flush=True)


def follow():
    """Wait for the job of this process and tell each step."""
    last = None
    while proxmox.job.get("state")=="running":
        now = proxmox.job.get("step"),proxmox.job.get("item") if proxmox.job.get("step")=="software" else ""
        if now!=last and now[0]:
            say("·",STEPS.get(now[0],now[0]),now[1])
            last = now
        time.sleep(0.3)
    if proxmox.job.get("state")=="failed":
        problem = machines.MachineError(proxmox.job["error"])
        problem.detail = proxmox.job.get("detail","")
        raise problem


def number(name):
    """A machine of Proxmox by its name."""
    found = next((v for v in proxmox.status(FOLDER).get("vms",[]) if name in (v["name"],str(v["id"]))),None)
    if not found:
        raise machines.MachineError("unknown")
    return found["id"]


def ident(name):
    m = next((m for m in machines.rows(FOLDER) if name in (m["id"],m["name"])),None)
    if not m:
        raise machines.MachineError("unknown")
    return m["id"]


def show(name):
    m = next((m for m in machines.rows(FOLDER) if name in (m["id"],m["name"])),None)
    if m and m["seen"]:
        say(f'{m["name"]}: {m["os"]} · ssh {m["user"]}@{m["host"]}'+(f' -p {m["port"]}' if m["port"]!=22 else ""))
        for x in m.get("software") or []:
            if x["port"]:
                say(f'  {x["name"]}: http://{m["host"]}:{x["port"]}'+(f'  {x["user"]} / {x["password"]}' if x["password"] else ""))


def create(o):
    body = dict(name=o.name,system=o.system,software=[x for x in o.software.replace(" ",",").split(",") if x],packages=o.packages,memory=o.memory,cores=o.cores,disk=o.disk,own=sys.stdin.read() if o.script=="-" else "",image=o.image,port=o.port)
    if o.on=="vagrant":
        software.want(FOLDER,body)
        return say(f"Written down. Now, in the folder of Study Lab:\n  cd vm\n  vagrant up {o.name}")
    if o.iso:
        found = [x["id"] for x in proxmox.act(FOLDER,{"action":"isos"})["isos"] if o.iso.lower() in x["name"].lower()]
        if len(found)!=1:
            raise SystemExit("There is no ISO with that name." if not found else "More than one: "+", ".join(found))
        body["system"] = found[0]
    proxmox.act(FOLDER,dict(body,action="create"))
    follow()
    last = next((v for v in proxmox.status(FOLDER)["vms"] if v["id"]==proxmox.job["vm"]),{})
    if last.get("manual"):
        return say("This installer asks questions. Answer them here, and then «./study connect»:\n ",last["console"])
    show(o.name)


def device_cmd(o):
    """A firewall, a switch, a router or a database. The password stays in this folder."""
    if os.getenv("STUDY_ENABLE_CHECKS")=="0":
        raise machines.MachineError("off")
    sub = o.name
    if sub=="platforms":
        cat = platforms.catalogue()
        for group in cat["groups"]:
            rows = [x for x in cat["platforms"] if x["group"]==group and x["reach"]!="tool"]
            if not rows:
                continue
            say(f"\n{group}")
            for x in rows:
                say(f'  {x["id"]:16}{x["name"] or "other"}')
        return
    if sub=="list":
        for d in devices.rows(FOLDER):
            who = f'{d["user"]}@' if d.get("user") else ""
            say(f'{d["name"]:22}{d["platform"]:16}{who}{d["host"]}:{d["port"]}')
        return
    if sub in ("test","remove"):
        if not o.ident:
            raise SystemExit("Which one? For example: ./study device "+sub+" r1")
        if sub=="remove":
            devices.remove(FOLDER,o.ident)
            return say("Done.")
        shown = devices.public(devices.test(FOLDER,o.ident))
        return say(f'{shown["name"]}: {shown.get("os") or "ok"}')
    if sub!="add":
        raise SystemExit("Use: ./study device platforms|list|add|test|remove")
    kind = platforms.PLATFORMS.get(o.platform)
    if not kind or kind["reach"]=="tool":
        raise machines.MachineError("unknown")
    if not o.host:
        raise machines.MachineError("host")
    port = o.port or kind.get("port") or 22
    user = o.user or ((kind.get("user") or "") if kind["reach"]=="sql" else "study")
    if o.password not in ("","-"):
        raise SystemExit("Write «--password -» and it will be asked for. Written there, it would stay in the history.")
    typed = getpass.getpass("Password: ") if o.password else ""
    made = devices.recipe(FOLDER,o.platform,user)
    # The block is shown once, so it can be pasted. The secret is not printed again.
    # With a password of their own, a block that sets another one would only confuse.
    if made["paste"] and not (typed and made["secret"]):
        say(made["paste"])
    body = dict(name=o.ident,platform=o.platform,host=o.host,port=port,user=made["user"] or user,context=o.context,password=typed or made["secret"],old=o.old)
    if kind["reach"]=="ssh":
        found = devices.scan(o.host,port,o.old)
        say("Identity:",found["fingerprint"])
        body["hostkey"] = found["hostkey"]
    if o.fingerprint and kind["reach"]=="ssh" and o.fingerprint!=found["fingerprint"]:
        raise SystemExit("That is not its identity: nothing was connected.")
    # A password must not reach an impostor: without the identity, somebody has to look.
    if not o.yes or (kind["reach"]=="ssh" and not o.fingerprint):
        if kind["reach"]=="ssh" and not o.fingerprint and not sys.stdin.isatty():
            raise SystemExit("Nobody is here to look at its identity: nothing was connected. If it is the one above, repeat it with --fingerprint.")
        try:
            said = input("Press Enter when it is ready"+(" and the identity is the same one" if kind["reach"]=="ssh" else "")+"… ")
        except EOFError:
            raise SystemExit("\nNobody confirmed it: nothing was connected.") from None
        if said.strip().casefold() not in ("","y","yes","s","si","sí"):
            raise SystemExit("Nothing was connected.")
    shown = devices.public(devices.add(FOLDER,body))
    say(shown["name"],"connected")


def main():
    cli = argparse.ArgumentParser(prog="./study",description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("action",choices=("systems","software","list","create","install","start","stop","clean","keep","delete","isos","connect","proxmox","plan","device"))
    cli.add_argument("name",nargs="?",default="",help="the machine, the address or the ISO")
    cli.add_argument("ident",nargs="?",default="",help="the equipment, when the action is device")
    cli.add_argument("--system",default="almalinux-10")
    cli.add_argument("--software",default="",help="names from «./study software», with commas")
    cli.add_argument("--packages",default="",help="packages of the system, by their name")
    cli.add_argument("--image",default="",help="a container image, like nginx:latest")
    cli.add_argument("--port",type=int,default=0,help="the port of that image")
    cli.add_argument("--script",default="",help="- reads your own installation script from the input")
    cli.add_argument("--iso",default="",help="part of the name of one of «./study isos»")
    cli.add_argument("--memory",type=int,help="MB")
    cli.add_argument("--cores",type=int)
    cli.add_argument("--disk",type=int,help="GB: 16, 32, 64 or 128")
    cli.add_argument("--on",choices=("proxmox","vagrant"),default="proxmox")
    cli.add_argument("--user",default="",help="study, unless you say another")
    cli.add_argument("--ssh-port",type=int,default=22)
    cli.add_argument("--platform",default="",help="from «./study device platforms»")
    cli.add_argument("--host",default="")
    cli.add_argument("--password",default="",help="- asks for it, so it does not stay in the history")
    cli.add_argument("--fingerprint",default="",help="the SSH identity the equipment must have; with --yes nothing is asked")
    cli.add_argument("--context",default="",help="a VDOM, or the database name")
    cli.add_argument("--old",action="store_true",help="SSH algorithms of older equipment")
    cli.add_argument("--yes",action="store_true",help="do not ask before connecting equipment, cleaning or deleting")
    cli.add_argument("--planned",action="store_true",help=argparse.SUPPRESS)
    o = cli.parse_args()
    try:
        run(o)
    except machines.MachineError as e:
        raise SystemExit("ERROR: "+WHY.get(str(e),str(e))+("\n"+e.detail if getattr(e,"detail","") else ""))


def run(o):
    if o.ident and o.action!="device":
        raise SystemExit("One name at a time.")
    if o.action=="systems":
        for x in software.catalogue()["systems"]:
            say(f'{x["id"]:14}{x["name"]}')
        say("\nAny other: --iso with an installer of your Proxmox, or --system with the https address of a cloud image.")
    elif o.action=="software":
        for group in software.GROUPS:
            say(f"\n{group}")
            for k,x in software.SOFTWARE.items():
                if x["group"]==group:
                    say(f'  {k:14}{x["name"]}')
        say("\nAnything else: --packages, --image with a container, or --script - with your own commands.")
    elif o.action=="list":
        live = {v["id"]:v for v in proxmox.status(FOLDER).get("vms",[])}
        for m in machines.rows(FOLDER):
            v = live.pop(m.get("vm"),None)
            say(f'{m["name"]:16}{m["os"]:34}{m["user"]}@{m["host"]:18}{(v or {}).get("state","")}  '+", ".join(x["name"] for x in m.get("software") or []))
        for v in live.values():
            say(f'{v["name"]:16}{"unfinished":34}Proxmox {v["id"]} {v["state"]}')
        for x in software.plan(FOLDER):
            if not any(m["name"]==x["name"] for m in machines.rows(FOLDER)):
                say(f'{x["name"]:16}{software.SYSTEMS[x["system"]]["name"]:34}waiting for: cd vm && vagrant up {x["name"]}')
    elif o.action=="device":
        device_cmd(o)
    elif o.action=="plan":
        rows = software.plan(FOLDER)
        # The ones that already exist stay in the list, so that they can be stopped or deleted. Without any, lab1.
        made = {m["name"]:int(m["host"].rsplit(".",1)[-1]) for m in machines.rows(FOLDER) if m["source"]=="vagrant" and re.fullmatch(r"[\d.]+",m["host"]) and all(m["name"]!=x["name"] for x in rows)}
        rows = [dict(name=name,system="almalinux-10",memory=1536,cores=1,place=place) for name,place in (made or ({} if rows else {"lab1":21})).items()]+rows
        say(json.dumps([dict(name=x["name"],memory=x["memory"],cores=x["cores"],place=x["place"],box=software.SYSTEMS[x["system"]]["box"],libvirt=software.SYSTEMS[x["system"]]["libvirt"]) for x in rows]))
    elif o.action=="proxmox":
        proxmox.connect(FOLDER,o.name or input("Paste the line: "))
        say("Connected to",proxmox.status(FOLDER)["node"])
    elif o.action=="isos":
        for x in proxmox.act(FOLDER,{"action":"isos"})["isos"]:
            say(x["name"]," installs by itself" if x["alone"] else " asks questions in its console")
    elif not o.name:
        raise SystemExit("Which one? For example: ./study "+o.action+" lab1")
    elif o.action=="create":
        create(o)
    elif o.action=="connect":
        found = machines.scan(o.name,o.ssh_port)
        say("Paste this on that machine:\n\n"+machines.enroll_command(FOLDER,o.user or "study")+"\n\nIt prints an identity at the end. It must be:\n "+found["fingerprint"])
        try:
            said = input("Press Enter when it is the same one… ")
        except EOFError:
            raise SystemExit("\nNobody confirmed it: nothing was connected.") from None
        if said.strip().casefold() not in ("","y","yes","s","si","sí"):
            raise SystemExit("Nothing was connected.")
        m = machines.add(FOLDER,dict(name=o.name,host=o.name,port=o.ssh_port,user=o.user or "study",hostkey=found["hostkey"]))
        show(m["id"])
    elif o.action=="install":
        planned = software.planned(FOLDER,o.name) if o.planned else None
        if o.planned and not planned:
            return
        what = planned or dict(software=[x for x in o.software.replace(" ",",").split(",") if x],packages=o.packages,image=o.image,port=o.port,own=sys.stdin.read() if o.script=="-" else "")
        proxmox.act(FOLDER,dict(what,action="install",id=ident(o.name)))
        follow()
        if planned:
            software.planned(FOLDER,o.name,machines.find(FOLDER,ident(o.name))["hostkey"])
        show(o.name)
        if any(m["id"]==ident(o.name) and m.get("vm") for m in machines.rows(FOLDER)):
            say(f"It goes away with ./study clean {o.name}. To make it part of the clean state: ./study keep {o.name}")
    else:
        words = {"clean":"Everything you did on it will be deleted.","delete":"The machine and its disks will be deleted from Proxmox.","keep":"What it is now replaces its clean state."}
        if o.action in words and not o.yes and input(words[o.action]+f" Write {o.name} to go on: ")!=o.name:
            raise SystemExit("Nothing was done.")
        own = next((m for m in machines.rows(FOLDER) if o.name in (m["id"],m["name"]) and not m.get("vm")),None)
        if own and o.action=="clean":
            machines.reset(FOLDER,own["id"])
        else:
            vm = number(o.name)
            proxmox.act(FOLDER,dict(action="reset" if o.action=="clean" else o.action,vm=vm,confirm=vm))
            follow()
        say("Done.")


if __name__=="__main__":
    main()
