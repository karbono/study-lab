"""The small answer disc that lets a system install or start by itself, without questions.

Cloud images read a disc called CIDATA (cloud-init). The installers of Red Hat, AlmaLinux, Rocky,
CentOS, Oracle and Fedora read one called OEMDRV (kickstart). It only holds the public key of the app.
"""
import json
import struct
import time

BLOCK = 2048
TOOLS = ("firewalld","lvm2","curl","tar","nano","bash-completion","man-db","git","python3")


def _both(n,size):
    return struct.pack("<I" if size==4 else "<H",n)+struct.pack(">I" if size==4 else ">H",n)


def _record(name,sector,length,folder):
    now = time.gmtime()
    raw = struct.pack("BB",0,0)+_both(sector,4)+_both(length,4)+bytes([now.tm_year-1900,*now[1:6],0,2 if folder else 0,0,0])+_both(1,2)+bytes([len(name)])+name
    raw += b"\0"*(len(raw)%2)
    return bytes([len(raw)])+raw[1:]


def iso(label,files):
    """A plain ISO 9660 image with a few files in its root. Linux shows their names in lower case."""
    first,at,records,body = 21,21,[],b""
    for name,data in sorted(files.items()):
        stored = name.upper()+("" if "." in name else ".")+";1"
        records.append(_record(stored.encode("ascii"),at,len(data),False))
        body += data+b"\0"*(-len(data)%BLOCK)
        at = first+len(body)//BLOCK
    root = lambda name: _record(name,20,BLOCK,True)
    folder = root(b"\0")+root(b"\1")+b"".join(records)
    if len(folder)>BLOCK or len(label)>32:
        raise ValueError("Too much for a small disc")
    pad = lambda text,size: text.encode("ascii").ljust(size)
    date = time.strftime("%Y%m%d%H%M%S00",time.gmtime()).encode()+b"\0"
    never = b"0"*16+b"\0"
    volume = (b"\1CD001\1\0"+pad("LINUX",32)+pad(label,32)+b"\0"*8+_both(at,4)+b"\0"*32+_both(1,2)*2+_both(BLOCK,2)+_both(10,4)
              +struct.pack("<II",18,0)+struct.pack(">II",19,0)+root(b"\0")+pad("",128*4)+pad("",37*3)+date*2+never*2+b"\1\0")
    table = lambda order: struct.pack(order+"BBIH",1,0,20,1)+b"\0\0"
    blocks = [volume,b"\xffCD001\1",table("<"),table(">"),folder]
    return b"\0"*BLOCK*16+b"".join(x.ljust(BLOCK,b"\0") for x in blocks)+body


def cloud(key):
    """cloud-init: the user of the app, its key and the agent that tells Proxmox the address."""
    user = {"users":[{"name":"study","shell":"/bin/bash","lock_passwd":True,"sudo":"ALL=(ALL) NOPASSWD:ALL","ssh_authorized_keys":[key]}],
            "ssh_pwauth":False,"package_update":True,"packages":["qemu-guest-agent"],"runcmd":["systemctl enable --now qemu-guest-agent || systemctl start qemu-guest-agent"]}
    return iso("CIDATA",{"user-data":("#cloud-config\n"+json.dumps(user)+"\n").encode(),"meta-data":b'{"instance-id":"study-lab","local-hostname":"lab"}\n'})


KICKSTART = '''# Study Lab: nobody has to answer anything
text
cdrom
lang en_US.UTF-8
keyboard us
timezone UTC --utc
network --bootproto=dhcp --activate --hostname=lab
rootpw --lock
user --name=study --groups=wheel --lock --shell=/bin/bash
sshkey --username=study "%(key)s"
selinux --enforcing
firewall --enabled --service=ssh
firstboot --disable
ignoredisk --only-use=sda
zerombr
clearpart --all --initlabel --drives=sda
autopart --type=lvm
bootloader --location=mbr
services --enabled=sshd
poweroff
%%packages --ignoremissing
@core
qemu-guest-agent
cronie
policycoreutils-python-utils
%(tools)s
%%end
%%post
echo 'study ALL=(ALL) NOPASSWD: ALL' > /etc/sudoers.d/study-lab; chmod 440 /etc/sudoers.d/study-lab
systemctl enable qemu-guest-agent crond firewalld
. /etc/os-release
if [ "$ID" = rhel ]; then
  # Without a subscription there are no repositories: the disc it was installed from is one.
  mkdir -p /mnt/dvd
  echo '/dev/sr0 /mnt/dvd iso9660 ro,nofail,x-systemd.automount 0 0' >> /etc/fstab
  for part in BaseOS AppStream; do
    printf '[dvd-%%s]\\nname=DVD %%s\\nbaseurl=file:///mnt/dvd/%%s\\nenabled=1\\ngpgcheck=1\\ngpgkey=file:///etc/pki/rpm-gpg/RPM-GPG-KEY-redhat-release\\n' $part $part $part
  done > /etc/yum.repos.d/dvd.repo
fi
%%end
'''


def kickstart(key):
    return iso("OEMDRV",{"ks.cfg":(KICKSTART%dict(key=key,tools="\n".join(TOOLS))).encode()})
