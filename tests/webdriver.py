"""The usual path in the real Safari or Firefox: cover, course, back, review and offline copy.

python tests/webdriver.py safari|firefox [folder for the screenshots]

Safari needs a Mac with «safaridriver --enable», and Firefox needs geckodriver.
"""
import base64
import json
import os
from pathlib import Path
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.error
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DRIVERS = {"safari":(["safaridriver","-p"],{}),"firefox":(["geckodriver","--port"],{"moz:firefoxOptions":{"args":["-headless"]}})}
NAME = sys.argv[1] if len(sys.argv)>1 else ""
SHOTS = Path(sys.argv[2]) if len(sys.argv)>2 else None


# While a page opens, its menu has a size but is still hidden and cannot be pressed.
SHOWN = "x=>x.getClientRects().length>0 && getComputedStyle(x).visibility==='visible'"


class Browser:
    """The few orders of WebDriver that this needs."""
    def __init__(self):
        with socket.socket() as s:
            s.bind(("127.0.0.1",0))
            port = s.getsockname()[1]
        self.base = f"http://127.0.0.1:{port}"
        command,options = DRIVERS[NAME]
        self.driver = subprocess.Popen([*command,str(port)])
        for _ in range(40):
            try:
                self.id = self.send("POST","/session",{"capabilities":{"alwaysMatch":{"browserName":NAME,**options}}})["sessionId"]
                break
            except (OSError,RuntimeError) as error:
                last = error
                time.sleep(.5)
        else:
            self.driver.kill()
            raise SystemExit(f"{NAME} did not start: {last}")
        self.order("window/rect",width=1366,height=850,x=0,y=0)
        self.order("timeouts",script=20000,pageLoad=30000,implicit=0)

    def send(self,method,path,body=None):
        request = urllib.request.Request(self.base+path,method=method,data=None if body is None else json.dumps(body).encode(),headers={"Content-Type":"application/json"})
        try:
            with urllib.request.urlopen(request,timeout=60) as r:
                return json.load(r)["value"]
        except urllib.error.HTTPError as error:
            raise RuntimeError(error.read().decode()[:600]) from None

    def order(self,path,**body):
        return self.send("POST",f"/session/{self.id}/{path}",body)

    def js(self,text,*args):
        return self.order("execute/sync",script=text,args=list(args))

    def until(self,text,*args,seconds=15):
        """Waits for a condition of the page, and says which one did not come."""
        end = time.monotonic()+seconds
        while time.monotonic()<end:
            try:
                if found := self.js("return "+text,*args):
                    return found
            except RuntimeError:  # the page is changing
                pass
            time.sleep(.15)
        self.shot("failed")
        raise AssertionError(f"{text} {args} in {self.js('return location.href')}: {self.js('return document.body.innerText.slice(0,600)')}")

    def see(self,css):
        return self.until(f"[...document.querySelectorAll(arguments[0])].some({SHOWN})",css)

    def click(self,css):
        self.see(css)
        found = self.order("elements",using="css selector",value=css)
        key = next(k for x in found if self.js(f"return ({SHOWN})(arguments[0])",x) for k in x.values())
        self.order(f"element/{key}/click")

    def go(self,url):
        self.order("url",url=url)

    def fits(self,name):
        wide = self.js("return document.documentElement.scrollWidth-document.documentElement.clientWidth")
        assert wide<=1,f"{name}: {wide}px too wide"
        self.shot(name)

    def shot(self,name):
        if SHOTS:
            SHOTS.mkdir(parents=True,exist_ok=True)
            (SHOTS/f"{name}.png").write_bytes(base64.b64decode(self.send("GET",f"/session/{self.id}/screenshot")))

    def close(self):
        try:
            self.send("DELETE",f"/session/{self.id}")
        finally:
            self.driver.terminate()


def walk(b,root,stop):
    course = root+"/portable/index.html?course=linux-demo"
    b.go(root+"/")
    b.see("#go-on")
    b.fits("cover")
    b.go(course)
    b.see("#session-start")
    b.fits("today")
    b.click('#nav [data-view="path"]')
    b.until("document.body.dataset.page==='path'")
    b.fits("chapters")
    b.order("back")
    b.until("document.body.dataset.page==='plan'")
    print("cover, course and back: ok",flush=True)
    # A review: the question, the answer with the keyboard, and the next one.
    b.go(course+"&view=recall")
    b.until("document.body.dataset.page==='recall'")
    if not b.js("return !!document.querySelector('.session-study')"):
        b.click("#view button.primary, #view .btn")
    b.see(".session-q")
    first = b.js("return document.querySelector('.session-q').innerText")
    b.fits("question")
    b.click(".session-reveal")
    b.see(".session-a")
    b.shot("answer")
    b.click(".session-study .session-focus")
    b.until("(document.querySelector('.session-q')?.innerText||'')!==arguments[0]",first)
    print("review: ok",flush=True)
    # The offline copy, with the server gone for real.
    b.go(course)
    b.see("#session-start")
    b.click("#btn-menu")
    b.js("window.confirm=()=>true")
    b.click("#save-offline")
    # That button is always there, and only shows once the copy is whole.
    b.until("document.querySelector('#remove-offline')?.getClientRects().length",seconds=40)
    stop()
    b.go(course)
    b.see("#session-start")
    b.fits("offline")
    print("offline: ok",flush=True)


def main():
    if NAME not in DRIVERS:
        raise SystemExit(__doc__)
    for name in list(os.environ):
        if name.startswith("STUDY_"):
            os.environ.pop(name)
    source = next(p for p in (ROOT/"courses/linux-demo",ROOT/"tests/courses/linux-demo") if p.is_dir())
    with tempfile.TemporaryDirectory() as work:
        base = Path(work)
        for name in ("core","providers"):
            shutil.copytree(ROOT/name,base/name,ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(source,base/"courses/linux-demo")
        os.environ.update(STUDY_API_OPEN="1",STUDY_LANGUAGE="en")
        sys.path.insert(0,str(base/"core"))
        import server
        server.catalog.init()
        http = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
        threading.Thread(target=http.serve_forever,daemon=True).start()
        def stop():
            http.shutdown()
            http.server_close()
        b = Browser()
        try:
            walk(b,f"http://localhost:{http.server_address[1]}",stop)
        finally:
            b.close()


if __name__=="__main__":
    main()
