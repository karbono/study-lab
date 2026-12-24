# Virtual machines / Máquinas virtuales

## English

Full machines for what a container cannot do: disks, services, SELinux, firewall, reboots. They connect themselves to Study Lab.

1. Install [Vagrant](https://developer.hashicorp.com/vagrant/install) and [VirtualBox](https://www.virtualbox.org/wiki/Downloads) (or VMware, Parallels or libvirt).
2. With Study Lab running:

```sh
cd vm
vagrant up
vagrant snapshot save clean
```

They are AlmaLinux 10, compatible with RHEL 10, with a spare 5 GB disk. The web shows them under **Practise → Machines** and your exercises are prepared and checked there.

| To | Run |
| --- | --- |
| Enter | `vagrant ssh lab1` |
| Go back to the clean state | `vagrant snapshot restore clean --no-provision` |
| Stop or start | `vagrant halt` / `vagrant up` |
| Delete them | `vagrant destroy` |
| Have two | `LAB_MACHINES=2 vagrant up` |
| Use Debian | `LAB_BOX=bento/debian-13 vagrant up` |

On Windows PowerShell set variables first: `$env:LAB_MACHINES=2`.

### On your Proxmox

Version 8.1 or newer. Copy `proxmox.sh` to the server and run it there as root, once:

```sh
bash proxmox.sh
```

It downloads the official AlmaLinux 10 image, checks it, makes a template and creates a user that can only touch the pool `study-lab`. It ends with one line: paste it in **Practise → Machines → On my Proxmox**. From then on you create, start, clean and delete machines from the web. The app only touches the ones it made.

- Choose the storage, the network or the address: `STORAGE=local-lvm BRIDGE=vmbr0 HOST=192.0.2.5 bash proxmox.sh`. Your network needs DHCP.
- Take the access away: `bash proxmox.sh --revoke`. Then delete the template from the Proxmox web if you do not want it.

## Español

Máquinas completas para lo que un contenedor no puede hacer: discos, servicios, SELinux, cortafuegos, reinicios. Se conectan solas a Study Lab.

1. Instala [Vagrant](https://developer.hashicorp.com/vagrant/install) y [VirtualBox](https://www.virtualbox.org/wiki/Downloads) (o VMware, Parallels o libvirt).
2. Con Study Lab en marcha:

```sh
cd vm
vagrant up
vagrant snapshot save clean
```

Son AlmaLinux 10, compatible con RHEL 10, con un disco libre de 5 GB. La web las muestra en **Practicar → Máquinas**, y tus ejercicios se preparan y se comprueban ahí.

| Para | Ejecuta |
| --- | --- |
| Entrar | `vagrant ssh lab1` |
| Volver al estado limpio | `vagrant snapshot restore clean --no-provision` |
| Apagar o encender | `vagrant halt` / `vagrant up` |
| Borrarlas | `vagrant destroy` |
| Tener dos | `LAB_MACHINES=2 vagrant up` |
| Usar Debian | `LAB_BOX=bento/debian-13 vagrant up` |

En PowerShell de Windows, pon antes las variables: `$env:LAB_MACHINES=2`.

### En tu Proxmox

Versión 8.1 o posterior. Copia `proxmox.sh` al servidor y ejecútalo allí como root, una sola vez:

```sh
bash proxmox.sh
```

Descarga la imagen oficial de AlmaLinux 10, la comprueba, crea una plantilla y un usuario que solo puede tocar el grupo `study-lab`. Termina con una línea: pégala en **Practicar → Máquinas → En mi Proxmox**. Desde ese momento creas, enciendes, limpias y borras máquinas desde la web. La app solo toca las que ha creado ella.

- Para elegir el almacenamiento, la red o la dirección: `STORAGE=local-lvm BRIDGE=vmbr0 HOST=192.0.2.5 bash proxmox.sh`. Tu red necesita DHCP.
- Para quitarle el acceso: `bash proxmox.sh --revoke`. Después borra la plantilla desde la web de Proxmox si no la quieres.
