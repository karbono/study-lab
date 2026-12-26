# Accounts nobody uses anymore

An extra account is an extra door. If someone left the team and their user can still log in, any key they still have, or any key that can still be set for them, opens a session. Deleting the user looks tidy and is sometimes a mistake: files they own are left with a number and no name, and a scheduled job that named that account no longer has a clear owner. On a lab, and on many servers, the first step is to take the shell away.

The user in this exercise is called studyold. On a fresh VM preparation leaves it with a normal shell, /bin/bash, as if it could still log in. The fix is usermod -L -e 1 -s /usr/sbin/nologin. After that the shell field in /etc/passwd is not an interactive program. Whoever tries to log in gets a refusal and no prompt. The account still exists, so files that were theirs still have an owner. Do not use userdel in this exercise. nologin only blocks a login shell. A valid key could still allow SSH forwarding without a shell. Lock the password, expire the account with usermod -L -e 1 and review authorized keys and active sessions. Verify expiry with sudo chage -l studyold.

Check the result with getent passwd studyold. The last field, separated by colons, is the shell. It has to be exactly /usr/sbin/nologin, which is the Debian path. /sbin/nologin is sometimes a link to the same thing, but the check compares the stored text, not the link target. If you write another path, it does not match even when it points at the same binary.

Do not touch your own user or root. Leaving root without a shell is a fast way to be unable to repair the machine. studyold is a practice account, marked for this exercise. If the user does not appear, preparation has not run: do not invent another account with another name, because the check looks for studyold.

Typical mistakes. Deleting the account so it disappears from the list. Changing the password and calling the job done: a new password is still a password. Setting a shell that does not exist, so login fails in a different way and the text does not match. And locking the user you are connected with over SSH: do it only to studyold.

How to check. The app reads the account and requires that shell. It does not look at whether a session is open right now.

## Example: close the shell

```sh
sudo usermod -L -e 1 -s /usr/sbin/nologin studyold
sudo chage -l studyold
sudo passwd -S studyold
getent passwd studyold
```

# A service account

A service should not log in over SSH. The account a process runs as needs to read its files and, at most, write in its working directory. It does not need bash, or a password, or a place in the group of people who administer the system. If the account is for people and for the program at the same time, anyone who gets in as the program inherits what the people could do.

The practice account is called studyweb. The shell is /usr/sbin/nologin. The group studyops gathers whoever operates the application: they can read what the group can read, without being the process user. useradd -m creates the home directory, -s sets the shell and -G adds the group. If the account already exists from an earlier attempt, useradd complains: usermod -s and usermod -aG leave the same state without deleting anything. -aG adds the group and does not remove the ones it already had. Without the a, usermod -G replaces the list.

A service account should not own directories it does not need either. The home directory that -m creates stays empty and closed to everyone else with the usual umask. Do not keep the application configuration there: that lives in /srv, with the group studyops, and the process reads it by membership, not because the file belongs to everyone. If the service later runs under systemd, User=studyweb makes the process start already under that identity. Changing the user by hand after it has started is late.

The group has to exist before you name it. groupadd creates it. If it already exists, groupadd fails and you can continue. A specific UID is not required: the check looks at the name, the shell and the membership, not the number. id studyweb shows the groups. getent passwd shows the shell.

Typical mistakes. Giving it /bin/bash because that is more comfortable to debug. Putting studyweb in sudo or in wheel. Using your personal user as the process owner. Creating the account without a group and then fixing permissions with mode 666 so anyone can read. And choosing a different name: the app looks for studyweb and studyops.

How to check. The app checks that the group exists and that studyweb has that shell and is a member of the group.

## Example: an account with no login

```sh
getent group studyops >/dev/null || sudo groupadd studyops
id studyweb >/dev/null 2>&1 || sudo useradd -m -s /usr/sbin/nologin -G studyops studyweb
sudo usermod -s /usr/sbin/nologin -aG studyops studyweb
```

# Permissions on a sensitive file

An application configuration file is not a notice board. If the mode is 666, anyone on the machine can read it and, worse, rewrite it. Rewriting it means changing what the program does the next time it starts, without touching the binary. The mode is read as three digits: owner, group and everyone else. Each digit adds 4 for read, 2 for write and 1 for execute. 640 is an owner who can read and write, a group that can only read, and nothing for the rest.

The practice file is /srv/study-app/api.env. It starts at 666. It has to end at 640, owner root and group studyops. Then the process, if it were in that group, could read it, the people in studyops could too, and other accounts could not. chown changes owner and group. chmod changes the mode. You need both: chmod 640 on a file whose group is someone else does not grant read to studyops. The usual order is chown and then chmod.

stat -c '%a %U %G' shows the mode and the owner-group pair on one line. 640 and root studyops is the answer you want. If you see 666, chmod did not apply. If you see 640 and root root, chown did not set the group. The numbers and the names are checked separately because one failure does not fix the other. Do not chmod the whole /srv directory: you would change permissions that are not part of this exercise and you might lock yourself out of other folders.

/srv is a usual place for service data, separate from /home. Do not move the file into your home directory so you can edit it without sudo: the check looks at that path. If studyops does not exist, create it before chown. A chown to a missing group fails and the file stays as it was.

Typical mistakes. 644, which leaves the file readable by everyone. 600, which leaves out the group that operates it. 666 again, or 777, which also makes it executable. Changing only the owner. And putting the file on another path with the right mode: the app will not look there.

How to check. The app reads the mode and the owner:group pair. Both have to match.

## Example: close the file

```sh
getent group studyops >/dev/null || sudo groupadd studyops
sudo chown root:studyops /srv/study-app/api.env
sudo chmod 640 /srv/study-app/api.env
```

# A script nobody else should rewrite

A script that another account will run is as sensitive as the program that calls it. If the mode is 777, any user on the machine can change the text. The next run, by hand or on a schedule, runs what that person wrote, with the permissions of whoever launches it. You do not need a live cron to understand the fault: the fault is already in the file. This exercise does not ask for crontab. On Debian the package may be absent, and the check does not depend on it.

The script is /srv/study-app/backup.sh. It starts at 777. It has to end at 750, owner root, group studyops. 750 is read, write and execute for the owner, read and execute for the group, nothing for everyone else. The group can launch it and cannot change it. Everyone else cannot even read it. That fits a backup operated by studyops and not by the whole machine.

Think about who runs it and who writes it. They are not the same person. The person who writes the script is root, or someone trusted who then hands it to root. The person who runs it may be root on a nightly job or someone in studyops launching it by hand. The rest of the machine needs neither. That is why 750 and not 755. The name backup.sh does not require it to actually copy anything: the exercise is about the permission, not about the contents of the backup.

Do not put access data inside the script. A script a group can read is already a bad place for a key. If the copy needs a value, it should read it from a 640 file, like the one in the previous chapter, not from a line written into the script itself. Do not turn the fix into deleting the script: the task is to leave it executable by the right people and not writable by the others.

Typical mistakes. 755, which is still readable and executable by everyone. 700, which leaves studyops out. Removing the execute bit and then being unable to launch it. Changing the mode and leaving the group as root, so studyops is not in the group account. And editing the script to add a line that downloads something: that is not the job.

How to check. The app looks at mode 750 and owner root:studyops. It does not run the script.

## Example: stop belonging to everyone

```sh
getent group studyops >/dev/null || sudo groupadd studyops
sudo chown root:studyops /srv/study-app/backup.sh
sudo chmod 750 /srv/study-app/backup.sh
```

# SSH without passwords and without root

SSH is the administration door. Two settings close the entries that are easiest to guess: do not accept a password, and do not accept root. A password can be tried over and over from outside. A public key cannot. Root over SSH also concentrates the damage: one success is the whole system, not an account that still has to be escalated. On Debian the settings fit in a file under /etc/ssh/sshd_config.d, and the main file includes that directory. A drop-in can be read and deleted, and it does not mix your change into the distribution file.

Only use a disposable VM with rescue console access and key login as a sudo user. This change persists and can lock you out on reload or reboot. Do not reload SSH. Write /etc/ssh/sshd_config.d/00-study-lab.conf with PasswordAuthentication no and PermitRootLogin no.

sshd uses the first global value it reads for each of these options. Included files are read in lexical order at the Include position. So 00 precedes 50-cloud-init.conf but cannot override an earlier directive. Require Include /etc/ssh/sshd_config.d/*.conf as the first active directive. If it is missing or inside Match, stop and check the practice image. Never append an Include at the end. A commented directive has no effect. If validation fails, remove only the lab drop-in before rebooting the VM.

Validate syntax with sudo sshd -t and inspect global values with sudo sshd -T. For Match blocks also check each context with sshd -T -C specifying user, host and address. Review KbdInteractiveAuthentication as well since it may allow other authentication paths.

Typical mistakes. Editing the main file and losing the Include. Writing yes where we asked for no. Reloading the service blindly. PermitRootLogin prohibit-password, which still lets root in with a key. And deleting other people's drop-ins: your file is named 00-study-lab.conf, do not replace the rest of the directory.

Validate 00-study-lab.conf with sudo sshd -t and save sudo sshd -T output to ~/study-lab/ssh-effective.txt. Check both options.

## Example: drop-in

```sh
(
set -e
sudo awk '/^[[:space:]]*(#|$)/ {next} {ok=(tolower($1)=="include" && $2=="/etc/ssh/sshd_config.d/*.conf"); exit} END {exit !ok}' /etc/ssh/sshd_config
sudo tee /etc/ssh/sshd_config.d/00-study-lab.conf >/dev/null <<'EOF'
PasswordAuthentication no
PermitRootLogin no
EOF
sudo /usr/sbin/sshd -t
mkdir -p ~/study-lab
sudo /usr/sbin/sshd -T > ~/study-lab/ssh-effective.txt
grep -Fx 'passwordauthentication no' ~/study-lab/ssh-effective.txt
grep -Fx 'permitrootlogin no' ~/study-lab/ssh-effective.txt
)
```

# Firewall rules in a file

A firewall decides what gets in. On Debian 13 the usual tool is nftables, not firewalld. firewalld may not be installed, and the app check that asks firewalld does not fit this machine. That is why the exercise does not load rules. You write a file that can be read, reviewed and, later, applied by hand when you are sure.

The file is /srv/study-fw/study.nft. It must accept TCP to port 443 from 10.40.8.0/24 without allowing other sources. A table with policy drop and no further rules would also drop SSH if someone loaded it. That is why the solution does not run nft -f. Loading this draft as it stands would cut administration off: it is missing, at least, traffic that is already established and the SSH port from the admin workstation. The chapter leaves you the draft of the web rule so you can review it. Applying it is another step, with a spare session open, and it is not part of what the app grades.

When you really load rules, in another window and not in this exercise, the minimum for not locking yourself out is to accept related and established traffic, accept SSH from the admin workstation and only then the 443 rule. A policy drop at the end of that chain closes the rest. The practice draft leaves those lines out on purpose, so it does not look like a file ready for nft -f. If you load it, that is not the check's fault: the check only reads the text.

Read the file before you call it good. An accept rule with no source address opens the port to the world even if the rest of the table says drop. Order inside the chain matters when there are several rules: nft uses the first one that matches. Here there is one, and the check looks at the text, not at a live firewall.

Typical mistakes. Running nft -f and locking yourself out. Copying a rule with 0.0.0.0/0 because that is what many examples show. Opening port 22 in this file towards everywhere. Installing firewalld and changing the live firewall of the practice machine. And saving the file on another path.

The app checks for the port 443 rule. Inspect other active rules yourself to make sure none of them exposes the service to other networks.

## Example: the draft only

```sh
sudo mkdir -p /srv/study-fw
sudo tee /srv/study-fw/study.nft >/dev/null << 'EOF'
table inet study {
    chain input {
        type filter hook input priority 0
        policy drop
        tcp dport 443 ip saddr 10.40.8.0/24 accept
    }
}
EOF
```

# Logs you can show somebody

Logs say who tried to get in, from where, and whether they managed it. They can also hold data you should not forward: session identifiers, cookies, request bodies. Showing a raw log in a chat or a ticket is another leak. The job in this exercise is to read an extract, count and write a short report. It is not an attack on anyone. The extract is already in the exercise folder, so you do not depend on the machine's real auth log, which in a lab may be empty or full of something else.

The file is called logs/auth-sample.log. There are three failed-attempt lines for the user studyweb from 10.40.8.15, one accepted public-key login from the same address and a later line with the marker demo-session. The report you write, logs/auth-report.txt, has to contain three concrete lines: count: 3, user: studyweb and from: 10.40.8.15. It must not contain the marker demo-session. That shows you counted the failures and did not copy the whole log.

Three failures in a row from the same address do not prove a sophisticated attack. They prove that someone, or something, tried an entry and did not get in. The report keeps the user, the address and the number. Whoever needs to investigate further can go back to the extract, which stays in the folder and does not need to be pasted. If the number is not 3, count again only the failed-attempt lines, not the accepted-key line and not the marker.

On a real server you would look at journalctl -u ssh or the file sshd uses, limit by date and separate failures from successes. Here the method is the same with a small file: grep the user, grep the address, count the failure lines and do not drag along the line you were not going to show. Save the report next to the extract, inside the exercise folder.

Typical mistakes. Copying the extract under another name. Also counting the public-key line as a failure. Writing the number three in words and not the line count: 3. Including the marker because it was in the same time window. And deleting the extract: preparation is the material, the report is the answer.

How to check. The app looks for those three lines in the report and checks that the marker is not there.

## Example: a short report

```sh
cd "${STUDY_LAB_DIR:-$HOME/study-lab}"
printf '%s\n' 'count: 3' 'user: studyweb' 'from: 10.40.8.15' > logs/auth-report.txt
```

# Updates that do not get forgotten

A secure server with old packages does not stay that way for long. Debian fixes arrive through apt. Remembering by hand works for a week. unattended-upgrades applies, in Debian's default configuration, security updates without you having to log in every day. It does not replace reading what was installed. It replaces forgetting.

Two things are required. The package unattended-upgrades, and the file /etc/apt/apt.conf.d/20auto-upgrades with two lines: one that updates the package lists and one that allows the unattended upgrade. The package sometimes leaves that file, and a minimal install sometimes does not. Write it yourself with tee so the text is what the check looks for, not a line a maintainer left commented out. Both lines put quotes around the one.

After you install, the apt log says which version came in. You can read it later in /var/log/apt or in the dpkg history. You do not have to watch it in this exercise, but it is worth knowing where to look on the day an update changes a service. The check restarts nothing and does not ask for a reboot. A security package sometimes warns that a service will reload: on Debian, unattended-upgrades has its own list of what it may restart, and writing the file is not you firing that list.

You need a network for apt-get update and for the install. If the practice machine cannot reach the network, this exercise cannot be finished: say so, do not invent a local package with another name. Do not run a full distribution upgrade inside the solution. On Debian the package limits itself to security by default. A major upgrade is a separate decision, with a backup and a window.

Typical mistakes. Installing the package and not writing the file. Leaving the lines commented out. Putting a zero, which turns the period off. Deleting the rest of apt.conf.d. And running the exercise in a container without a network and blaming the statement for an apt failure.

How to check. The app checks that the package is installed and that both lines are in that file.

## Example: write it down

```sh
sudo apt-get update
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y unattended-upgrades
sudo tee /etc/apt/apt.conf.d/20auto-upgrades >/dev/null << 'EOF'
APT::Periodic::Update-Package-Lists "1";
APT::Periodic::Unattended-Upgrade "1";
EOF
```

# A laboratory certificate

TLS needs a certificate and a key. The certificate is public: you show it to the client. The key opens what the certificate promises: it is not copied into a chat, or a repository, or a mode that anyone can read. A certificate you sign yourself is fine for a lab. The browser will warn, and it should warn. Do not use it for a site with real users. That needs an authority the clients already trust.

openssl req -x509 creates the certificate and the key in one step. -newkey rsa:2048 asks for a key of that size. -nodes stops openssl asking for a passphrase: in an exercise that runs straight through, a question would hang the command. -days 30 makes it obvious that it expires soon. -subj sets the name study.lab without questions. The output goes to /srv/study-tls/study.crt and the key to /srv/study-tls/study.key. The certificate stays at 644, readable. The key stays at 600 and owner root: only root can read it. Many services start as root, read the key and then drop privileges, so 600 is enough for them. If one needs it without being root, create a group just for that; do not use the root group.

Open the certificate with openssl x509 -in /srv/study-tls/study.crt -noout -subject -dates if you want to see the name and the expiry without dumping the key. That command reads the certificate, which is public. Do not point it at study.key to inspect the key on a shared screen. Mode 600 is checked with stat. OpenSSL can overwrite the key without asking. Use only the dedicated practice paths and stop if they contain unrelated material.

Install openssl if it is missing. On Debian it is usually there, and asking for it does no harm. Do not download an image or a certificate bundle from a random site. Do not restart a web service: this exercise does not need anything to be listening. The file is enough.

Typical mistakes. Leaving the key at 644. Pasting the key into the exercise report. A ten-year certificate that gets forgotten. Leaving out -subj and sitting in the openssl questionnaire. And saving the files in your home directory, where the app does not look.

How to check. The app looks for the certificate header in study.crt and for mode 600 on the key, with owner root.

## Example: a short certificate

```sh
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openssl
sudo mkdir -p /srv/study-tls
sudo openssl req -x509 -newkey rsa:2048 -nodes -keyout /srv/study-tls/study.key -out /srv/study-tls/study.crt -days 30 -subj '/CN=study.lab'
sudo chown root:root /srv/study-tls/study.key
sudo chmod 600 /srv/study-tls/study.key
```

# A tighter server

This project puts together what a practice server should have before you expose a service, under names you can apply even if you did not do the chapters one by one. The account studyweb has no login shell and belongs to studyops. The file /srv/study-app/api.env ends at 640, root:studyops. The SSH drop-in refuses passwords and root, and you do not reload the daemon. The kernel records impossible source addresses: net.ipv4.conf.all.log_martians becomes 1 now, with sysctl -w, and is written in /etc/sysctl.d/99-study-lab.conf for the next boot. There is a certificate in /srv/study-tls with the key at 600.

log_martians is not a firewall. It does not drop packets. It asks the kernel to record packets whose source address should not have arrived on that interface. It is for seeing noise and routing mistakes. The value that counts is the one in /proc, the live one. The sysctl.d file is the copy for the next boot. Write both. You do not need to change accept_redirects or other switches: many already come turned off and would not show that you did the work.

Do not load the nftables draft in this project. Do not restart ssh. Do not delete studyold if it exists: it is not part of the statement. The calm order is group and account, file permissions, drop-in, sysctl and certificate. If a step says the account already exists, adjust it with usermod instead of deleting it.

Typical mistakes. Reloading SSH and losing the session. Setting log_martians only in the file and not in the live kernel, or the reverse. Leaving api.env at 666 because you already did the permissions chapter in another directory. A certificate whose key everyone can read. And opening ports in nft because the project is called tighter and a rule seems to be missing.

How to check. The app looks at the account, the file, the drop-in, the live sysctl, the sysctl file and the certificate. Each piece on its own.

## Example: the set

Only use a disposable VM with rescue console access and key login as a sudo user. This change persists and can lock you out on reload or reboot. Do not reload SSH. OpenSSL can overwrite the key without asking. Use only the dedicated practice paths and stop if they contain unrelated material.

```sh
getent group studyops >/dev/null || sudo groupadd studyops
id studyweb >/dev/null 2>&1 || sudo useradd -m -s /usr/sbin/nologin -G studyops studyweb
sudo usermod -s /usr/sbin/nologin -aG studyops studyweb
sudo chown root:studyops /srv/study-app/api.env
sudo chmod 640 /srv/study-app/api.env
(
set -e
sudo awk '/^[[:space:]]*(#|$)/ {next} {ok=(tolower($1)=="include" && $2=="/etc/ssh/sshd_config.d/*.conf"); exit} END {exit !ok}' /etc/ssh/sshd_config
sudo tee /etc/ssh/sshd_config.d/00-study-lab.conf >/dev/null <<'EOF'
PasswordAuthentication no
PermitRootLogin no
EOF
sudo /usr/sbin/sshd -t
mkdir -p ~/study-lab
sudo /usr/sbin/sshd -T > ~/study-lab/ssh-effective.txt
grep -Fx 'passwordauthentication no' ~/study-lab/ssh-effective.txt
grep -Fx 'permitrootlogin no' ~/study-lab/ssh-effective.txt
)
sudo sysctl -w net.ipv4.conf.all.log_martians=1
printf '%s\n' 'net.ipv4.conf.all.log_martians = 1' | sudo tee /etc/sysctl.d/99-study-lab.conf >/dev/null
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y openssl
sudo mkdir -p /srv/study-tls
sudo openssl req -x509 -newkey rsa:2048 -nodes -keyout /srv/study-tls/study.key -out /srv/study-tls/study.crt -days 30 -subj '/CN=study.lab'
sudo chown root:root /srv/study-tls/study.key /srv/study-tls/study.crt
sudo chmod 600 /srv/study-tls/study.key
sudo chmod 644 /srv/study-tls/study.crt
```
