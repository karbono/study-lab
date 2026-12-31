<div align="center">
  <p><a href="README.md"><img src="https://img.shields.io/badge/Read_in-English-3b6fe0.svg?style=for-the-badge" alt="Read in English"></a></p>
  <img src="core/web/portable/icon.svg" alt="" width="88" height="88">
  <h1>Study Lab</h1>
  <p><strong>Convierte tus apuntes, libros y vídeos en un curso que puedas estudiar.</strong><br>
  La academia de informática que te montas en tu propio equipo: cursos, máquinas de práctica y exámenes. Sin cuenta de IA.</p>
  <p>
    <a href="https://github.com/karbono/study-lab/actions/workflows/ci.yml"><img src="https://github.com/karbono/study-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-AGPL--3.0-3b6fe0.svg" alt="AGPL-3.0"></a>
    <img src="https://img.shields.io/badge/Docker-Compose-2496ed.svg" alt="Docker Compose">
  </p>
</div>

<p align="center"><img src="docs/screenshots/es-academy-desktop.webp" alt="La academia con un curso en marcha" width="100%"></p>

| Hoy | Un capítulo |
| :---: | :---: |
| <img src="docs/screenshots/es-today.webp" alt="Lo que toca hoy"> | <img src="docs/screenshots/es-chapter.webp" alt="Un capítulo con su práctica al lado"> |
| **Práctica** | **Repaso** |
| <img src="docs/screenshots/es-practice.webp" alt="Un ejercicio de Linux"> | <img src="docs/screenshots/es-session.webp" alt="Repaso a pantalla completa"> |

<sub>Capturas de los cursos de muestra que trae la app.</sub>

## Arranque

Instala [Docker](https://docs.docker.com/get-docker/) con Compose v2. Abre Docker Desktop en Windows o macOS y espera a que arranque. En Linux, comprueba que Docker está en marcha y tu usuario puede usarlo.

Descomprime el ZIP en una carpeta fija. Abre PowerShell o un terminal **en la carpeta que contiene `compose.yml`**. Ejecuta las órdenes una a una. Si falla alguna, para ahí.

```sh
docker info
docker compose version
docker compose up -d --build
docker compose exec study cat progress/.access-key
```

La última orden enseña tu clave de acceso, creada en el primer arranque. Abre <http://127.0.0.1:8010> e introdúcela. La página sale en el idioma de tu navegador, español o inglés.

### Si no arranca

- Si `docker info` falla, comprueba la instalación y arranca Docker. Si falla `docker compose version`, instala el complemento Compose v2.
- Si el puerto está ocupado, añade `STUDY_PORT=8011` a `.env` junto a `compose.yml`. Usa un editor de texto y guarda en UTF-8, sin extensión `.txt`. Repite el arranque y abre <http://127.0.0.1:8011>.
- Si no aparece la clave, espera unos segundos y repite la última orden. Si configuraste `STUDY_API_TOKEN`, usa ese valor. Si sigue sin arrancar, comprueba el estado con `docker compose ps -a` y los registros con `docker compose logs --tail 40 study`. No publiques el registro.
- Para ver la ayuda, usa `.\study.cmd --help` en PowerShell o `sh study --help` en macOS y Linux. En los ejemplos, sustituye `./study` por `.\study.cmd` o `sh study`. Para generar un informe local sin enviar nada, usa `.\study.cmd informe` o `sh study informe`. Revisa el archivo antes de compartirlo.

[Copias y desinstalación](docs/configuracion.md#copias) · [Actualizar con otro ZIP](docs/configuracion.md#actualizar)

## Tu primer curso

La academia empieza vacía. En **Crear curso** eliges por dónde empezar:

- **Un curso ya hecho.** Se publica con un clic y trae ejercicios que se preparan y se corrigen solos. [Los que hay](#cursos-ya-hechos).
- **Una ruta.** Unas 60, de sistemas, redes, seguridad, programación, bases de datos, datos e IA, contenedores, automatización, nube, monitorización, almacenamiento, virtualización y web. Trae los objetivos, busca material libre contigo y propone la máquina para practicar.
- **Tu material.** Lo que ya tengas.

Vale cualquier tema, sea o no de informática. Con una ruta o con tu material, el camino es el mismo:

1. **Reúne las fuentes.** Pega apuntes, sube hasta 12 archivos (16 MB en total) o deja una carpeta en `inbox/`. Lee PDF con texto, EPUB sin protección, Word, PowerPoint, OpenDocument, mazos de Anki, Markdown, HTML, texto y subtítulos VTT o SRT. Después te pregunta si **busca más**: documentación oficial, material libre (Internet Archive, Wikipedia, Wikibooks, Wikiversity, GitHub y PeerTube) y foros (Stack Exchange y Hacker News). También puedes traer cualquier página que encuentres. Enseña autor y licencia, y tú eliges qué entra. Fuera solo sale el tema que escribes.
2. **Cuenta para qué lo quieres.** Un examen, el trabajo o curiosidad, tu tiempo y lo que ya sabes. «No lo sé» también vale.
3. **Confirma lo dudoso.** Si un documento no parece del tema, te enseña un trozo y pregunta: va dentro, fuera o para otro curso. Hasta que contestas no se crea nada.
4. **Lee el informe.** Qué cubren tus fuentes, qué se repite, en qué se contradicen y qué falta.
5. **Revisa, publica y estudia.** Nada entra en un curso hasta que lo apruebas. **+ Añadir material** lo hace crecer después y conserva tu progreso.

## Cursos ya hechos

Escritos para Study Lab, en español y en inglés, con teoría, ejercicios, incidencias y un proyecto final: Linux, redes, Python, SQL y PostgreSQL, Git y contenedores, monitorización, almacenamiento, Kubernetes, automatización, nube y seguridad. [Qué trae cada uno](examples/README.md).

## Practica en máquinas de verdad

Abre **Practicar → Máquinas** y elige:

| Máquina | Cómo | Sirve para |
| --- | --- | --- |
| **La de Study Lab** | Pon `COMPOSE_PROFILES=lab` en `.env` y `docker compose up -d --build` | Ficheros, usuarios, permisos, red, web |
| **Máquinas virtuales en tu ordenador** | `cd vm` y `vagrant up` ([guía](vm/README.md)) | Todo: servicios, discos, SELinux, cortafuegos |
| **Máquinas virtuales en tu Proxmox** | Escribe su dirección y [entra una vez](vm/README.md#en-tu-proxmox). Después las creas, enciendes y limpias desde la web, también desde tus propias ISOs | Lo mismo, en tu servidor |
| **Una que ya tienes** | En VMware, Nutanix, XCP-ng, oVirt, Hyper-V, la nube o un mini PC: la eliges de la lista o escribes su dirección. [Paso a paso](providers/README.md#conecta-tu-máquina-desde-la-web) | Cualquier Linux con SSH |
| **Un contenedor** | En Docker, Podman, LXC, Incus, Kubernetes u OpenShift. [Paso a paso](providers/README.md#un-contenedor) | Ficheros, usuarios, paquetes y programas |

<details>
<summary>Todas las plataformas, paso a paso</summary>

1. En **Practicar → Máquinas**, elige una fila de la tabla y pulsa **Buscar**.
2. Compara la huella con la consola de confianza. En la lista, busca por nombre y pulsa **Usar esta**.
3. Para Linux, elige una IP, verifica la huella SSH y conecta con una clave privada, contraseña o la orden de la web. [Guía de máquinas](providers/README.md#conecta-tu-máquina-desde-la-web).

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

</details>

| Máquinas | Se corrige solo |
| :---: | :---: |
| <img src="docs/screenshots/es-machines.webp" alt="Elegir el sistema y el software de una máquina nueva"> | <img src="docs/screenshots/es-checked.webp" alt="Un ejercicio comprobado por SSH"> |
| **Examen práctico** | **Firewalls, switches y bases de datos** |
| <img src="docs/screenshots/es-exam.webp" alt="Un examen contra el reloj"> | <img src="docs/screenshots/es-equipment.webp" alt="Conectar un firewall"> |

Eliges el sistema (AlmaLinux, Rocky, CentOS, Fedora, Debian o Ubuntu) y el software (Docker, Kubernetes, PostgreSQL, GitLab, Grafana… 57 en la lista, y cualquier otro), y se instala todo sin preguntar. También se puede hacer [desde la terminal](vm/README.md#desde-la-terminal): `./study create web --system debian-13 --software docker`.

### Y con lo que no es Linux

En la misma página conectas **firewalls** (FortiGate, Palo Alto, OPNsense, Check Point), **switches y routers** (Cisco, Juniper, Arista, MikroTik, VyOS, Aruba, Huawei…), **bases de datos** (PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, MongoDB, Redis) y **Windows Server**. Kubernetes, AWS, Azure y Google Cloud se consultan desde una máquina Linux conectada. La app te da lo que hay que pegar para crear una cuenta que solo mira: corrige consultando, nunca cambia la configuración de un equipo. Si no llega hasta él, pegas tú la salida y la corrige igual.

### Cómo se corrige

Las tres primeras máquinas se conectan solas. Desde ese momento cada ejercicio tiene **Preparar** y **Comprobar**, y la página de examen ofrece uno práctico. La app tiene su propia clave SSH, y confirma la identidad de cada máquina. Solo guarda contraseñas de los equipos y bases de datos que no admiten clave, en un fichero del servidor que no sale en ninguna página ni copia. Usa máquinas que sean solo para practicar: los ejercicios necesitan permisos de administrador.

## Tu copia privada

**Más → Copia privada**, en el menú, te guía para crear un repositorio privado en GitHub, GitLab, Codeberg o tu propio servidor. Guarda ahí tus cursos, tu progreso y tus notas, los actualiza cada media hora y los recupera en otro ordenador. Rechaza repositorios públicos y nunca sube tu clave de acceso.

## Qué hace

- **Capítulos a partir de tus fuentes**, con teoría, ejemplos, práctica y la referencia de dónde sale cada cosa.
- **Ejercicios, tarjetas y exámenes de prueba** sacados de tu material. Si no hay bastante para un capítulo, lo dice en vez de inventárselo.
- **La foto del curso es tu progreso**: empieza apagada y cada capítulo que terminas enciende su trozo. Lo que hace tiempo que no repasas pierde color.
- **A tu ritmo**: una sesión encadena capítulo, repaso y práctica a pantalla completa, sin límite de tiempo salvo que lo quieras. Al cerrarla te dice qué has terminado y te deja una pregunta del siguiente.
- **Hecha para trabajar en el ordenador**, con la teoría, la práctica y la terminal a la vista. En el móvil, para repasos y cuestionarios: se instala, funciona sin conexión y mantiene el progreso igual en todas partes.
- **Práctica en máquinas de verdad**: conecta una y la app prepara ahí cada ejercicio y comprueba el resultado por SSH. [Cómo](#practica-en-máquinas-de-verdad).
- **Máquinas listas para usar**: eliges un sistema y su software, en tu ordenador o en tu Proxmox. [Guía](vm/README.md).
- **Exámenes prácticos**: contra el reloj, sin pistas y corregidos por la máquina.
- **Una copia privada y tuya**: cursos, progreso y notas en tu propio repositorio Git. [Cómo](#tu-copia-privada).
- **Se actualiza desde la propia página**: comprueba la firma, prueba la versión nueva antes de usarla y vuelve a la anterior si algo falla. [Cómo](docs/configuracion.md#actualizar).
- **IA, opcional**: sin ella, la búsqueda y el tutor trabajan con extractos de tu material. Puedes conectar un modelo local o cualquier API compatible con OpenAI.
- **Bot de Telegram, opcional**: reto diario y tarjetas de repaso. Mira [bot](core/bot/README.md).

## Privacidad

Todo se queda en tu equipo. La app no tiene telemetría y es para una persona por instalación. Una vez al día mira en GitHub si hay versión nueva, sin enviar nada ([se puede apagar](docs/configuracion.md#actualizar)). Aparte de eso, solo contacta con otros cuando le pides que busque más material (reciben las palabras que escribes), cuando configuras un proveedor de IA (recibe preguntas y extractos) o cuando activas un conector o el bot.

Usa material que tengas permiso para usar. Un curso hecho con el libro o el vídeo de otra persona es para ti, no para publicarlo.

## Más

- [Configuración](docs/configuracion.md): móvil y HTTPS, máquinas, carpetas grandes y NAS, IA, transcripción, conectores, copias y actualizaciones.
- [Contribuir](CONTRIBUTING.es.md) · [Seguridad](SECURITY.es.md) · [Créditos](CREDITS.md)

## Licencia

[AGPL-3.0](LICENSE). Puedes usarla, cambiarla y compartirla. Si ofreces por red una versión modificada, tienes que ofrecer su código a quienes la usan. Tus cursos son tuyos: la licencia cubre solo la app. Las fotos y las fuentes conservan [sus licencias](CREDITS.md).
