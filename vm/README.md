# Machines / Máquinas

## English

Choose the **system** and the **software** and Study Lab does the rest: it makes the machine, installs everything without asking and connects it. From then on your exercises are prepared and checked there. Everything can be done from the web, in **Practise → Machines**, or from the terminal.

| | On this computer | On your Proxmox | One you already have |
| --- | --- | --- | --- |
| How | [Vagrant](#on-this-computer) with VirtualBox, VMware, Parallels or libvirt | [One script](#on-your-proxmox), once | An address and a line to paste |
| Systems | AlmaLinux, Rocky, CentOS Stream, Fedora, Debian, Ubuntu | The same, **your ISOs** or any cloud image | Any Linux with SSH |
| Software | Yes | Yes | Yes, with `dnf` or `apt` |
| Clean state | `vagrant snapshot` | A button | — |

### Software

There are 36 to choose from: Docker, Podman, Kubernetes, Nginx, Apache, PostgreSQL, MariaDB, Redis, MongoDB, Ansible, OpenTofu, Jenkins, GitLab, Gitea, n8n, Vault, Grafana, Prometheus, WordPress, Nextcloud, Keycloak, Python, Node.js, Java, Go, Julia and more. The page puts first what your course talks about, and shows the address and the password of each application.

What is not in the list can be installed too: packages of the system, any container image or your own script.

### On this computer

1. Install [Vagrant](https://developer.hashicorp.com/vagrant/install) and [VirtualBox](https://www.virtualbox.org/wiki/Downloads) (or VMware, Parallels or libvirt).
2. Choose the machines in the web. If you choose nothing, there is one with AlmaLinux 10, compatible with RHEL 10.
3. With Study Lab running:

```sh
cd vm
vagrant up
vagrant snapshot save clean
```

| To | Run |
| --- | --- |
| Enter | `vagrant ssh lab1` |
| Go back to the clean state | `vagrant snapshot restore clean --no-provision` |
| Stop or start | `vagrant halt` / `vagrant up` |
| Delete them | `vagrant destroy` |

They bring a spare 5 GB disk, except with Parallels.

### On your Proxmox

Version 8.4 or newer, and a network with DHCP. Copy `proxmox.sh` to the server and run it there as root, once:

```sh
bash proxmox.sh
```

It makes no machine. It creates a folder for the images and a user that can only touch the pool `study-lab`, and ends with one line: paste it in **Practise → Machines → On my Proxmox**.

- **Official images.** They are downloaded once and checked with the sum their distribution publishes.
- **Your ISOs.** The DVDs of RHEL, AlmaLinux, Rocky, CentOS, Oracle Linux and Fedora Server install by themselves in 10 to 20 minutes. RHEL works without a subscription, with the packages of its own disc. Any other ISO, Windows included, starts for you to install it in its console. Study Lab only checks exercises on Linux.
- **What it touches.** Only the machines it made. It can read your other ISOs, not change them.
- **Options:** `STORAGE=local-lvm BRIDGE=vmbr0 VLAN=5 HOST=192.0.2.5 bash proxmox.sh`.
- **Take the access away:** `bash proxmox.sh --revoke`. It deletes no machine.

If you connected it with an older version, run the script again and paste the new line.

### From the terminal

In the folder of Study Lab. In Windows, `.\study.cmd` instead of `./study`.

```sh
./study create web --system debian-13 --software docker,grafana         # on your Proxmox
./study create db --on vagrant --system rocky-9 --software postgresql   # on this computer
./study create r1 --iso rhel-10.2                                       # from one of your ISOs
./study install web --packages "htop jq"                                # on any connected machine
cat script.sh | ./study install web --script -                          # with your own script
./study list
./study clean web
./study --help
```

## Español

Eliges el **sistema** y el **software**, y Study Lab hace el resto: crea la máquina, lo instala todo sin preguntar y la conecta. Desde ese momento tus ejercicios se preparan y se comprueban ahí. Se puede hacer todo desde la web, en **Practicar → Máquinas**, o desde la terminal.

| | En este ordenador | En tu Proxmox | Una que ya tienes |
| --- | --- | --- | --- |
| Cómo | [Vagrant](#en-este-ordenador) con VirtualBox, VMware, Parallels o libvirt | [Un script](#en-tu-proxmox), una vez | Una dirección y una línea para pegar |
| Sistemas | AlmaLinux, Rocky, CentOS Stream, Fedora, Debian, Ubuntu | Los mismos, **tus ISOs** o cualquier imagen cloud | Cualquier Linux con SSH |
| Software | Sí | Sí | Sí, con `dnf` o `apt` |
| Estado limpio | `vagrant snapshot` | Un botón | — |

### Software

Hay 36 para elegir: Docker, Podman, Kubernetes, Nginx, Apache, PostgreSQL, MariaDB, Redis, MongoDB, Ansible, OpenTofu, Jenkins, GitLab, Gitea, n8n, Vault, Grafana, Prometheus, WordPress, Nextcloud, Keycloak, Python, Node.js, Java, Go, Julia y más. La página pone primero lo que trata tu curso, y enseña la dirección y la contraseña de cada aplicación.

Lo que no esté en la lista también se puede instalar: paquetes del sistema, cualquier imagen de contenedor o tu propio script.

### En este ordenador

1. Instala [Vagrant](https://developer.hashicorp.com/vagrant/install) y [VirtualBox](https://www.virtualbox.org/wiki/Downloads) (o VMware, Parallels o libvirt).
2. Elige las máquinas en la web. Si no eliges nada, hay una con AlmaLinux 10, compatible con RHEL 10.
3. Con Study Lab en marcha:

```sh
cd vm
vagrant up
vagrant snapshot save clean
```

| Para | Ejecuta |
| --- | --- |
| Entrar | `vagrant ssh lab1` |
| Volver al estado limpio | `vagrant snapshot restore clean --no-provision` |
| Apagar o encender | `vagrant halt` / `vagrant up` |
| Borrarlas | `vagrant destroy` |

Traen un disco libre de 5 GB, salvo con Parallels.

### En tu Proxmox

Versión 8.4 o posterior, y una red con DHCP. Copia `proxmox.sh` al servidor y ejecútalo allí como root, una sola vez:

```sh
bash proxmox.sh
```

No crea ninguna máquina. Prepara una carpeta para las imágenes y un usuario que solo puede tocar el grupo `study-lab`, y termina con una línea: pégala en **Practicar → Máquinas → En mi Proxmox**.

- **Imágenes oficiales.** Se descargan una vez y se comprueban con la suma que publica su distribución.
- **Tus ISOs.** Los DVD de RHEL, AlmaLinux, Rocky, CentOS, Oracle Linux y Fedora Server se instalan solos en 10 a 20 minutos. RHEL funciona sin suscripción, con los paquetes de su propio disco. Cualquier otra ISO, también Windows, arranca para que la instales en su consola. Study Lab solo corrige ejercicios en Linux.
- **Qué toca.** Solo las máquinas que ha creado. Tus otras ISOs las puede leer, no cambiar.
- **Opciones:** `STORAGE=local-lvm BRIDGE=vmbr0 VLAN=5 HOST=192.0.2.5 bash proxmox.sh`.
- **Quitarle el acceso:** `bash proxmox.sh --revoke`. No borra ninguna máquina.

Si lo conectaste con una versión anterior, vuelve a ejecutar el script y pega la línea nueva.

### Desde la terminal

En la carpeta de Study Lab. En Windows, `.\study.cmd` en vez de `./study`.

```sh
./study create web --system debian-13 --software docker,grafana         # en tu Proxmox
./study create db --on vagrant --system rocky-9 --software postgresql   # en este ordenador
./study create r1 --iso rhel-10.2                                       # desde una de tus ISOs
./study install web --packages "htop jq"                                # en cualquier máquina conectada
cat script.sh | ./study install web --script -                          # con tu propio script
./study list
./study clean web
./study --help
```
