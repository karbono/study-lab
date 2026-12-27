"""Official documentation for a topic. A link is not a copy.

copy is true only when the licence of that documentation allows a copy.
Nothing in this list is fetched or pasted into a course by itself.
"""
import re

# Licences checked against the project pages. Rust's book was not re-checked:
# it stays link-only until that licence is confirmed.
DOCS = (
    {"id": "prometheus", "words": "prometheus promql", "name": "Prometheus",
     "url": "https://prometheus.io/docs/", "repo": "https://github.com/prometheus/prometheus",
     "licence": "Apache-2.0", "terms": "https://www.apache.org/licenses/LICENSE-2.0", "copy": True,
     "note": "Documentación oficial. El código es Apache-2.0. No se clona el repositorio."},
    {"id": "grafana", "words": "grafana", "name": "Grafana",
     "url": "https://grafana.com/docs/grafana/latest/", "repo": "https://github.com/grafana/grafana",
     "licence": "AGPL-3.0", "terms": "https://www.gnu.org/licenses/agpl-3.0.html", "copy": True,
     "note": "El repositorio es AGPL-3.0. No se clona: es enorme."},
    {"id": "postgresql", "words": "postgresql postgres psql", "name": "PostgreSQL",
     "url": "https://www.postgresql.org/docs/", "repo": "https://github.com/postgres/postgres",
     "licence": "PostgreSQL", "terms": "https://www.postgresql.org/about/licence/", "copy": True,
     "note": "La documentación viaja con la licencia del código. No se copia el árbol."},
    {"id": "ansible", "words": "ansible", "name": "Ansible",
     "url": "https://docs.ansible.com/", "repo": "https://github.com/ansible/ansible-documentation",
     "licence": "GPL-3.0", "terms": "https://www.gnu.org/licenses/gpl-3.0.html", "copy": True,
     "note": "El repositorio de documentación se trata como GPL-3.0. Hay otras licencias en partes sueltas."},
    {"id": "terraform", "words": "terraform", "name": "Terraform",
     "url": "https://developer.hashicorp.com/terraform/docs", "repo": "",
     "licence": "BUSL", "terms": "https://www.hashicorp.com/license-faq", "copy": False,
     "note": "Desde 2023 la licencia no permite copiar la documentación. Solo el enlace."},
    {"id": "opentofu", "words": "opentofu", "name": "OpenTofu",
     "url": "https://opentofu.org/docs/", "repo": "https://github.com/opentofu/opentofu",
     "licence": "MPL-2.0", "terms": "https://www.mozilla.org/MPL/2.0/", "copy": True,
     "note": "Documentación MPL-2.0. No se clona el repositorio."},
    {"id": "kubernetes", "words": "kubernetes kubectl k8s", "name": "Kubernetes",
     "url": "https://kubernetes.io/docs/", "repo": "https://github.com/kubernetes/website",
     "licence": "CC BY 4.0", "terms": "https://creativecommons.org/licenses/by/4.0/", "copy": True,
     "note": "La web de documentación es CC BY 4.0. El código del proyecto es Apache-2.0."},
    {"id": "rust", "words": "rust rustc cargo", "name": "Rust",
     "url": "https://doc.rust-lang.org/book/", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "La licencia del libro no está verificada aquí. Solo el enlace."},
    {"id": "nginx", "words": "nginx", "name": "nginx",
     "url": "https://nginx.org/en/docs/", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "La documentación es de Nginx y F5. Solo el enlace."},
    {"id": "proxmox", "words": "proxmox pve", "name": "Proxmox VE",
     "url": "https://pve.proxmox.com/pve-docs/", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "La licencia de la documentación no está confirmada. Solo el enlace."},
    {"id": "fortigate", "words": "fortigate fortinet fortios", "name": "FortiGate",
     "url": "https://docs.fortinet.com/product/fortigate", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "Documentación del fabricante. Solo el enlace."},
    {"id": "docker", "words": "docker dockerfile", "name": "Docker",
     "url": "https://docs.docker.com/", "repo": "https://github.com/docker/docs",
     "licence": "Apache-2.0", "terms": "https://www.apache.org/licenses/LICENSE-2.0", "copy": True,
     "note": "Documentación Apache-2.0."},
    {"id": "helm", "words": "helm", "name": "Helm",
     "url": "https://helm.sh/docs/", "repo": "https://github.com/helm/helm-www",
     "licence": "MIT", "terms": "https://opensource.org/license/mit", "copy": True,
     "note": "Documentación MIT."},
    {"id": "aws", "words": "aws amazon", "name": "AWS",
     "url": "https://docs.aws.amazon.com/", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "Documentación de Amazon. Solo el enlace."},
    {"id": "redhat", "words": "redhat rhel", "aliases": ("red hat",), "name": "Red Hat",
     "url": "https://docs.redhat.com/", "repo": "",
     "licence": "", "terms": "", "copy": False,
     "note": "La documentación de producto no se copia. Solo el enlace."},
)
# The rest of the subjects: where its own documentation is. Only the link, except the projects of SOURCE, whose licence allows bringing it.
_PLACES = """
linux|Manual del administrador de Debian|The Debian Administrator's Handbook|https://debian-handbook.info/browse/stable/
bash|Manual de Bash (GNU)|Bash manual (GNU)|https://www.gnu.org/software/bash/manual/
systemd|systemd|systemd|https://systemd.io/
windows|Windows Server|Windows Server|https://learn.microsoft.com/windows-server/
powershell|PowerShell|PowerShell|https://learn.microsoft.com/powershell/
devops|DORA: capacidades de DevOps|DORA: DevOps capabilities|https://dora.dev/capabilities/
sre|Libros de SRE de Google|Google SRE books|https://sre.google/books/
platform|CNCF: plataformas para equipos de desarrollo|CNCF: platforms white paper|https://tag-app-delivery.cncf.io/whitepapers/platforms/
github-actions|GitHub Actions|GitHub Actions|https://docs.github.com/actions
jenkins|Jenkins|Jenkins|https://www.jenkins.io/doc/
gitlab|GitLab CI/CD|GitLab CI/CD|https://docs.gitlab.com/ci/
argocd|Argo CD|Argo CD|https://argo-cd.readthedocs.io/en/stable/
git|Pro Git|Pro Git|https://git-scm.com/book/
podman|Podman|Podman|https://docs.podman.io/en/latest/
openshift|OpenShift|OpenShift|https://docs.openshift.com/
istio|Istio|Istio|https://istio.io/latest/docs/
azure|Microsoft Azure|Microsoft Azure|https://learn.microsoft.com/azure/
gcp|Google Cloud|Google Cloud|https://cloud.google.com/docs
openstack|OpenStack|OpenStack|https://docs.openstack.org/
opentelemetry|OpenTelemetry|OpenTelemetry|https://opentelemetry.io/docs/
opensearch|OpenSearch|OpenSearch|https://docs.opensearch.org/latest/
frr|FRRouting|FRRouting|https://docs.frrouting.org/en/latest/
opnsense|OPNsense|OPNsense|https://docs.opnsense.org/
owasp|OWASP: hojas de referencia|OWASP Cheat Sheet Series|https://cheatsheetseries.owasp.org/
keycloak|Keycloak|Keycloak|https://www.keycloak.org/documentation
mariadb|MariaDB|MariaDB|https://mariadb.com/docs/
kafka|Apache Kafka|Apache Kafka|https://kafka.apache.org/documentation/
python|Python|Python|https://docs.python.org/3/
javascript|MDN: tecnologías web|MDN: web technologies|https://developer.mozilla.org/docs/Web
java|Java|Java|https://docs.oracle.com/en/java/
dotnet|.NET|.NET|https://learn.microsoft.com/dotnet/
golang|Go|Go|https://go.dev/doc/
ceph|Ceph|Ceph|https://docs.ceph.com/en/latest/
scikit|scikit-learn|scikit-learn|https://scikit-learn.org/stable/user_guide.html
mongodb|MongoDB|MongoDB|https://www.mongodb.com/docs/manual/
redis|Redis|Redis|https://redis.io/docs/latest/
php|PHP|PHP|https://www.php.net/manual/
rlang|R|R|https://cran.r-project.org/manuals.html
apparmor|AppArmor|AppArmor|https://gitlab.com/apparmor/apparmor/-/wikis/Documentation
gawk|Manual de GNU Awk|GNU Awk manual|https://www.gnu.org/software/gawk/manual/
openssh|Manual de OpenSSH|OpenSSH manual|https://www.openssh.com/manual.html
puppet|Puppet|Puppet|https://help.puppet.com/core/current/Content/PuppetCore/puppet_index.htm
pfsense|pfSense|pfSense|https://docs.netgate.com/pfsense/en/latest/
vault|HashiCorp Vault|HashiCorp Vault|https://developer.hashicorp.com/vault/docs
elasticsearch|Elasticsearch|Elasticsearch|https://www.elastic.co/docs
rabbitmq|RabbitMQ|RabbitMQ|https://www.rabbitmq.com/docs
typescript|TypeScript|TypeScript|https://www.typescriptlang.org/docs/
react|React|React|https://react.dev/learn
ruby|Ruby|Ruby|https://docs.ruby-lang.org/en/
kotlin|Kotlin|Kotlin|https://kotlinlang.org/docs/home.html
swift|The Swift Programming Language|The Swift Programming Language|https://docs.swift.org/swift-book/
wordpress|WordPress|WordPress|https://developer.wordpress.org/
vim|Documentación de Vim|Vim documentation|https://vimhelp.org/
emacs|Manual de GNU Emacs|GNU Emacs manual|https://www.gnu.org/software/emacs/manual/html_node/emacs/
libreoffice|Guías de LibreOffice|LibreOffice guides|https://books.libreoffice.org/en/
wazuh|Wazuh|Wazuh|https://documentation.wazuh.com/current/index.html
wireguard|WireGuard|WireGuard|https://www.wireguard.com/
home-assistant|Home Assistant|Home Assistant|https://www.home-assistant.io/docs/
restic|Restic|Restic|https://restic.readthedocs.io/en/stable/
freebsd|Manual de FreeBSD|FreeBSD Handbook|https://docs.freebsd.org/en/books/handbook/
nixos|Manual de NixOS|NixOS Manual|https://nixos.org/manual/nixos/stable/
ebpf|eBPF|eBPF|https://ebpf.io/what-is-ebpf/
tmux|tmux|tmux|https://github.com/tmux/tmux/wiki
wireshark|Wireshark|Wireshark|https://www.wireshark.org/docs/
mikrotik|MikroTik|MikroTik|https://manual.mikrotik.com/
netbox|NetBox|NetBox|https://netboxlabs.com/docs/netbox/
cloudflare|Cloudflare|Cloudflare|https://developers.cloudflare.com/
incus|Incus|Incus|https://linuxcontainers.org/incus/docs/main/
kustomize|Kustomize|Kustomize|https://kubectl.docs.kubernetes.io/references/kustomize/
cilium|Cilium|Cilium|https://docs.cilium.io/en/stable/
linkerd|Linkerd|Linkerd|https://linkerd.io/docs/overview/
saltstack|Salt Project|Salt Project|https://docs.saltproject.io/en/latest/
pulumi|Pulumi|Pulumi|https://www.pulumi.com/docs/
packer|HashiCorp Packer|HashiCorp Packer|https://developer.hashicorp.com/packer/docs
vagrant|HashiCorp Vagrant|HashiCorp Vagrant|https://developer.hashicorp.com/vagrant/docs
zabbix|Zabbix|Zabbix|https://www.zabbix.com/documentation/current/en/manual
sqlite|SQLite|SQLite|https://www.sqlite.org/docs.html
duckdb|DuckDB|DuckDB|https://duckdb.org/docs/stable/
clickhouse|ClickHouse|ClickHouse|https://clickhouse.com/docs
cassandra|Apache Cassandra|Apache Cassandra|https://cassandra.apache.org/doc/latest/
neo4j|Neo4j|Neo4j|https://neo4j.com/docs/
influxdb|InfluxDB|InfluxDB|https://docs.influxdata.com/
supabase|Supabase|Supabase|https://supabase.com/docs
firebase|Firebase|Firebase|https://firebase.google.com/docs
vue|Vue.js|Vue.js|https://vuejs.org/guide/introduction.html
angular|Angular|Angular|https://angular.dev/overview
svelte|Svelte|Svelte|https://svelte.dev/docs
dart|Dart|Dart|https://dart.dev/docs
scala|Scala|Scala|https://docs.scala-lang.org/
perl|Perl|Perl|https://perldoc.perl.org/
lua|Lua|Lua|https://www.lua.org/manual/5.4/
elixir|Elixir|Elixir|https://hexdocs.pm/elixir/
haskell|Haskell|Haskell|https://www.haskell.org/documentation/
clojure|Clojure|Clojure|https://clojure.org/guides/learn/syntax
ocaml|OCaml|OCaml|https://ocaml.org/docs
julia|Julia|Julia|https://docs.julialang.org/en/v1/
wasm|MDN: WebAssembly|MDN: WebAssembly|https://developer.mozilla.org/docs/WebAssembly
zig|Zig|Zig|https://ziglang.org/documentation/master/
caddy|Caddy|Caddy|https://caddyserver.com/docs/
drupal|Drupal|Drupal|https://www.drupal.org/docs
vscode|Visual Studio Code|Visual Studio Code|https://code.visualstudio.com/docs
k6|Grafana k6|Grafana k6|https://grafana.com/docs/k6/latest/
make|Manual de GNU Make|GNU Make manual|https://www.gnu.org/software/make/manual/
godot|Godot|Godot|https://docs.godotengine.org/en/stable/
typst|Typst|Typst|https://typst.app/docs/
"""
PLACES = {k: (es, en, url) for k, es, en, url in (line.split("|") for line in _PLACES.strip().splitlines())}
_WORD = re.compile(r"[a-z0-9]{3,}")
# Where the documentation itself can be brought from, with the licence its project states.
SOURCE = {"kubernetes":"kubernetes/website","prometheus":"prometheus/docs","ansible":"ansible/ansible-documentation",
          "opentofu":"opentofu/opentofu","helm":"helm/helm-www","docker":"docker/docs",
          "argocd":"argoproj/argo-cd","opentelemetry":"open-telemetry/opentelemetry.io","opensearch":"opensearch-project/documentation-website","owasp":"OWASP/CheatSheetSeries",
          "rabbitmq":"rabbitmq/rabbitmq-website","typescript":"microsoft/TypeScript-Website","react":"reactjs/react.dev",
          "swift":"swiftlang/swift-book","ebpf":"ebpf-io/ebpf.io-website","linkerd":"linkerd/website",
          "duckdb":"duckdb/duckdb-web","restic":"restic/restic","incus":"lxc/incus","svelte":"sveltejs/svelte"}
REPOS = frozenset(SOURCE.values())

_LICENCE = {"argocd":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),"opensearch":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),
            "opentelemetry":("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"),"owasp":("CC BY-SA 4.0","https://creativecommons.org/licenses/by-sa/4.0/"),
            "rabbitmq":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),"typescript":("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"),
            "react":("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"),"swift":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),
            "ebpf":("CC BY 4.0","https://creativecommons.org/licenses/by/4.0/"),"linkerd":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),
            "duckdb":("MIT","https://opensource.org/license/mit"),"restic":("BSD-2-Clause","https://opensource.org/license/bsd-2-clause"),
            "incus":("Apache-2.0","https://www.apache.org/licenses/LICENSE-2.0"),"svelte":("MIT","https://opensource.org/license/mit")}


def _row(item):
    return {
        "group": "official", "site": "official", "id": item["id"], "title": item["name"],
        "url": item["url"], "repo": item["repo"], "author": item["name"],
        "licence": item["licence"], "terms": item["terms"], "copy": item["copy"],
        "date": "", "note": item["note"], "excerpt": "", "kind": "official",
        "why": "Documentación oficial de " + item["name"] + ".",
        **({"site": "github", "ref": SOURCE[item["id"]]} if item["id"] in SOURCE else {}),
    }


def of(ids, lang="es"):
    """The documentation of the subjects that were recognised, by its name here."""
    rows = []
    for ident in ids:
        item = next((x for x in DOCS if x["id"] == ident), None)
        if item is None and ident in PLACES:
            es, en, url = PLACES[ident]
            licence, terms = _LICENCE.get(ident, ("", ""))
            item = {"id": ident, "name": es if lang == "es" else en, "url": url, "repo": "https://github.com/" + SOURCE[ident] if ident in SOURCE else "",
                    "licence": licence, "terms": terms, "copy": ident in SOURCE, "note": "Documentación oficial." if ident in SOURCE else "Solo el enlace."}
        if item:
            rows.append(_row(item))
    return rows


def match(topic):
    """Rows whose name is in the topic. The topic is the only text this function reads."""
    folded = str(topic or "").casefold()
    words = set(_WORD.findall(folded))
    if not words:
        return []
    rows = []
    for item in DOCS:
        aliases = item.get("aliases") or ()
        if words & set(item["words"].split()) or any(alias in folded for alias in aliases):
            rows.append(_row(item))
    return rows