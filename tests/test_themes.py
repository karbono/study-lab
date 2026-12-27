"""What is understood from what people write, and that nothing gets through that does not speak of it. Nothing leaves this machine."""
import json
from pathlib import Path
import sys
import unittest
from unittest.mock import patch

BASE = Path(__file__).parents[1]
for part in ("core","core/ai","core/importer"):
    sys.path.insert(0,str(BASE/part))

import community
import discover
import gather
import official
import themed
import themes

PHRASES = json.loads((Path(__file__).parent/"phrases.json").read_text("utf-8"))


def ids(text):
    return [[a.theme.id if a.theme else a.word for a in u] for u in themes.read(text).units]


class Understood(unittest.TestCase):
    def test_each_subject_apart(self):
        for text,want in {
            "devops linux ci cd platform engineer": [["devops"],["linux"],["cicd"],["platform"]],
            "CI/CD": [["cicd"]], "ci-cd": [["cicd"]], "permisos en linux": [["permissions","linux"]],
            "monitorizar kubernetes con prometheus": [["monitoring","kubernetes","prometheus"]],
            "dame un curso de devops para principiantes con prácticas en 10 horas": [["devops"]],
            "kubernetes, helm y kustomize": [["kubernetes"],["helm"],["kustomize"]], "aprender c desde cero": [["clang"]], "estadística con r": [["estadística","rlang"]],
            "docker+kubernetes": [["docker"],["kubernetes"]], "python3": [["python"]], "Java Script": [["javascript"]], "curso de Python en francés": [["python"]],
            "automatización con ansible sin agentes ni python": [["automation","ansible"]], "running docker in production": [["running","docker","production"]],
        }.items():
            with self.subTest(text):
                self.assertEqual(ids(text),want)

    def test_mistakes_are_corrected_and_told(self):
        for typed,right in {"kuberentes":"kubernetes","dokcer":"docker","ngnix":"nginx","linxu":"linux","exel":"excel","ansibel":"ansible"}.items():
            with self.subTest(typed):
                self.assertEqual(themes.read(typed).fixed,{typed:right})
        # Words that only look like a name.
        for text in ("coffee roasting","fontanería doméstica","How to go to Paris","gastronomía molecular"):
            with self.subTest(text):
                self.assertEqual(themes.read(text).fixed,{})

    def test_two_courses_are_not_one(self):
        for text,sides in {"dame un curso de devops con carpintería":["DevOps","Carpintería"],"sql, ganchillo":["SQL","Ganchillo"],"helm y bordado mexicano":["Helm","Bordado mexicano"]}.items():
            with self.subTest(text):
                said = gather.understand(text)[1]
                self.assertEqual((said["verdict"],said["sides"]),("apart",sides))
        self.assertEqual(themes.read("devops para carpinteros").verdict,"doubt")
        for text in ("python para biología","inglés para informáticos","historia de la informática","sonido y vídeo","cocina italiana","química de la cocina"):
            with self.subTest(text):
                self.assertEqual(themes.read(text).verdict,"ok")

    def test_a_name_with_two_meanings(self):
        for text,computing in {"Kafka":True,"kafka y la literatura":False,"red de pesca":False,"redes":True,"redes sociales":False,"rust":True,"isla de java":False,"terminal de linux":True}.items():
            with self.subTest(text):
                self.assertEqual(any(a.theme for u in themes.read(text).units for a in u),computing)

    def test_what_is_known_already_is_not_the_subject(self):
        for text,want in {"curso rápido de TypeScript para gente que ya sabe JavaScript":["typescript"],"aprender sql sin conocimientos previos de programación":["sql"],"ya sé docker, quiero kubernetes":["kubernetes"],"rust for people who already know C++":["rust"]}.items():
            with self.subTest(text):
                self.assertEqual([a.theme.id for u in themes.read(text).units for a in u if a.theme],want)

    def test_what_is_known_or_left_out_is_not_the_subject(self):
        for text,want in {"ya sé Linux y quiero aprender Kubernetes":"Kubernetes","I already know Python and I want to learn Rust":"Rust","SQL para gente que ya sabe Excel":"SQL",
                          "SQL para gente que usa Linux y Windows":"SQL","SQL para principiantes y Python":"SQL, Python","docker+kubernetes sin helm":"Docker, Kubernetes",
                          "docker swarm - alta disponibilidad":"Docker, Alta disponibilidad","docker compose / podman":"Docker, Podman","python programming":"Python","asp.net":"C# y .NET",
                          "programación en Go":"Go","curs de cuina sense gluten":"Cuina",
                          "ya sé Node.js, quiero Docker":"Docker","Python para gente que ya sabe .NET":"Python","C+++Python":"C++, Python","emacs":"Emacs","number sense":"Number sense"}.items():
            with self.subTest(text):
                request = themes.read(text)
                self.assertEqual((request.verdict,", ".join(themes.said(u,"es") for u in request.units)),("ok",want))
        for text in ("kubectl get pods -n kube-system","docker run -it ubuntu bash","sudo apt install nginx -y"):
            self.assertEqual(themes.read(text).verdict,"nothing",text)

    def test_a_part_goes_with_its_product_unless_it_is_a_list(self):
        for text,want in {"postgresql copias de seguridad":["PostgreSQL + Copias de seguridad"],"docker, copias de seguridad":["Docker","Copias de seguridad"],
                          "opnsense firewall":["OPNsense + Cortafuegos"],"iptables":["Iptables"],"redes cisco":["Cisco"],"redes y cisco":["Redes informáticas","Cisco"],"bases de datos mysql y docker":["MySQL y MariaDB","Docker"],
                          "devops linux ci cd platform engineer":["DevOps","Linux","CI/CD","Ingeniería de plataformas"],"kubernetes testing y helm":["Kubernetes + Pruebas de software","Helm"]}.items():
            with self.subTest(text):
                self.assertEqual([themes.said(u,"es") for u in themes.read(text).units],want)

    def test_a_word_well_written_is_not_corrected(self):
        for text in ("inglés para programadores","francés","fotografía nocturna"):
            self.assertEqual(themes.read(text).fixed,{},text)

    def test_a_page_of_a_book_about_something_else(self):
        for page,book,word,want in (("Guitarra","Aprender español","guitarra",False),("Chapter 13 (Cooking)","Spanish 2","cooking",False),("Unattended Cooking and Teenagers Project Initiative","Fire school","cooking",False),
                                    ("Recetas/Pan casero","Artes culinarias","pan",True),("Arduino motors","Engineering Projects","arduino",True),("Saludos","Aprender español","español",True)):
            with self.subTest(page):
                self.assertEqual(discover._alone(page,book,[word]),want)

    def test_every_subject_shown_has_its_own_results(self):
        """The buttons that filter by subject say exactly what the results carry."""
        found = self.look_for("puppet, copias de seguridad")
        self.assertEqual({x["theme"] for x in found["groups"]["free"]}-set(found["understood"]["themes"]),set())
        self.assertTrue(found["groups"]["free"])

    def look_for(self,text):
        discover._kept.clear()
        with patch.object(discover,"_json",reply),patch.object(discover,"_wikimedia",side_effect=OSError),patch.object(community,"_fetch",return_value=(200,{"items":[]})):
            return gather.seek(text,"es")

    def test_names_of_one_letter_in_a_title(self):
        by = {name:theme for name,theme in themes._EXACT.items()}
        for name,text,want in (("Go","Go programming",True),("Go","Golang basics",True),("Go","Go to the beach",False),("Go","Ready, set, Go",False),
                               ("R","R for statistics",True),("R","Plan R",False),("C","C programming",True),("C","Vitamin C",False)):
            with self.subTest(text):
                self.assertEqual(themes.fits(by[name],text),want)

    def test_no_subject(self):
        for text,verdict in {"quiero un curso":"nothing","":"nothing","12345":"nothing","🙂🙂":"nothing","Xk9#mP2$vL8@qR4!":"nothing","https://kubernetes.io/docs/":"link"}.items():
            with self.subTest(text):
                self.assertEqual(themes.read(text).verdict,verdict)

    def test_what_people_write(self):
        """Phrases written by somebody who did not know the rules. The odd one may fail; a whole kind may not."""
        wrong = {}
        for text,lang,kind,together in PHRASES:
            verdict = themes.read(text[:80]).verdict
            bad = verdict=="ok" if together is False else verdict!="ok" if together else verdict not in ("nothing","link","ok")
            wrong.setdefault(kind,[]).append(text if bad else "")
        for kind,all_ in wrong.items():
            failed = [x for x in all_ if x]
            with self.subTest(kind):
                self.assertLessEqual(len(failed),len(all_)*(.18 if kind=="mix_bad" else .05)+1,failed)


def reply(url,**query):
    """A tiny world with the results that a catalogue really gives, good and bad."""
    if "advancedsearch" in url:
        cc = "http://creativecommons.org/licenses/by/4.0/"
        return dict(response=dict(docs=[] if "movies" in query["q"] else [
            dict(identifier="a",title="Introduction to Puppet for system administrators",licenseurl=cc,language="eng",creator="Ana",description="Automate servers"),
            dict(identifier="b",title="Puppet theatre in the nineteenth century",licenseurl=cc,language="eng",creator="Luis",description="Marionettes and their public"),
            dict(identifier="c",title="Puppet: The Complete Reference",licenseurl=cc,language="eng",creator="McGraw-Hill",description="Servers"),
            dict(identifier="d",title="Linux servers",licenseurl="http://creativecommons.org/publicdomain/mark/1.0/",language="eng",description="Puppet and Linux")]))
    if "api.github.com" in url:
        return dict(items=[dict(full_name="x/learn-puppet",description="A course",topics=["puppet"],license=dict(key="cc-by-4.0"),owner=dict(login="x"),html_url=""),
                           dict(full_name="x/awesome-things",description="Links",topics=["other"],license=dict(key="cc-by-4.0"),owner=dict(login="x"))])
    if "sepiasearch" in url:
        return dict(data=[])
    raise OSError


class Verified(unittest.TestCase):
    def look(self,text,**more):
        discover._kept.clear()
        with patch.object(discover,"_json",reply),patch.object(discover,"_wikimedia",side_effect=OSError),patch.object(community,"_fetch",return_value=(200,{"items":[]})):
            return gather.seek(text,"es",**more)

    def test_only_what_speaks_of_it(self):
        found = self.look("puppet")
        self.assertEqual(sorted(x["title"] for x in found["groups"]["free"]),["Introduction to Puppet for system administrators","Learn puppet"])
        self.assertEqual([x for x in found["groups"]["free"] if "value" in x or "subject" in x],[])

    def test_nothing_is_asked_for_two_courses(self):
        def never(*_,**__):
            raise AssertionError("It went out")
        with patch.object(discover,"_json",never),patch.object(discover,"_wikimedia",never),patch.object(community,"_fetch",never):
            for text in ("devops con carpintería","quiero un curso","https://kubernetes.io/"):
                found = gather.seek(text,"es")
                self.assertNotEqual(found["understood"]["verdict"],"ok")
                self.assertFalse(any(found["groups"].values()))
            self.assertEqual(gather.books("devops con carpintería")["results"],[])

    def test_who_insists_decides_only_on_a_doubt(self):
        self.assertTrue(self.look("puppet para carpinteros",together=True)["about"])
        self.assertFalse(self.look("puppet con carpintería",together=True)["about"])

    def test_an_unknown_word_is_asked(self):
        known = lambda words: {w:"crafts" for w in words}
        self.assertEqual(themes.read("kubernetes y kumihimo",learn=known).verdict,"apart")
        self.assertEqual(themes.read("kubernetes y kumihimo").verdict,"ok")
        self.assertEqual(themes.guess("Arte textil. Bordado. Tejidos"),"crafts")

    def test_official_documentation_of_each(self):
        with patch.object(community,"_fetch",return_value=(200,{"items":[]})):
            found = gather.seek("git, kubernetes","es",["official"])["groups"]
        self.assertEqual([x["title"] for x in found["official"]+found["link"]],["Kubernetes","Pro Git"])
        for theme in themes.THEMES.values():
            self.assertEqual(len(official.of(theme.docs)),len(theme.docs),theme.id)
            self.assertTrue(set(theme.parts)<=set(themes.THEMES),theme.id)
            self.assertTrue(not theme.forum or theme.forum[0] in community.STACK,theme.id)

    def test_tagged_questions(self):
        def forum(url):
            if "/answers/" in url:
                return 200,{"items":[dict(answer_id=9,owner=dict(display_name="Eva"),content_license="CC BY-SA 4.0",body="<p>So</p>",score=5)]}
            self.assertIn("tagged=kubernetes",url)
            return 200,{"items":[dict(question_id=1,accepted_answer_id=9,title="Why?",score=7,creation_date=1700000000),dict(question_id=2,title="Bad",score=-3)]}
        rows,notices = community.tagged([themes.THEMES["kubernetes"]],transport=forum,now=1.8e9)
        self.assertEqual([(x["title"],x["copy"],x["author"]) for x in rows],[("Why?",True,"Eva")])


class ITCovered(unittest.TestCase):
    def test_no_duplicate_names_in_table(self):
        seen = {}
        for theme in themes.THEMES.values():
            for name in theme.names:
                self.assertNotIn(name, seen, f"{name!r} duplicated in {seen.get(name)!r} and {theme.id!r}")
                seen[name] = theme.id

    def test_it_certifications_and_coverage(self):
        expected = {
            # Certificaciones
            "RHCSA": "rhel", "EX200": "rhel", "RHCE": "rhel", "EX294": "rhel", "RHCA": "rhel",
            "LPIC-1": "linux", "LPIC-2": "linux", "LPIC-3": "linux",
            "LFCS": "linux", "LFCE": "linux", "CompTIA Linux+": "linux",
            "CompTIA Network+": "networking", "Network+": "networking",
            "CompTIA Security+": "security", "SY0-701": "security", "CySA+": "security",
            "PenTest+": "security", "CASP+": "security", "CompTIA A+": "hardware",
            "CompTIA Cloud+": "cloud", "CompTIA Server+": "sysadmin", "CompTIA Data+": "data-science",
            "CKA": "kubernetes", "CKAD": "kubernetes", "CKS": "kubernetes",
            "KCNA": "kubernetes", "KCSA": "kubernetes",
            "CCNA": "networking", "CCNP": "cisco", "CCIE": "cisco",
            "JNCIA": "juniper", "MTCNA": "mikrotik", "NSE 4": "fortigate",
            "PCNSA": "palo-alto", "PCNSE": "palo-alto",
            "AWS SAA-C03": "aws", "CLF-C02": "aws", "AWS Solutions Architect": "aws",
            "AZ-104": "azure", "AZ-305": "azure", "AZ-500": "azure", "SC-200": "azure", "DP-203": "azure",
            "GCP ACE": "gcp", "Cloud Digital Leader": "gcp", "Professional Cloud Architect": "gcp",
            "Terraform Associate": "terraform", "Vault Associate": "vault",
            "OSCP": "security", "OSWE": "web-security", "CISSP": "security",
            "CISM": "security", "CISA": "compliance", "CEH": "security",
            "VCP-DCV": "vmware", "ITIL 4 Foundation": "itil", "PSM I": "agile", "ISTQB": "testing",
            # Nuevos temas IT
            "FreeBSD": "bsd", "NixOS": "nixos", "eBPF": "ebpf", "tmux": "tmux",
            "Wireshark": "wireshark", "MikroTik": "mikrotik", "Juniper": "juniper",
            "Palo Alto": "palo-alto", "NetBox": "netbox", "Cloudflare": "cloudflare",
            "LXC": "lxc", "Incus": "lxc", "Kustomize": "kustomize", "Cilium": "cilium",
            "Linkerd": "linkerd", "Chef": "chef", "SaltStack": "saltstack", "Pulumi": "pulumi",
            "Packer": "packer", "Vagrant": "vagrant", "Zabbix": "zabbix",
            "SQLite": "sqlite", "DuckDB": "duckdb", "ClickHouse": "clickhouse",
            "Cassandra": "cassandra", "Neo4j": "neo4j", "InfluxDB": "influxdb",
            "Supabase": "supabase", "Firebase": "firebase",
            "Vue": "vue", "Angular": "angular", "Svelte": "svelte",
            "Dart": "dart", "Scala": "scala", "Perl": "perl", "Lua": "lua",
            "Elixir": "elixir", "Haskell": "haskell", "Clojure": "clojure", "OCaml": "ocaml",
            "Julia": "julia", "Assembly": "assembly", "WebAssembly": "wasm",
            "COBOL": "cobol", "Fortran": "fortran", "Ada": "ada", "Zig": "zig", "Nim": "nim",
            "Caddy": "caddy", "Drupal": "drupal", "VS Code": "vscode", "k6": "k6",
            "Makefile": "make", "CMake": "make", "GNU Make": "make",
            "sistemas embebidos": "embedded", "FreeRTOS": "embedded",
            "Godot": "godot", "ERP": "erp", "SAP": "erp", "Odoo": "erp",
            "LaTeX": "latex", "Typst": "typst", "Markdown": "markdown",
        }
        for name, want in expected.items():
            with self.subTest(name):
                req = themes.read(name)
                real = [a.theme.id for u in req.units for a in u if a.theme and a.theme.id in themes.THEMES]
                self.assertEqual(req.verdict, "ok")
                self.assertEqual(req.fixed, {})
                self.assertIn(want, real)

    def test_it_bugfixes_and_disambiguation(self):
        fixes = {
            "ISO 27001": "compliance", "ISO 27002": "compliance",
            "Visual Studio Code": "vscode", "NestJS": "typescript",
            "Route 53": "aws", "Red Team": "security",
            "informática forense": "security", "sistemas distribuidos": "architecture",
            "Bitbucket Pipelines": "cicd", "python para sysadmins": "python",
            "CompTIA Network+": "networking",
        }
        for text, want in fixes.items():
            with self.subTest(text):
                req = themes.read(text)
                real = [a.theme.id for u in req.units for a in u if a.theme and a.theme.id in themes.THEMES]
                self.assertEqual(req.verdict, "ok")
                self.assertEqual(req.fixed, {})
                self.assertIn(want, real)
        self.assertNotEqual(ids("Emacs"), ids("Vim"))
        self.assertNotEqual(ids("Godot"), ids("Unity"))
        for text in ("cocina para chef", "ginebra de juniper", "playwright theatre",
                     "samba dance", "bootstrap statistics", "historia de los apaches"):
            with self.subTest(text):
                req = themes.read(text)
                self.assertFalse(any(a.theme for u in req.units for a in u), f"{text}: {req.units}")

    def test_it_combinations_stay_together(self):
        combos = [
            "devops linux ci cd", "kubernetes con helm y argocd", "preparar CKA desde cero",
            "python para sysadmins", "redes para el ccna", "linux docker kubernetes terraform",
            "docker compose y traefik", "podman y systemd quadlet en rhel", "ansible y terraform para aws",
            "opentofu con gitlab ci y kubernetes", "prometheus grafana y alertmanager",
            "grafana loki tempo y opentelemetry", "elk elasticsearch logstash kibana",
            "opensearch y fluent bit para logs", "jenkins con docker y git",
            "github actions para python y docker", "gitlab ci cd con kubernetes y helm",
            "gitops con argocd y kustomize", "fluxcd y helm en kubernetes",
            "istio service mesh en kubernetes", "cilium y network policies en kubernetes",
            "openshift y podman para ex280", "preparar RHCSA y RHCE con laboratorios",
            "preparar EX200 y EX294 en rhel", "LPIC-1 y LPIC-2 desde cero",
            "LFCS con bash systemd y permisos", "administrar linux con bash awk sed y grep",
            "ssh hardening y fail2ban en debian", "selinux y firewalld en rhel",
            "nginx como proxy inverso con tls y certbot", "haproxy y keepalived para alta disponibilidad",
            "caddy y docker compose", "proxmox ve con ceph y zfs",
            "proxmox backup server y restic", "vmware vsphere esxi y vcenter para vcp",
            "kvm qemu y libvirt en linux", "truenas zfs nfs y smb",
            "lvm raid y sistemas de archivos en linux", "copias de seguridad con borgbackup y rclone",
            "minio s3 y copias de seguridad", "networking tcp ip subnetting y vlan",
            "ospf bgp y frr en linux", "cisco ios switching vlan y stp",
            "ccna y ccnp enterprise", "preparar CompTIA Network+ desde cero",
            "preparar CompTIA Security+ y CySA+", "opnsense con wireguard vlan y dns",
            "pfsense vpn ipsec y openvpn", "fortigate fortios para nse4",
            "palo alto pan-os y cortafuegos", "mikrotik routeros para mtcna",
            "dns con bind9 unbound y pi-hole", "wireshark tcpdump y analisis de red",
            "tailscale wireguard y vpn mesh", "windows server active directory gpo y powershell",
            "azure az-104 y entra id", "azure devops bicep y aks",
            "preparar AZ-305 y AZ-500", "aws ec2 s3 vpc iam para saa-c03",
            "aws solutions architect con terraform y eks", "aws lambda serverless y dynamodb",
            "gcp associate cloud engineer con gke y cloud run", "google cloud bigquery y terraform",
            "preparar terraform associate con aws y azure", "hashicorp vault y gestion de secretos en kubernetes",
            "keycloak oauth2 oidc y sso", "wazuh siem y suricata para blue team",
            "splunk siem y analisis soc", "hacking etico con kali nmap y metasploit",
            "pentesting web con owasp burp suite y sql injection", "preparar OSCP desde cero con laboratorios",
            "ciberseguridad defensiva hardening e iso 27001", "cissp y cumplimiento normativo nist ens",
            "analisis forense digital dfir e ingenieria inversa con ghidra",
            "sql y postgresql para desarrolladores", "postgresql replicacion indices y copias de seguridad",
            "mysql mariadb y optimizacion sql", "sql server t-sql y administracion dba",
            "oracle database y pl/sql", "mongodb redis y bases de datos nosql",
            "sqlite y duckdb para analisis local", "kafka rabbitmq y arquitecturas orientadas a eventos",
            "python con fastapi sqlalchemy y postgresql", "django docker y celery con redis",
            "javascript typescript y nodejs con express", "react nextjs tailwind y typescript",
            "vue nuxt y typescript", "angular typescript y rxjs",
            "java spring boot hibernate y maven", "csharp dotnet asp.net y sql server",
            "go golang grpc y protobuf", "rust webassembly y programacion de sistemas",
            "php laravel y mysql", "ruby on rails y postgresql",
            "kotlin android y jetpack compose", "swift y swiftui para ios",
            "flutter y dart para apps moviles", "c y c++ con cmake y linux",
            "html css sass y javascript moderno", "apis rest graphql y openapi con postman",
            "testing con pytest selenium y playwright", "pruebas de carga con k6 y jmeter para apis",
            "arquitectura de software microservicios ddd y clean architecture",
            "agile scrum kanban y jira", "itil 4 y gestion de incidentes sre",
            "inteligencia artificial llms rag y langchain con python",
            "ollama vllm y modelos de lenguaje en local", "machine learning pytorch scikit-learn y mlflow",
            "ciencia de datos con python pandas polars y jupyter", "power bi sql y analisis de datos",
            "ingenieria de datos con airflow spark dbt y kafka",
            "snowflake databricks y bigquery para data engineering",
            "home assistant mqtt esphome e iot", "vim neovim tmux y bash",
            "git github y control de versiones", "sre slos error budgets y monitorizacion",
            "platform engineering con backstage kubernetes y argocd", "freebsd zfs y pf",
            "nixos y flakes para reproducibilidad", "ebpf y observabilidad del kernel linux",
            "preparar CKAD y CKS con kubernetes",
            "ansible puppet y chef", "cisco y juniper", "cisco y arista",
            "restic y borg", "power bi y tableau", "bash zsh y fish shell",
            "java y quarkus", "nodejs y express.js", "visual studio code y git",
            "typescript con nestjs y prisma", "aws cloudformation y route 53",
            "postgresql con postgis y timescaledb", "comptia network+ y ccna",
            "comptia security+ cysa+ y pentest+", "iso 27001 nist y ens",
        ]
        self.assertGreaterEqual(len(combos), 100)
        for text in combos:
            with self.subTest(text):
                req = themes.read(text)
                self.assertEqual(req.verdict, "ok")
                self.assertEqual(req.fixed, {})
        for text, want in {
            "devops linux ci cd": [["devops"], ["linux"], ["cicd"]],
            "kubernetes con helm y argocd": [["kubernetes", "helm"], ["gitops"]],
            "preparar CKA desde cero": [["kubernetes"]],
            "python para sysadmins": [["python", "sysadmin"]],
            "redes para el ccna": [["networking"]],
            "emacs y vim": [["emacs"], ["vim"]],
            "godot y unity": [["godot"], ["gamedev"]],
            "palo alto pan-os y cortafuegos": [["palo-alto"], ["firewall"]],
        }.items():
            with self.subTest(text):
                self.assertEqual(ids(text), want)

    def test_official_docs_verified(self):
        verified_copy = ("rabbitmq", "typescript", "react", "swift", "ebpf",
                         "linkerd", "duckdb", "restic", "incus", "svelte")
        link_only = ("apparmor", "gawk", "openssh", "puppet", "pfsense", "vault",
                     "elasticsearch", "ruby", "kotlin", "wordpress", "vim", "emacs",
                     "libreoffice", "wazuh", "wireguard", "home-assistant", "freebsd",
                     "nixos", "tmux", "wireshark", "mikrotik", "netbox", "cloudflare",
                     "kustomize", "cilium", "saltstack", "pulumi", "packer", "vagrant",
                     "zabbix", "sqlite", "clickhouse", "cassandra", "neo4j", "influxdb",
                     "supabase", "firebase", "vue", "angular", "dart", "scala", "perl",
                     "lua", "elixir", "haskell", "clojure", "ocaml", "julia", "wasm",
                     "zig", "caddy", "drupal", "vscode", "k6", "make", "godot", "typst")
        rows = official.of(verified_copy)
        self.assertEqual(len(rows), len(verified_copy))
        for row in rows:
            with self.subTest(row["id"]):
                self.assertTrue(row["copy"])
                self.assertEqual(row["site"], "github")
                self.assertIn(row["id"], official._LICENCE)
                self.assertTrue(discover._REF["github"].fullmatch(row["ref"]))
        for row in official.of(link_only):
            with self.subTest(row["id"]):
                self.assertFalse(row["copy"])
                self.assertTrue(row["url"].startswith("https://"))


if __name__=="__main__":
    unittest.main()
