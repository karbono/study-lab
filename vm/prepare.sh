#!/bin/bash
# Runs once as root inside a practice machine: the user of the app, its key and the usual tools.
set -eu
keys=/home/study/.ssh/authorized_keys
# Going back to a snapshot runs this without asking the app: the key it already has stays.
[ -n "${STUDY_KEY:-}" ] || STUDY_KEY=$(cat "$keys" 2>/dev/null || true)
[[ $STUDY_KEY == "restrict ssh-ed25519 "* ]] || { echo "Missing key"; exit 1; }
id study >/dev/null 2>&1 || useradd -m -s /bin/bash study
install -d -m 700 -o study -g study /home/study/.ssh
printf '%s\n' "$STUDY_KEY" > "$keys"
chown study:study "$keys"; chmod 600 "$keys"
command -v restorecon >/dev/null && restorecon -R /home/study/.ssh
echo 'study ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/study-lab; chmod 440 /etc/sudoers.d/study-lab
# Boxes come with a password everybody knows. Vagrant and the app enter with their keys.
if [ -d /etc/ssh/sshd_config.d ]; then
  echo 'PasswordAuthentication no' > /etc/ssh/sshd_config.d/01-study-lab.conf
  systemctl reload sshd 2>/dev/null || systemctl reload ssh
fi
if command -v dnf >/dev/null; then
  dnf -y -q install firewalld lvm2 cronie policycoreutils-python-utils curl tar nano bash-completion man-db git python3
  systemctl enable --now -q firewalld crond
else
  apt-get -qq update; DEBIAN_FRONTEND=noninteractive apt-get -y -qq install firewalld lvm2 cron acl curl nano bash-completion man-db git python3 >/dev/null
fi
echo "Practice machine ready"
