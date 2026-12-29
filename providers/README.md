# Conectar máquinas / Connecting machines

[Español](#español) · [English](#english)

## Español

### Conecta tu máquina desde la web

No hace falta tocar ningún fichero. Abre **Practicar → Máquinas** y elige dónde está:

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
| Un firewall, un switch, una base de datos… | **Equipos**, más abajo en la misma página | Su dirección, usuario y contraseña |

#### En mi Proxmox

Antes de escribir contraseñas o claves, abre Study Lab por HTTPS o en `localhost` en el mismo ordenador. La huella solo protege la conexión entre Study Lab y Proxmox.

1. Escribe la dirección que usas en el navegador, por ejemplo `https://192.0.2.5:8006`, y pulsa **Buscarlo**.
2. Compara la huella con la de Proxmox: tu servidor → **Sistema → Certificados**.
3. Entra con un administrador, como `root@pam`. Si usas verificación en dos pasos, te pedirá el código. También vale un token de API: su identificador como usuario y su secreto como contraseña.
4. Elige el disco y la red, y pulsa **Preparar y conectar**. Desde ahí creas, enciendes, limpias y borras las máquinas de Study Lab.

Para usar una VM o un contenedor que **ya tienes** en Proxmox, pulsa **Usar esta** en la lista del paso 4. Study Lab lee su dirección, la escribe en **Cualquier otra máquina** y sigues ahí.

La contraseña se usa una vez y no se guarda. Queda un usuario, `study-lab@pve`, que solo puede tocar las máquinas creadas por Study Lab. Si prefieres no escribirla en la web, copia el fichero `vm/proxmox.sh` a tu Proxmox, ejecútalo allí como root con `bash proxmox.sh` y pega en la web la línea que escribe.

#### Plataforma de virtualización

1. En VMware usa vCenter o el propio ESXi (443), en Nutanix usa Prism Central (9440), en XCP-ng o XenServer el coordinador del grupo y en oVirt el servidor de gestión. Usa `[IPv6]:puerto` si hace falta.
2. En Hyper-V abre **Activar SSH en Windows** y sigue los pasos en PowerShell como administrador. Comprueba la huella con la orden que muestra la página. Inicia sesión con contraseña o clave y una cuenta que pueda consultar Hyper-V, por ejemplo `DOMINIO\ana`.
3. En OpenStack copia desde Horizon las dos direcciones HTTPS, con puerto y ruta (por ejemplo `/v3` y `/v2.1`). Confirma los dos certificados. Indica un proyecto del mismo dominio que tu usuario.
4. Si el certificado es propio, compara la huella SHA-256 en una consola de confianza. Si cambia, para y pregunta al administrador. Con doble factor, usa el código de Proxmox o una cuenta de consulta compatible. También puedes conectar directamente la máquina por SSH.
5. Pulsa **Usar esta** y elige la IP accesible desde Study Lab. Si falta, abre la consola de la máquina y ejecuta `hostname -I`. Comprueba VMware Tools o el agente del invitado. Si está apagada, enciéndela en su plataforma.

Consultar la lista solo lee nombres, estados y direcciones. La sesión de Proxmox caduca a los 15 minutos. Preparar Proxmox crea permisos y renueva la credencial de Study Lab. Usa un entorno de prácticas dedicado.

#### Un contenedor

Un contenedor no suele tener SSH, así que Study Lab entra a través del equipo donde corre.

1. Conecta ese equipo en **Cualquier otra máquina**. Para Kubernetes u OpenShift, uno donde ya funcione `kubectl` u `oc`.
2. En su ficha pulsa **Ver lo que tiene dentro**. También salen KVM, VirtualBox y las máquinas encendidas que muestra `vmrun list`.
3. Pulsa **Usar esta**.

El contenedor necesita `bash`. Sirve para ficheros, usuarios, paquetes y programas. Para servicios, discos o SELinux hace falta una máquina virtual.

#### Cualquier otra máquina

1. Escribe su dirección, el puerto SSH (casi siempre 22) y el usuario, y pulsa **Buscarla**.
2. Compara la huella y elige cómo entrar:
   - **Con la contraseña.** Se usa una vez para dejar la clave de Study Lab y no se guarda.
   - **Con una orden.** La copias, la pegas en la máquina y pulsas **Hecho, conectar**. Crea el usuario `study` con permisos de administrador.

Usa solo máquinas de práctica: los ejercicios cambian usuarios, servicios y discos.

**Clave privada y salto SSH**

Usa HTTPS o localhost en una instalación de confianza. Compara la huella antes de enviar nada. En **Con mi clave privada** elige el fichero OpenSSH o PEM y escribe la frase si tiene. Study Lab lo procesa en memoria con OpenSSH y añade su propia clave pública al usuario. No guarda tu fichero ni tu contraseña. Si root no acepta contraseñas, prueba con el usuario de la imagen. Sin permisos de administrador puedes practicar con ficheros.

Para un salto, conecta primero el equipo intermedio. En el destino elige **Conectar a través de**. El intermedio necesita `ssh-keyscan` y autorización de reenvío. El administrador puede cambiar el prefijo `restrict` de la clave pública de Study Lab en `authorized_keys` por `restrict,port-forwarding,permitopen="192.0.2.10:22"`, usando la dirección y el puerto exactos del destino. En la configuración de sshd, limita esa cuenta de salto con `AllowTcpForwarding local` para impedir túneles inversos. Verifica también la huella del destino.

En la nube permite TCP 22 solo desde Study Lab y usa el usuario indicado en la ayuda de tu proveedor. Para contenedores necesitas permiso de ejecución y Bash. Sin systemd los ejercicios de servicios se quedan en papel. Para discos y SELinux usa una VM.

**Pruebas.** SSH y el salto se han probado con servidores locales temporales. Las plataformas, PowerShell, los motores de contenedores y las herramientas de virtualización se han probado con simuladores. Las indicaciones para nubes y equipos locales son guías, sin pruebas en esas cuentas.

#### Si no conecta

| Qué pasa | Qué mirar |
| --- | --- |
| No responde | Que esté encendida, con SSH abierto, y que se llegue a ella desde el ordenador donde corre Study Lab. Con Docker, `127.0.0.1` es el propio contenedor: usa la dirección de tu red |
| No acepta la contraseña | Muchos Linux no dejan entrar a `root` con contraseña. Usa otro usuario o la orden |
| Proxmox no sabe su dirección | La máquina está apagada o le falta `qemu-guest-agent`. Escríbela a mano |
| Ya no es la misma | Si la has vuelto a crear o has renovado el certificado, conéctala otra vez |

### Para administradores: perfiles y línea de órdenes

Lo que sigue solo hace falta para laboratorios de Kubernetes u OpenShift, o para manejar los perfiles sin la web.

`providers/` unifica los seis adaptadores de laboratorio de `study-lab` (`theory`, `ssh`, `docker`, `kubernetes`, `openshift` y `proxmox`) bajo una única CLI:

```sh
python3 -m providers <curso|perfil> <plan|preflight|status|prepare|check|cleanup> [--confirm <objetivo>:<accion>]
```

#### Variables para Proxmox

Se aceptan también con el prefijo antiguo `RHCSA_`, que tiene prioridad:
- `STUDY_PVE_URL` (p. ej. `https://pve.example.internal:8006`)
- `STUDY_PVE_NODE` (por defecto `proxmox`)
- `STUDY_PVE_TOKEN` (`user@realm!tokenid=secret`, siempre redactado en errores)
- `STUDY_PVE_CA` (ruta al certificado CA)
- `STUDY_PVE_UI` (URL base para enlaces noVNC)
- `STUDY_LAB_SNAPSHOT` (por defecto `clean`)

También incluye `read_conf(path)` para leer `KEY="value"` tipo `examples/lab.conf.example` sin ejecutar shell.

#### Resolución `<curso|perfil>` y seguridad

1. `theory` funciona offline sin perfil.
2. Si existe `<profiles>/<objetivo>.json`, se carga exigiendo directorio `0700` del usuario actual, fichero regular (sin symlinks), modo `0600` y `< 4 KiB` (`~/.config/study-lab/labs` o `STUDY_LAB_PROFILES`).
3. Si no hay perfil directo, se consulta `courses/<id>/course-meta.json` y `courses/<id>/pack.json` (`labProfile` / `labProvider` / `lab`).
4. `plan` es siempre offline y nunca lanza comandos reales.
5. `prepare` y `cleanup` exigen confirmación exacta `--confirm <objetivo>:<accion>` antes de contactar con ningún destino.
6. Para Proxmox API desde CLI puedes pasar `--conf /ruta/a/lab.conf` (o `STUDY_LAB_CONF`), `--vm vm1` y `--vm-action rollback`.

#### Ejemplos de perfiles

En `providers/examples/` hay plantillas listas para revisar y adaptar con destinos ficticios (`*.invalid` / `pve.example.internal`):
- `theory.json` — estudio offline sin infraestructura.
- `shell.json` — cuenta SSH sin privilegios (`~/.study-<id>/ready`).
- `linux.json` — VM Proxmox con monitor SSH de solo lectura (`qm config` / `qm status`).
- `linux-api.json` — VM Proxmox vía API REST (`labctl.Lab`).
- `containers.json` — contexto Docker aislado con imagen fijada por digest y sin volúmenes ni red.
- `kube.json` — namespace Kubernetes `study-<id>` con ConfigMap etiquetado.
- `ocp.json` — proyecto OpenShift `study-<id>` con ConfigMap etiquetado.
- `lab.conf.example` — configuración de ejemplo para Proxmox API.

## English

### Connect your machine from the web

There is no file to edit. Open **Practise → Machines** and choose where it is:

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
| A firewall, a switch, a database… | **Equipment**, further down on the same page | Its address, user and password |

#### On my Proxmox

Before entering passwords or keys, open Study Lab over HTTPS or on `localhost` on the same computer. The fingerprint only protects the connection from Study Lab to Proxmox.

1. Write the address you use in the browser, like `https://192.0.2.5:8006`, and press **Find it**.
2. Compare the fingerprint with the one in Proxmox: your server → **System → Certificates**.
3. Enter with an administrator, like `root@pam`. With two-step verification it asks for the code. An API token works too: its identifier as the user and its secret as the password.
4. Choose the disk and the network, and press **Prepare and connect**. From there you create, start, clean and delete the machines of Study Lab.

To use a VM or a container you **already have** in Proxmox, press **Use this one** in the list of step 4. Study Lab reads its address, writes it in **Any other machine**, and you go on there.

The password is used once and never kept. What stays is a user, `study-lab@pve`, that can only touch the machines made by Study Lab. If you prefer not to write it in the web, copy the file `vm/proxmox.sh` to your Proxmox, run it there as root with `bash proxmox.sh`, and paste in the web the line it prints.

#### Virtualisation platform

1. Use vCenter or standalone ESXi (443), Nutanix Prism Central (9440), the XCP-ng or XenServer pool coordinator, or the oVirt engine. Use `[IPv6]:port` when needed.
2. For Hyper-V, expand **Enable SSH in Windows** and follow the administrator PowerShell steps. Check the host key using the command shown. Use a password or key for a local or domain account allowed to query Hyper-V.
3. For OpenStack, copy both HTTPS URLs from Horizon including port and path (typically `/v3` and `/v2.1`). Check both certificates and choose a project in your user domain.
4. Verify SHA-256 in a trusted console, including for self-signed certificates. If it changes, stop and check with the administrator. For two-step sign-in, use the Proxmox code or a compatible read-only account. Direct SSH is also available.
5. Select **Use this one** and pick an IP reachable from Study Lab. If none appears, run `hostname -I` in the guest console and check VMware Tools or the guest agent. Start stopped machines in their own platform.

Listing reads names, states and addresses only. The Proxmox session expires after 15 minutes. Preparing Proxmox sets permissions and replaces the Study Lab credential. Use a dedicated practice environment.

#### A container

A container usually has no SSH, so Study Lab enters through the computer that runs it.

1. Connect that computer in **Any other machine**. For Kubernetes or OpenShift, one where `kubectl` or `oc` already works.
2. On its card press **See what is inside**. The same list includes KVM, VirtualBox and running VMware Workstation guests.
3. Press **Use this one**.

The container needs `bash`. It is good for files, users, packages and programs. For services, disks or SELinux you need a virtual machine.

#### Any other machine

1. Write its address, the SSH port (almost always 22) and the user, and press **Find it**.
2. Compare the fingerprint, then choose a sign-in method.
   - **With the password.** It is used once to leave the key of Study Lab, and is not kept.
   - **With a command.** Copy it, paste it on the machine and press **Done, connect**. It creates the user `study` with administrator rights.

Use practice machines only: the exercises change users, services and disks.

**Private key and SSH jump**

Use HTTPS or localhost on a trusted installation. Verify the fingerprint before submitting anything. Under **With my private key**, choose an OpenSSH or PEM file and supply its passphrase if needed. Study Lab processes it in memory with OpenSSH and adds its own public key to the account. It keeps neither your file nor your password. If root cannot sign in with a password, try the image user. File exercises work without administrator rights.

Connect the jump host first and choose **Connect through** on the destination. The jump host needs `ssh-keyscan` and forwarding permission. Its administrator can replace the `restrict` prefix on the Study Lab public key in `authorized_keys` with `restrict,port-forwarding,permitopen="192.0.2.10:22"`, using the exact destination and port. Set `AllowTcpForwarding local` for that jump account in sshd to prevent reverse tunnels. Verify the destination host key too.

For cloud machines allow TCP 22 only from Study Lab and use the account in the provider guide. Containers require permission to execute commands and Bash. Service exercises stay on paper without systemd. Use a VM for disks and SELinux.

**Test coverage.** SSH and jump connections used temporary local servers. Platform APIs, PowerShell, container engines and virtualisation commands used simulators. Cloud and desktop instructions are guides without live account tests.

#### If it does not connect

| What happens | What to check |
| --- | --- |
| It does not answer | That it is on, with SSH open, and reachable from the computer where Study Lab runs. With Docker, `127.0.0.1` is the container itself: use the address in your network |
| It does not accept the password | Many Linux systems do not let `root` in with a password. Use another user, or the command |
| Proxmox does not know its address | The machine is off, or `qemu-guest-agent` is missing. Write it by hand |
| It is not the same one | If you made it again, or renewed the certificate, connect it once more |

### For administrators: profiles and command line

The rest is only needed for Kubernetes or OpenShift labs, or to use the profiles without the web.

`providers/` unifies all six `study-lab` lab adapters (`theory`, `ssh`, `docker`, `kubernetes`, `openshift`, and `proxmox`) behind one CLI:

```sh
python3 -m providers <course|profile> <plan|preflight|status|prepare|check|cleanup> [--confirm <target>:<action>]
```

- **Proxmox**: set `STUDY_PVE_URL`, `STUDY_PVE_NODE`, `STUDY_PVE_TOKEN`, `STUDY_PVE_CA`, `STUDY_PVE_UI` and `STUDY_LAB_SNAPSHOT`. Tokens are redacted in every error.
- **Course resolution**: checks `theory`, private profiles under `~/.config/study-lab/labs/<id>.json` (`0700`/`0600`, no symlinks), and finally `courses/<id>/course-meta.json` / `pack.json`.
- **Safe execution**: `plan` is strictly offline; `prepare` and `cleanup` require `--confirm <target>:<action>`; Docker enforces `--pull=never --network=none --read-only --cap-drop=ALL`; SSH enforces `BatchMode=yes` and `StrictHostKeyChecking=yes`; Kubernetes/OpenShift patch only owned `study.lab` ConfigMaps with conditional `uid`/`resourceVersion` tests.
- **Never commit secrets**: use `providers/examples/` templates with placeholder addresses only (`pve.example.internal`, `*.invalid`).

## Referencias oficiales / Official references

| Plataforma / Platform | Documentación / Documentation |
| --- | --- |
| Proxmox | [API](https://pve.proxmox.com/pve-docs/api-viewer/) · [pct](https://github.com/proxmox/pve-docs/blob/master/generated/pct.1-synopsis.adoc) |
| vSphere / ESXi | [PropertyCollector](https://developer.broadcom.com/xapis/vsphere-web-services-api/latest/vmodl.query.PropertyCollector.html) |
| Nutanix | [Prism v3](https://www.nutanix.dev/lab_content/php-api-lab-v3/contents/intro.html) |
| XenServer / XCP-ng | [XAPI](https://xapi-project.github.io/new-docs/xen-api/wire-protocol/index.html) |
| oVirt | [REST API](https://github.com/oVirt/ovirt-engine/blob/master/backend/manager/modules/restapi/README.adoc) |
| Hyper-V | [OpenSSH](https://learn.microsoft.com/en-us/windows-server/administration/openssh/openssh_install_firstuse) · [Get-VM](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vm) · [Get-VMNetworkAdapter](https://learn.microsoft.com/en-us/powershell/module/hyper-v/get-vmnetworkadapter) |
| OpenStack | [Keystone](https://docs.openstack.org/api-ref/identity/v3/) · [Nova](https://docs.openstack.org/api-ref/compute/) |
| SSH | [OpenSSH](https://man.openbsd.org/ssh_config) · [virsh](https://www.libvirt.org/manpages/virsh.html) · [VBoxManage](https://docs.oracle.com/en/virtualization/virtualbox/7.2/user/vboxmanage.html) |
| Containers | [Docker](https://docs.docker.com/reference/cli/docker/container/exec/) · [Podman](https://docs.podman.io/en/latest/markdown/podman-exec.1.html) · [Incus](https://linuxcontainers.org/incus/docs/main/instance-exec/) · [LXD](https://canonical.com/lxd/docs/latest/reference/manpages/lxc/exec/) · [kubectl](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_exec/) · [OpenShift](https://docs.redhat.com/en/documentation/red_hat_openshift_service_on_aws/4/html/nodes/working-with-containers) |
