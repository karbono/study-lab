"""The whole way on a real practice machine, for CI or by hand from the folder of Study Lab:

  python3 tests/on_machine.py docker compose exec -T -u study lab bash -s
  python3 tests/on_machine.py ssh study@192.0.2.10 bash -s

It publishes the Linux example, or the ones named in COURSES, prepares every exercise the machine can do, checks that it is not
solved yet, runs the published solution inside the machine and checks it again. It leaves the
machine changed: use one that is only for practice. The app must be running with its own key.
"""
import json
import os
import subprocess
import sys
import time
import urllib.error
import urllib.request

BASE = os.getenv("STUDY_URL","http://127.0.0.1:8010")
KEY = os.getenv("STUDY_KEY") or subprocess.run(["docker","compose","exec","-T","study","cat","progress/.access-key"],capture_output=True,text=True,check=True).stdout.strip()
SKIP = set(os.getenv("SKIP","").split())
COURSES = os.getenv("COURSES","linux-en").split()


def call(path,body=None):
    request = urllib.request.Request(BASE+path,json.dumps(body).encode() if body is not None else None,{"Content-Type":"application/json","Authorization":"Bearer "+KEY})
    try:
        with urllib.request.urlopen(request,timeout=640) as answer:
            return json.load(answer)
    except urllib.error.HTTPError as error:
        raise SystemExit(f"{path} {body and body.get('action')}: {error.code} {error.read()[:300]!r}")


def inside(script):
    done = subprocess.run(sys.argv[1:],input=script,capture_output=True,text=True,timeout=600)
    if done.returncode:
        print(done.stdout[-1500:],done.stderr[-1500:])
    return done.stdout


def wait(what,get,seconds=60):
    for _ in range(seconds):
        if found := get():
            return found
        time.sleep(1)
    if what:
        raise SystemExit("Timed out: "+what)


def try_course(COURSE,machine):
    if not any(c["id"]==COURSE for c in call("/api/courses")["courses"]):
        call("/api/import/example",{"folder":COURSE})
    where = "/api/labs?course="+COURSE
    env = call(where,{"action":"configure","previous":call(where)["config"],"config":{"mode":"machine","machine":machine["id"],"caps":[]}})
    assert env["direct"] and env["machine"]["id"]==machine["id"],env
    with open(f"examples/{COURSE}/course.json") as source:
        rows = json.load(source)["labs"]
    print("==",COURSE)
    done = bad = 0
    for lab in rows:
        state = env["labs"][lab["id"]]["state"]
        if state!="ready" or lab["id"] in SKIP or not lab.get("solution"):
            print("-",lab["id"],"skipped" if lab["id"] in SKIP else "no solution" if state=="ready" else state)
            bad += state!="ready" and bool(os.getenv("ALL"))  # with ALL, everything must be possible
            continue
        body = {"lab":lab["id"],"selection":env["selection"][lab["id"]],"confirm":f"{COURSE}:{lab['id']}"}
        if lab.get("setup"):
            for _ in range(2):  # preparing twice is as good as once
                ready = call(where,dict(body,action="prepare"))
                assert ready["ok"],(lab["id"],ready)
        before = call(where,dict(body,action="run"))
        disk = "d=$(lsblk -dnpo NAME,TYPE | awk '$2==\"disk\"{print $1}' | while read -r x; do [ $(lsblk -no NAME $x | wc -l) = 1 ] && echo $x; done | head -1)\n" if "/dev/sdX" in lab["solution"] else ""
        inside(disk+lab["solution"].replace("/dev/sdX","$d")+"\n")
        after = wait("",lambda:(lambda r:r if r["result"]=="passed" else None)(call(where,dict(body,action="run"))),12) if before["result"]!="passed" else None
        # What does not exist yet may not be answered at all: «incomplete». Solved before starting is the mistake.
        ok = before["result"] in ("failed","incomplete") and bool(after)
        done += ok
        bad += not ok
        print("+" if ok else "x",lab["id"],before["result"],"→",after and after["result"],flush=True)
        if not ok:
            print("   ",json.dumps(call(where,dict(body,action="run")),ensure_ascii=False)[:900])
    return done,bad


def main():
    name = os.getenv("MACHINE")
    machine = wait("machine",lambda:next((m for m in call("/api/machines")["machines"] if m["seen"] and name in (None,m["name"])),None))
    print("Machine:",machine["name"],machine["os"],*machine["caps"])
    done = bad = 0
    for course in COURSES:
        good,wrong = try_course(course,machine)
        done,bad = done+good,bad+wrong
    if os.getenv("RESET") and machine["reset"]:
        call("/api/machines",{"action":"reset","id":machine["id"],"confirm":machine["id"]})
        left = inside("ls /srv ~/study-lab; id marta 2>/dev/null; true").strip()
        print("Clean state:",repr(left))
        bad += "shop" in left or "marta" in left
    print(done,"exercises solved and checked,",bad,"problems")
    raise SystemExit(bool(bad) or not done)


if __name__=="__main__":
    main()
