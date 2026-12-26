"""Every platform: one order that only reads, and several that must never be sent."""
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT/"core")]
import platforms


SAFE = {
    "fortios": ("get system status", "show router static"),
    "panos": ("show system info",),
    "opnsense": ("ifconfig", "uname", "uname -a"),
    "checkpoint": ("show version all",),
    "cisco-ios": ("show ip interface brief", "show vlan brief"),
    "cisco-nxos": ("show vlan",),
    "junos": ("show interfaces terse",),
    "arista-eos": ("show vlan",),
    "mikrotik": ("/ip address print", "/ip address print detail where interface=ether1", "/export terse"),
    "vyos": ("show interfaces",),
    "srlinux": ("info", "show version"),
    "aruba-cx": ("show vlan",),
    "comware": ("display vlan",),
    "huawei-vrp": ("display vlan",),
    "dell-os10": ("show vlan",),
    "network": ("display version", "show interface ethernet 1/1"),
    "windows": ("Get-ComputerInfo OsName", "Get-Service", "Get-Service -Name sshd", "Get-ADUser -Identity ana -Properties MemberOf", "Test-NetConnection -ComputerName 192.0.2.1 -Port 443"),
    "postgresql": ("select 1", "select count(*) from pg_tables where schemaname = 'study_lab'", "select rolname from pg_roles", "select pg_get_userbyid(relowner) from pg_catalog.pg_class", "select version()", "with a(x, y) as (select 1, 2) select count(*), sum(x) from a where x in (1, 2)", "select t.a from (values (1, 'b')) as t (a, b)", "select rank() over (partition by a order by b) from t",
                   "select a::numeric(10,2) from t where exists (select 1 from u)", "select has_table_privilege('ana', 'study_lab.t', 'select')"),
    "mysql": ("show tables", "show full columns from t", "show variables like 'port'", "show index from study_lab.t"),
    "mssql": ("select 1",),
    "oracle": ("select 1 from dual",),
    "mongodb": ("collections", "version"),
    "redis": ("DBSIZE", "INFO server", "CONFIG GET maxmemory"),
    "frr": ("show ip route", "show version"),
    "kubernetes": ("get pods", "get pod web -o yaml", "get secret web --no-headers", "get svc -o jsonpath={.items[0].spec.type}"),
    "aws": ("sts get-caller-identity", "s3api get-object-acl --bucket study-lab-notes --key readme.txt"),
    "azure": ("group list", "network vnet subnet list --vnet-name v"),
    "gcloud": ("projects list", "compute instances describe web --zone z", "compute networks subnets list"),
    "docker": ("ps", "images", "inspect web", "inspect -f '{{.State.Running}} {{ json .NetworkSettings.Ports }}' web", "volume inspect --format={{.Mountpoint}} data", "network ls", "network inspect web", "volume ls", "volume inspect data", "compose ls", "port web 80", "top web"),
    "git": ("log --oneline -n 5", "show HEAD --stat", "branch -a", "branch --list", "tag -l", "status -s", "status --short", "remote -v", "diff --stat", "ls-files", "rev-parse --abbrev-ref HEAD", "cat-file -t HEAD"),
    "helm": ("list", "list -n web", "status demo -n web", "list --date", "status demo", "history demo"),
    "tofu": ("version", "output", "state list", "state show web", "state show aws_instance.web[0]", "state show aws_instance.my-web"),
    "storage": ("lsblk", "blkid", "df -h", "findmnt", "mdadm --detail /dev/md0", "zpool list", "zpool status", "zpool get health", "zfs list", "zfs get all", "exportfs -v", "showmount -e localhost", "iscsiadm -m session", "lvs", "vgs", "pvs", "swapon --show"),
}
HARMFUL = {
    "fortios": ("reload", "get system status; reboot", "get system status && id", "get system status `id`", "get system status $(id)"),
    "panos": ("configure", "show system info && id"),
    "opnsense": ("reboot", "ifconfig; id", "uname -a | id", "uname -a; reboot", "uname -a -x"),
    "checkpoint": ("reboot", "show version all | id"),
    "cisco-ios": ("reload", "configure terminal", "show vlan brief && id"),
    "cisco-nxos": ("reload", "show vlan; write"),
    "junos": ("configure", "request system reboot"),
    "arista-eos": ("reload", "configure"),
    "mikrotik": ("/system reboot", "/user add", "/ip address set", "/export fi=x", "/ip address PRINT file=x", "/ip address print [/sys reb]", "/ip address print where a=[/sys reb]"),
    "vyos": ("configure", "show interfaces | cat"),
    "srlinux": ("configure", "tools system reboot"),
    "aruba-cx": ("configure", "boot system"),
    "comware": ("reboot", "system-view"),
    "huawei-vrp": ("reboot", "system-view"),
    "dell-os10": ("reload", "configure", "show version | find /var -delete"),
    "network": ("display version; reboot", "reboot", "/bin/rm -rf /etc print", "show version | find /var -delete", "show /etc/shadow", "info --output=x", "show version | grep x", "show -x"),
    "windows": ("Restart-Computer", "Get-CimInstance -ClassName Win32_Product", "Get-Service | Format-Table", "Get-Process; Restart-Computer", "Get-WindowsUpdateLog -LogPath C:/x", "Get-Content C:/x", "Test-ComputerSecureChannel -Repair", "Get-Certificate -Template X", "Get-WindowsFeature -Log C:/x", "Get-Service \u2013Repair", "Get-GPOReport -All -Path C:/x"),
    "postgresql": ("drop table t", "select subconninfo from pg_subscription", "select umoptions from pg_user_mapping", "select umoptions from pg_catalog.pg_user_mapping", "select srvoptions from \"pg_foreign_server\"", "show primary_conninfo", "select setting from pg_settings where name = 'primary_conninfo'", "select passwd from pg_shadow", "insert into t values (1)", "delete from t", "update t set a=1", "select 1; drop table t", "select pg_notify('a', 'b')", "select pg_wal_replay_pause()", "select pg_stat_statements_reset()", "select pg_catalog.pg_notify('a', 'b')", "select \"pg_notify\"('a', 'b')", "select pg_notify ('a', 'b')",
                   "with a as (select 1), pg_notify(x) as (select 2) select pg_notify('a', 'b')", "select mine()"),
    "mysql": ("drop table t", "select Password from mysql.servers", "select user, host from mysql.db", "select * from `mysql` . servers", "show grants", "show  GRANTS for root@localhost", "show full processlist", "show create user root", "show binary logs", "select * from mysql.user", "select * from `mysql`.`user`", "select next value for s", "delete from t", "insert into t values (1)", "update t set a=1"),
    "mssql": ("drop table t", "shutdown", "select 1 disable trigger all on all server", "select 1 checkpoint"),
    "oracle": ("drop table t", "select 1 from dual; drop table t"),
    "mongodb": ("drop", 'find c {"$where":1}', 'find c {"$function":1}', "find system.users", 'count System.users {"user":"a"}'),
    "redis": ("SET a 1", "FLUSHALL", "DEL a", "CONFIG SET a b", "CONFIG GET save requirepass", "CONFIG GET save *", "CONFIG GET *"),
    "frr": ("configure terminal", "show ip route; reboot"),
    "kubernetes": ("delete pods", "describe secret web", "describe secret/web -n a", "describe secrets", "apply -f x", "get pods -f x.yaml", "get pods -o go-template-file=/root/.ssh/id_rsa", "get pods --output=jsonpath-file=/x", "get secrets -A -o yaml", "get pod,secret -o json", "get secret/x -o jsonpath={.data}"),
    "aws": ("ec2 terminate-instances", "s3 rb", "ec2 describe-instances --filters fileb:///etc/passwd",
            "s3api get-object --bucket demo --key note output.txt", "s3api put-object-acl --bucket demo --key note",
            "s3api get-object-acl --bucket demo --key note output.txt", "s3api get-object-acl --bucket demo --key file:///etc/passwd",
            "s3api get-bucket-acl --bucket demo --key note"),
    "azure": ("vm delete", "group delete", "vm delete list", "keyvault secret show --name x"),
    "gcloud": ("compute instances delete", "projects delete", "compute instances delete list prod --zone z", "compute instances stop list prod", "projects delete describe", "scheduler jobs run list"),
    "docker": ("run -it web sh", "exec web id", "ps -H tcp://127.0.0.1:1", "ps --context other", "compose -f /tmp/x.yml ls", "cp web:/etc/passwd .", "inspect -f {{.Config.Env}} web", "inspect --format={{json .}} web", "inspect -f '{{range .Config.Env}}{{.}}{{end}}' web", "inspect -f '{{.Name}} {{json .Config}}' web", "volume inspect -f {{.Options}} data", "-s inspect web", "inspect --format=json web", "inspect -f json web", "inspect web --format=", "inspect web -f ''", "inspect --format= web", "inspect -f=json web", "inspect -f {{{{.Name}} web"),
    "git": ("-c core.pager=sh log", "log --output=/tmp/out", "diff --ext-diff", "show --textconv HEAD", "alias", "status --git-dir=/tmp/x", "-p log -p", "branch feature", "tag v1.0", "tag -n release", "log -n x", "diff /etc/passwd"),
    "helm": ("install demo chart", "list --kubeconfig /tmp/k", "list --kube-context other", "uninstall demo", "get values demo"),
    "tofu": ("-no-color output token", "output a[0]", "output -json", "output -raw token", "output token -raw", "output -json=true", "output --json", "output -raw=true token", "state show -json web", "apply", "destroy", "console", "-chdir=/tmp state list", "state pull"),
    "storage": ("swapon /dev/sda", "zfs destroy tank", "zpool create tank /dev/sda", "mdadm --create /dev/md0", "exportfs -u", "iscsiadm -m node --op delete", "zfs set mountpoint=/ tank"),
}


class Orders(unittest.TestCase):
    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_a_sensitive_output_is_not_asked_for(self):
        import subprocess, tempfile, os
        with tempfile.TemporaryDirectory() as box:
            fake = Path(box)/"tofu"
            fake.write_text('#!/bin/sh\n[ "$2" = -no-color ] && { echo "token = <sensitive>"; echo \'port = "80"\'; exit; }\necho "$2" >> "$0.asked"\necho "value of $2"\n')
            fake.chmod(0o755)
            ask = lambda text:subprocess.run(["bash","-c",platforms.shell("tofu",text)],env=dict(os.environ,PATH=box+":"+os.environ["PATH"]),capture_output=True,text=True).stdout
            self.assertEqual(ask("output port"),"value of port\n")
            self.assertEqual(ask("output token"),"")
            self.assertEqual(ask("output other"),"")
            self.assertEqual(Path(box,"tofu.asked").read_text().split(),["port"])
            # If the list fails, nobody knows whether it is sensitive: it is not asked.
            fake.write_text('#!/bin/sh\n[ "$2" = -no-color ] && { echo "port = 1"; exit 1; }\necho "value of $2"\n')
            self.assertEqual(ask("output port"),"")

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_a_look_at_git_runs_nothing_of_the_repo(self):
        import subprocess, tempfile, os
        with tempfile.TemporaryDirectory() as box:
            env = dict({k:v for k,v in os.environ.items() if not k.startswith("GIT_")},GIT_CONFIG_GLOBAL="/dev/null",GIT_CONFIG_SYSTEM="/dev/null",HOME=box)
            run = lambda *a:subprocess.run(["git","-c","user.name=t","-c","user.email=t@localhost",*a],cwd=box,env=env,check=True,capture_output=True)
            run("init","-q"); (Path(box)/"a").write_text("1"); run("add","a"); run("commit","-qm","one")
            bad = Path(box)/".git"/"hooks"/"post-index-change"
            bad.parent.mkdir(exist_ok=True)
            bad.write_text(f"#!/bin/sh\ntouch {box}/ran\n"); bad.chmod(0o755)
            run("config","core.fsmonitor",str(bad)); run("config","gpg.program",str(bad)); run("config","core.pager",str(bad))
            for text in ("status -s","log --format=%G?","diff","show"):
                os.utime(Path(box)/"a",(1,1))
                r = subprocess.run(["bash","-c",platforms.shell("git",text)],cwd=box,env=env,capture_output=True,text=True)
                self.assertEqual(r.returncode,0,r.stderr)
                self.assertFalse((Path(box)/"ran").exists(),text)

    def test_the_machine_compares_numbers_like_the_server(self):
        import subprocess, sys
        sys.path.insert(0,str(ROOT/"core"))
        import labs
        for seen,want,good in (("12.00","12",True),("9007199254740993","9007199254740992",False),("9007199254740993","9007199254740993",True),("3.5","3.50",True),("x","y",False)):
            code = labs._gear_probe({"type":"query","on":"postgresql","sql":"select 1","value":want,"id":"q"})
            code = code if isinstance(code,str) else "\n".join(code)
            said = subprocess.run(["bash","-c",f"ask_postgresql() {{ echo {seen}; }}\n{code}\necho rc=$rc"],capture_output=True,text=True).stdout
            self.assertIn("rc=0" if good else "rc=1",said,(seen,want))

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_what_docker_describes_comes_without_its_variables(self):
        import subprocess, tempfile, os
        with tempfile.TemporaryDirectory() as box:
            fake = Path(box)/"docker"
            # It knows one volume, and writes what it was asked with.
            fake.write_text('#!/bin/sh\nfor n; do :; done\n[ "$1 $n" = "volume data" ] || exit 1\nprintf \'%s\\n\' \'{"asked":"\'"$1 $3"\'","Name":"data"}\'\n')
            fake.chmod(0o755)
            ask = lambda text:subprocess.run(["bash","-c",platforms.shell("docker",text)],env=dict(os.environ,PATH=box+":"+os.environ["PATH"]),capture_output=True,text=True)
            for order in ("inspect data","inspect --type volume data","inspect --type=volume data","volume inspect data"):
                self.assertEqual(ask(order).stdout,'{"asked": "volume -f","Name": "data"}\n',order)
            for order in ("inspect none","network inspect data","inspect --type image data","inspect data none"):
                self.assertNotEqual(ask(order).returncode,0,order)
        for text in platforms._DESCRIBES.values():
            self.assertNotRegex(text,r"Env|Options|DriverOpts|Labels|Cmd|Entrypoint|json \.(?:Config|HostConfig|IPAM|NetworkSettings|State)\}")
            self.assertNotIn("{{{",text)
        for order in ("inspect --type plugin a","inspect --type","inspect -f '{{json .NetworkSettings.Networks}}' web"):
            with self.subTest(order),self.assertRaises(ValueError):
                platforms.command("docker",order)

    def test_lists_show_only_known_columns(self):
        for platform,text in (("docker","ps --format json"),("docker","ps --format '{{json .}}'"),("docker","ps --no-trunc"),("docker","ps --format '{{.Command}}'"),("docker","volume ls --format={{.Labels}}"),
                              ("helm","status demo -o json"),("helm","status demo -ojson"),("helm","status demo --output=yaml")):
            with self.subTest(text),self.assertRaises(ValueError):
                platforms.command(platform,text)
        for text in ("ps --format 'table {{.Names}} {{.Status}}'","images --format '{{.Repository}}:{{.Tag}}'","ps -a -q"):
            self.assertEqual(platforms.command("docker",text),text)
        self.assertNotIn("Command",platforms.shell("docker","ps -a"))
        self.assertIn("-eo pid,user,comm",platforms.shell("docker","top web"))
        self.assertIn("NOTES",platforms.shell("helm","status demo"))

    def test_what_others_are_doing_is_not_asked(self):
        for platform,text in (("mysql","select info from information_schema.processlist"),("mysql","select * from information_schema . innodb_trx"),("postgresql","select query from pg_stat_activity"),("postgresql","select * from information_schema.user_mapping_options"),
                              ("mssql","select password_hash from sys.sql_logins"),("oracle","select sql_text from v$sql"),("oracle","select sql_text from v$sqlarea"),("mysql","select sql_text from performance_schema.events_statements_current"),("mysql","select * from `sys`.`session`"),("aws","eks get-token --cluster-name a")):
            with self.subTest(text),self.assertRaises(ValueError):
                platforms.command(platform,text)
        for platform,text in (("mysql","select count(*) from information_schema.tables where table_schema = 'study_lab'"),("postgresql","select column_name from information_schema.columns"),("postgresql","select count(*) from pg_stat_user_tables")):
            self.assertEqual(platforms.command(platform,text),text)
        with self.assertRaises(ValueError):
            platforms.shell("mysql","select 1","information_schema")

    def test_what_a_server_says_about_itself_is_on_a_list(self):
        no = {"postgresql":("select setting from pg_settings where name like 'primary_conn%'","select * from pg_settings","select setting from \"pg_settings\"","select setting from pg_settings where name = 'archive_command'",
                            "select setting from pg_settings where name = 'work_mem' or true","select setting from pg_settings where name in ('work_mem', 'restore_command')","select current_setting('primary_'||'conninfo')","select current_setting('restore_command')","select \"current_setting\"(lower('X'))","select current_setting('work_mem'), current_setting(a) from t","select 'current_setting(''work_mem'')', current_setting(a) from t",
                            "show all","show archive_command","select * from pg_stat_wal_receiver","select * from pg_stats"),
              "mysql":("show variables","show global variables like '%'","show variables like 'report%'","show variables like 'r_port_password'","show variables where variable_name = 'report_password'","select @@global.report_password","select @@`report_password`"),
              "mssql":("select * from sys.credentials","select * from [sys].[linked_logins]","select * from sys . sysprocesses","select * from sysprocesses","select * from sys.sql_modules","select * from msdb.dbo.backupset","select * from \"sys\".\"dm_exec_requests\""),
              "oracle":("select * from v$session","select * from gv$parameter","select * from dba_source","select * from all_source","select * from dba_db_links","select * from unified_audit_trail","select * from sys.user$","select * from \"DBA_SOURCE\"")}
        yes = {"postgresql":("select setting from pg_settings where name = 'work_mem'","select name, setting from pg_catalog.pg_settings where name in ('work_mem', 'port') order by name","show work_mem","select current_setting('work_mem')","select current_setting('work_mem', true)","select * from pg_stat_replication","select count(*) from pg_tables"),
               "mysql":("show variables like 'max_connections'","show global variables like 'innodb%'","select @@version","show global status like 'Threads%'"),
               "mssql":("select name from sys.databases","select count(*) from sys.tables t join sys.schemas s on s.schema_id = t.schema_id"),
               "oracle":("select user_id from clientes","select status from v$instance","select username from dba_users","select table_name from user_tables")}
        for platform,texts in no.items():
            for text in texts:
                with self.subTest(text),self.assertRaises(ValueError):
                    platforms.command(platform,text)
        for pattern,taken in (("%",True),("report%",True),("r_port\\_password",False),("r_port_password",True),("%pass%",True),("max%",False),("%port",False),("REPORT_PASSWORD",True)):
            self.assertEqual(platforms._like(pattern,"report_password"),taken,pattern)
        import time
        start = time.monotonic()
        for text in ("show variables like '"+"%a"*200+"'","show variables like '"+"%"*400+"x'","select"+" "*400+"x from  pg_settings"):
            try:
                platforms.command("postgresql" if "pg_" in text else "mysql",text)
            except ValueError:
                pass
        self.assertLess(time.monotonic()-start,1)
        for platform,texts in yes.items():
            for text in texts:
                with self.subTest(text):
                    self.assertEqual(platforms.command(platform,text),text)

    def test_an_address_is_not_the_beginning_of_another(self):
        for said,want in (("route 10.0.0.1 up","0"),("route 10.0.0.1. up","0"),("route 10.0.0.1.5 up","1"),("route 10.0.0.10 up","1"),("route 10.0.0.1/24 up","0")):
            self.assertEqual(platforms.judge({"line":["10.0.0.1","up"]},said)[0],want,said)
        self.assertEqual(platforms.judge({"line":["nginx","running"]},"nginx.service running")[0],"0")

    def test_a_bare_inspect_and_a_bare_table_do_not_reach_secrets(self):
        for order in ("inspect web","inspect --type container web","container inspect web","network inspect a","volume inspect a"):
            try:
                text = platforms.shell("docker",platforms.command("docker",order))
            except ValueError:
                continue  # not accepted at all
            self.assertIn("inspect -f",text,order)
            for word in (".Env","Config.Cmd","Labels","Options","{{json .}}"):
                self.assertNotIn(word,text,order)
        for base in ("mysql","MySQL","sys","performance_schema"):
            with self.assertRaises(ValueError):
                platforms.shell("mysql",platforms.command("mysql","select * from user"),base)

    def test_a_number_made_out_of_letters_is_not_told(self):
        for sql,told in (("select count(*) from t",True),("select a from study_lab.t where b in (1, 2)",True),("select round(avg(a), 2) from study_lab.t",True),("select count(*) from t where c = 'x;(\"' and (a > 1)",True),
                         ("select a from t",False),("select \"ascii\"(\"substr\"(a,1,1)) from study_lab.t",False),("select count(*) from generate_series(1, ascii(a))",False),("select count(*) from t, \"ascii\"(a)",False),
                         ("select count(*) from t union select ascii(a) from t",False),("select a from study_lab.f(1)",False),("select p.pin from study_lab.e e join privada.u p on 1=1",False),("select p.pin from study_lab.e e, privada.u p",False),("select sum(p.pin) from study_lab.e natural join privada.p",False),("select count(*) from a join b on a.x = b.x",True),("select ascii(substring(a, 1, 1)) from t",False),("select length(a) from t",False)):
            self.assertEqual(platforms.shown(sql),told,sql)
            self.assertEqual(platforms.compare({"value":"7","sql":sql},[["65"]])[1],"65" if told else "other-value")

    def test_windows_only_looks_at_the_practice_network(self):
        for text in ("Test-Path //198.51.100.7/share","Test-Path \\\\198.51.100.7\\share"):
            with self.subTest(text),self.assertRaises(ValueError):
                platforms.command("windows",text)
        for text in ("Test-NetConnection 8.8.8.8","Test-NetConnection -ComputerName www.microsoft.com -Port 443","Test-Connection 134744072","Get-ADUser -Identity ana -Server:dc.contoso.com","Test-NetConnection -ComputerName 8.8.8.8"):
            with self.subTest(text),self.assertRaises(ValueError):
                platforms.command("windows",text)
        for text in ("Test-NetConnection -ComputerName dc1.academia.lab -Port 389","Test-Connection -ComputerName 192.0.2.7 -Count 2","Test-NetConnection srv1 -Port 445"):
            self.assertEqual(platforms.command("windows",text),text)

    @unittest.skipUnless(sys.platform=="linux","runs the orders of a practice machine, which is Linux")
    def test_a_remote_is_shown_without_its_password(self):
        import os, subprocess, tempfile
        env = {k:v for k,v in os.environ.items() if not k.startswith("GIT_")}
        with tempfile.TemporaryDirectory() as box:
            subprocess.run(["git","init","-q",box],check=True,env=env)
            subprocess.run(["git","-C",box,"remote","add","origin","https://ana:p@ss@example.com/a.git"],check=True,env=env)
            done = subprocess.run(["bash","-c",platforms.shell("git","remote -v")],cwd=box,env=env,capture_output=True,text=True)
            self.assertEqual((done.returncode,done.stdout.splitlines()[0]),(0,"origin\thttps://example.com/a.git (fetch)"))
            self.assertNotEqual(subprocess.run(["bash","-c",platforms.shell("git","remote -v",directory="none")],cwd=box,env=env,capture_output=True).returncode,0)
            # A link does not take it to a repository out of the exercises.
            with tempfile.TemporaryDirectory() as home:
                os.symlink(box,Path(home)/"away"); subprocess.run(["git","clone","-q",box,str(Path(home)/"own")],check=True,env=env,capture_output=True)
                seen = {where:subprocess.run(["bash","-c",platforms.shell("git","status --short --branch",directory=where)],cwd=home,env=env,capture_output=True,text=True) for where in ("own","away")}
                self.assertEqual((seen["own"].returncode,seen["away"].returncode==0,seen["away"].stdout),(0,False,""))

    def test_windows_gets_an_account_without_rights(self):
        text = platforms.PLATFORMS["windows"]["enrol"]
        self.assertNotRegex(text,"S-1-5-32-544|administrators|(?i:Administrator)")
        self.assertIn("S-1-5-32-545",text)

    def test_the_accounts_of_a_database_are_out_of_reach(self):
        for platform,name in (("mysql","mysql"),("mysql","MySQL"),("mysql","sys"),("mongodb","admin")):
            with self.subTest(platform=platform,name=name),self.assertRaises(ValueError):
                platforms.shell(platform,"select 1" if platform=="mysql" else "version",name)
        self.assertIn("study_lab",platforms.shell("mysql","select 1","study_lab"))

    def test_git_tells_capitals_apart_and_equipment_does_not(self):
        look = dict(type="look",command="tag",text="v1")
        self.assertEqual(platforms.judge(dict(look,on="git"),"V1\n")[0],"1")
        self.assertEqual(platforms.judge(dict(look,on="git"),"v1\n")[0],"0")
        self.assertEqual(platforms.judge(dict(look,on="cisco-ios",text="up"),"GigabitEthernet0/1 is UP\n")[0],"0")
        self.assertEqual(platforms.judge(dict(type="look",on="git",line=["Taller"]),"* taller\n")[0],"1")

    def test_a_learner_never_reads_an_internal_code(self):
        page = (ROOT/"core/web/portable/modules.js").read_text(encoding="utf-8")
        table = page[page.index("const SEEN = {"):page.index("const saw = ")]
        source = (ROOT/"core/labs.py").read_text(encoding="utf-8")+(ROOT/"core/platforms.py").read_text(encoding="utf-8")
        codes = set(re.findall(r"seen=([a-z]+(?:-[a-z]+)*)\b(?!-\$)",source))|set(re.findall(r'"[013]","([a-z]+(?:-[a-z]+)*)"',source))
        self.assertIn("not-there",codes)
        for code in codes-{"seen","curl","fail","pass","unverified"}:
            if not re.fullmatch(r"no-[a-z]+",code):
                self.assertRegex(table,rf'(?<![\w-])"?{code}"?: \(\) =>')

    def test_every_platform_accepts_a_look_and_refuses_a_change(self):
        self.assertEqual(set(SAFE), set(platforms.PLATFORMS))
        self.assertEqual(set(HARMFUL), set(platforms.PLATFORMS))
        for platform, goods in SAFE.items():
            for text in goods:
                with self.subTest(platform=platform, text=text):
                    self.assertTrue(platforms.command(platform, text))
        for platform, bads in HARMFUL.items():
            for text in bads:
                with self.subTest(platform=platform, text=text):
                    with self.assertRaises(ValueError):
                        platforms.command(platform, text)

    def test_version_probes_pass_the_read_only_filter(self):
        for name, spec in platforms.PLATFORMS.items():
            if spec["reach"] != "tool":
                with self.subTest(platform=name):
                    self.assertEqual(platforms.command(name, spec["version"]), spec["version"])

    def test_fortios_read_profile_enables_only_read_cli_commands(self):
        recipe = platforms.PLATFORMS["fortios"]["enrol"]
        self.assertIn("set cli-get enable", recipe)
        self.assertIn("set cli-show enable", recipe)
        self.assertNotIn("cli-exec enable", recipe)
        self.assertNotIn("cli-config enable", recipe)

    def test_junos_ping_does_not_grant_general_network_access(self):
        recipe = platforms.PLATFORMS["junos"]["enrol"]
        self.assertIn('allow-commands "^ping [0-9.]+ count [1-5]$"', recipe)
        self.assertNotIn("network", recipe)
        with self.assertRaises(ValueError):
            platforms.command("junos", "ping 192.0.2.1 count 50")

    def test_cli_errors_do_not_prove_absence(self):
        for error in ("% Invalid input detected at '^' marker.", "% Ambiguous command",
                      "Command fail. Return code -61", "Invalid syntax.", "syntax error.",
                      "Parsing error: Unknown token", "bad command name nosuch (line 1 column 5)",
                      "not enough permissions (9)", "pfctl: /dev/pf: Permission denied",
                      "cat: /etc/version: No such file or directory",
                      "cat: /usr/local/opnsense/version/core: No such file or directory",
                      "Incomplete command (at token 4: 'drops')",
                      "Get-Service : Cannot find service\n    + CategoryInfo : ObjectNotFound",
                      "    + FullyQualifiedErrorId : NoServiceFoundForGivenName"):
            self.assertEqual(platforms.judge({"absent": "running"}, error), ("3", "rejected"))

    def test_numbers_are_compared_as_numbers(self):
        self.assertTrue(platforms.same("12.00", "12"))
        self.assertFalse(platforms.same("9007199254740993", "9007199254740992"))
        self.assertFalse(platforms.same("nan", "NaN"))
        with self.assertRaises(ValueError):
            platforms.shell("postgresql", "select 1", "host=198.51.100.1")

    def test_the_verdict_does_not_repeat_the_equipment(self):
        code, seen = platforms.judge({"line": ["Full"]}, "SECRET neighbor Full")
        self.assertEqual((code, seen), ("0", ""))
        code, seen = platforms.judge({"text": "Full"}, "nothing useful")
        self.assertEqual((code, seen), ("1", "not-there"))
        self.assertNotIn("SECRET", seen)
        self.assertEqual(platforms.judge({"line": ["Full"]}, None), ("3", "no-answer"))
        self.assertEqual(platforms.compare({"value": ""}, []), ("1", "nothing"))
        self.assertEqual(platforms.compare({"value": ""}, [[""]])[0], "0")
        code, seen = platforms.compare({"value": "1"}, [["x"*80]])
        self.assertEqual(code, "1")
        self.assertLessEqual(len(seen), 60)
        self.assertNotIn("x"*61, seen)

    def test_a_table_keeps_only_study_lab(self):
        orders = platforms.table("mysql", "rutas", [["destino", "text"], ["via", "text"], ["activa", "bool"], ["metros", "number"], ["alta", "date"], ["saltos", "int"]],
                                 [["10.8.0.0/16", "10.1.1.1", True, 16.0, "2026-12-25", 3]])
        self.assertIn("varchar(255)", orders[3])
        self.assertIn("decimal(12,2)", orders[3])
        pg = platforms.table("postgresql", "rutas", [["destino", "text"], ["metros", "number"]], [["a", 1]])
        self.assertIn("numeric(12,2)", pg[2])
        self.assertNotIn("cascade", " ".join(pg))
        # The one there was only goes when the new one is whole.
        self.assertEqual(["select if(" if o == platforms.pointed("rutas") else o.split(" (")[0].split(" values")[0] for o in orders],
                         ["select if(", "create database if not exists study_lab", "drop table if exists study_lab.study_new_rutas", "create table study_lab.study_new_rutas", "insert into study_lab.study_new_rutas",
                          "drop table if exists study_lab.study_old_rutas", "create table if not exists study_lab.rutas like study_lab.study_new_rutas",
                          "rename table study_lab.rutas to study_lab.study_old_rutas, study_lab.study_new_rutas to study_lab.rutas", "drop table if exists study_lab.study_old_rutas"])
        self.assertTrue(all("study_lab" in order for order in orders))
        for bad in (
            ("postgresql", "Rutas", [["a", "text"]], []),
            ("mysql", "study_new_rutas", [["a", "text"]], []),
            ("postgresql", "rutas", [["a", "blob"]], []),
            ("postgresql", "rutas", [["a", "text"]], [["x;y"]]),
            ("postgresql", "rutas", [["a", "text"]], [["a\\b"]]),
            ("postgresql", "rutas", [["a", "int"]], [[True]]),
            ("postgresql", "rutas", [["a", "bool"]], [[1]]),
            ("postgresql", "rutas", [["a", "date"]], [["2026-13-40"]]),
            ("postgresql", "rutas", [["a", "text"]], [[None]]),
            ("redis", "rutas", [["a", "text"]], []),
            ("postgresql", "rutas", [], []),
            ("postgresql", "rutas", [["a", "text"], ["a", "int"]], []),
        ):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                platforms.table(*bad)

    def test_quotes_do_not_hide_an_order(self):
        for platform, text in (("mysql", "select \"'\", 1 into outfile \"/x\", \"'\""), ("mysql", "select `'`, 1 into outfile '/x', '`'"), ("mssql", "select ['], 1 into t, [']"),
                               ("postgresql", "select \"'\", pg_read_file('x'), \"'\""), ("postgresql", "select \"pg_read_file\"('/etc/passwd')"),
                               ("postgresql", "select $a$'$a$, pg_read_file('/etc/passwd'), $b$'$b$"),
                               ("postgresql", "select $€$'$€$, pg_read_file($€$/etc/passwd$€$), $€$'$€$"), ("mssql", "select 1 as [x]]'] drop table t select 1 as [y]]']"), ("oracle", "select 1q'[']', 2 from dual"), ("postgresql", "select U&\"!0070g_read_file\" UESCAPE '!' ('/etc/passwd')"), ("oracle", "select q'[a]' from dual"),
                               ("postgresql", "select rolpassword from pg_authid"), ("mssql", "select 1 use master"), ("postgresql", "select database_to_xml(true,true,'')")):
            with self.subTest(text=text), self.assertRaises(ValueError):
                platforms.command(platform, text)
        for platform, text in (("postgresql", "select 'it''s', \"Name\" from t"), ("mysql", "select `name` from t where a=\"x\""), ("mssql", "select [name] from sys.tables"),
                               ("postgresql", "select array['a','b']"), ("postgresql", "select count(*) from t where action = 'drop'")):
            self.assertEqual(platforms.command(platform, text), text)

    def test_the_shell_quotes_the_order(self):
        text = platforms.shell("frr", "show ip route")
        self.assertIn("ask_frr", text)
        self.assertIn("show ip route", text)
        self.assertNotIn(";", text)
        listed = platforms.catalogue()
        self.assertEqual({x["id"] for x in listed["platforms"]}, set(platforms.PLATFORMS))
        self.assertEqual(tuple(listed["groups"]), platforms.GROUPS)

    def test_a_repo_config_cannot_run_and_docker_stays_local(self):
        text = platforms.shell("git", "log --oneline")
        for flag in ("--no-optional-locks", "-c core.hooksPath=/dev/null", "-c gpg.program=false", "-c core.fsmonitor=", "-c core.pager=cat", "-c diff.external=", "--no-ext-diff", "--no-textconv"):
            self.assertIn(flag, text)
        self.assertLess(text.index("-c core.pager=cat"), text.index("log"))
        folded = platforms.shell("git", "status -s", directory="repo")
        self.assertIn("cd -- repo", folded)
        self.assertNotIn("--no-ext-diff", folded)
        for bad in ("/tmp", "../x", "repo/../../etc"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                platforms.shell("git", "status -s", directory=bad)
        docker = platforms.shell("docker", "ps")
        self.assertTrue(docker.startswith("timeout 20 docker ps --format "))
        self.assertIn("timeout 20 helm", platforms.shell("helm", "list"))
        self.assertIn("cd -- lab", platforms.shell("tofu", "state list", directory="lab"))

    def test_a_redis_database_is_a_number(self):
        self.assertIn(" 3", platforms.shell("redis", "DBSIZE", "3"))
        for name in ("study", "-1", "1;id"):
            with self.assertRaises(ValueError):
                platforms.shell("redis", "DBSIZE", name)

    def test_the_page_knows_which_accounts_can_do_more(self):
        full = {x["id"] for x in platforms.catalogue()["platforms"] if x["full"]}
        self.assertEqual(full, {"cisco-ios", "vyos"})


if __name__ == "__main__":
    unittest.main()
