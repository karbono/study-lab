#!/bin/bash
# Run once as root on your Proxmox (8.1 or newer). It leaves:
#   - a template with the official AlmaLinux 10 cloud image
#   - a pool, a role and a user that can only touch that pool
#   - one line to paste in Study Lab, under Machines
# Options: STORAGE=local-lvm BRIDGE=vmbr0 HOST=192.0.2.5 TEMPLATE_ID=9000 bash proxmox.sh
# To take the access away: bash proxmox.sh --revoke   (it deletes no VM and no template)
set -euo pipefail
POOL=study-lab; ROLE=StudyLab; WHO=study-lab@pve
die() { echo "ERROR: $*" >&2; exit 1; }
command -v pveum >/dev/null && [ "$(id -u)" = 0 ] || die "run this as root on the Proxmox host"
has() { grep -c "\"$1\"" >/dev/null; }  # it reads everything: with -q the other side of the pipe could fail

if [ "${1:-}" = --revoke ]; then
  pveum user delete "$WHO" 2>/dev/null || true
  pveum role delete "$ROLE" 2>/dev/null || true
  echo "Study Lab can no longer enter. The pool $POOL keeps its template and VMs: delete them from the Proxmox web if you do not want them."
  exit 0
fi

NODE=$(hostname -s)
STORAGE=${STORAGE:-$(pvesm status --content images 2>/dev/null | awk 'NR>1 && $3=="active" {print $1; exit}')}
[ -n "$STORAGE" ] || die "no storage for disks. Choose one with STORAGE=name"
BRIDGE=${BRIDGE:-vmbr0}
[ -e "/sys/class/net/$BRIDGE" ] || die "there is no network $BRIDGE. Choose one with BRIDGE=name"
HOST=${HOST:-$(hostname -I | awk '{print $1}')}
CERT=/etc/pve/local/pveproxy-ssl.pem; [ -s "$CERT" ] || CERT=/etc/pve/local/pve-ssl.pem

pveum pool list --output-format json | has "$POOL" || pveum pool add "$POOL" --comment "Practice machines of Study Lab"
TEMPLATE=$(pvesh get "/pools/$POOL" --output-format json | NODE=$NODE python3 -c 'import json,os,sys
print(next((m["vmid"] for m in json.load(sys.stdin).get("members",[]) if m.get("type")=="qemu" and m.get("template")==1 and m.get("node")==os.environ["NODE"]),""))')
if [ -z "$TEMPLATE" ]; then
  TEMPLATE=${TEMPLATE_ID:-$(pvesh get /cluster/nextid | tr -d '"')}
  # Version 10 needs a processor with AVX2. Older ones have their own image.
  ARCH=x86_64; grep -qw avx2 /proc/cpuinfo || ARCH=x86_64_v2
  URL=https://repo.almalinux.org/almalinux/10/cloud/$ARCH/images; FILE=AlmaLinux-10-GenericCloud-latest.$ARCH.qcow2
  TMP=$(mktemp -d /var/tmp/study-lab.XXXXXX); trap 'rm -rf "$TMP"' EXIT
  echo "Downloading AlmaLinux 10"
  curl -fL --progress-bar -o "$TMP/$FILE" "$URL/$FILE"
  curl -fsS "$URL/CHECKSUM" | awk -v f="$FILE" '$2==f' > "$TMP/sum"
  [ -s "$TMP/sum" ] && (cd "$TMP" && sha256sum -c --quiet sum) || die "the download is not the published image"
  trap 'rm -rf "$TMP"; echo "ERROR: VM $TEMPLATE was left unfinished. Delete it from the Proxmox web before trying again." >&2' EXIT
  qm create "$TEMPLATE" --name study-lab-template --pool "$POOL" --ostype l26 --cpu host --cores 1 --memory 1536 --agent 1 \
    --scsihw virtio-scsi-single --net0 "virtio,bridge=$BRIDGE" --serial0 socket --vga serial0
  qm set "$TEMPLATE" --scsi0 "$STORAGE:0,import-from=$TMP/$FILE" --ide2 "$STORAGE:cloudinit" --boot order=scsi0 >/dev/null
  qm template "$TEMPLATE"
  trap 'rm -rf "$TMP"' EXIT
fi

BASE="VM.Allocate VM.Audit VM.Clone VM.PowerMgmt VM.Snapshot VM.Snapshot.Rollback VM.Config.CPU VM.Config.Memory VM.Config.Disk VM.Config.Cloudinit VM.Config.Network VM.Config.Options VM.Config.HWType"
# Asking the guest agent has another name since version 9.
pveum role list --output-format json | has "$ROLE" || pveum role add "$ROLE" --privs "$BASE VM.GuestAgent.Audit" 2>/dev/null || pveum role add "$ROLE" --privs "$BASE VM.Monitor"
pveum user list --output-format json | has "$WHO" || pveum user add "$WHO" --comment "Study Lab"
pveum acl modify "/pool/$POOL" --users "$WHO" --roles "$ROLE"
pveum acl modify "/storage/$STORAGE" --users "$WHO" --roles PVEDatastoreUser
pveum acl modify "/sdn/zones/localnetwork/$BRIDGE" --users "$WHO" --roles PVESDNUser
pveum user token remove "$WHO" app >/dev/null 2>&1 || true
SECRET=$(pveum user token add "$WHO" app --privsep 0 --output-format json | python3 -c 'import json,sys; print(json.load(sys.stdin)["value"])')
FINGERPRINT=$(openssl x509 -in "$CERT" -noout -fingerprint -sha256 | cut -d= -f2)

echo; echo "Paste this line in Study Lab, under Machines. Treat it like a password:"; echo
H=$HOST N=$NODE P=$POOL T="$WHO!app" S=$SECRET F=$FINGERPRINT I=$TEMPLATE python3 -c 'import base64,json,os
e=os.environ
print(base64.b64encode(json.dumps(dict(host=e["H"],port=8006,node=e["N"],pool=e["P"],token=e["T"],secret=e["S"],fingerprint=e["F"],template=int(e["I"]))).encode()).decode())'
