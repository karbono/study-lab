# Machines / Máquinas

## English

Choose the **system** and the **software** and Study Lab does the rest: it makes the machine, installs everything without asking and connects it. From then on your exercises are prepared and checked there. Everything can be done from the web, in **Practise → Machines**, or from the terminal.

| | On this computer | On your Proxmox | One you already have |
| --- | --- | --- | --- |
| How | [Vagrant](#on-this-computer) with VirtualBox, VMware, Parallels or libvirt | [Its address and entering once](#on-your-proxmox) | SSH address and a private key, password or command |
| Systems | AlmaLinux, Rocky, CentOS Stream, Fedora, Debian, Ubuntu | The same, **your ISOs** or any cloud image | Any Linux with SSH |
| Software | Yes | Yes | Yes, with `dnf` or `apt` |
| Clean state | `vagrant snapshot` | A button | — |

### Software

There are 36 to choose from: Docker, Podman, Kubernetes, Nginx, Apache, PostgreSQL, MariaDB, Redis, MongoDB, Ansible, OpenTofu, Jenkins, GitLab, Gitea, n8n, Vault, Grafana, Prometheus, WordPress, Nextcloud, Keycloak, Python, Node.js, Java, Go, Julia and more. The page puts first what your course talks about, and shows the address and the password of each application.

What is not in the list can be installed too: packages of the system, any container image or your own script.

1. In **Practise → Machines**, choose a route below and find the host.
2. Verify its fingerprint in a trusted console. Search the list by name and select **Use this one**.
3. For Linux, choose an IP, verify the SSH fingerprint and use a private key, password or the command shown. [Machine guide](../providers/README.md#connect-your-machine-from-the-web).

| Where it runs | Choose in Machines | Next step |
| --- | --- | --- |
| Proxmox VE | On my Proxmox | Verify the fingerprint and pick a VM or LXC. Use **Prepare and connect** only to enable creation |
| vCenter, vSphere, ESXi, Nutanix AHV, XCP-ng, XenServer, oVirt, OLVM, RHV | Virtualisation platform | Select the service and verify its certificate |
| Hyper-V | Virtualisation platform | Check SSH on Windows and use a local or domain account |
| OpenStack | Virtualisation platform | Enter the Keystone and Nova URLs and verify both fingerprints |
| KVM/libvirt, VirtualBox, VMware Workstation or Fusion | Machines on another host | Connect the Linux host over SSH and browse the list |
| Docker, Podman, Proxmox LXC, LXD, Incus, Kubernetes, OpenShift, k3s | Machines on another host | Connect the host that manages them and select a container |
| AWS, Azure, Google Cloud, Hetzner, DigitalOcean, Oracle Cloud, OVH | Any other machine | Open the address and user guide, select the provider and use the image key |
| WSL 2, Multipass, UTM, OrbStack or any Linux with SSH | Any other machine | Open the guide, find the IP and check that Study Lab can reach it |
| Local computer without guests | The one from Study Lab or A new one on this computer | Follow the Docker or Vagrant command on screen |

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

Before entering passwords or keys, open Study Lab over HTTPS or on `localhost` on the same computer. The fingerprint only protects the connection from Study Lab to Proxmox.

Version 8.4 or newer, and a network with DHCP. In **Practise → Machines → On my Proxmox** write its address, compare its fingerprint and enter once with an administrator. Study Lab uses the password then and does not keep it. [Step by step](../providers/README.md#on-my-proxmox).

If you prefer not to write the password in the web, copy `proxmox.sh` to the server and run it there as root, once. It does the same:

```sh
bash proxmox.sh
```

It makes no machine. It creates a folder for the images and a user that can only touch the pool `study-lab`, and ends with one line: paste it in **Practise → Machines → On my Proxmox**.

- **Official images.** They are downloaded once and checked with the sum their distribution publishes.
- **Your ISOs.** The DVDs of RHEL, AlmaLinux, Rocky, CentOS, Oracle Linux and Fedora Server install by themselves in 10 to 20 minutes. RHEL works without a subscription, with the packages of its own disc. Any other ISO, Windows included, starts for you to install it in its console. Study Lab only checks exercises on Linux.
- **What it touches.** Only the machines it made. It can read your other ISOs, not change them.
- **Options:** `STORAGE=local-lvm BRIDGE=vmbr0 VLAN=5 HOST=192.0.2.5 bash proxmox.sh`.
- **Take the access away:** `bash proxmox.sh --revoke`. It deletes no machine.

**Machines you already have there** can be used too: choose one from the list and Study Lab fills in its address.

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
| Cómo | [Vagrant](#en-este-ordenador) con VirtualBox, VMware, Parallels o libvirt | [Su dirección y entrar una vez](#en-tu-proxmox) | Dirección SSH y clave privada, contraseña u orden |
| Sistemas | AlmaLinux, Rocky, CentOS Stream, Fedora, Debian, Ubuntu | Los mismos, **tus ISOs** o cualquier imagen cloud | Cualquier Linux con SSH |
| Software | Sí | Sí | Sí, con `dnf` o `apt` |
| Estado limpio | `vagrant snapshot` | Un botón | — |

### Software

Hay 36 para elegir: Docker, Podman, Kubernetes, Nginx, Apache, PostgreSQL, MariaDB, Redis, MongoDB, Ansible, OpenTofu, Jenkins, GitLab, Gitea, n8n, Vault, Grafana, Prometheus, WordPress, Nextcloud, Keycloak, Python, Node.js, Java, Go, Julia y más. La página pone primero lo que trata tu curso, y enseña la dirección y la contraseña de cada aplicación.

Lo que no esté en la lista también se puede instalar: paquetes del sistema, cualquier imagen de contenedor o tu propio script.

1. En **Practicar → Máquinas**, elige una fila de la tabla y pulsa **Buscar**.
2. Compara la huella con la consola de confianza. En la lista, busca por nombre y pulsa **Usar esta**.
3. Para Linux, elige una IP, verifica la huella SSH y conecta con una clave privada, contraseña o la orden de la web. [Guía de máquinas](../providers/README.md#conecta-tu-máquina-desde-la-web).

| Dónde está | Qué eliges en Máquinas | Siguiente paso |
| --- | --- | --- |
| Proxmox VE | En mi Proxmox | Comprueba la huella y elige una VM o LXC. Solo usa **Preparar y conectar** si quieres crear máquinas |
| vCenter, vSphere, ESXi, Nutanix AHV, XCP-ng, XenServer, oVirt, OLVM, RHV | Plataforma de virtualización | Elige el servicio y confirma el certificado |
| Hyper-V | Plataforma de virtualización | Comprueba SSH en Windows y entra con tu cuenta de dominio o local |
| OpenStack | Plataforma de virtualización | Copia las direcciones de Keystone y Nova y confirma ambas huellas |
| KVM/libvirt, VirtualBox, VMware Workstation o Fusion | Máquinas en otro equipo | Conecta el anfitrión Linux con SSH y consulta la lista |
| Docker, Podman, LXC de Proxmox, LXD, Incus, Kubernetes, OpenShift, k3s | Máquinas en otro equipo | Conecta el equipo que los gestiona y elige el contenedor |
| AWS, Azure, Google Cloud, Hetzner, DigitalOcean, Oracle Cloud, OVH | Cualquier otra máquina | Despliega la ayuda de dirección y usuario, elige proveedor y usa la clave de la imagen |
| WSL 2, Multipass, UTM, OrbStack o cualquier Linux con SSH | Cualquier otra máquina | Abre la ayuda, localiza la IP y comprueba que se llega desde Study Lab |
| Equipo local sin máquinas | La de Study Lab o Una nueva en este ordenador | Sigue la orden para Docker o Vagrant que aparece en pantalla |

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

Antes de escribir contraseñas o claves, abre Study Lab por HTTPS o en `localhost` en el mismo ordenador. La huella solo protege la conexión entre Study Lab y Proxmox.

Versión 8.4 o posterior, y una red con DHCP. En **Practicar → Máquinas → En mi Proxmox** escribe su dirección, compara su huella y entra una vez con un administrador. Study Lab usa la contraseña en ese momento y no la guarda. [Paso a paso](../providers/README.md#en-mi-proxmox).

Si prefieres no escribir la contraseña en la web, copia `proxmox.sh` al servidor y ejecútalo allí como root, una sola vez. Hace lo mismo:

```sh
bash proxmox.sh
```

No crea ninguna máquina. Prepara una carpeta para las imágenes y un usuario que solo puede tocar el grupo `study-lab`, y termina con una línea: pégala en **Practicar → Máquinas → En mi Proxmox**.

- **Imágenes oficiales.** Se descargan una vez y se comprueban con la suma que publica su distribución.
- **Tus ISOs.** Los DVD de RHEL, AlmaLinux, Rocky, CentOS, Oracle Linux y Fedora Server se instalan solos en 10 a 20 minutos. RHEL funciona sin suscripción, con los paquetes de su propio disco. Cualquier otra ISO, también Windows, arranca para que la instales en su consola. Study Lab solo corrige ejercicios en Linux.
- **Qué toca.** Solo las máquinas que ha creado. Tus otras ISOs las puede leer, no cambiar.
- **Opciones:** `STORAGE=local-lvm BRIDGE=vmbr0 VLAN=5 HOST=192.0.2.5 bash proxmox.sh`.
- **Quitarle el acceso:** `bash proxmox.sh --revoke`. No borra ninguna máquina.

**Las máquinas que ya tienes ahí** también valen: elige una de la lista y Study Lab escribe su dirección.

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
