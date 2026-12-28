"""The mailbox of the error notices: a program of its own, for whoever publishes a copy of Study Lab.

It is the only piece that faces the internet, so it holds nothing: no courses, keys, pages or machines.
It takes one POST, writes it in STUDY_REPORTS_INBOX and never answers with data. The academy reads that folder.
Run: STUDY_REPORTS_INBOX=/data python core/mailbox.py [port]
"""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import ipaddress
import sys
import threading

import reports

ROUTE = "/api/reports/in"
_places = threading.BoundedSemaphore(16)


class Handler(BaseHTTPRequestHandler):
    timeout = 5

    def handle(self):
        if not _places.acquire(blocking=False):
            return
        try:
            super().handle()
        except OSError:
            pass
        finally:
            _places.release()

    def log_message(self,*args):
        pass

    def answer(self,status):
        self.close_connection = True
        self.send_response_only(status)
        self.send_header("Connection","close")
        self.send_header("Content-Length","0")
        self.end_headers()

    def send_error(self,code,*args,**kwargs):
        self.answer(code)

    def origin(self):
        # Behind the proxy everybody has its address. It only spreads the limit: the total does not depend on it.
        try:
            return str(ipaddress.ip_address(self.headers.get("X-Real-IP","")))
        except ValueError:
            return self.client_address[0]

    def do_POST(self):
        if self.path!=ROUTE:
            return self.answer(404)
        if not reports.allowed(self.origin()):
            return self.answer(429)
        size = self.headers.get_all("Content-Length",[])
        if (self.headers.get_content_type()!="application/json" or self.headers.get("Transfer-Encoding")
                or len(size)!=1 or not size[0].isascii() or not size[0].isdigit() or len(size[0])>9 or size[0].strip("0")==""):
            return self.answer(400)
        if int(size[0])>reports.LIMIT:
            return self.answer(413)
        try:
            raw = self.rfile.read(int(size[0]))
            if len(raw)!=int(size[0]):
                return self.answer(400)
            reports.accept(raw)
        except OSError:
            return self.answer(503)  # the disk, or a line that was cut: it will be sent again
        except Exception:
            return self.answer(400)
        self.answer(204)


class Server(ThreadingHTTPServer):
    daemon_threads = True

    def handle_error(self,*args):
        pass


if __name__=="__main__":
    Server(("",int(sys.argv[1]) if len(sys.argv)>1 else 8012),Handler).serve_forever()
