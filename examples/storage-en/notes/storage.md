# The partition table

A partition table says how a disk is divided. GPT is the table that fits large disks and keeps a copy at the end. Each row describes one piece: where it starts, how big it is, and what type it has. sfdisk reads a short text and applies it. The first line, label: gpt, chooses the table. A line that starts with a comma leaves the start free and sets the size and the type. ,64M,L asks for 64 megabytes and the Linux type. The rest of the disk stays untouched if you do not write more lines.

This exercise stores that recipe in ~/study-lab/storage/tabla.sfdisk and does not apply it to a disk. The name of the first piece is not the same on every bus: on an sda disk the first piece is sda1, and on an nvme0n1 disk it is nvme0n1p1. A check that looked for only one of those names would fail on the other machine. The recipe is the same either way. Applying it is the step you take once you know which device is the empty one, with sfdisk reading that file, and you look at it with lsblk. The later exercises use the whole disk as a volume, precisely so they do not depend on that suffix.

Use only a disposable VM and the dedicated lab names. Before repeating, check the devices and run the previous attempt’s rollback. Stop if unrelated data exists. An unmounted disk without partitions can still hold data. Check its identity, lsblk -f and wipefs -n. Here you only write the recipe.

The recipe includes a header and one partition entry. You can document the chosen size in a comment. Check the entry fields before saving the file.

## How to do it

Write the recipe for one 64-megabyte Linux partition.

```text
label: gpt
,64M,L
```

## Typical mistakes

Using a colon where sfdisk wants a comma. That colon belongs to interactive fdisk, not to this script. Asking for type 83 in decimal when this form uses the letter L. Saving the file outside storage. Adding a second partition the exercise does not ask for, and then rewriting the line you needed. Applying the recipe to the disk that holds the system.

## How to check

~/study-lab/storage/tabla.sfdisk contains label: gpt and ,64M,L. When you have identified an empty disk, sfdisk of that device with this file, and lsblk, show the piece. If lsblk does not change, sfdisk was not aimed at that device.

# LVM volumes

LVM puts a layer between the disk and the filesystem. The disk, or a piece of it, becomes a physical volume with pvcreate. One or more physical volumes form a group, with vgcreate. Inside the group you create logical volumes with lvcreate, at the size you ask for, without carving the disk by hand again. The logical volume datos in this exercise is 64 megabytes in the group vgacademia. The check looks at the group, the name, and a size between 60 and 70 megabytes, because rounding to extents can move the number a little and the result must not depend on one version.

Use only a disposable VM and the dedicated lab names. Before repeating, check the devices and run the previous attempt’s rollback. Stop if unrelated data exists. Use the 128 MiB /srv/study-vgacademia.img. losetup -f --show attaches it and returns the device. Check the mapping with losetup -j before acting. wipefs removes signatures and vgremove destroys logical volumes in the group. Never use a physical disk.

You do not need a filesystem yet. This exercise checks that the volume exists. The next one creates and mounts a separate volume. Mixing the two is possible and easier to get wrong. Create the volume and stop.

lvs --units m shows the size in megabytes. If vgacademia/datos does not appear, the group has another name or the logical volume was not created.

## How to do it

Create the group vgacademia on a 128 MB loop file under /srv, never on a system disk, and the logical volume datos of 64 megabytes. The check accepts 60 to 70 because of rounding to extents. Remove the group if it already existed, detach the previous loop and wipe old signatures before pvcreate. Do not format it yet.

```sh
(
set -e
sudo vgremove -f vgacademia 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgacademia.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=128 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgacademia "$loop"
sudo lvcreate -n datos -L 64M vgacademia
)
```

## Typical mistakes

Creating the group under another name. Asking for 64G instead of 64M. Using the system disk. Forgetting wipefs, so pvcreate refuses because of an old ext4 signature. Creating the logical volume in some other group you already had. Trusting the literal path /dev/sdX on a machine where that node does not exist.

## How to check

sudo lvs vgacademia/datos shows about 64 megabytes. The check accepts 60 to 70. If lvs says it cannot find the volume, the name or the group is not the one asked for. Confirm that the loop is backed by the practice image with losetup -j /srv/study-vgacademia.img.

# Mounting by UUID

A filesystem is the structure that stores files inside a volume. mkfs.ext4 creates it. -F goes ahead even when the device looks like a whole disk. Mounting attaches that filesystem to a folder, here /srv/study-mnt. While it is mounted, writing in that folder writes on the volume. After you unmount, the folder is empty and the data stays on the volume.

The name /dev/vgmnt/datos depends on the group still being called that. At boot the UUID is more stable. It is an identifier of the filesystem that blkid prints. The /etc/fstab line uses UUID= that value, the folder, the type ext4, and the options defaults,nofail. nofail means a missing disk does not stop the practice machine from booting. The boot check looks at whether fstab, or a mount unit, names the folder. mount -a applies fstab now, without a reboot.

The UUID identifies the filesystem, but fstab does not reattach the loop image on reboot. Without reattachment and volume group activation, nofail allows boot without the mount. Check the current mount and its fstab entry here. Use /srv/study-vgmnt.img only for vgmnt.

Write a file ok.txt with the word listo inside the mount. That shows you did not mount an empty folder on the system disk. You mounted the new volume.

## How to do it

Format the logical volume, mount it on /srv/study-mnt, and leave it in fstab by UUID. The file ok.txt contains listo.

```sh
(
set -e
sudo umount /srv/study-mnt 2>/dev/null || true
sudo vgremove -f vgmnt 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgmnt.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=128 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgmnt "$loop"
sudo lvcreate -n datos -L 64M vgmnt
sudo mkfs.ext4 -F /dev/vgmnt/datos
sudo mkdir -p /srv/study-mnt
uuid=$(sudo blkid -s UUID -o value /dev/vgmnt/datos)
test -n "$uuid"
sudo sed -i '\|[[:space:]]/srv/study-mnt[[:space:]]|d' /etc/fstab
echo "UUID=${uuid} /srv/study-mnt ext4 defaults,nofail 0 2" | sudo tee -a /etc/fstab
sudo mount /srv/study-mnt
mountpoint -q /srv/study-mnt
echo listo | sudo tee /srv/study-mnt/ok.txt >/dev/null
)
```

Stop if blkid returns no UUID.

## Typical mistakes

Putting /dev/sdX in fstab: after a reboot the name can be a different one. Forgetting mount -a and believing fstab already mounted. Formatting the system disk. Mounting on a folder that already had files, and hiding them. Repeating the solution and piling up broken UUID lines because you did not delete the previous one.

## How to check

findmnt /srv/study-mnt shows ext4. cat /srv/study-mnt/ok.txt shows listo. grep study-mnt /etc/fstab shows UUID= and not a /dev/sd name that can change. If findmnt does not list the folder, it is not mounted now. If it disappears after a reboot, fstab has no line, or the UUID is not the one of that volume.

# Swap space

Swap is a place where the kernel can leave pages that do not fit in RAM. It can be a volume or a file. This exercise uses a 64-megabyte file, /srv/study-swap, so it does not ask for another disk. dd fills it with zeros. chmod 600 stops another user from reading it: a memory page dumped there can hold data from a process. mkswap writes the signature. swapon activates it. The fstab line is the path, none, the type swap, and the options sw,nofail, so a missing file does not stop boot.

swapon --show lists what is active, with the path. The check looks for /srv/study-swap in that list. It is not enough that the machine already has some other swap: this file has to appear. A file that was created and not activated exists, and it does not show up in the list.

Remove the old fstab line before you add the new one, the same way as with the mount. 64 megabytes is too small for real work and large enough to see the mechanism. Do not use this file as the swap of a machine under load. It is for practice. swapoff and deleting the file undo the exercise.

dd with bs=1M and count=64 is quick. Do not use a count in gigabytes. mkswap on a file that is already in use as swap fails: run swapoff before you repeat.

## How to do it

Create the file, sign it, activate it, and record it in fstab.

```sh
(
set -e
if sudo swapon --show=NAME --noheadings | grep -Fxq /srv/study-swap; then sudo swapoff /srv/study-swap; fi
sudo install -m 600 /dev/null /srv/study-swap
sudo dd if=/dev/zero of=/srv/study-swap bs=1M count=64 status=none
sudo chmod 600 /srv/study-swap
sudo mkswap /srv/study-swap
sudo swapon /srv/study-swap
sudo sed -i '\|^[[:space:]]*/srv/study-swap[[:space:]]|d' /etc/fstab
echo '/srv/study-swap none swap sw,nofail 0 0' | sudo tee -a /etc/fstab
)
```

## Typical mistakes

Forgetting swapon and leaving only the file. Leaving the file readable by everyone. Pointing fstab at another path. Activating the file and not recording it: after a reboot it does not come back. Using the system disk as swap and destroying the filesystem. Repeating mkswap without swapoff.

## How to check

swapon --show contains /srv/study-swap. grep study-swap /etc/fstab shows the swap line. If --show does not list it, it is not active. If the size is near 64 megabytes, dd wrote what you asked.

# RAID with mdadm

RAID1 stores the same data on two devices. If one fails, the other continues. It does not replace a copy on another machine: a deletion is replicated. mdadm creates the array. This exercise uses two 32-megabyte files attached as loop devices, so it does not ask for two physical disks. losetup -f --show picks a free loop and attaches it. The array is named /dev/md/academia, level 1, two devices, metadata 1.2.

--force accepts devices that are not whole disks, such as loops. The confirmation question is answered with yes on standard input, because a pasted solution cannot sit there waiting. If the array already exists, mdadm --stop stops it before you create it again. Stopping an array that is not the practice one would be a mistake: the name academia avoids that.

mdadm --detail /dev/md/academia shows the level. The check looks for the text raid1. It does not look at the loop name, which changes. You do not need a filesystem for this exercise. The detail is enough to see that the level is the one asked for. A RAID0 would say raid0 and would not pass.

The backing files live in /srv/study-raid. Delete them on a repeat only after you have released the loops. losetup -d of the specific device, not losetup -D, which releases every loop on the machine.

## How to do it

Two images, two loops, and a mirror named academia.

```sh
(
set -e
if ! sudo mdadm --version >/dev/null 2>&1; then sudo apt-get update && sudo apt-get install -y mdadm || sudo dnf install -y mdadm; fi
sudo mdadm --stop /dev/md/academia 2>/dev/null || true
sudo mkdir -p /srv/study-raid
for img in /srv/study-raid/a.img /srv/study-raid/b.img; do
  for dev in $(sudo losetup -j "$img" | cut -d: -f1); do sudo losetup -d "$dev"; done
  test -z "$(sudo losetup -j "$img")"
done
sudo dd if=/dev/zero of=/srv/study-raid/a.img bs=1M count=32 status=none
sudo dd if=/dev/zero of=/srv/study-raid/b.img bs=1M count=32 status=none
a=$(sudo losetup -f --show /srv/study-raid/a.img)
b=$(sudo losetup -f --show /srv/study-raid/b.img)
printf 'yes\n' | sudo mdadm --create /dev/md/academia --level=1 --raid-devices=2 --metadata=1.2 --force "$a" "$b"
)
```

## Typical mistakes

Creating raid0. Using a single device. Leaving mdadm's question unanswered so the solution stops. Naming the array something else. Releasing every loop on the machine. Accepting the detail of some other array that was already raid1.

## How to check

sudo mdadm --detail /dev/md/academia contains raid1. If it says the array does not exist, create did not use that name. If the level is something else, --level was not 1.

# An open NFS export

NFS lets another machine mount a folder of yours. /etc/exports lists which folder and for whom. A line with an asterisk, in the client position, offers the folder to anyone who can reach it. In a practice that is too much, and it is the incident: the note you are given uses the asterisk. The good line limits the client to 127.0.0.1, this same machine. The options rw,sync,no_subtree_check are those of a simple lab export: write access, a reply only after the data is on disk, and without the subtree check that complicates renames.

Check that /srv/study-share exists and contains ok.txt. After editing /etc/exports, apply your changes with exportfs -ra. Check the export list to confirm that only the local client appears for this directory. A comment about a previous permission can document the incident without affecting active clients.

Preserve exports for other directories. Modify only active entries for /srv/study-share. Debian usually provides nfs-kernel-server while other distributions use nfs-utils. Find the package that includes exportfs. After applying the configuration, inspect the effective clients for unexpected permissions. A second source can be on a different line or on the same line as the first one.

## How to do it

Publish the folder only toward 127.0.0.1.

```sh
(
set -e
if ! command -v exportfs >/dev/null; then
  if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y nfs-kernel-server
  elif command -v dnf >/dev/null; then
    sudo dnf install -y nfs-utils
  fi
fi
sudo mkdir -p /srv/study-share
echo listo | sudo tee /srv/study-share/ok.txt >/dev/null
sudo touch /etc/exports
sudo sed -i '\|^[[:space:]]*/srv/study-share[[:space:]]|d' /etc/exports
echo '/srv/study-share 127.0.0.1(rw,sync,no_subtree_check)' | sudo tee -a /etc/exports
sudo exportfs -ra

sudo exportfs -s
)
```

## Typical mistakes

Leaving the asterisk on a second line. Forgetting exportfs -ra. Exporting a folder that does not exist. Opening writes to the world and believing that 127.0.0.1 in a comment is enough. Replacing the whole file and deleting exports that are not yours.

## How to check

Use exportfs -s to check that /srv/study-share allows only 127.0.0.1. If other clients appear, review the active entries for that directory and reapply the configuration.

# An iSCSI session

iSCSI presents a disk across the network. The target offers the disk. The initiator connects and sees a block device. This exercise brings both up on the same machine, against 127.0.0.1, so it does not depend on another host. The target name is iqn.2026-03.lab.academia:disco. The store is a 32-megabyte file, /srv/study-iscsi.img, registered as a fileio backstore named academia.

targetcli applies those pieces: the backstore, the target, a LUN that points at the backstore, and a portal on 127.0.0.1:3260. generate_node_acls=1 and authentication=0 let the practice initiator in without an account. demo_mode_write_protect=0 allows writes. This is a local practice, not a target exposed to the network. saveconfig stores the target configuration. Check in configfs that 127.0.0.1:3260 is the only portal before creating the LUN and allowing unauthenticated writes. Stop if any additional IPv4 or IPv6 portal remains.

Then the initiator discovers and logs in: iscsiadm -m discovery against 127.0.0.1, and iscsiadm -m node with the iqn and --login. iscsiadm -m session lists the sessions. The check looks for the iqn in that list. If the command fails because there is no initiator or no target, there is no session that counts, and the app will say so. Do not copy an invented session.

The packages are not named the same everywhere. You need targetcli, sometimes as targetcli-fb, and the initiator open-iscsi. Install them with the machine's package manager, without pinning a version. Port 3260 has to be free.

## How to do it

Create the local target, discover it, and log in. The session has to show iqn.2026-03.lab.academia:disco.

```sh
(
set -e
iqn=iqn.2026-03.lab.academia:disco
if ! command -v targetcli >/dev/null || ! command -v iscsiadm >/dev/null; then
  if command -v apt-get >/dev/null; then
    sudo apt-get update
    sudo apt-get install -y open-iscsi targetcli-fb || sudo apt-get install -y open-iscsi targetcli
  elif command -v dnf >/dev/null; then
    sudo dnf install -y targetcli iscsi-initiator-utils
  fi
fi
sudo test ! -e /srv/study-iscsi.img
sudo test ! -L /srv/study-iscsi.img
sudo dd if=/dev/zero of=/srv/study-iscsi.img bs=1M count=32 status=none
sudo targetcli /backstores/fileio create academia /srv/study-iscsi.img
sudo targetcli /iscsi create "$iqn"
np="/sys/kernel/config/target/iscsi/$iqn/tpgt_1/np"
if sudo test -d "$np/0.0.0.0:3260"; then
  sudo targetcli /iscsi/"$iqn"/tpg1/portals delete 0.0.0.0 3260
fi
sudo targetcli /iscsi/"$iqn"/tpg1/portals create 127.0.0.1 3260
test "$(sudo ls -1 "$np")" = 127.0.0.1:3260
sudo targetcli /iscsi/"$iqn"/tpg1/luns create /backstores/fileio/academia
sudo targetcli /iscsi/"$iqn"/tpg1 set attribute generate_node_acls=1 authentication=0 demo_mode_write_protect=0
sudo targetcli saveconfig
sudo iscsiadm -m discovery -t st -p 127.0.0.1
sudo iscsiadm -m node -T "$iqn" -p 127.0.0.1 --login

sudo iscsiadm -m session
)
```

On completion log out, delete the node, target and backstore and save the configuration before removing the image.

## Typical mistakes

An iqn different from the one asked for. Forgetting the login and looking only at discovery. Leaving authentication at 1 without creating the account, so the login fails. Using a portal on an address that is not local. Stopping iscsid and having nobody to do the login. Treating the targetcli configuration as enough when there is no session.

## How to check

sudo iscsiadm -m session contains iqn.2026-03.lab.academia:disco. If it says there are no active sessions, the login did not happen or the target is not listening. Check the portal and the LUN before you change the iqn.

# The snapshot that saves the file

An LVM snapshot is a logical volume that keeps what changes on the origin from that moment on. What was there before stays in the snapshot. It is a way to go back on a file you are about to modify. It does not replace a copy off the machine: if the group breaks, both copies break. The snapshot size is the size of the changes, not the size of the origin. 16 megabytes is enough for a small file. If it fills up, the snapshot becomes invalid.

The incident is that order. First you write bien.txt with the word bien on the datos volume of the group vgfoto. You unmount. You create the snapshot foto. You mount the origin again and replace the contents with mal. The snapshot, mounted on another folder, still says bien. Someone who mounts the origin and reads mal has not shown the snapshot. The check reads /srv/study-foto/bien.txt and expects bien. It also checks that the logical volume foto exists, between 12 and 20 megabytes.

The group sits on a 64-megabyte loop file, separate from the other images, so it does not collide with them. pvcreate, vgcreate vgfoto, lvcreate datos of 32M, the filesystem, the file, umount, the snapshot, the damage to the origin, and the mount of foto. umount before the snapshot avoids creating it while the filesystem is mounted in a way you then confuse when you mount again. A snapshot can be taken live. Here the umount makes the order obvious.

lvcreate --size 16M --snapshot --name foto /dev/vgfoto/datos is the command. The name foto is the one that is checked.

## How to do it

After you have written bien and unmounted, create the snapshot, damage the origin, and mount foto on /srv/study-foto.

```sh
(
set -e
sudo umount /srv/study-foto /srv/study-vivo 2>/dev/null || true
sudo lvremove -f vgfoto/foto vgfoto/datos 2>/dev/null || true
sudo vgremove -f vgfoto 2>/dev/null || true
sudo mkdir -p /srv
img=/srv/study-vgfoto.img
devs=$(sudo losetup -j "$img" | cut -d: -f1)
for x in $devs; do sudo losetup -d "$x"; done
test -z "$(sudo losetup -j "$img")"
test ! -L "$img"
sudo dd if=/dev/zero of="$img" bs=1M count=64 status=none
loop=$(sudo losetup -f --show "$img")
sudo wipefs -a "$loop"
sudo pvcreate -ff -y "$loop"
sudo vgcreate vgfoto "$loop"
sudo lvcreate -n datos -L 32M vgfoto
sudo mkfs.ext4 -F /dev/vgfoto/datos
sudo mkdir -p /srv/study-vivo
sudo mount /dev/vgfoto/datos /srv/study-vivo
echo bien | sudo tee /srv/study-vivo/bien.txt >/dev/null
sudo umount /srv/study-vivo
sudo lvcreate --size 16M --snapshot --name foto /dev/vgfoto/datos
sudo mount /dev/vgfoto/datos /srv/study-vivo
echo mal | sudo tee /srv/study-vivo/bien.txt >/dev/null
sudo umount /srv/study-vivo
sudo mkdir -p /srv/study-foto
sudo mount /dev/vgfoto/foto /srv/study-foto
)
```

## Typical mistakes

Mounting the origin on the folder the check reads. Creating the snapshot after writing mal. A tiny size that fills up when you modify the file. Using the group vgacademia and colliding with the other exercise. Reading the file before mounting the snapshot and believing it is already done.

## How to check

cat /srv/study-foto/bien.txt shows bien. lvs vgfoto/foto shows about 16 megabytes. If the file says mal, you mounted the live volume. If foto does not exist, the snapshot was not created with that name.

# The night backup

A backup is a second place that holds the data and survives you deleting the first place. The archive in this project is ~/study-lab/backup/noche.tar, made with tar from ~/study-lab/share. tar -c creates. -f names the archive. -C changes into the folder so that inside the archive the path is ok.txt and not an absolute path from that day. Restoring is tar -x into another folder, ~/study-lab/restore. If ok.txt reappears there with the word listo, the archive really contains the file. An empty archive, or a manifest written by hand, does not restore that word.

The script ~/study-lab/storage/copia.sh is the command you would repeat at night. It has to contain the call to tar and the path noche.tar. You run it once so the practice copy is actually made. A script that was never launched does not create the archive, and the check looks at the archive and at the restored file, not only at the text of the script.

You do not need cron under a fixed account: the account name changes, and a cron line under the wrong user does not prove the copy. The script is what you would schedule. The proof that it works is the restore. You can delete share/ok.txt after restoring and restore still has its own: they are different files. If deleting the one in share also deletes the one in restore, you did not copy. It was the same file, or a link.

The folders are inside your study-lab. You do not need root. Running the script again overwrites the tar and extracts again. It is idempotent.

## How to do it

Leave listo in share/ok.txt, archive, and restore with the script.

```sh
mkdir -p ~/study-lab/share ~/study-lab/backup ~/study-lab/storage
printf '%s\n' listo > ~/study-lab/share/ok.txt
cat > ~/study-lab/storage/copia.sh << 'EOF'
#!/bin/sh
tar -C "$HOME/study-lab/share" -cf "$HOME/study-lab/backup/noche.tar" ok.txt
mkdir -p "$HOME/study-lab/restore"
tar -C "$HOME/study-lab/restore" -xf "$HOME/study-lab/backup/noche.tar"
EOF
sh ~/study-lab/storage/copia.sh
```

## Typical mistakes

Archiving the restore folder into the same tar and tangling the paths. Using an absolute path inside the archive and extracting on top of share. Writing listo into restore by hand, without tar. Forgetting to run the script. Deleting the tar after extracting: the check also looks for the archive itself.

## How to check

~/study-lab/backup/noche.tar exists. ~/study-lab/restore/ok.txt contains listo. copia.sh mentions noche.tar. Delete restore and extract again: the word has to come back. If it does not come back, the archive did not have it.
