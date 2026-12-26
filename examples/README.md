# Ejemplos / Examples

## Linux con las manos · Linux, hands on

**ES** · Un curso pequeño y original: 9 capítulos y 9 ejercicios que la app prepara y corrige en una [máquina de prácticas](../README.es.md#practica-en-máquinas-de-verdad). Entra en **Crear curso**, elige **Ejemplo · linux-es**, sigue los pasos y publica. Siete funcionan en la máquina que trae Study Lab. Los de servicios y discos piden una máquina virtual.

**EN** · A small original course: 9 chapters and 9 exercises that the app prepares and corrects on a [practice machine](../README.md#practise-on-real-machines). Open **Create course**, choose **Example · linux-en**, follow the steps and publish. Seven work on the machine that comes with Study Lab. Services and disks ask for a virtual machine.

`setup` leaves the starting point and `checks` says how it must end. Copy `linux-en/course.json` to write your own.

## Redes con equipos de verdad · Networks on real equipment

**ES** · Seis ejercicios originales: dos de FRRouting, dos de PostgreSQL con una tabla `study_lab`, uno de FortiGate y uno de un switch Cisco. Entra en **Crear curso** y elige **Ejemplo · networks-es**. Cada comprobación es una orden de solo lectura. Si el equipo no está conectado, la app muestra la orden para pegarla y corrige la pantalla que copies.

**EN** · Six original exercises: two for FRRouting, two for PostgreSQL with a `study_lab` table, one for FortiGate and one for a Cisco switch. Open **Create course** and choose **Example · networks-en**. Every check is a read-only command. If the equipment is not connected, the app shows the command to paste and grades the screen you copy.

## AWS en local con Moto · AWS locally with Moto

**ES** · Diez capítulos originales sobre el CLI de AWS contra Moto en la propia máquina (127.0.0.1:5000): identidad, IAM, una VPC, una instancia, un grupo de seguridad, un bucket privado y etiquetas. Entra en **Crear curso** y elige **Ejemplo · cloud-es**. Las comprobaciones son órdenes de solo lectura (`look` on aws). Hace falta el software AWS de la página de máquinas. No usa una cuenta de pago.

**EN** · Ten original chapters on the AWS CLI against Moto on the same machine (127.0.0.1:5000): identity, IAM, a VPC, an instance, a security group, a private bucket and tags. Open **Create course** and choose **Example · cloud-en**. Checks are read-only commands (`look` on aws). The AWS software from the machines page is required. It does not use a paid account.

## Endurecer un Linux propio · Hardening a Linux server of your own

**ES** · Diez capítulos originales para cerrar un Debian propio: cuentas, permisos, SSH, un borrador de nftables que no se carga, un informe de registro, actualizaciones y un certificado de laboratorio. Elige **Ejemplo · security-es**. No hay ataques: solo defensa. El cortafuegos se escribe en un fichero y no se aplica, para no cortar SSH.

**EN** · Ten original chapters for tightening a Debian server of your own: accounts, permissions, SSH, an nftables draft that is not loaded, a log report, updates and a lab certificate. Choose **Example · security-en**. There are no attacks: defence only. The firewall is written to a file and not applied, so SSH is not cut off.

## Kubernetes con k3s · Kubernetes with k3s

**ES** · Nueve capítulos y nueve ejercicios originales (`kubernetes-es`) pensados para un clúster k3s de un nodo (software `kubernetes`): Namespaces, Pods, Deployments, Services, ConfigMaps, PVC, sondas y límites, dos incidentes (selectores/Endpoints y `CrashLoopBackOff`) y un proyecto final con RBAC. `kubectl` se ejecuta como el alumno.

**EN** · Nine original chapters and nine labs (`kubernetes-en`) designed for a single-node k3s cluster (`kubernetes` software): Namespaces, Pods, Deployments, Services, ConfigMaps, PVCs, probes and limits, two incidents (selectors/Endpoints and `CrashLoopBackOff`), and a final RBAC web app project. `kubectl` runs as the learner.

## Automatización con Ansible y OpenTofu · Automation with Ansible and OpenTofu

**ES** · Nueve capítulos y nueve ejercicios originales (`automation-es`) usando Ansible en conexión local (inventario, plantillas Jinja2, handler de `systemd`, roles, incidente de playbook) y OpenTofu con `terraform_data` y `hashicorp/local` (estado, módulos con `for_each`, incidente de configuración y proyecto final combinando ambas herramientas). Las comprobaciones `on: "tofu"` siguen el contrato de `ENCARGO-2.md`.

**EN** · Nine original chapters and nine labs (`automation-en`) using local Ansible (inventory, Jinja2 templates, `systemd` handler, roles, broken playbook incident) and OpenTofu with `terraform_data` and `hashicorp/local` (state, `for_each` modules, configuration incident, and a combined final project). `on: "tofu"` checks follow the `ENCARGO-2.md` contract.

## Python desde cero · Python from scratch

**ES** · Nueve capítulos y nueve ejercicios originales en `python-es`. Entra en **Crear curso** y elige **Ejemplo · python-es**. Cada ejercicio ejecuta el programa del alumno con el tipo `program`, en su máquina, nunca como root, sin red y solo dentro de la carpeta del ejercicio. La salida se compara sin contar los espacios del final de la línea. Hay dos incidentes y un proyecto.

**EN** · Nine original chapters and nine exercises in `python-en`. Open **Create course** and choose **Example · python-en**. Each exercise runs the student's program with the `program` check, on their machine, never as root, without network and only inside the exercise folder. The output is compared without counting trailing spaces. There are two incidents and one project.

## SQL y PostgreSQL · SQL and PostgreSQL

**ES** · Nueve capítulos y nueve ejercicios originales en `sql-es`. Las comprobaciones son `query` sobre PostgreSQL, en el esquema `study_lab`. El alumno escribe con `psql`. La consulta de la prueba solo lee. Hay dos incidentes y un proyecto.

**EN** · Nine original chapters and nine exercises in `sql-en`. The checks are `query` on PostgreSQL, in the `study_lab` schema. The student writes with `psql`. The graded query only reads. There are two incidents and one project.

## Git, Docker y Compose · Git, Docker, and Compose

**ES** · Nueve capítulos y nueve ejercicios originales en `containers-es`. Git se mira con `look` sobre `git` (rama, etiqueta, log, remoto). Docker se mira con el contenedor en marcha y con `look` sobre `docker`. Si Docker no está, la aplicación lo dice: no se finge un contenedor. Hay dos incidentes y un proyecto.

**EN** · Nine original chapters and nine exercises in `containers-en`. Git is read with `look` on `git` (branch, tag, log, remote). Docker is read from the running container and with `look` on `docker`. If Docker is missing, the app says so: a container is not faked. There are two incidents and one project.

## Prometheus, Grafana y Loki · Prometheus, Grafana, and Loki

**ES** · Nueve capítulos y nueve ejercicios originales en `monitoring-es`. Se corrigen ficheros de configuración en `~/study-lab/vigilancia`. El capítulo dice cómo se vería la comprobación en vivo y no simula un scrape si el servicio no está. Hay dos incidentes y un proyecto.

**EN** · Nine original chapters and nine exercises in `monitoring-en`. Configuration files under `~/study-lab/vigilancia` are what gets graded. The chapter says how a live check would look and does not simulate a scrape when the service is absent. There are two incidents and one project.

## Discos, red y copias · Disks, network, and backups

**ES** · Nueve capítulos y nueve ejercicios originales en `storage-es`: particiones, LVM, UUID, swap, RAID, NFS, iSCSI, instantáneas y una copia. El de la tabla de particiones corrige la receta, no un nombre de dispositivo. Los `look` de almacenamiento (`swapon`, `mdadm`, `exportfs`, `iscsiadm`) necesitan esas herramientas. La copia de la noche cabe en `~/study-lab` y no pide root. Hay dos incidentes y un proyecto.

**EN** · Nine original chapters and nine exercises in `storage-en`: partitions, LVM, UUID, swap, RAID, NFS, iSCSI, snapshots, and a backup. The partition exercise grades the recipe, not a device name. Storage `look` checks (`swapon`, `mdadm`, `exportfs`, `iscsiadm`) need those tools. The night backup stays inside `~/study-lab` and does not ask for root. There are two incidents and one project.

## Fuentes que se contradicen / Sources that disagree

Material inventado sobre Linux, Docker y CI/CD. No contiene cursos reales ni datos privados.
Synthetic material. No real courses or private data.

### Probarlo en cinco pasos

No hay que copiar nada: la app trae las dos carpetas como **Ejemplo · devops** y **Ejemplo · devops-update**.

1. **+ Crear curso**, carpeta **Ejemplo · devops**, **Siguiente**. Pon `devops` como nombre corto, responde y pulsa **Analizar el material**. Lee el informe y sigue. Tres fuentes quedan en siete capítulos. La app no deja publicar todavía: dos fuentes se contradicen sobre `chmod 640` y a un objetivo le falta práctica.
2. En **Mejorar la redacción con IA**, pulsa **Usar la respuesta incluida con el material**. Es una respuesta de ejemplo ya escrita (`examples/devops/proposal.json`). Resuelve la contradicción, lee cada texto y apruébalo. Publica.
3. Abre un capítulo y recorre Teoría, Ejemplos, Práctica y Fuentes.
4. Practica sin Docker ni root en una máquina Linux con Python, `curl` y `ss`:

   ```sh
   python3 examples/sandbox/lab.py init        # tienda rota a propósito: devuelve 502
   python3 examples/sandbox/lab.py restart     # después de corregir ~/study-lab/tienda/app.conf
   python3 examples/sandbox/lab.py deploy v2   # proyecto: despliegue correcto
   python3 examples/sandbox/lab.py deploy v3   # versión rota: vuelve sola a v2
   python3 examples/sandbox/lab.py stop
   ```

   En **Entorno de prácticas** elige SSH, con un alias `study-…` y el hostname de esa máquina. En **Labs** abre INC-502, copia el comprobador, ejecútalo allí y pega la salida.
5. **+ Añadir material**, carpeta **Ejemplo · devops-update**. Aparece un capítulo nuevo y otro gana una alternativa. Lo que ya habías completado sigue igual.

`course.json` declara títulos, fuentes, objetivos y laboratorios. Cada comprobación es un tipo cerrado (fichero, permisos, puerto, servicio, HTTP local, contenedor). Un curso nunca puede traer comandos propios para comprobar.

### Try it

The app lists both folders as **Example · …**. Create the course from `devops`, answer the questions, read the report, use the AI answer included with the material, settle the contradiction, approve each text and publish. Set up the environment as SSH, start the sandbox, solve INC-502 and paste the checker output. Finally add `devops-update` as new material. Finished chapters stay finished.
