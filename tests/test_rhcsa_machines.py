"""The RHCSA course on the machines connected from the page, without a lab of the server."""
from pathlib import Path
import base64
import json
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer")]
import machines
import proxmox
import server

ROW = dict(port=22,user="study",os="AlmaLinux 10",hostname="x",hostkey="ssh-ed25519 "+"A"*68,reset=False,seen=5,source="added")


class Chosen(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.progress = Path(temp.name)
        for p in (patch.multiple(server,PROGRESS=self.progress,LAB_ENABLED=False,API_MODE="auth",machine_list=lambda *a:machines.rows(server.machine_folder())),
                  patch.object(machines,"remote",self.remote),patch.object(server.subprocess,"run",side_effect=AssertionError("it goes through the connected machine")),
                  patch.dict(server.os.environ,{"STUDY_ENABLE_CHECKS":""})):
            p.start()
            self.addCleanup(p.stop)
        self.sent,self.answer = [],"@@STEP 0 0\n\n@@END\nOK\n"
        full = ["files","root","systemd"]
        self.rows = [dict(ROW,id="work",name="Work",host="192.0.2.10",caps=full,vm=101),dict(ROW,id="help",name="Help",host="192.0.2.11",caps=full),dict(ROW,id="box",name="Box",host="192.0.2.12",caps=["files","root"])]
        machines._write(machines._folder(server.machine_folder())/"machines.json",json.dumps(self.rows))
        self.assertEqual([m["id"] for m in machines.rows(server.machine_folder())],["work","help","box"])

    def remote(self,folder,m,script,timeout=60,root=False,run=None):
        self.assertTrue(root)
        self.sent.append((m["id"],script))
        if isinstance(self.answer,Exception):
            raise self.answer
        return self.answer

    def choose(self,**body):
        return server.rhcsa_choose(body)[0]

    def test_choosing(self):
        self.assertEqual(server.rhcsa_machines(),{})
        self.assertEqual([(m["id"],m["fits"]) for m in server.rhcsa_choices()["machines"]],[("work",True),("help",True),("box",False)])
        for body in (dict(exam="box"),dict(exam="nobody"),dict(exam="work",helper="work"),dict(helper="help"),dict(exam=["work"])):
            with self.subTest(body=body):
                self.assertEqual(self.choose(**body),409)
        self.assertEqual(self.choose(exam="work",helper="help"),200)
        self.assertEqual({k:m["id"] for k,m in server.rhcsa_machines().items()},{"rhel2":"work","rhel1":"help"})
        self.assertEqual(server.exam_consts(),{"helper_ip":"192.0.2.11","server_ip":"192.0.2.10"})
        with patch.object(server,"LAB_ENABLED",True):
            self.assertEqual(server.rhcsa_machines(),{},"the lab of the server goes first")
        with patch.dict(server.os.environ,{"STUDY_ENABLE_CHECKS":"0"}):
            self.assertEqual((server.rhcsa_machines(),server.rhcsa_choices(),self.choose(exam="work")),({},{},409))
        # The machine was removed from the list.
        machines.remove(server.machine_folder(),"work")
        self.assertEqual(server.rhcsa_machines(),{})

    def test_each_script_goes_to_its_machine(self):
        self.choose(exam="work")
        got = server.run_scenario(dict(id="s",setup="true",checks=[]),"check")
        self.assertEqual((got["ok"],got["target"],self.sent[-1][0]),(True,"study@192.0.2.10","work"))
        self.assertTrue(server.run_scenario(dict(id="s",setup="true",checks=[]),"setup")["ok"])
        # Without a helper nothing runs, and never on the other machine.
        before = len(self.sent)
        got = server.run_scenario(dict(id="s",vm="rhel1",setup="true",checks=[]),"setup")
        self.assertEqual((got["ok"],len(self.sent)),(False,before))
        self.assertIn("helper",got["output"])
        self.choose(exam="work",helper="help")
        server.run_scenario(dict(id="s",vm="rhel1",setup="true",checks=[]),"setup")
        self.assertEqual(self.sent[-1][0],"help")
        self.answer = machines.MachineError("unreachable")
        got = server.run_scenario(dict(id="s",setup="true",checks=[]),"check")
        self.assertEqual((got["ok"],"does not answer" in got["error"]),(False,True))

    def test_no_disk_selected_by_size_or_container_for_rhcsa(self):
        self.choose(exam="work")
        server.run_remote("true",server.vm_dest("rhel2"))
        self.assertNotIn("lsblk()",self.sent[-1][1])
        machines.update(server.machine_folder(),"work",dict(inside=dict(kind="docker",name="web")))
        self.assertEqual(self.choose(exam="work"),409)
        self.assertFalse(server.rhcsa_machines())
        with patch.object(server,"read_conf",return_value=dict(VM_HOSTS="rhel2:demo")):
            self.assertFalse(server.rhcsa_can_choose())

    def test_connection_failure_and_disabled_checks(self):
        self.choose(exam="work")
        self.answer = "stopped"
        self.assertEqual(server.run_remote("true")["exit"],1)
        with patch.dict(server.os.environ,{"STUDY_ENABLE_CHECKS":"0"}):
            for action in ("add","test","inside","enter","reset","scan"):
                self.assertEqual(server.machine_api(dict(action=action,id="work",jump="help"))[0],403)

    def test_exam_uses_selected_roles(self):
        self.choose(exam="work",helper="help")
        with patch.object(server,"exam") as bank,patch.object(server,"exam_objectives",return_value=set()):
            bank.public.return_value = {"bank":"demo"}
            bank.helper_script.return_value = "echo helper"
            bank.setup_script.return_value = "echo work"
            bank.grade_steps.return_value = []
            bank.score.return_value = {"score":100}
            request = dict(seed=1,size=1,bank="demo")
            self.assertTrue(server.run_exam(dict(request,action="setup"))[1]["ok"])
            self.assertEqual([x[0] for x in self.sent],["help","work"])
            self.assertEqual(server.run_exam(dict(request,action="grade"))[1]["score"],100)
            self.assertEqual(self.sent[-1][0],"work")

    def test_changed_selection_rejects_stale_requests(self):
        self.choose(exam="work")
        handler = object.__new__(server.Handler)
        handler.send_json = lambda result,status=200:status
        with patch.object(handler,"native",True,create=True):
            for path in ("scenario","exam","break","verify"):
                handler.path = "/api/"+path
                self.assertEqual(handler._lab_post(dict(action="setup",targets={"rhel2":"help"}),server.rhcsa_machines()),409)
        self.assertFalse(self.sent)
        token = server._request_machines.set(server.rhcsa_machines())
        try:
            self.choose(exam="help")
            self.assertEqual(server.vm_dest("rhel2")["id"],"work")
        finally:
            server._request_machines.reset(token)

    def test_status_uses_one_selection_and_only_public_jump_fields(self):
        self.choose(exam="work")
        work = dict(self.rows[0],jump="help",vm=None)
        with patch.object(server,"rhcsa_machines",side_effect=[{"rhel2":work}]):
            status = server.rhcsa_status()
        self.assertEqual(status["choices"]["exam"],"work")
        self.assertEqual(status["vms"][0]["jump"],dict(user="study",host="192.0.2.11",port=22))

    def test_power_is_only_for_what_study_lab_made(self):
        self.choose(exam="work",helper="help")
        vms = [dict(id=101,name="Work",ready=True,state="stopped",console="https://192.0.2.5:8006/")]
        asked = []
        with patch.object(proxmox,"status",lambda f:{"vms":vms}),patch.object(proxmox,"act",lambda f,b,track:asked.append(b) or dict(state="done")),patch.object(proxmox,"job",dict(state="failed")):
            self.answer = "OK\n"
            shown = server.rhcsa_status()
            work,helper = shown["vms"]
            self.assertEqual((work["status"],work["ssh"],work["clean"],work["actions"]),("stopped",False,True,["start","shutdown","rollback"]))
            self.assertEqual((helper["status"],helper["ssh"],helper["clean"],helper["actions"]),("running",True,False,[]))
            self.assertNotIn("hostkey",json.dumps(shown))
            self.assertEqual(server.rhcsa_action("rhel2","rollback")[0],409)
            self.assertEqual(server.rhcsa_action("rhel2","rollback","help")[0],409)
            self.assertFalse(asked)
            self.assertEqual(server.rhcsa_action("rhel2","rollback",work["machine"]),(200,{"ok":True,"detail":""}))
            self.assertEqual(asked,[{"action":"reset","vm":101,"confirm":101}])
            for name,action in (("rhel1","start"),("rhel2","delete"),("rhel9","start"),(["rhel2"],"start"),("rhel2",None)):
                self.assertEqual(server.rhcsa_action(name,action)[0],400)
            self.assertEqual(len(asked),1)


if __name__=="__main__":
    unittest.main()
