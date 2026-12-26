#!/bin/bash
# Run once as root on your Proxmox (8.4 or newer). It makes no machine: it only leaves
#   - a pool, and a user that can make machines there and nowhere else
#   - one line to paste in Study Lab, under Machines
# From then on you choose the system and the software in the web.
# Options: STORAGE=local-lvm BRIDGE=vmbr0 VLAN=5 HOST=192.0.2.5 bash proxmox.sh
#   STORAGE  where the disks go
#   FILES    a storage of yours for the images, instead of a new folder only for this. Study Lab could then
#            replace the ISOs you keep in it. In all the others it can only read them.
# To take the access away: bash proxmox.sh --revoke   (it deletes no machine)
set -euo pipefail
POOL=study-lab; WHO=study-lab@pve
die() { echo "ERROR: $*" >&2; exit 1; }
command -v pveum >/dev/null && [ "$(id -u)" = 0 ] || die "run this as root on the Proxmox host"
has() { grep -c "\"$1\"" >/dev/null; }  # it reads everything: with -q the other side of the pipe could fail

if [ "${1:-}" = --revoke ]; then
  pveum user delete "$WHO" 2>/dev/null || true
  for role in StudyLab StudyLabFiles StudyLabRead; do pveum role delete "$role" 2>/dev/null || true; done
  echo "Study Lab can no longer enter. The pool $POOL keeps its machines: delete them from the Proxmox web if you do not want them."
  exit 0
fi

VERSION=$(pveversion | sed -E 's#^pve-manager/([0-9.]+).*#\1#')
dpkg --compare-versions "$VERSION" ge 8.4 || die "this needs Proxmox 8.4 or newer, and this one is $VERSION"
NODE=$(hostname -s)
active() { pvesm status --content "$1" 2>/dev/null | awk 'NR>1 && $3=="active" {print $1}'; }
STORAGE=${STORAGE:-$(active images | head -1)}
[ -n "$STORAGE" ] || die "no storage for disks. Choose one with STORAGE=name"
if [ -z "${FILES:-}" ]; then
  FILES=study-lab-$NODE
  active iso | grep -qxF -- "$FILES" || pvesm add dir "$FILES" --path "${FILES_DIR:-/var/lib/study-lab-files}" --content iso,import --nodes "$NODE"
fi
active iso | grep -qxF -- "$FILES" && active import | grep -qxF -- "$FILES" || die "the storage $FILES must allow the contents «ISO image» and «Import»"
BRIDGE=${BRIDGE:-vmbr0}
[ -e "/sys/class/net/$BRIDGE" ] || die "there is no network $BRIDGE. Choose one with BRIDGE=name"
VLAN=${VLAN:-0}
[[ $VLAN =~ ^(0|[1-9][0-9]{0,3})$ ]] || die "VLAN is a number"
CPU=3; grep -qw avx2 /proc/cpuinfo || CPU=2  # some systems need the newer processors
HOST=${HOST:-$(hostname -I | awk '{print $1}')}
CERT=/etc/pve/local/pveproxy-ssl.pem; [ -s "$CERT" ] || CERT=/etc/pve/local/pve-ssl.pem

pveum pool list --output-format json | has "$POOL" || pveum pool add "$POOL" --comment "Practice machines of Study Lab"
role() {
  local verb=add; ! pveum role list --output-format json | has "$1" || verb=modify
  pveum role "$verb" "$1" --privs "$2"
}
VMS="VM.Allocate VM.Audit VM.PowerMgmt VM.Snapshot VM.Snapshot.Rollback VM.Config.CPU VM.Config.Memory VM.Config.Disk VM.Config.CDROM VM.Config.Cloudinit VM.Config.Network VM.Config.Options VM.Config.HWType"
# Asking the guest agent has another name since version 9.
role StudyLab "$VMS VM.GuestAgent.Audit" 2>/dev/null || role StudyLab "$VMS VM.Monitor"
role StudyLabFiles "Datastore.Audit Datastore.AllocateTemplate"
role StudyLabRead "Datastore.Audit"
pveum user list --output-format json | has "$WHO" || pveum user add "$WHO" --comment "Study Lab"
pveum acl modify "/pool/$POOL" --users "$WHO" --roles StudyLab
pveum acl modify "/storage/$STORAGE" --users "$WHO" --roles PVEDatastoreUser
pveum acl modify "/storage/$FILES" --users "$WHO" --roles StudyLabFiles
for own in $(active iso); do
  [ "$own" != "$FILES" ] || continue
  # It could write there if an earlier run chose it.
  pveum acl delete "/storage/$own" --users "$WHO" --roles StudyLabFiles 2>/dev/null || true
  pveum acl modify "/storage/$own" --users "$WHO" --roles StudyLabRead
done
pveum acl modify "/sdn/zones/localnetwork/$BRIDGE" --users "$WHO" --roles PVESDNUser
pveum user token remove "$WHO" app >/dev/null 2>&1 || true
SECRET=$(pveum user token add "$WHO" app --privsep 0 --output-format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["value"])')
FINGERPRINT=$(openssl x509 -in "$CERT" -noout -fingerprint -sha256 | cut -d= -f2)

echo; echo "Paste this line in Study Lab, under Machines. Treat it like a password:"; echo
H=$HOST N=$NODE P=$POOL T="$WHO!app" S=$SECRET F=$FINGERPRINT D=$STORAGE I=$FILES B=$BRIDGE V=$VLAN C=$CPU python3 -c 'import base64,json,os
e=os.environ
print(base64.b64encode(json.dumps(dict(host=e["H"],port=8006,node=e["N"],pool=e["P"],token=e["T"],secret=e["S"],fingerprint=e["F"],storage=e["D"],files=e["I"],bridge=e["B"],vlan=int(e["V"]),cpu=int(e["C"]))).encode()).decode())'
