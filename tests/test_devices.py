"""Equipment connections with SSH and database drivers replaced by fakes."""
from pathlib import Path
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"), str(ROOT/"core/ai"), str(ROOT/"core/importer")]
import devices
import lab
import machines
import platforms

KEY = "ssh-ed25519 "+"A"*68


def completed(stdout, code=0, stderr=""):
    return subprocess.CompletedProcess(["ssh"], code, stdout, stderr)


class Store(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)/".machines"

    def add_switch(self, password="Lab-only-7", run=None):
        run = run or (lambda *args, **kwargs: completed("Cisco IOS Software, Version 15.2\n"))
        return devices.add(self.folder, dict(name="r1", platform="cisco-ios", host="192.0.2.10", port=22, user="study", hostkey=KEY, password=password), run)

    def test_a_password_stays_out_of_the_public_record(self):
        row = self.add_switch()
        public = devices.public(row)
        self.assertNotIn("password", public)
        self.assertNotIn("Lab-only-7", json.dumps(public))
        self.assertNotIn(KEY.split()[1], json.dumps(public))
        self.assertIn("Lab-only-7", (self.folder/"devices.secret").read_text())
        self.assertNotIn("Lab-only-7", (self.folder/"devices.json").read_text())
        self.assertEqual((self.folder/"devices.secret").stat().st_mode & 0o777, 0o600)
        self.assertTrue(public["fingerprint"])

    def test_a_failed_check_removes_the_new_row(self):
        with self.assertRaisesRegex(machines.MachineError, "login"):
            self.add_switch(password="", run=lambda *args, **kwargs: completed("", 255, "Permission denied"))
        self.assertEqual(devices.rows(self.folder), [])

    def test_a_change_is_refused_before_anything_is_sent(self):
        row = self.add_switch(password="")
        def boom(*args, **kwargs):
            raise AssertionError("sent")
        for order in ("reload", "show vlan brief; write", "show vlan brief && id"):
            with self.subTest(order=order):
                with self.assertRaises(ValueError):
                    devices.look(self.folder, row, order, boom)
        db = dict(id="db", platform="postgresql", host="192.0.2.20", port=5432, user="postgres", context="")
        for order in ("drop table t", "insert into t values (1)", "select 1; drop table t"):
            with self.subTest(order=order):
                with self.assertRaises(ValueError):
                    devices.query(self.folder, db, order)
        with self.assertRaises(ValueError):
            devices.query(self.folder, dict(db, platform="redis"), "FLUSHALL")
        with self.assertRaises(ValueError):
            devices.query(self.folder, dict(db, platform="mongodb"), 'find c {"$where":1}')

    def test_fill_accepts_parenthesised_types_and_nothing_else(self):
        seen = []
        row = dict(id="db", platform="mysql", host="192.0.2.20", port=3306, user="root", context="")
        orders = platforms.table("mysql", "rutas", [["destino", "text"], ["metros", "number"]], [["10.8.0.0/16", 16.0]])
        with patch.object(devices, "_sql", lambda *args: seen.append(args[-2] if False else args[2]) or []):
            devices.fill(self.folder, row, orders)
        self.assertEqual(seen, [orders])
        pg = platforms.table("postgresql", "rutas", [["destino", "text"]], [["a"]])
        with patch.object(devices, "_sql", lambda *args: seen.append(args[2]) or []):
            devices.fill(self.folder, dict(row, platform="postgresql"), pg)
        self.assertEqual(seen[1], pg)
        self.assertIn("varchar(255)", orders[3])
        self.assertIn("decimal(12,2)", orders[3])
        def boom(*args, **kwargs):
            raise AssertionError("sent")
        with patch.object(devices, "_sql", boom):
            for bad in ([pg[1].replace("end $$", "drop table public.x; end $$")], [pg[1]], ["drop table if exists study_lab.rutas cascade"], ["drop database study_lab"], ["rename table study_lab.study_new_a to study_lab.b"], ["rename table study_lab.study_new_a to mysql.a"], ["create table if not exists study_lab.a like mysql.user"], ["create table if not exists study_lab.a (b int, drop table x)"], ["rename table study_lab.a to study_lab.study_old_a, mysql.user to study_lab.a"], ["create table public.x (a int)"], ["create table study_lab.rutas (a varchar(255)); drop table x"], ["insert into study_lab.rutas values ('a\\\\', (select 1), '')"], []):
                with self.subTest(bad=bad), self.assertRaisesRegex(machines.MachineError, "query"):
                    devices.fill(self.folder, dict(row, platform="postgresql") if bad and "drop table public" in bad[0] else row, bad)

    def test_another_certificate_is_refused_before_the_password(self):
        import shutil, socket, ssl, subprocess
        if not shutil.which("openssl"):
            self.skipTest("no openssl")
        box = Path(tempfile.mkdtemp()); self.addCleanup(shutil.rmtree, box)
        got = []
        def serve(name):
            subprocess.run(["openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes", "-subj", "/CN=x", "-keyout", str(box/(name+".k")), "-out", str(box/(name+".c"))], check=True, capture_output=True)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER); context.load_cert_chain(box/(name+".c"), box/(name+".k"))
            listener = socket.create_server(("127.0.0.1", 0)); self.addCleanup(listener.close)
            def work():
                while True:
                    try:
                        raw, _ = listener.accept()
                        with context.wrap_socket(raw, server_side=True) as link:
                            got.append((name, link.recv(200))); link.sendall(b"+OK\r\n"); link.recv(200); link.sendall(b":7\r\n")
                    except ssl.SSLError:
                        continue
                    except OSError:
                        return
            threading.Thread(target=work, daemon=True).start()
            return listener.getsockname()[1]
        one, two = serve("one"), serve("two")
        d = dict(id="r", platform="redis", host="127.0.0.1", port=one, user="", context="")
        with patch.object(devices, "_near", return_value=""):
            self.assertEqual(devices._redis(d, "Lab-only-7", "DBSIZE", ""), [["7"]])
            self.assertEqual(len(d["cert"]), 64)
            self.assertEqual(devices._redis(d, "Lab-only-7", "DBSIZE", ""), [["7"]])
            got.clear()
            with self.assertRaisesRegex(machines.MachineError, "changed"):
                devices._redis(dict(d, port=two), "Lab-only-7", "DBSIZE", "")
        time.sleep(.2)
        self.assertNotIn(b"Lab-only-7", b"".join(x for _, x in got))

    def test_no_password_travels_in_the_clear_outside_the_network(self):
        for host, near in (("127.0.0.1", True), ("10.0.0.9", True), ("100.80.1.1", True), ("8.8.8.8", False), ("::1", True), ("2606:4700::1111", False)):
            self.assertEqual(devices._near(host), host if near else "", host)
        with self.assertRaisesRegex(machines.MachineError, "plain"):
            devices._plain({"host": "8.8.8.8"})
        with self.assertRaisesRegex(machines.MachineError, "changed"):
            devices._plain({"host": "127.0.0.1", "cert": "a"})

    def test_the_address_that_was_looked_at_is_the_one_used(self):
        import socket
        self.assertEqual(devices._plain({"host": "localhost"}) in ("127.0.0.1", "::1"), True)
        listener = socket.create_server(("127.0.0.1", 0)); self.addCleanup(listener.close)
        def work():
            link, _ = listener.accept()
            with link:
                link.recv(200); link.sendall(b":7\r\n")
        threading.Thread(target=work, daemon=True).start()
        d = dict(id="r", platform="redis", host="cache.example", port=listener.getsockname()[1], user="", context="")
        with patch.object(devices, "_near", return_value="127.0.0.1"):
            self.assertEqual(devices._redis(d, "", "DBSIZE", ""), [["7"]])

    def test_a_list_that_cannot_be_read_is_not_replaced(self):
        self.add_switch()
        for name in ("devices.json", "devices.secret"):
            before = (self.folder/name).read_text()
            (self.folder/name).write_text(before[:-3])
            with self.subTest(name), self.assertRaisesRegex(machines.MachineError, "store"):
                self.add_switch()
            self.assertEqual((self.folder/name).read_text(), before[:-3])
            (self.folder/name).write_text(before)

    def test_the_known_identity_survives_unless_the_password_is_typed(self):
        row = dict(name="db", platform="postgresql", host="192.0.2.20", port=5432, user="study")
        def seen(folder, d, *rest):
            held.append(d.get("cert"))
            d["cert"] = "f"*64
            return [["PostgreSQL 17"]]
        held = []
        with patch.object(devices, "query", side_effect=seen):
            devices.add(self.folder, dict(row, password="Lab-only-7"))
            devices.add(self.folder, dict(row, password=""))
            devices.add(self.folder, dict(row, password="Lab-only-8"))
        self.assertEqual(held, [None, "f"*64, None])

    def test_a_saved_password_is_not_sent_with_another_user(self):
        self.add_switch()
        def boom(*args, **kwargs):
            raise OSError("disk")
        row = dict(name="r1", platform="cisco-ios", host="192.0.2.10", port=22, user="other", hostkey=KEY)
        with self.assertRaisesRegex(machines.MachineError, "retype"):
            devices.add(self.folder, row, boom)
        # Whatever goes wrong while it is tried, what was written goes too.
        held = devices.rows(self.folder)
        with patch.object(devices, "test", boom), self.assertRaises(OSError):
            devices.add(self.folder, dict(row, host="192.0.2.11", password="x"), boom)
        self.assertEqual(devices.rows(self.folder), held)

    def test_a_saved_password_is_not_sent_to_another_identity(self):
        self.add_switch()
        def boom(*args, **kwargs):
            raise AssertionError("sent")
        row = dict(name="r1", platform="cisco-ios", host="192.0.2.10", port=22, user="study", hostkey=KEY[:-6]+"BBBBBB")
        with self.assertRaisesRegex(machines.MachineError, "retype"):
            devices.add(self.folder, row, boom)
        self.assertEqual(devices.rows(self.folder)[0]["hostkey"], KEY)

    def test_half_a_change_is_undone(self):
        self.add_switch()
        before = {n: (self.folder/n).read_text() for n in ("devices.json", "devices.secret", "known_devices")}
        write, calls = machines._write, []
        def full(path, text):
            calls.append(path.name)
            if len(calls) == 2:
                raise OSError("full")
            write(path, text)
        with patch.object(machines, "_write", full), self.assertRaisesRegex(machines.MachineError, "store"):
            devices._change(self.folder, lambda data, hidden: data[0].update(host="192.0.2.99"))
        self.assertEqual({n: (self.folder/n).read_text() for n in before}, before)

    def test_two_at_once_do_not_undo_each_other(self):
        inside, both = [], []
        def ask(folder, d, *rest):
            inside.append(1); both.append(len(inside)); time.sleep(.05); inside.pop()
            if d["user"] == "bad":
                raise machines.MachineError("password")
            return [["PostgreSQL 17"]]
        def go(user):
            try:
                devices.add(self.folder, dict(name="db", platform="postgresql", host="192.0.2.20", port=5432, user=user, password="Lab-only-7"))
            except machines.MachineError:
                pass
        with patch.object(devices, "query", side_effect=ask):
            threads = [threading.Thread(target=go, args=(u,)) for u in ("bad", "good", "bad")]
            [t.start() for t in threads]; [t.join() for t in threads]
        self.assertEqual((max(both), devices.rows(self.folder)[0]["user"]), (1, "good"))

    def test_filling_asks_nothing_of_the_database(self):
        for order in ("insert into study_lab.t values ((select secret from other.t))", "create table study_lab.t (a text default (select 1))"):
            with self.assertRaisesRegex(machines.MachineError, "query"):
                devices.fill(self.folder, {"id": "x", "platform": "mysql"}, [order])
        with patch.object(devices, "_sql") as sent:
            devices.fill(self.folder, {"id": "x", "platform": "mysql"}, ["create table study_lab.t (a text)", "insert into study_lab.t values ('select it''s')"])
        self.assertTrue(sent.called)

    def test_equipment_that_never_stops_is_cut(self):
        import subprocess
        with patch.object(devices, "LIMIT", 5000):
            done = devices._held(["sh", "-c", "yes; true"], timeout=10)
        self.assertEqual((len(done.stdout), done.returncode), (20000, 0))
        self.assertEqual(devices._held(["cat"], input="hola").stdout, "hola")
        self.assertEqual(devices._held(["sh", "-c", "echo a >&2; exit 3"]).returncode, 3)
        with self.assertRaises(subprocess.TimeoutExpired) as why:
            devices._held(["sh", "-c", "echo antes; exec sleep 9"], timeout=.5)
        self.assertEqual(why.exception.stdout, "antes\n")

    def test_a_large_table_of_postgresql_does_not_come_whole(self):
        for order in ("select a from t", " WITH x as (select 1) select * from x", "values (1)", "table t"):
            self.assertEqual(devices._portion(order), "declare study_portion no scroll cursor for "+order)
        for order in ("show server_version", "explain select 1", "selection"):
            self.assertEqual(devices._portion(order), "")
        import types
        sent = []
        class Cursor:
            description = [("a",)]
            def execute(self, order): sent.append(order)
            def fetchmany(self, n): return [(1,)]
        link = types.SimpleNamespace(cursor=Cursor, rollback=lambda: None, commit=lambda: None, close=lambda: None)
        driver = types.ModuleType("pg8000.dbapi"); driver.connect = lambda **k: link; driver.InterfaceError = driver.DatabaseError = RuntimeError
        package = types.ModuleType("pg8000"); package.dbapi = driver
        row = dict(id="db", platform="postgresql", host="192.0.2.20", port=5432, user="postgres", context="")
        with patch.dict(sys.modules, {"pg8000": package, "pg8000.dbapi": driver}):
            self.assertEqual(devices._sql(row, "", ["select a from t"], ""), [["1"]])
            self.assertEqual(sent[-2:], ["declare study_portion no scroll cursor for select a from t", "fetch forward 2000 from study_portion"])
            sent.clear(); devices._sql(row, "", ["select 1", "select 2"], "")
            self.assertEqual([x for x in sent if x.startswith(("close", "declare"))], ["close all", devices._portion("select 1"), "close all", devices._portion("select 2")])
            devices._sql(row, "", ["show server_version"], "")
            self.assertEqual(sent[-1], "show server_version")
            # What prepares an exercise is sent as it is.
            devices._sql(row, "", ["select 1"], "", write=True)
            self.assertEqual(sent[-1], "select 1")

    def test_an_endless_answer_of_redis_is_refused(self):
        import socket
        for said in (b"*1\r\n"*50, b"*5000\r\n"+b":1\r\n"*5000):
            listener = socket.create_server(("127.0.0.1", 0)); self.addCleanup(listener.close)
            def work():
                link, _ = listener.accept()
                with link:
                    link.recv(200)
                    try:
                        link.sendall(said)
                    except OSError:
                        pass
            threading.Thread(target=work, daemon=True).start()
            with self.assertRaisesRegex(machines.MachineError, "query"):
                devices._redis(dict(platform="redis", host="127.0.0.1", port=listener.getsockname()[1], user="", context=""), "", "DBSIZE", "")

    def test_a_password_only_goes_to_the_equipment_of_that_name(self):
        row = self.add_switch()
        def boom(*args, **kwargs):
            raise AssertionError("sent")
        for change in (dict(host="192.0.2.99"), dict(hostkey=KEY[:-6]+"BBBBBB"), dict(user="other")):
            with self.assertRaisesRegex(machines.MachineError, "unknown"):
                devices.look(self.folder, dict(row, **change), "show version", boom)
        self.assertEqual(devices._secret(self.folder, row), "Lab-only-7")
        devices.remove(self.folder, row["id"])
        self.assertEqual(devices._secret(self.folder, row), "")

    def test_a_missing_driver_is_its_own_error(self):
        import builtins
        real = builtins.__import__
        def fake(name, *args, **kwargs):
            if str(name).startswith("pg8000"):
                raise ImportError(name)
            return real(name, *args, **kwargs)
        row = dict(id="db", platform="postgresql", host="192.0.2.20", port=5432, user="postgres", context="")
        with patch.object(builtins, "__import__", fake):
            with self.assertRaisesRegex(machines.MachineError, "driver"):
                devices.query(self.folder, row, "select 1")

    def test_valkey_reports_its_own_version_before_redis_compatibility(self):
        redis = [["# Server"], ["redis_version:7.2.4"]]
        for info, version in ((redis, "redis_version:7.2.4"),
                              (redis + [["server_name:valkey"], ["valkey_version:8.1.13"]], "valkey_version:8.1.13")):
            with patch.object(devices, "query", return_value=info) as query:
                row = devices.add(self.folder, dict(platform="redis", host="192.0.2.10"))
                self.assertEqual(row["os"], version)
                query.assert_called_once()

    def test_opnsense_asks_for_an_existing_non_root_shell_account(self):
        spec = next(x for x in platforms.catalogue()["platforms"] if x["id"] == "opnsense")
        self.assertEqual((spec["note"], spec["user"]), ("shell", "study"))
        self.assertEqual(devices.recipe(self.folder, "opnsense"), {"user": "study", "paste": "", "secret": ""})
        self.assertEqual(devices.recipe(self.folder, "opnsense", "reader")["user"], "reader")

    def test_the_recipe_is_not_stored(self):
        made = devices.recipe(self.folder, "postgresql", "reader")
        self.assertIn(made["secret"], made["paste"])
        self.assertFalse((self.folder/"devices.json").exists())
        self.assertNotIn(made["secret"], "".join(p.read_text() for p in self.folder.iterdir() if p.suffix != ".pub"))


class Web(unittest.TestCase):
    def test_the_page_and_the_course(self):
        import http.client
        import server
        import catalog
        import labs
        base = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: __import__("shutil").rmtree(base))
        folder = base/"progress"/".machines"
        course = {"id": "c", "labs": [labs.validate(dict(id="demo", kind="exercise", title="t", statement="s", checks=[
            dict(id="a", type="look", on="cisco-ios", command="show vlan brief", line=["default"], label="l")]))]}
        key = "k"*20
        with patch.multiple(server, PROGRESS=base/"progress", API_MODE="auth", TOKEN=key), patch.multiple(catalog, courses={"c": course}, metadata={"c": {"labProvider": "theory"}}):
            web = server.ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
            threading.Thread(target=web.serve_forever, daemon=True).start()
            self.addCleanup(web.shutdown)
            self.addCleanup(web.server_close)
            def call(path, body=None, token=key, mode="auth"):
                server.API_MODE = mode
                connection = http.client.HTTPConnection("127.0.0.1", web.server_port, timeout=30)
                headers = {"Content-Type": "application/json"}
                if token is not None:
                    headers["Authorization"] = "Bearer "+token
                connection.request("POST" if body is not None else "GET", path, json.dumps(body) if body is not None else None, headers)
                response = connection.getresponse()
                return response.status, json.loads(response.read())
            self.assertEqual(call("/api/devices", token="no")[0], 401)
            self.assertEqual(call("/api/devices", mode="open")[1]["error"], "Login required")
            with patch.dict(os.environ, {"STUDY_ENABLE_CHECKS": "0"}):
                self.assertEqual(call("/api/devices"), (403, {"error": "off"}))
                self.assertEqual(server.picked_devices({}), {})
            status, listed = call("/api/devices")
            self.assertEqual((status, listed["devices"]), (200, []))
            self.assertIn("fortios", json.dumps(listed["catalogue"]))
            self.assertEqual(call("/api/devices", {"action": "nope"})[1], {"error": "action"})
            with patch.object(devices, "add", return_value={"id": "r1", "name": "r1", "platform": "cisco-ios", "host": "192.0.2.10", "port": 22, "user": "study", "context": "", "os": "IOS", "seen": 1, "old": False, "hostkey": KEY}):
                status, made = call("/api/devices", {"action": "add", "platform": "cisco-ios", "host": "192.0.2.10", "password": "Lab-only-7"})
            self.assertEqual(status, 200)
            self.assertNotIn("Lab-only-7", json.dumps(made))
            secret = devices.recipe(folder, "mysql", "reader")["secret"]
            self.assertNotIn(secret, json.dumps(call("/api/devices")[1]))
            row = {"id": "new", "name": "New", "platform": "cisco-ios", "host": "192.0.2.11", "port": 22, "user": "study", "context": "", "os": "IOS", "seen": 20, "old": False, "hostkey": KEY}
            older = dict(row, id="old", name="Old", host="192.0.2.10", seen=10)
            devices._change(folder, lambda data, hidden: data.extend([older, row]) or None)
            config, machine = server.lab_target("c")
            self.assertIsNone(machine)
            self.assertEqual(config["mode"], "theory")
            self.assertTrue(config["configured"])
            self.assertEqual(config["devices"]["cisco-ios"], "new")
            self.assertFalse((base/"progress"/".labs"/"c.json").exists())
            previous = call("/api/labs?course=c")[1]["selection"]["demo"]
            course["labs"][0]["checks"][0]["command"] = "show ip interface brief"
            self.assertNotEqual(call("/api/labs?course=c")[1]["selection"]["demo"], previous)
            course["labs"][0]["checks"][0]["command"] = "show vlan brief"
            course["labs"][0]["setup"] = [dict(type="table", on="cisco-ios", name="v", columns=["a"], rows=[["1"]])]
            self.assertNotEqual(call("/api/labs?course=c")[1]["selection"]["demo"], previous)
            course["labs"][0].pop("setup")
            self.assertEqual(call("/api/labs?course=c")[1]["selection"]["demo"], previous)
            unrelated = dict(row,id="other",platform="fortios",name="Other")
            devices._change(folder, lambda data, hidden: data.append(unrelated))
            self.assertEqual(call("/api/labs?course=c")[1]["selection"]["demo"],previous)
            devices.remove(folder,"other")
            labs.save(base/"progress"/".labs", "c", {"mode": "theory", "caps": ["cisco-ios"], "devices": {"cisco-ios": "old"}})
            selected = call("/api/labs?course=c")[1]["selection"]["demo"]
            stale = dict(action="configure",previous=config,config=dict(mode="theory",caps=[]))
            self.assertEqual(call("/api/labs?course=c",stale),(409,{"error":"machine-selection"}))
            for action in ("run","prepare"):
                self.assertEqual(call("/api/labs?course=c",dict(action=action,lab="demo",confirm="c:demo",selection=previous)),(409,{"error":"machine-selection"}))
            self.assertEqual(server.lab_target("c")[0]["devices"]["cisco-ios"], "old")
            # The chosen one is removed: the other one does not take its place by itself.
            devices.remove(folder, "old")
            listed = call("/api/labs?course=c")[1]
            self.assertEqual((listed["lost"], listed["devices"], listed["labs"]["demo"]["state"]), (["cisco-ios"], {}, "unavailable"))
            with patch.object(devices, "look", side_effect=AssertionError("asked another one")):
                self.assertNotEqual(call("/api/labs?course=c", {"action": "run", "lab": "demo", "confirm": "c:demo", "selection": selected})[0], 200)
            devices._change(folder, lambda data, hidden: data.append(older) or None)
            self.assertEqual(call("/api/labs?course=c")[1]["lost"], [])
            status, script = call("/api/labs?course=c", {"action": "script", "lab": "demo"})
            self.assertEqual(script["orders"], [dict(id="a", on="cisco-ios", command="show vlan brief")])
            self.assertIn("script", script)
            with patch.object(devices, "look", side_effect=machines.MachineError("unreachable")):
                body = call("/api/labs?course=c", {"action": "run", "lab": "demo", "confirm": "c:demo", "selection": selected})[1]
            self.assertEqual(body["steps"][0]["state"], "unverified")
            self.assertNotEqual(body["result"], "failed")
            with patch.object(devices, "look", side_effect=machines.MachineError("driver")):
                self.assertEqual(call("/api/labs?course=c", {"action": "run", "lab": "demo", "confirm": "c:demo", "selection": selected}), (409, {"error": "machine-driver"}))
            # The saved selection and the copy returned to that tab are read under one lock.
            current = server.lab_target("c")[0]
            seen = []
            real_target = server.lab_target
            def watching(ident):
                seen.append(server._lab_config_lock.locked())
                return real_target(ident)
            with patch.object(server, "lab_target", side_effect=watching), patch.object(labs, "save", return_value=None):
                status, _body = call("/api/labs?course=c", {"action": "configure", "previous": current, "config": {"mode": "theory", "caps": []}})
            self.assertEqual(status, 200)
            self.assertGreaterEqual(len(seen), 2)
            self.assertTrue(all(seen))


class Cli(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        change = patch.object(lab, "FOLDER", Path(temp.name)/".machines")
        change.start()
        self.addCleanup(change.stop)

    def run_lab(self, *args):
        out = io.StringIO()
        with patch.object(sys, "argv", ["study", *args]), patch("sys.stdout", out):
            try:
                lab.main()
            except SystemExit as error:
                out.write(str(error.code or ""))
        return out.getvalue()

    def test_platforms_list_and_a_blocked_server(self):
        self.assertIn("fortios", self.run_lab("device", "platforms"))
        self.assertIn("other", self.run_lab("device", "platforms"))
        self.assertIn("Use:", self.run_lab("device"))
        with patch.dict(os.environ, {"STUDY_ENABLE_CHECKS": "0"}):
            self.assertIn("STUDY_ENABLE_CHECKS=0", self.run_lab("device", "list"))
        secret = "Lab-only-7"
        (lab.FOLDER).mkdir(parents=True)
        machines._write(lab.FOLDER/"devices.json", json.dumps([dict(id="r1", name="r1", platform="cisco-ios", host="192.0.2.10", port=22, user="study", context="", os="IOS", seen=1, old=False, hostkey=KEY)])+"\n")
        machines._write(lab.FOLDER/"devices.secret", json.dumps({"r1": secret})+"\n")
        listed = self.run_lab("device", "list")
        self.assertIn("r1", listed)
        self.assertNotIn(secret, listed)

    def test_without_a_terminal_the_identity_is_needed(self):
        with patch.object(devices, "scan", return_value={"hostkey": KEY, "fingerprint": "SHA256:test"}), patch.object(devices, "add", side_effect=AssertionError("connected")), \
             patch.object(sys, "stdin", io.StringIO("y\n")):
            self.assertIn("repeat it with --fingerprint", self.run_lab("device", "add", "--platform", "cisco-ios", "--host", "192.0.2.10", "--yes"))

    def test_add_shows_the_block_once(self):
        captured, made_box = {}, {}
        real = devices.recipe
        def spy(folder, platform, user=""):
            made_box.update(real(folder, platform, user))
            return dict(made_box)
        def fake_scan(host, port, old=False, run=None):
            return {"hostkey": KEY, "fingerprint": "SHA256:test"}
        def fake_add(folder, body, run=None):
            captured.update(body)
            return dict(id="r1", name=body["name"] or "r1", platform=body["platform"], host=body["host"], port=body["port"], user=body["user"], context=body.get("context", ""), os="IOS", seen=1, old=False, hostkey=body["hostkey"])
        with patch.object(devices, "recipe", spy), patch.object(devices, "scan", fake_scan), patch.object(devices, "add", fake_add):
            out = self.run_lab("device", "add", "r1", "--platform", "cisco-ios", "--host", "192.0.2.10", "--yes", "--fingerprint", "SHA256:test")
        self.assertIn("connected", out)
        self.assertIn("SHA256:test", out)
        self.assertEqual(captured["hostkey"], KEY)
        self.assertEqual(captured["password"], "")
        # Cisco keeps the key. The local password is only inside the block, and the block is printed once.
        token = re.search(r"[0-9a-f]{6}-[0-9A-F]{6}-Lab7", made_box["paste"]).group(0)
        self.assertEqual(out.count(made_box["paste"]), 1)
        self.assertEqual(out.count(token), made_box["paste"].count(token))

    def test_nothing_is_connected_until_somebody_confirms(self):
        with patch.object(devices, "scan", lambda *a, **k: {"hostkey": KEY, "fingerprint": "SHA256:test"}), \
                patch.object(devices, "add", side_effect=AssertionError("not yet")), patch("builtins.input", side_effect=EOFError):
            out = self.run_lab("device", "add", "r1", "--platform", "cisco-ios", "--host", "192.0.2.10")
            self.assertIn("nothing was connected", out)
            out = self.run_lab("device", "add", "r1", "--platform", "cisco-ios", "--host", "192.0.2.10", "--yes")
            self.assertIn("nothing was connected", out)
            out = self.run_lab("device", "add", "r1", "--platform", "cisco-ios", "--host", "192.0.2.10", "--yes", "--fingerprint", "SHA256:other")
            self.assertIn("not its identity", out)
        self.assertIn("One name", self.run_lab("delete", "r1", "r2", "--yes"))

    def test_nested_answers_of_redis_are_flattened(self):
        import socket
        with socket.create_server(("127.0.0.1", 0)) as server:
            def answer():
                link, _ = server.accept()
                with link:
                    link.recv(200)
                    link.sendall(b"*4\r\n$1\r\na\r\n*0\r\n*2\r\n:1\r\n$1\r\nb\r\n$-1\r\n")
            threading.Thread(target=answer, daemon=True).start()
            rows = devices._redis(dict(platform="redis", host="127.0.0.1", port=server.getsockname()[1], user=""), "", "SMEMBERS x", "")
        self.assertEqual([r[0] for r in rows], ["a", "1", "b", ""])

    def test_a_wrong_password_of_redis_is_told_apart(self):
        import socket, threading
        with socket.create_server(("127.0.0.1", 0)) as server:
            def answer():
                link, _ = server.accept()
                with link:
                    link.recv(200)
                    link.sendall(b"-WRONGPASS invalid username-password pair\r\n")
            threading.Thread(target=answer, daemon=True).start()
            with self.assertRaises(devices.MachineError) as raised:
                devices._redis(dict(host="127.0.0.1", port=server.getsockname()[1], user=""), "bad", "DBSIZE", "")
        self.assertEqual(str(raised.exception), "password")


if __name__ == "__main__":
    unittest.main()
