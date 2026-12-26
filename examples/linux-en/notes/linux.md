# Files and folders

In Linux everything hangs from a single tree that starts at /. A path that starts with / is absolute and means the same from anywhere. A relative path starts at the current folder. Moving a file inside the same file system only changes its name, so it is immediate even when it is large. Copying duplicates the data, and with -a it also keeps dates, owners and permissions.

## Example: files and folders

Prepare the reports exercise and group both years.

```sh
cd ~/study-lab/reports || exit 1
mkdir -p 2025 2026
mv sales-2025-0[12].txt 2025/
mv sales-2026-0[12].txt 2026/
rm draft.tmp
```

# Symbolic links

A symbolic link is a small file that stores the path of another one. Programs that open the link reach its target. If the target disappears, the link stays and points to nothing. Publishing versions this way is common: each version has its folder and a link called current says which one is in use. Changing version is replacing the link, and going back is just as quick.

## Example: symbolic links

Point current to the second version. Without -n, ln would create the link inside the old folder.

```sh
sudo ln -sfn /srv/shop/v2 /srv/shop/current
```

# File permissions

Permissions separate what the owner, the group and everyone else can do. Each digit adds read 4, write 2 and execute 1. With 640 the owner reads and writes, the group only reads and the rest have no access. In a folder, execute means being able to enter it. A configuration file with passwords must never be readable by everyone.

## Example: file permissions

Give a file to a group and close it to the rest.

```sh
sudo chown root:appops /srv/app/app.conf
sudo chmod 640 /srv/app/app.conf
```

# Users and groups

Each process runs as a user, and that user decides what it may touch. The user has one main group and can belong to several more. usermod -aG adds a group and keeps the others. Without -a it replaces the whole list, a classic mistake. A group change applies to new sessions, not to those already open.

## Example: users and groups

Create a group and a user that belongs to it.

```sh
getent group support >/dev/null || sudo groupadd -g 3500 support
id marta >/dev/null 2>&1 || sudo useradd -m marta
sudo usermod -s /bin/bash -aG support marta
id marta
```

# Searching in logs

A log is a text file where each line records an event with its date. grep keeps the lines that contain a text, and with -v those that do not. The | sign passes the output of one command to the next. With > the result is saved in a file and replaces what it had, while >> adds to the end. Filtering first and counting later answers most questions.

## Example: searching in logs

Count how many times each service failed.

```sh
grep ERROR ~/study-lab/logs/app.log | awk '{print $3}' | sort | uniq -c | sort -rn
```

# Scheduled tasks

cron runs commands at fixed times. Each line has five fields, which are minute, hour, day of the month, month and day of the week, followed by the command. An asterisk means every value. Each user has their own table, which is edited with crontab -e. cron starts with very few variables, so it is best to write full paths and send the output to a file.

## Example: scheduled tasks

Run a script every day at 02:30.

```sh
(
set -e
if ! jobs=$(sudo env LC_ALL=C crontab -u study -l 2>&1); then
  case "$jobs" in *"no crontab for study"*) jobs=;; *) echo "$jobs" >&2; exit 1;; esac
fi
printf '%s\n' "$jobs" | awk '!/^[[:space:]]*30 2 [*] [*] [*] \/opt\/backup\/run[.]sh$/ {print}
END {print "30 2 * * * /opt/backup/run.sh"}' | sudo crontab -u study -
)
```

# Ports and local web

A program that offers something on the network listens on an address and a port. If it listens on 127.0.0.1 it only accepts connections from its own machine. If it listens on 0.0.0.0 it accepts them from any network. ss -ltn shows who is listening. When a website fails, first check that someone is listening and then ask with curl, before blaming the network.

## Example: ports and local web

Serve a folder on port 8081 and ask for its page.

```sh
if ! curl -fsS --max-time 3 http://127.0.0.1:8081/ | grep -Fq 'Shop open'; then
   nohup python3 -m http.server 8081 --bind 127.0.0.1 --directory /srv/web >"$HOME/study-web.log" 2>&1 &
 fi
curl --retry 3 --retry-connrefused --max-time 5 http://127.0.0.1:8081/
```

# Services with systemd

systemd starts services, watches them and keeps their logs. start turns one on now and enable leaves it ready for every boot. They are two different things, and enable --now does both. If a service does not start, systemctl status gives the summary and journalctl -u the detail. After a configuration change, reload applies it without cutting connections if the service supports it.

## Example: services with systemd

Leave a web server on, now and after a reboot. Freshly installed, nginx listens on port 80 on every address of the machine: anyone who can reach it over the network can see it. Do this on a practice machine and, once the app has checked it, turn it off with `sudo systemctl disable --now nginx` if you are not going to use it.

```sh
if command -v dnf >/dev/null; then sudo dnf install -y nginx; else sudo apt-get install -y nginx; fi
sudo systemctl enable --now nginx
```

# Disks with LVM

LVM puts a layer between the disks and the file systems. A disk becomes a physical volume, one or more of these form a group, and the group is divided into logical volumes that can grow later. Each volume needs a file system and a folder to mount it on. Without a line in /etc/fstab, the mount is lost on reboot. mount -a tests that file without rebooting.

## Example: Disks with LVM

Create a 500 MB volume on the empty disk and mount it. Find the empty disk with lsblk first and write its name instead of sdX.

Verify the practice disk identity, lsblk -f and sudo wipefs -n /dev/sdX. An unmounted device may still hold data.

```sh
(
set -e
lsblk -f
sudo wipefs -n /dev/sdX
test -z "$(sudo wipefs -n --noheadings /dev/sdX)"
sudo vgcreate practice /dev/sdX
sudo lvcreate -n data -L 500M practice
sudo mkfs.ext4 /dev/practice/data
sudo mkdir -p /srv/data
echo '/dev/practice/data /srv/data ext4 defaults 0 2' | sudo tee -a /etc/fstab
sudo mount /srv/data
)
```
