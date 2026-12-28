"""The private copy, against a real Git repository served by SSH on this computer."""
from pathlib import Path
import getpass
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core"),str(ROOT/"core/ai"),str(ROOT/"core/importer"),str(ROOT/"tests")]
import backup
import machines
from test_machines import SSHD, Server


PICTURE = "progress/.covers/linux/main-0123456789abcdef.webp"


@unittest.skipUnless(SSHD and shutil.which("git"),"needs sshd and git")
class Copy(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.ssh = Server(temp.name)
        self.ssh.start()
        self.addCleanup(self.ssh.stop)
        self.repo = self.base/"mine/copy.git"
        self.bare("init","-q","--bare","-b","main",str(self.repo),at=self.base)
        self.url = f"ssh://{getpass.getuser()}@127.0.0.1:{self.ssh.port}{self.repo}"
        p = patch.object(backup,"_visibility",lambda c:"private")
        p.start()
        self.addCleanup(p.stop)

    def bare(self,*args,at=None):
        env = dict(os.environ,GIT_CONFIG_GLOBAL="/dev/null",GIT_AUTHOR_NAME="x",GIT_AUTHOR_EMAIL="x@localhost",GIT_COMMITTER_NAME="x",GIT_COMMITTER_EMAIL="x@localhost")
        return subprocess.run(["git","-C",str(at or self.repo),*args],env=env,check=True,capture_output=True,text=True).stdout

    def house(self,name,full=True):
        """An installation: (private folder, places)."""
        at = self.base/name
        places = (at/"courses",at/"progress",at/"progress/.covers")
        for p in places:
            p.mkdir(parents=True)
        if full:
            (at/"courses/linux/data").mkdir(parents=True)
            (at/"courses/linux/pack.json").write_text('{"a":1}')
            (at/"courses/linux/data/x.json").write_text("[]")
            (at/"courses/linux/.publish.lock").touch()
            (at/"courses/linux/link.json").symlink_to("/etc/passwd")
            (at/"progress/linux.json").write_text('{"notes":"mine"}')
            (at/"courses/linux/.materials").mkdir()
            (at/"courses/linux/.materials/batch-1-0a.json").write_text('{"more":1}')
            (at/"courses/linux/.materials/revision-2-0b.json").write_text('{"read":1}')
            (at/"courses/linux/.materials/.lock").touch()
            (at/"courses/linux/.materials/other.json").write_text("SECRET")
            (at/"progress/.covers/linux").mkdir()
            (at/PICTURE).write_bytes(b"\x00\xff")
            (at/"progress/.covers/linux/cover.json").write_text('{"focus":"50% 20%"}')
            (at/"progress/.covers/linux/tmpabc").write_text("SECRET")
            (at/"progress/.access-key").write_text("SECRET")
            (at/"progress/.machines").mkdir()
            (at/"progress/.machines/id_ed25519").write_text("SECRET")
        return at/"progress/.backup",places

    def join(self,house):
        backup.act(house[0],house[1],dict(action="connect",url=self.url),None)
        with open(self.ssh.keys,"a") as keys:
            keys.write(backup.status(house[0])["key"]+"\n")

    def files(self):
        return self.bare("ls-tree","-r","--name-only","main").split()

    def test_from_one_installation_to_another(self):
        old = self.house("old")
        self.join(old)
        shown = backup.act(*old,dict(action="save"),None)
        self.assertEqual((shown["on"],shown["error"],shown["files"]),(True,"",7))
        self.assertEqual(self.files(),["README.md","courses/linux/.materials/batch-1-0a.json","courses/linux/.materials/revision-2-0b.json","courses/linux/data/x.json","courses/linux/pack.json","covers/linux/cover.json","covers/linux/main-0123456789abcdef.webp","progress/linux.json","study-lab.json"])
        self.assertNotIn("SECRET",self.bare("log","-p","--all"))
        first = self.bare("rev-parse","main")
        backup.save(*old)
        self.assertEqual(self.bare("rev-parse","main"),first,"nothing changed, nothing uploaded")
        (old[1][1]/"linux.json").write_text('{"notes":"more"}')
        (old[1][0]/"linux/data/x.json").unlink()
        backup.save(*old)
        self.assertNotIn("courses/linux/data/x.json",self.files())
        self.assertIn("more",self.bare("show","main:progress/linux.json"))
        # Another computer brings it back. What it already had wins.
        new = self.house("new",False)
        (new[1][0]/"mine").mkdir()
        self.join(new)
        with self.assertRaisesRegex(backup.BackupError,"other"):
            backup.save(*new)
        self.assertEqual(backup.status(new[0])["error"],"other")
        seen = []
        got = backup.act(*new,dict(action="restore"),seen.append)
        self.assertEqual((got["brought"],got["kept"],seen,got["on"]),(["linux"],[],["linux"],True))
        self.assertEqual((new[1][0]/"linux/pack.json").read_text(),'{"a":1}')
        self.assertEqual((new[1][1]/"linux.json").read_text(),'{"notes":"more"}')
        self.assertEqual((new[1][2]/"linux"/Path(PICTURE).name).read_bytes(),b"\x00\xff")
        self.assertIn("50% 20%",(new[1][2]/"linux/cover.json").read_text())
        self.assertEqual(sorted(p.name for p in (new[1][0]/"linux/.materials").iterdir()),["batch-1-0a.json","revision-2-0b.json"])
        (new[1][1]/"linux.json").write_text('{"notes":"newer"}')
        self.assertEqual(backup.act(*new,dict(action="restore"),seen.append)["kept"],["linux"])
        self.assertEqual((new[1][1]/"linux.json").read_text(),'{"notes":"newer"}')
        backup.save(*new)
        # The old one finds out instead of overwriting the copy.
        with self.assertRaisesRegex(backup.BackupError,"other"):
            backup.save(*old)
        self.assertIn("newer",self.bare("show","main:progress/linux.json"))

    def test_a_deleted_course_does_not_come_back(self):
        import catalog
        house = self.house("one")
        self.join(house)
        backup.save(*house)
        with patch.object(catalog,"ROOT",house[1][0]),patch.object(catalog,"shelf",house[1][2]),patch.dict(os.environ,{"STUDY_ASIDE_DIR":"","STUDY_PROGRESS_DIR":str(house[1][1])}),\
                patch.dict(catalog.metadata,{"linux":{"title":"Linux"}},clear=True):
            self.assertEqual(catalog.delete_course("linux","linux")[0],200)
            self.assertEqual(backup.act(*house,dict(action="restore"),None)["brought"],[])
            self.assertFalse((house[1][0]/"linux").exists() or (house[1][1]/"linux.json").exists() or (house[1][2]/"linux").exists())
            # The only course is gone: the copy is emptied too, and from then on the name is free.
            backup.save(*house)
            self.assertEqual(self.files(),["README.md","study-lab.json"])
            self.assertEqual(catalog.erased(),{})

    def test_a_disk_that_is_not_there_never_empties_the_copy(self):
        import catalog
        house = self.house("one")
        self.join(house)
        backup.save(*house)
        whole = self.files()
        with patch.object(catalog,"ROOT",house[1][0]),patch.dict(os.environ,{"STUDY_ASIDE_DIR":"","STUDY_PROGRESS_DIR":str(house[1][1])}):
            catalog._save_gone({"another":False})  # one was deleted, but not what the copy holds
            with patch.object(backup,"_gather",return_value={}),self.assertRaisesRegex(backup.BackupError,"nothing"):
                backup.save(*house)
            self.assertEqual(self.files(),whole)
            self.assertEqual(catalog.erased(),{"another":False})
            # While one is being deleted it is not copied again, and its name is not freed.
            catalog._save_gone({"linux":True})
            backup.save(*house)
            self.assertFalse([x for x in self.files() if "linux" in x])
            self.assertEqual(catalog.erased(),{"linux":True})

    def test_a_new_repository_keeps_its_first_files(self):
        work = self.base/"work"
        work.mkdir()
        self.bare("init","-q","-b","trunk",at=work)
        (work/"README.md").write_text("my own words")
        self.bare("add","-A",at=work)
        self.bare("commit","-q","-m","first",at=work)
        self.bare("push","-q",str(self.repo),"trunk",at=work)
        self.bare("symbolic-ref","HEAD","refs/heads/trunk")
        house = self.house("one")
        self.join(house)
        with self.assertRaisesRegex(backup.BackupError,"empty"):
            backup.restore(*house,None)
        backup.save(*house)
        self.assertEqual(self.bare("show","trunk:README.md"),"my own words")
        self.assertIn("progress/linux.json",self.bare("ls-tree","-r","--name-only","trunk"))

    def test_problems_have_a_name(self):
        house = self.house("one")
        backup.connect(house[0],self.url)
        with self.assertRaisesRegex(backup.BackupError,"login"):
            backup.save(*house)
        self.join(house)
        # Public, or not sure: nothing leaves.
        for seen,error in (("public","public"),("unknown","unreachable")):
            with patch.object(backup,"_visibility",lambda c:seen), self.assertRaisesRegex(backup.BackupError,error):
                backup.save(*house)
            self.assertEqual(backup.status(house[0])["error"],error)
        with patch.object(backup,"_visibility",lambda c:"public"), self.assertRaisesRegex(backup.BackupError,"public"):
            backup.connect(house[0],self.url)
        self.assertEqual(self.bare("for-each-ref"),"")
        backup.save(*house)
        (house[1][1]/"linux.json").write_text('{"notes":"far too long now"}')
        with patch.object(backup,"BIG",20):
            backup.save(*house)
        self.assertEqual(backup.status(house[0])["skipped"],["progress/linux.json"])
        self.assertIn("mine",self.bare("show","main:progress/linux.json"),"the last version that fitted stays")
        with patch.object(backup.shutil,"copyfile",side_effect=OSError("disk full")), self.assertRaises(OSError):
            backup.save(*house)
        self.assertEqual(backup.status(house[0])["error"],"failed")
        self.ssh.stop()
        self.ssh.new_identity()
        self.ssh.start()
        with self.assertRaisesRegex(backup.BackupError,"changed"):
            backup.save(*house)
        backup.act(*house,dict(action="forget"),None)
        self.assertEqual(backup.status(house[0])["connected"],False)
        self.assertTrue((house[1][1]/"linux.json").exists())
        with self.assertRaisesRegex(backup.BackupError,"unknown"):
            backup.save(*house)

    def test_a_server_that_cannot_be_asked_needs_a_yes(self):
        house = self.house("one")
        with patch.object(backup,"_visibility",lambda c:"unknown"):
            self.join(house)
            with self.assertRaisesRegex(backup.BackupError,"unsure"):
                backup.act(*house,dict(action="save"),None)
            self.assertEqual(self.bare("for-each-ref"),"")
            backup.act(*house,dict(action="save",sure=True),None)
            (house[1][1]/"linux.json").write_text('{"notes":"later"}')
            backup.save(*house)  # the automatic one remembers the answer
        self.assertIn("later",self.bare("show","main:progress/linux.json"))

    def test_an_empty_house_does_not_empty_the_copy(self):
        house = self.house("one")
        self.join(house)
        backup.save(*house)
        saved = json.loads((house[0]/"backup.json").read_text())
        self.assertEqual(saved.pop("remote"),self.url)
        (house[0]/"backup.json").write_text(json.dumps(saved))
        self.assertEqual(backup.load(house[0])["remote"],self.url,"saved without it")
        self.join(house)  # connecting again forgets nothing
        (house[0]/"repo/.git/index.lock").touch()  # a save cut short does not block the next one
        (house[1][1]/"linux.json").write_text('{"notes":"after"}')
        backup.save(*house)
        for place in house[1][0],house[1][2]:
            shutil.rmtree(place)
        (house[1][1]/"linux.json").unlink()
        with self.assertRaisesRegex(backup.BackupError,"nothing"):
            backup.save(*house)
        self.assertIn("after",self.bare("show","main:progress/linux.json"))

    def test_a_restore_cut_short_uploads_nothing(self):
        old,new = self.house("old"),self.house("new",False)
        self.join(old)
        backup.save(*old)
        self.join(new)
        with patch.object(backup.shutil,"copyfile",side_effect=OSError("disk full")), self.assertRaises(OSError):
            backup.restore(*new,lambda x:None)
        with self.assertRaisesRegex(backup.BackupError,"half"):
            backup.save(*new)
        self.assertIn("progress/linux.json",self.files())
        self.assertEqual(backup.restore(*new,lambda x:None)[0],["linux"])
        backup.save(*new)
        self.assertIn("progress/linux.json",self.files())

    def test_a_repository_with_other_things_is_left_alone(self):
        work = self.base/"work"
        (work/"courses").mkdir(parents=True)
        self.bare("init","-q","-b","main",at=work)
        (work/"courses/mine.txt").write_text("not yours")
        self.bare("add","-A",at=work)
        self.bare("commit","-q","-m","x",at=work)
        self.bare("push","-q",str(self.repo),"main",at=work)
        house = self.house("one")
        self.join(house)
        with self.assertRaisesRegex(backup.BackupError,"content"):
            backup.save(*house)
        self.assertEqual(self.files(),["courses/mine.txt"])

    def test_a_hostile_copy_stays_in_its_place(self):
        work = self.base/"work"
        work.mkdir()
        self.bare("init","-q","-b","main",at=work)
        for name in ("courses/ok/pack.json","courses/.bad/x","courses/UP/x","courses/ok/.hidden","progress/.access-key","progress/x.sh","other/file"):
            (work/name).parent.mkdir(parents=True,exist_ok=True)
            (work/name).write_text("evil")
        (work/"study-lab.json").write_text("{}")
        (work/"progress/link.json").symlink_to("/etc/passwd")
        self.bare("add","-A",at=work)
        self.bare("commit","-q","-m","x",at=work)
        self.bare("push","-q",str(self.repo),"main",at=work)
        house = self.house("one",False)
        self.join(house)
        backup.restore(*house,lambda x:None)
        names = sorted(str(p.relative_to(house[1][0].parent)) for p in house[1][0].parent.rglob("*") if p.is_file() and ".backup" not in p.parts)
        self.assertEqual(names,["courses/ok/pack.json","progress/link.json"])
        self.assertFalse((house[1][1]/"link.json").is_symlink())
        self.assertNotIn("root:",(house[1][1]/"link.json").read_text())


class Addresses(unittest.TestCase):
    def test_not_knowing_is_not_the_same_as_private(self):
        c = dict(host="git.example.org",path="a/b")
        for code,text,want in ((0,"","public"),(128,"fatal: could not read Username for 'https://x': terminal prompts disabled","private"),(128,"fatal: repository 'https://x/' not found","unknown"),
                               (128,"The requested URL returned error: 429","unknown"),(128,"The requested URL returned error: 503","unknown"),(128,"Could not resolve host: x","unknown"),(128,"unable to update url base from redirection","unknown")):
            with self.subTest(text=text), patch.object(backup.subprocess,"run",lambda *a,**k:subprocess.CompletedProcess(a,code,"",text)):
                self.assertEqual(backup._visibility(c),want)
        with patch.object(backup.subprocess,"run",lambda *a,**k:subprocess.CompletedProcess(a,128,"","fatal: repository 'https://x/' not found")):
            self.assertEqual(backup._visibility(dict(c,host="gitlab.com")),"private")
        with patch.object(backup,"_visibility",lambda c:"unknown"):
            self.assertFalse(backup._guard(c),"a server without a web")
            for sure in (dict(c,checked=True),dict(c,host="github.com")):
                with self.assertRaisesRegex(backup.BackupError,"unreachable"):
                    backup._guard(sure)

    def test_what_people_paste(self):
        want = dict(user="git",host="github.com",port=22,path="ana/study")
        for url in ("https://github.com/ana/study","https://github.com/ana/study.git"," git@github.com:ana/study.git\n","ssh://git@github.com/ana/study.git","https://GitHub.com/ana/study/"):
            with self.subTest(url=url):
                got = backup.parse(url)
                self.assertIn(got.pop("remote"),("ssh://git@github.com:22/ana/study.git","git@github.com:ana/study.git"))
                self.assertEqual(got,want)
        self.assertEqual(backup.parse("ssh://me@git.example.org:2222/a/b/c.git"),dict(user="me",host="git.example.org",port=2222,path="a/b/c",remote="ssh://me@git.example.org:2222/a/b/c.git"))
        self.assertEqual(backup.parse("me@nas:repos/mine")["remote"],"me@nas:repos/mine")
        for bad in (None,"","github.com","https://github.com/ana","file:///etc/passwd","ext::sh -c id/x/y","git@-oProxyCommand=x:a/b","https://github.com/a/../b","git@github.com:-x/y","https://github.com/a/b?x=1","https://u:p@github.com/a/b"):
            with self.subTest(bad=bad), self.assertRaisesRegex(backup.BackupError,"url"):
                backup.parse(bad)


if __name__=="__main__":
    unittest.main()
