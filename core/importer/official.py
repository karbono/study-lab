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
_WORD = re.compile(r"[a-z0-9]{3,}")
# Where the documentation itself can be brought from, with the licence its project states.
SOURCE = {"kubernetes":"kubernetes/website","prometheus":"prometheus/docs","ansible":"ansible/ansible-documentation",
          "opentofu":"opentofu/opentofu","helm":"helm/helm-www","docker":"docker/docs"}
REPOS = frozenset(SOURCE.values())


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
            rows.append({
                "group": "official", "site": "official", "id": item["id"], "title": item["name"],
                "url": item["url"], "repo": item["repo"], "author": item["name"],
                "licence": item["licence"], "terms": item["terms"], "copy": item["copy"],
                "date": "", "note": item["note"], "excerpt": "", "kind": "official",
                "why": "Documentación oficial de " + item["name"] + ".",
                **({"site": "github", "ref": SOURCE[item["id"]]} if item["id"] in SOURCE else {}),
            })
    return rows
