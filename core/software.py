"""What a practice machine can be: its system and the software it brings.

Everything is installed over SSH on a machine that is already connected, so the same list works
on Proxmox, on this computer with Vagrant, on a cloud server or on the included container.
"""
import base64
import hmac
import json
import re
import shlex

import machines

# ---- systems ----
_ALMA = "https://repo.almalinux.org/almalinux/{0}/cloud/{1}/images/"
_ROCKY = "https://dl.rockylinux.org/pub/rocky/{0}/images/x86_64/Rocky-{0}-GenericCloud-Base.latest.x86_64.qcow2"
_FEDORA = "https://download.fedoraproject.org/pub/fedora/linux/releases/44/Cloud/x86_64/images/"
_DEBIAN = "https://cloud.debian.org/images/cloud/{}/latest/"
_UBUNTU = "https://cloud-images.ubuntu.com/releases/{0}/release/"


def _system(name,image,sums,box,libvirt,needs=2,old=""):
    # needs: generation of the processor (3 is AVX2, from 2013 on). old: the image for the ones before.
    return dict(name=name,image=image,sums=sums,box=box,libvirt=libvirt,needs=needs,old=old)


SYSTEMS = {
    "almalinux-10":_system("AlmaLinux 10",_ALMA.format(10,"x86_64")+"AlmaLinux-10-GenericCloud-latest.x86_64.qcow2","CHECKSUM","bento/almalinux-10","almalinux/10",3,_ALMA.format(10,"x86_64_v2")+"AlmaLinux-10-GenericCloud-latest.x86_64_v2.qcow2"),
    "almalinux-9":_system("AlmaLinux 9",_ALMA.format(9,"x86_64")+"AlmaLinux-9-GenericCloud-latest.x86_64.qcow2","CHECKSUM","bento/almalinux-9","almalinux/9"),
    "rocky-10":_system("Rocky Linux 10",_ROCKY.format(10),".CHECKSUM","bento/rockylinux-10","cloud-image/rocky-10",3),
    "rocky-9":_system("Rocky Linux 9",_ROCKY.format(9),".CHECKSUM","bento/rockylinux-9","generic/rocky9"),
    "centos-10":_system("CentOS Stream 10","https://cloud.centos.org/centos/10-stream/x86_64/images/CentOS-Stream-GenericCloud-10-latest.x86_64.qcow2",".SHA256SUM","bento/centos-stream-10","cloud-image/centos-10-stream",3),
    "fedora":_system("Fedora",_FEDORA+"Fedora-Cloud-Base-Generic-44-1.7.x86_64.qcow2","Fedora-Cloud-44-1.7-x86_64-CHECKSUM","bento/fedora-43","cloud-image/fedora-43"),
    "debian-13":_system("Debian 13",_DEBIAN.format("trixie")+"debian-13-genericcloud-amd64.qcow2","SHA512SUMS","bento/debian-13","debian/trixie64"),
    "debian-12":_system("Debian 12",_DEBIAN.format("bookworm")+"debian-12-genericcloud-amd64.qcow2","SHA512SUMS","bento/debian-12","debian/bookworm64"),
    "ubuntu-26.04":_system("Ubuntu 26.04",_UBUNTU.format("26.04")+"ubuntu-26.04-server-cloudimg-amd64.img","SHA256SUMS","bento/ubuntu-26.04","cloud-image/ubuntu-26.04"),
    "ubuntu-24.04":_system("Ubuntu 24.04",_UBUNTU.format("24.04")+"ubuntu-24.04-server-cloudimg-amd64.img","SHA256SUMS","bento/ubuntu-24.04","cloud-image/ubuntu-24.04"),
}
# Installers that read our answers. The others are installed by hand, from the console of Proxmox.
UNATTENDED = re.compile(r"(?i)(?=.*dvd)(rhel|almalinux|rocky|centos|oraclelinux|fedora-server)[\w.+-]*\.iso")


def checksum(text,file):
    """(algorithm, digest) of a file in the list its distribution publishes."""
    for line in text.splitlines():
        m = re.fullmatch(r"([0-9a-f]{64,128}) [ *](?:\./)?(\S+)",line.strip()) or re.fullmatch(r"SHA(?:256|512) \((\S+)\) = ([0-9a-f]{64,128})",line.strip())
        if m and file in m.groups():
            digest = m[1] if m[2]==file else m[2]
            return {64:"sha256",128:"sha512"}[len(digest)],digest
    raise machines.MachineError("image")


# ---- software ----
def _packages(name,group,words,apt,dnf,units="",ports="",**more):
    """`apt` and `dnf` are package names. A | means the first one that exists."""
    pair = lambda x: x if isinstance(x,tuple) else (x,x)
    return dict(name=name,group=group,words=words,apt=apt,dnf=dnf,units=pair(units),ports=ports,systemd=bool(units),**more)


def _app(name,group,words,image,port,run="",memory=2048,user="",note=""):
    """A well-known application in its own container, with its data in a volume."""
    return dict(name=name,group=group,words=words,after="docker",systemd=True,memory=memory,port=port,user=user,note=note,
                script=f"app {{id}} {port} {run} {image}")


DOCKER = '''. /etc/os-release
if command -v dnf >/dev/null; then
  case $ID in fedora|rhel) d=$ID;; *) d=centos;; esac
  curl -fsSL "https://download.docker.com/linux/$d/docker-ce.repo" -o /etc/yum.repos.d/docker-ce.repo
else
  pkg ca-certificates; install -m 755 -d /etc/apt/keyrings
  curl -fsSL "https://download.docker.com/linux/$ID/gpg" -o /etc/apt/keyrings/docker.asc
  echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.asc] https://download.docker.com/linux/$ID $VERSION_CODENAME stable" > /etc/apt/sources.list.d/docker.list
  apt-get -qq update
fi
pkg docker-ce docker-ce-cli containerd.io docker-compose-plugin
systemctl enable --now docker; usermod -aG docker "$learner"'''
KUBERNETES = '''if systemctl is-active -q firewalld; then
  for net in 10.42.0.0/16 10.43.0.0/16; do firewall-cmd -q --permanent --zone=trusted --add-source=$net; done
  firewall-cmd -q --permanent --add-port=6443/tcp; firewall-cmd -q --reload
fi
curl -fsSL https://get.k3s.io | K3S_KUBECONFIG_MODE=644 sh -
curl -fsSL https://raw.githubusercontent.com/helm/helm/main/scripts/get-helm-3 | USE_SUDO=false HELM_INSTALL_DIR=/usr/local/bin PATH=$PATH:/usr/local/bin bash
echo 'export KUBECONFIG=/etc/rancher/k3s/k3s.yaml' > /etc/profile.d/study-k3s.sh
# sudo does not look in /usr/local/bin in every system, and Helm reads the file of each user.
for one in kubectl helm; do [ -e /usr/bin/$one ] || ln -s /usr/local/bin/$one /usr/bin/$one; done
for who in root "$learner"; do
  home=$(getent passwd "$who" | cut -d: -f6)
  [ -e "$home/.kube/config" ] || { mkdir -p "$home/.kube"; ln -s /etc/rancher/k3s/k3s.yaml "$home/.kube/config"; chown -h "$who": "$home/.kube" "$home/.kube/config"; }
done
for i in $(seq 60); do /usr/local/bin/kubectl get nodes 2>/dev/null | grep -qw Ready && break; sleep 3; done
/usr/local/bin/kubectl get nodes | grep -qw Ready'''
POSTGRES = '''if command -v dnf >/dev/null; then pkg postgresql-server; [ -s /var/lib/pgsql/data/PG_VERSION ] || postgresql-setup --initdb; else pkg postgresql; fi
systemctl enable --now postgresql'''
REDIS = '''if command -v dnf >/dev/null; then pkg "valkey|redis"; else pkg "redis-server|valkey-server"; fi
for u in valkey redis redis-server valkey-server; do systemctl enable --now $u 2>/dev/null && exit 0; done; exit 1'''
TOFU = '''f=$(mktemp); curl -fsSL https://get.opentofu.org/install-opentofu.sh -o $f
if command -v dnf >/dev/null; then sh $f --install-method rpm; else sh $f --install-method deb; fi; rm -f $f'''
WORDPRESS = '''docker network create wordpress >/dev/null 2>&1 || true
[ -s /root/.study-wordpress ] || (umask 077; head -c 16 /dev/urandom | od -An -tx1 | tr -d ' \\n' > /root/.study-wordpress)
secret=$(cat /root/.study-wordpress)
app wordpress-db 0 --network wordpress -e MARIADB_RANDOM_ROOT_PASSWORD=1 -e MARIADB_DATABASE=wordpress -e MARIADB_USER=wordpress -e MARIADB_PASSWORD=$secret -v wordpress-db:/var/lib/mysql mariadb:lts
for i in $(seq 60); do docker exec wordpress-db healthcheck.sh --connect >/dev/null 2>&1 && break; sleep 3; done
docker exec wordpress-db healthcheck.sh --connect
app wordpress 8085 --network wordpress -p 8085:80 -e WORDPRESS_DB_HOST=wordpress-db -e WORDPRESS_DB_USER=wordpress -e WORDPRESS_DB_PASSWORD=$secret -e WORDPRESS_DB_NAME=wordpress -v wordpress:/var/www/html wordpress:latest'''
JULIA = '''su - "$learner" -c 'curl -fsSL https://install.julialang.org | sh -s -- --yes'
ln -sf "$(getent passwd "$learner" | cut -d: -f6)/.juliaup/bin/julia" /usr/local/bin/julia'''
FRR = '''pkg frr
sed -i -e 's/^ospfd=no/ospfd=yes/' -e 's/^bgpd=no/bgpd=yes/' /etc/frr/daemons
systemctl enable frr
systemctl restart frr'''
CLAB = '''curl -fsSL https://get.containerlab.dev | bash
command -v containerlab >/dev/null'''
# Practice AWS on this machine: the CLI talks to Moto, never to a real account.
AWS = '''command -v curl >/dev/null || pkg curl
command -v unzip >/dev/null || pkg unzip
if ! command -v aws >/dev/null; then
  case $(uname -m) in x86_64|aarch64) arch=$(uname -m);; *) echo "AWS CLI needs x86_64 or aarch64"; exit 1;; esac
  d=$(mktemp -d)
  curl -fsSL "https://awscli.amazonaws.com/awscli-exe-linux-${arch}.zip" -o "$d/aws.zip"
  unzip -q "$d/aws.zip" -d "$d"
  "$d/aws/install" --update
  rm -rf "$d"
fi
home=$(getent passwd "$learner" | cut -d: -f6)
if [ -z "$learner" ] || [ -z "$home" ] || [ ! -d "$home" ]; then echo "The learner has no home directory."; exit 1; fi
if [ -L "$home/.aws" ] || [ -L "$home/.aws/config" ] || [ -L "$home/.aws/credentials" ] || { [ -e "$home/.aws" ] && [ ! -d "$home/.aws" ]; }; then echo "AWS config already exists and was left untouched."; exit 1; fi
own=0
if [ -f "$home/.aws/config" ] && [ -f "$home/.aws/credentials" ] && grep -qx 'endpoint_url = http://127.0.0.1:5000' "$home/.aws/config" && grep -qx 'aws_access_key_id = testing' "$home/.aws/credentials" && grep -qx 'aws_secret_access_key = testing' "$home/.aws/credentials" \\
  && [ "$(grep -c '^[[:space:]]*\\[' "$home/.aws/config")" = 1 ] && [ "$(grep -c '^[[:space:]]*\\[' "$home/.aws/credentials")" = 1 ] && grep -qx '\\[default\\]' "$home/.aws/config" && grep -qx '\\[default\\]' "$home/.aws/credentials" \\
  && [ "$(grep -c 'endpoint_url' "$home/.aws/config")" = 1 ]; then own=1
elif [ -e "$home/.aws/config" ] || [ -e "$home/.aws/credentials" ]; then echo "AWS config already exists and was left untouched."; exit 1; fi
if [ "$own" = 0 ]; then
  [ -d "$home/.aws" ] || install -d -m 700 -o "$learner" -g "$learner" "$home/.aws"
  t=$(mktemp -d)
  umask 077
  cat > "$t/config" <<'EOF'
[default]
region = us-east-1
output = json
endpoint_url = http://127.0.0.1:5000
EOF
  cat > "$t/credentials" <<'EOF'
[default]
aws_access_key_id = testing
aws_secret_access_key = testing
EOF
  if mv -n "$t/config" "$home/.aws/config" && [ ! -e "$t/config" ]; then
    if mv -n "$t/credentials" "$home/.aws/credentials" && [ ! -e "$t/credentials" ]; then rm -rf "$t"
    else rm -f "$home/.aws/config"; rm -rf "$t"; echo "AWS config already exists and was left untouched."; exit 1; fi
  else rm -rf "$t"; echo "AWS config already exists and was left untouched."; exit 1; fi
  chown "$learner:$learner" "$home/.aws/config" "$home/.aws/credentials"
  chmod 600 "$home/.aws/config" "$home/.aws/credentials"
fi
app moto 5000 -e MOTO_IAM_LOAD_MANAGED_POLICIES=true -p 127.0.0.1:5000:5000 motoserver/moto:latest'''
AZURE = '''command -v curl >/dev/null || pkg curl
if command -v apt-get >/dev/null; then curl -fsSL https://aka.ms/InstallAzureCLIDeb | bash
elif command -v dnf >/dev/null; then
  rpm --import https://packages.microsoft.com/keys/microsoft.asc
  case $(rpm -E %rhel) in 8|9|10) at=$(rpm -E %rhel);; *) at=9;; esac
  dnf install -y https://packages.microsoft.com/config/rhel/$at/packages-microsoft-prod.rpm
  dnf install -y azure-cli
else echo "Only systems with dnf or apt"; exit 1; fi
command -v az >/dev/null'''
GCLOUD = '''command -v curl >/dev/null || pkg curl
curl -fsSL https://sdk.cloud.google.com | bash -s -- --disable-prompts --install-dir=/opt
ln -sfn /opt/google-cloud-sdk/bin/gcloud /usr/local/bin/gcloud
command -v gcloud >/dev/null'''
MINIO = '''app minio 9000 -p 127.0.0.1:9000:9000 -p 127.0.0.1:9001:9001 -e MINIO_ROOT_USER=study -e MINIO_ROOT_PASSWORD=$PASS -v minio:/data minio/minio:latest server /data --console-address :9001'''
OPENSEARCH = '''now=$(sysctl -n vm.max_map_count 2>/dev/null || echo 0)
if [ "$now" -lt 262144 ]; then echo "OpenSearch needs vm.max_map_count=262144 (it is $now). Raising it for this machine."; sysctl -w vm.max_map_count=262144 >/dev/null 2>&1 || true; fi
app opensearch 9200 -p 127.0.0.1:9200:9200 -e discovery.type=single-node -e DISABLE_SECURITY_PLUGIN=true -e DISABLE_INSTALL_DEMO_CONFIG=true -e OPENSEARCH_JAVA_OPTS="-Xms512m -Xmx512m" -v opensearch:/usr/share/opensearch/data opensearchproject/opensearch:2'''
# The kernel module is packaged on Debian and Ubuntu. On the others it is not installed unattended.
ZFS = '''if ! command -v apt-get >/dev/null; then
  echo "ZFS is installed only on Debian and Ubuntu, where the kernel module is packaged."
  exit 1
fi
pkg zfsutils-linux
modprobe zfs
command -v zfs >/dev/null && command -v zpool >/dev/null'''
RUST = '''for f in /usr/local/bin/rustc /usr/local/bin/cargo; do
  if [ -e "$f" ] && ! grep -q 'RUSTUP_HOME=/opt/rust/rustup' "$f"; then echo "There is already another Rust in /usr/local/bin and it was left untouched."; exit 1; fi
done
command -v curl >/dev/null || pkg curl
install -d -m 755 /opt/rust
d=$(mktemp -d)
curl --proto '=https' --tlsv1.2 -fsSL https://sh.rustup.rs -o "$d/rustup-init.sh"
RUSTUP_HOME=/opt/rust/rustup CARGO_HOME=/opt/rust/cargo bash "$d/rustup-init.sh" -y --default-toolchain stable --profile minimal --no-modify-path
rm -rf "$d"
rm -f /usr/local/bin/rustc /usr/local/bin/cargo
cat > /usr/local/bin/rustc <<'EOF'
#!/bin/sh
export RUSTUP_HOME=/opt/rust/rustup
exec /opt/rust/cargo/bin/rustc "$@"
EOF
cat > /usr/local/bin/cargo <<'EOF'
#!/bin/sh
export RUSTUP_HOME=/opt/rust/rustup
exec /opt/rust/cargo/bin/cargo "$@"
EOF
chmod 755 /usr/local/bin/rustc /usr/local/bin/cargo
env -u RUSTUP_HOME -u CARGO_HOME rustc --version >/dev/null'''
DOTNET = '''command -v curl >/dev/null || pkg curl
pkg "libicu|libicu-dev"
d=$(mktemp -d)
curl -fsSL https://dot.net/v1/dotnet-install.sh -o "$d/dotnet-install.sh"
bash "$d/dotnet-install.sh" --channel 8.0 --install-dir /usr/share/dotnet
rm -rf "$d"
ln -sfn /usr/share/dotnet/dotnet /usr/local/bin/dotnet
dotnet --info >/dev/null'''

GROUPS = ("containers","web","data","automation","code","network","watch","apps")
SOFTWARE = {
    "docker":dict(name="Docker",group="containers",words=r"docker|dockerfile|docker compose",systemd=True,script=DOCKER,test="docker info"),
    "podman":_packages("Podman, Buildah, Skopeo","containers",r"podman|buildah|skopeo","podman buildah skopeo","podman buildah skopeo"),
    "kubernetes":dict(name="Kubernetes (k3s) + Helm",group="containers",words=r"kubernetes|kubectl|k8s|helm|pods?",systemd=True,memory=2048,script=KUBERNETES,test="/usr/local/bin/kubectl version"),
    "portainer":_app("Portainer","containers",r"portainer","portainer/portainer-ce:lts",9000,"-v /var/run/docker.sock:/var/run/docker.sock -v {id}:/data",note="new"),
    "registry":_app("Registry","containers",r"container registry|registry privado","registry:3",5000,"-v {id}:/var/lib/registry",1024),
    "nginx":_packages("Nginx","web",r"nginx","nginx","nginx","nginx","80 443",rival="apache"),
    "apache":_packages("Apache","web",r"apache|httpd|virtualhost","apache2","httpd mod_ssl",("apache2","httpd"),"80 443",rival="nginx"),
    "haproxy":_packages("HAProxy","web",r"haproxy|balanceador|load balancer","haproxy","haproxy"),
    "postgresql":dict(name="PostgreSQL",group="data",words=r"postgres(ql)?|psql",systemd=True,script=POSTGRES),
    "mariadb":_packages("MySQL / MariaDB","data",r"mariadb|mysql","mariadb-server","mariadb-server","mariadb"),
    "redis":dict(name="Redis / Valkey",group="data",words=r"redis|valkey",systemd=True,script=REDIS),
    "mongodb":_app("MongoDB","data",r"mongo(db)?","mongo:8",27017,"-e MONGO_INITDB_ROOT_USERNAME=study -e MONGO_INITDB_ROOT_PASSWORD=$PASS -v {id}:/data/db",user="study"),
    "mssql":_app("SQL Server","data",r"sql server|mssql","mcr.microsoft.com/mssql/server:2022-latest",1433,"-e ACCEPT_EULA=Y -e MSSQL_SA_PASSWORD=$PASS",user="sa"),
    "rabbitmq":_app("RabbitMQ","data",r"rabbitmq|amqp","rabbitmq:4-management",15672,"-p 5672:5672 -e RABBITMQ_DEFAULT_USER=study -e RABBITMQ_DEFAULT_PASS=$PASS -v {id}:/var/lib/rabbitmq",user="study"),
    "ansible":_packages("Ansible","automation",r"ansible|playbooks?","ansible","ansible-core"),
    "opentofu":dict(name="OpenTofu (Terraform)",group="automation",words=r"terraform|opentofu|infraestructura como código|infrastructure as code",script=TOFU),
    "jenkins":_app("Jenkins","automation",r"jenkins","jenkins/jenkins:lts",8080,"-v {id}:/var/jenkins_home",note="secret"),
    "gitea":_app("Gitea","automation",r"gitea","gitea/gitea:latest",3000,"-p 2222:22 -v {id}:/data",1024,note="new"),
    "gitlab":_app("GitLab","automation",r"gitlab","gitlab/gitlab-ce:latest",8929,"-p 8929:80 -p 2224:22 --shm-size 256m -e GITLAB_ROOT_PASSWORD=$PASS -v {id}-config:/etc/gitlab -v {id}-data:/var/opt/gitlab",8192,user="root",note="slow"),
    "n8n":_app("n8n","automation",r"n8n","n8nio/n8n:latest",5678,"-e N8N_SECURE_COOKIE=false -v {id}:/home/node/.n8n",note="new"),
    "vault":_app("Vault","automation",r"hashicorp vault|vault kv","hashicorp/vault:latest",8200,"--cap-add IPC_LOCK -e VAULT_DEV_ROOT_TOKEN_ID=$PASS -e VAULT_DEV_LISTEN_ADDRESS=0.0.0.0:8200",1024,user="token"),
    "python":_packages("Python","code",r"python|pip|django|flask|fastapi","python3 python3-pip python3-venv","python3 python3-pip"),
    "node":_packages("Node.js","code",r"node\.?js|npm|javascript|typescript|react","nodejs npm","nodejs npm|nodejs-npm"),
    "java":_packages("Java + Maven","code",r"java|maven|spring","default-jdk-headless maven","java-21-openjdk-devel|java-25-openjdk-devel|java-latest-openjdk-devel maven"),
    "go":_packages("Go","code",r"golang|goroutines?","golang-go","golang"),
    "c":_packages("C / C++","code",r"gcc|c\+\+|makefile|cmake","build-essential gdb cmake","gcc gcc-c++ make gdb cmake"),
    "julia":dict(name="Julia",group="code",words=r"julia|pluto\.jl",script=JULIA),
    "bind":_packages("DNS (BIND)","network",r"named|bind9?|zona dns|dns zone","bind9 bind9-utils","bind bind-utils","named","53"),
    "samba":_packages("Samba","network",r"samba|smb|cifs","samba smbclient","samba samba-client",("smbd","smb"),"445"),
    "nfs":_packages("NFS","network",r"nfs|exportfs|autofs","nfs-kernel-server","nfs-utils",("nfs-kernel-server","nfs-server"),"2049"),
    "wireguard":_packages("WireGuard","network",r"wireguard|vpn","wireguard-tools","wireguard-tools"),
    "frr":dict(name="FRRouting",group="network",words=r"frr|vtysh|ospfd?|bgpd?",systemd=True,script=FRR,test="vtysh -c 'show version'"),
    "containerlab":dict(name="containerlab",group="network",words=r"containerlab|clab",after="docker",systemd=True,script=CLAB,test="containerlab version"),
    "nettools":_packages("nmap, tcpdump, dig","network",r"nmap|tcpdump|wireshark|traceroute","nmap tcpdump traceroute dnsutils|bind9-dnsutils","nmap tcpdump traceroute bind-utils"),
    "grafana":_app("Grafana","watch",r"grafana","grafana/grafana:latest",3001,"-p 3001:3000 -e GF_SECURITY_ADMIN_PASSWORD=$PASS -v {id}:/var/lib/grafana",user="admin"),
    "prometheus":_app("Prometheus","watch",r"prometheus|promql","prom/prometheus:latest",9090,"-v {id}:/prometheus",1024),
    "wordpress":dict(name="WordPress",group="apps",words=r"wordpress",after="docker",systemd=True,memory=2048,port=8085,user="",note="new",script=WORDPRESS),
    "nextcloud":_app("Nextcloud","apps",r"nextcloud","nextcloud:stable",8081,"-p 8081:80 -v {id}:/var/www/html",note="new"),
    "keycloak":_app("Keycloak","apps",r"keycloak|openid connect|oidc","quay.io/keycloak/keycloak:latest start-dev",8082,"-p 8082:8080 -e KC_BOOTSTRAP_ADMIN_USERNAME=admin -e KC_BOOTSTRAP_ADMIN_PASSWORD=$PASS",user="admin"),
    "aws":dict(name="AWS CLI + Moto",group="automation",words=r"\baws\b|moto|amazon web services",after="docker",systemd=True,port=5000,memory=1024,script=AWS,test="command -v aws"),
    "azure":dict(name="Azure CLI",group="automation",words=r"\baz\b|azure cli|microsoft azure",script=AZURE,test="command -v az"),
    "gcloud":dict(name="Google Cloud CLI",group="automation",words=r"gcloud|google cloud",script=GCLOUD,test="command -v gcloud"),
    "loki":_app("Loki","watch",r"loki|grafana loki","grafana/loki:3",3100,"-p 127.0.0.1:3100:3100 -v {id}:/loki",1024),
    "alertmanager":_app("Alertmanager","watch",r"alertmanager","prom/alertmanager:latest",9093,"-p 127.0.0.1:9093:9093 -v {id}:/alertmanager",512),
    "node_exporter":_app("node_exporter","watch",r"node.exporter|node_exporter","prom/node-exporter:latest",9100,"-p 127.0.0.1:9100:9100",256),
    "uptime-kuma":_app("Uptime Kuma","watch",r"uptime kuma|uptime-kuma","louislam/uptime-kuma:1",3002,"-p 127.0.0.1:3002:3001 -v {id}:/app/data",512,note="new"),
    "minio":dict(name="MinIO",group="data",words=r"minio|\bs3\b",after="docker",systemd=True,memory=1024,port=9000,user="study",script=MINIO),
    "clickhouse":_app("ClickHouse","data",r"clickhouse","clickhouse/clickhouse-server:24",8123,"-p 127.0.0.1:8123:8123 -v {id}:/var/lib/clickhouse",2048),
    "kafka":_app("Kafka","data",r"\bkafka\b","apache/kafka:3.9.1",9092,"-p 127.0.0.1:9092:9092",2048),
    "opensearch":dict(name="OpenSearch",group="data",words=r"opensearch|elasticsearch",after="docker",systemd=True,memory=2048,port=9200,script=OPENSEARCH),
    "mdadm":_packages("mdadm","data",r"mdadm|raid","mdadm","mdadm"),
    "zfs":dict(name="ZFS",group="data",words=r"\bzfs\b|zpool",script=ZFS,test="command -v zfs"),
    "iscsi":_packages("iSCSI (targetcli)","data",r"targetcli|iscsi","targetcli-fb","targetcli"),
    "git":_packages("Git","code",r"\bgit\b","git","git"),
    "rust":dict(name="Rust",group="code",words=r"\brust\b|rustc|cargo",script=RUST,test="env -u RUSTUP_HOME -u CARGO_HOME rustc --version"),
    "dotnet":dict(name=".NET",group="code",words=r"dotnet|\.net\b|c#",script=DOTNET,test="command -v dotnet"),
    "php":_packages("PHP","code",r"\bphp\b","php-cli","php-cli"),
}
_PACKAGE = re.compile(r"[A-Za-z0-9][A-Za-z0-9+._-]{0,79}")
_IMAGE = re.compile(r"[a-z0-9][a-z0-9._/-]{0,150}(?::\d{2,5}/[a-z0-9][a-z0-9._/-]{0,150})?(?::[A-Za-z0-9_][\w.-]{0,100})?")
LIMIT = 20_000

HEAD = '''set -e
export DEBIAN_FRONTEND=noninteractive LC_ALL=C.UTF-8 PATH=$PATH:/usr/local/bin
learner=%(user)s; PASS=%(password)s
pkg() {
  local want one found
  if command -v dnf >/dev/null; then
    for want; do found=; for one in ${want//|/ }; do ! dnf -y -q install "$one" || { found=1; break; }; done; [ "$found" ] || return 1; done
  elif command -v apt-get >/dev/null; then
    [ "$updated" ] || { apt-get -qq update; updated=1; }
    for want; do found=; for one in ${want//|/ }; do ! apt-get -y -qq -o DPkg::Lock::Timeout=120 -o Dpkg::Options::=--force-unsafe-io install "$one" || { found=1; break; }; done; [ "$found" ] || return 1; done
  else echo "Only systems with dnf or apt"; return 1; fi
}
open_port() { ! systemctl is-active -q firewalld 2>/dev/null || { firewall-cmd -q --permanent --add-port=$1/tcp; firewall-cmd -q --add-port=$1/tcp; }; }
port_free() { local who; systemctl is-active -q $2 $3 2>/dev/null || { who=$(ss -ltnpH "sport = :$1" 2>/dev/null | grep -oE '"[^"]+"' | head -1); [ -z "$who" ] || { echo "Port $1 is already used by $who"; return 1; }; }; }
app() {
  local id=$1 port=${2%%%%:*} inside=${2#*:}; shift 2  # 8090, or 8090:80 if it listens on another one inside
  command -v curl >/dev/null || pkg curl
  case " $* " in *" -p $port:"*|*":$port:"*) ;; *) [ $port = 0 ] || set -- -p "$port:$inside" "$@";; esac
  # One of that name that somebody else made is not touched.
  if docker container inspect "$id" >/dev/null 2>&1; then
    [ "$(docker container inspect -f '{{index .Config.Labels "study-lab"}}' "$id")" = 1 ] || { echo "There is already a container called $id"; return 1; }
    docker rm -f "$id" >/dev/null
  fi
  docker run -d --name "$id" --label study-lab=1 --restart unless-stopped "$@"
  # Until it answers. Some prepare their data the first time; one that keeps falling is a failure.
  local end=$((SECONDS+300)) empty=0
  sleep 3
  while [ $SECONDS -lt $end ]; do
    [ "$(docker container inspect -f '{{.RestartCount}}' "$id")" -lt 4 ] || { docker logs --tail 5 "$id" 2>&1; docker rm -f "$id" >/dev/null; return 1; }
    if [ $port = 0 ]; then [ "$(docker container inspect -f '{{.State.Restarting}}' "$id")" = true ] || return 0
    else
      local said=0; curl -s -o /dev/null --max-time 5 "http://127.0.0.1:$port" || said=$?
      # 1 and 8: it answers, but it is not a web page. An empty answer may come from Docker while the application
      # starts: it only counts when it goes on for half a minute.
      case $said in 0|1|8) return 0;; 52) empty=$((empty+1)); [ $empty -lt 10 ] || return 0;; *) empty=0;; esac
    fi
    sleep 3
  done
}
any() {
  # The port is the one to open it with. If the image says it listens on another one, they are joined.
  docker pull -q "$3" >/dev/null
  local inside=$(docker image inspect -f '{{range $p, $x := .Config.ExposedPorts}}{{$p}} {{end}}' "$3" | tr ' ' '\n' | sed -n 's#/tcp$##p')
  if [ $2 = 0 ] || [ "$(echo $inside | wc -w)" != 1 ]; then app "$1" $2 "$3"; else app "$1" $2:$inside "$3"; fi
}
'''


def order(body):
    """What was asked for, checked: {software, packages, image, port, own}. Raises if something is not valid."""
    get = lambda key,kind: body.get(key) or kind()
    chosen,packages,image,port,own = get("software",list),get("packages",list),get("image",str),body.get("port") or 0,get("own",str)
    if isinstance(packages,str):
        packages = packages.replace(","," ").split()
    if not isinstance(chosen,list) or not isinstance(packages,list) or not all(isinstance(x,str) for x in chosen+packages) or not isinstance(image,str) or not isinstance(own,str):
        raise machines.MachineError("software")
    if set(chosen)-set(SOFTWARE) or len(packages)>40 or not all(_PACKAGE.fullmatch(x) for x in packages) or len(own)>LIMIT or "\0" in own:
        raise machines.MachineError("software")
    if image and (not _IMAGE.fullmatch(image) or type(port) is not int or not 0<=port<=65535):
        raise machines.MachineError("software")
    if any(SOFTWARE[x].get("rival") in chosen for x in chosen):
        raise machines.MachineError("rival")
    needed = {SOFTWARE[x].get("after") for x in chosen}|({"docker"} if image else set())
    return dict(software=[x for x in SOFTWARE if x in chosen or x in needed],packages=list(dict.fromkeys(packages)),image=image,port=port if image else 0,own=own.replace("\r\n","\n"))


def memory(what):
    """MB that the choice needs to work at ease."""
    return max([1536,*(SOFTWARE[x].get("memory",0) for x in what["software"])])


def steps(what,user,passwords):
    """[(name, script)] in the order they are installed."""
    out = []
    for ident in what["software"]:
        x = SOFTWARE[ident]
        if x.get("script"):
            text = x["script"].replace("{id}",ident) if x.get("port") else x["script"]
        else:
            units = "".join(f"systemctl enable --now {u}\n" for u in x["units"][0:1] if u) if x["units"][0]==x["units"][1] else f"if command -v dnf >/dev/null; then systemctl enable --now {x['units'][1]}; else systemctl enable --now {x['units'][0]}; fi\n"
            text = f"port_free {x['ports'].split()[0]} {x['units'][0]} {x['units'][1]}\n" if x.get("rival") else ""
            text += "if command -v dnf >/dev/null; then pkg "+" ".join(map(shlex.quote,x["dnf"].split()))+"; else pkg "+" ".join(map(shlex.quote,x["apt"].split()))+"; fi\n"+units+"".join(f"open_port {p}\n" for p in x["ports"].split())
        if x.get("test"):
            text += "\n"+x["test"]+" >/dev/null"
        out.append((ident,x["name"],text,passwords.get(ident,"")))
    if what["packages"]:
        out.append(("packages",", ".join(what["packages"])[:60],"pkg "+" ".join(map(shlex.quote,what["packages"])),""))
    if what["image"]:
        name = re.sub(r"[^a-z0-9]+","-",what["image"].split(":")[0].split("/")[-1]).strip("-") or "app"
        out.append(("image",what["image"],f"any {name} {what['port']} {shlex.quote(what['image'])}",""))
    if what["own"].strip():
        body = base64.b64encode(what["own"].encode()).decode()
        out.append(("own","",f"f=$(mktemp); echo {body} | base64 -d > $f; code=0; bash $f || code=$?; rm -f $f; exit $code",""))
    return [(ident,name,wrap(text,user,password)) for ident,name,text,password in out]


def wrap(text,user,password):
    """Runs one step and says how it went. If it fails, the end of its output explains why."""
    inner = base64.b64encode((HEAD%dict(user=shlex.quote(user),password=shlex.quote(password))+text+"\n").encode()).decode()
    return (f"log=$(mktemp); f=$(mktemp); echo {inner} | base64 -d > $f\nbash $f >$log 2>&1 </dev/null; code=$?\n"
            'if [ $code = 0 ]; then echo "@@M done"; else echo "@@M failed"; tail -c 500 $log | tr -cd "[:print:]\\n"; fi\nrm -f $log $f\n')


def _password(folder,m,ident):
    """The same one if it is tried again: an application keeps the first it was given with its data."""
    machines.public_key(folder)
    return hmac.new((machines._folder(folder)/"id_ed25519").read_bytes(),f'{m["hostkey"]} {ident}'.encode(),"sha256").hexdigest()[:16]


def credential(ident,raw):
    """SQL Server refuses a password made only of hex. The others keep the short one."""
    return "Aa1!"+raw if ident=="mssql" else raw


def install(folder,ident,what,progress=lambda name:None):
    """Install on a connected machine, one thing after another. What is already there is left as it is."""
    m = machines.find(folder,ident)
    if not m or not m.get("seen"):
        raise machines.MachineError("unknown")
    if "root" not in m["caps"]:
        raise machines.MachineError("noroot")
    have = {x["id"]:x for x in m.get("software") or []}
    if "systemd" not in m["caps"] and any(SOFTWARE[x].get("systemd") for x in what["software"]):
        raise machines.MachineError("nosystemd")
    passwords = {x:have.get(x,{}).get("password") or credential(x,_password(folder,m,x)) for x in what["software"] if SOFTWARE[x].get("user")}
    user = m.get("inside_user","") if m.get("inside") else m["user"]
    if m.get("inside") and not machines._USER.fullmatch(user):
        raise machines.MachineError("noroot")
    for name,label,script in steps(what,user,passwords):
        progress(label or name)
        if name in have and name in SOFTWARE:
            continue
        out = machines.remote(folder,m,script,1500,True)
        if "@@M done" not in out.splitlines():
            problem = machines.MachineError("install")
            problem.detail = (out.split("@@M failed\n",1)[-1].strip() or "…")[-500:]
            raise problem
        x = SOFTWARE.get(name,{})
        have[name] = dict(id=name,name=label or "script",port=x.get("port") or (what["port"] if name=="image" else 0),user=x.get("user",""),password=passwords.get(name,""),note=x.get("note",""))
        machines.update(folder,ident,{"software":list(have.values())})
    return machines.test(folder,ident)


def _traces(words):
    """A piece of plain text that each way to write it always has: without any of them there is nothing to count."""
    plain = re.sub(r"\([^)]*\)\?|\w\?|\\b","\0",words).replace("\\","")  # what may be missing says nothing
    return [max(re.split(r"\0|[.?]",x),key=len) for x in plain.split("|")]


_HINTS = {k:_traces(x["words"]) for k,x in SOFTWARE.items()}


def suggest(course):
    """Software a course talks about, the most mentioned first. Only counts words."""
    # The chapters, the cards and the exercises come from the pieces of the sources: a long course is read once, not four times.
    many = len(course.get("chunks") or ())>200
    kept = {k:v for k,v in course.items() if (k in ("title","chunks","labs") if many else k not in ("photos","cover"))}
    text = json.dumps([[c.get("title",""),c.get("text","")] for c in kept.pop("chunks")] if many else [],ensure_ascii=False)
    text = (text+json.dumps(kept,ensure_ascii=False,default=lambda x:"")).lower()
    found = {k:len(re.findall(rf"(?<![\w-])(?:{x['words']})(?![\w-])",text)) if any(h in text for h in _HINTS[k]) else 0 for k,x in SOFTWARE.items()}
    top = sorted((k for k,n in found.items() if n>=5),key=lambda k:-found[k])
    top = [k for n,k in enumerate(top) if SOFTWARE[k].get("rival") not in top[:n]]
    return [k for k in top if found[k]*8>=found[top[0]]][:4]


def catalogue():
    """For the page and the terminal."""
    return {"systems":[dict(id=k,name=x["name"],needs=x["needs"] if not x["old"] else 2) for k,x in SYSTEMS.items()],
            "software":[dict(id=k,name=x["name"],group=x["group"],memory=x.get("memory",0),systemd=bool(x.get("systemd")),rival=x.get("rival",""),port=x.get("port",0)) for k,x in SOFTWARE.items()],"groups":GROUPS}


# ---- machines on this computer ----
# lab1, the one that is made without choosing, is at 21. The page and the terminal write down which ones are wanted. `vagrant up` asks for that list and makes them.
PLAN = 3


def plan(folder):
    try:
        data = json.loads((machines.Path(folder)/"plan.json").read_text())
        return [x for x in data if x["system"] in SYSTEMS and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}",x["name"])]
    except (OSError,ValueError,KeyError,TypeError):
        return []


def want(folder,body):
    """Add a machine to the list, or change the one with that name."""
    name,system,data = body.get("name"),body.get("system") or "almalinux-10",plan(folder)
    if not isinstance(name,str) or not re.fullmatch(r"[a-z0-9][a-z0-9-]{0,30}",name) or system not in SYSTEMS:
        raise machines.MachineError("host")
    what = order(body)
    size,cores = body.get("memory") or memory(what),body.get("cores") or 2
    if type(size) is not int or not 1024<=size<=16384 or cores not in (1,2,4,8):
        raise machines.MachineError("host")
    old = next((x for x in data if x["name"]==name),None)
    if not old and len(data)>=PLAN:
        raise machines.MachineError("full")
    place = old["place"] if old else next(n for n in range(24,33) if n not in {x["place"] for x in data})
    data = [x for x in data if x["name"]!=name]+[dict(name=name,system=system,memory=size,cores=cores,place=place,what=what)]
    machines._write(machines._folder(folder)/"plan.json",json.dumps(sorted(data,key=lambda x:x["place"]),indent=1)+"\n")


def planned(folder,name,done=""):
    """What is left to install on one of the list. With `done`, the identity of the machine that already has it."""
    data = plan(folder)
    row = next((x for x in data if x["name"]==name),None)
    if row and done:
        row["done"] = done
        machines._write(machines._folder(folder)/"plan.json",json.dumps(data,indent=1)+"\n")
    known = next((m["hostkey"] for m in machines.rows(folder) if m["name"]==name),None)
    return row["what"] if row and row.get("done")!=known else None


def forget(folder,name):
    machines._write(machines._folder(folder)/"plan.json",json.dumps([x for x in plan(folder) if x["name"]!=name],indent=1)+"\n")
