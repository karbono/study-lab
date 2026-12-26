"""Starts Study Lab in its newest version and stays next to it.

A version just installed has to answer. If it does not, the one before comes back by itself.
"""
import os
from pathlib import Path
import re
import signal
import subprocess
import sys
import time

import update

IMAGE = Path(__file__).resolve().parents[1]


def main():
    port,child,ending = sys.argv[1] if len(sys.argv)>1 else "8010",None,False
    env = dict(os.environ,STUDY_LAUNCHER="1",STUDY_BASE=str(IMAGE))
    env.setdefault("STUDY_PROGRESS_DIR",str(IMAGE/"progress"))
    def stop(number,frame):
        nonlocal ending
        ending = True
        if child and child.poll() is None:
            child.terminate()
    for s in (signal.SIGTERM,signal.SIGINT):
        signal.signal(s,stop)
    while True:
        folder = update.choose(IMAGE)
        state = update._read("current.json")
        trial = folder!=IMAGE and state.get("trial")
        print(f"Study Lab {update.version(folder)}",flush=True)
        child = subprocess.Popen([sys.executable,str(folder/"core"/"server.py"),port],env=env)
        if ending:
            child.terminate()
        if trial and not ending:
            if update.answers(int(port),child,60,os.getenv("STUDY_BIND","") if re.fullmatch(r"(?!0\.0\.0\.0)[\w.-]+",os.getenv("STUDY_BIND","")) else "127.0.0.1"):
                update._write("current.json",dict(state,trial=False))
            elif not ending:
                print("The new version does not answer. Back to the one before.",file=sys.stderr,flush=True)
                child.kill()
                child.wait()
                update._write("current.json",dict(version=state.get("before",""),failed=state["version"],trial=False))
                continue
        code = child.wait()
        if ending:
            return 0
        if code!=update.RESTART:
            return code if code>0 else 1
        time.sleep(0.2)


if __name__=="__main__":
    sys.exit(main())
