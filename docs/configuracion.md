# Configuración

[English](configuration.md)

Los ajustes van en un fichero `.env` junto a `compose.yml`. Después de cambiarlo, ejecuta `docker compose up -d`. Si prefieres que te pregunte, `python3 tools/setup.py` escribe el fichero por ti.

| Variable | Qué hace | Por defecto |
| --- | --- | --- |
| `STUDY_API_TOKEN` | Tu propia clave de acceso, de 16 caracteres o más | Se crea una en el primer arranque |
| `STUDY_LANGUAGE` | `auto`, `en` o `es` | `auto` (el del navegador) |
| `STUDY_NAME` | Nombre de tu academia | Study Lab |
| `STUDY_PORT` | Puerto en tu equipo | `8010` |
| `STUDY_LISTEN` | Dirección en la que escucha | `127.0.0.1` (solo este equipo) |
| `STUDY_HOSTS` | Otros nombres o direcciones con los que la abres, separados por comas | Ninguno |
| `STUDY_INBOX_PATH` | Carpeta con tu material | `./inbox` |
| `STUDY_LIBRARY_PATH` | Biblioteca de cursos y libros, solo lectura. Vacía, el botón no aparece | `./library` |
| `STUDY_DEFAULT_LAB` | Práctica sugerida: `theory`, `ssh`, `docker`, `kubernetes`, `openshift` o `proxmox` | `theory` |
| `COMPOSE_PROFILES` | `lab` añade la máquina de prácticas | Ninguno |
| `STUDY_ENABLE_CHECKS` | `0` prohíbe ejecutar nada en las máquinas. `1` lo permite también con los perfiles de [laboratorios](../providers/README.md#para-administradores-perfiles-y-línea-de-órdenes) | Solo en máquinas conectadas |

## En el móvil

Para instalar la app y usarla sin conexión hace falta HTTPS. Lo habitual es una VPN con certificados, como Tailscale Serve, o un proxy inverso tuyo, como Caddy o Nginx. Dirígelo a `127.0.0.1:8010`, pasa la cabecera `X-Forwarded-Proto` y añade el nombre a `STUDY_HOSTS`:

```sh
STUDY_HOSTS=study.example.com
```

Para probarla en la red de tu casa, sin instalarla, ábrela por su dirección. Va por HTTP, así que la clave viaja sin cifrar: solo en una red de confianza.

```sh
STUDY_LISTEN=0.0.0.0
STUDY_HOSTS=192.0.2.10
```

No la abras a internet sin HTTPS.

## Máquinas de prácticas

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

Se conectan en **Practicar → Máquinas**, sin tocar ficheros: [paso a paso](../providers/README.md#conecta-tu-máquina-desde-la-web). Lo que conviene saber:

- **De Docker a una máquina virtual.** Study Lab tiene que llegar a la dirección que escribas. `127.0.0.1` es el propio contenedor: usa la dirección de la máquina en tu red.
- **Permisos.** La orden que pegas crea el usuario `study` con permisos de administrador y deja ahí la clave pública de la app. La clave privada no sale del volumen `progress`.
- **Identidad.** Si una máquina muestra otra identidad, la app deja de hablar con ella. Si la has vuelto a crear, conéctala otra vez.
- **Qué puede hacer un ejercicio.** Un curso nunca trae órdenes: elige entre comprobaciones y preparaciones fijas. Una preparación solo toca la carpeta del ejercicio y lo que creó otra anterior en `/srv`, `/opt`, `/var/www` o `/tmp`. Lo que ya tuvieras ahí se queda como está.
- **Desde un terminal.** `./study --help` las crea, las conecta y las limpia. [Guía](../vm/README.md#desde-la-terminal).
- **Equipos.** Firewalls, switches, routers, Windows y bases de datos se conectan en la misma página, o con `./study device`. La contraseña se queda en este servidor. Usa una cuenta que solo pueda leer. `STUDY_ENABLE_CHECKS=0` también cierra `/api/devices`.

Para Kubernetes, OpenShift y otros perfiles, mira [los perfiles](../providers/README.md#para-administradores-perfiles-y-línea-de-órdenes).

## Carpetas grandes y NAS

Cada subcarpeta de `inbox/` aparece como opción en **Crear curso**. Para usar otro sitio, pon una ruta absoluta en `STUDY_INBOX_PATH`. Se monta en solo lectura y el usuario 10001 del contenedor tiene que poder leerla. Los originales no se tocan: solo se guarda el texto extraído.

`STUDY_LIBRARY_PATH` es la biblioteca. También va en solo lectura. Si la carpeta no existe o no tiene cursos ni libros, **Desde mi biblioteca** no se muestra. Para un disco pequeño, copia antes solo el texto con `python3 core/importer/corpus.py mirror`, eligiendo carpetas (por ejemplo sin `books/archive`). El temario reunido se guarda en el volumen de progreso, no en la biblioteca ni en `inbox/`.

## Transcribir vídeo y audio

Los subtítulos se usan tal cual. Para transcribir lo que no los tenga, construye con Whisper y marca la opción al crear el curso. Necesita memoria y tiempo, y descarga un modelo.

Pon `WHISPER=1` en `.env` y reconstruye la imagen.

```sh
docker compose up -d --build
```

## Reddit

Reddit no deja buscar a las aplicaciones sin su permiso. **Buscar en Reddit** abre la búsqueda en tu navegador, con tu cuenta. Para usar una conversación, pega su dirección y su texto en **Trae cualquier página**.

Si Reddit te ha aprobado una aplicación de tipo «script», ponla en **Tengo una aplicación aprobada por Reddit**: sus conversaciones saldrán con los demás foros. La clave se guarda en `progress/.reddit/key.json` con permisos 0600, fuera de la copia privada.

## IA

Entra con tu clave de Study Lab y abre **Más → Tu IA**. En un servidor abierto no puedes cambiar estos ajustes. Sin IA puedes buscar en español o inglés y leer fragmentos del curso.

1. Elige un servicio, una IA de tu red o un equipo conectado. Con una API, comprueba la dirección antes de introducir la clave. **Ver los modelos** envía la clave para consultar los modelos. Si no hay lista, escribe el nombre.
2. Pulsa **Probar**. Verás la respuesta a una suma sencilla, el modelo y los segundos que ha tardado. La prueba no cambia el proveedor activo. **Guardar** aplica los ajustes a todo el servidor, incluidas las tarjetas. **Desconectar** olvida la clave guardada y mantiene la búsqueda sin IA.
3. Abre un ejercicio y despliega **Ayuda**. Pide una pista, una explicación o una revisión. Puedes pegar órdenes y adjuntar la comprobación. Para repreguntar, escribe y pulsa **Explícamelo**. Se usan los seis últimos mensajes del panel mientras esté en la página. Contrasta las respuestas con las fuentes, sobre todo si no hay evidencia del curso o usas el modelo pequeño.

La IA puede recibir la pregunta, el ejercicio, los mensajes recientes, lo que pegues o adjuntes y fragmentos del curso. Quitamos los secretos reconocibles. Revisa lo que envías. El proveedor puede cobrar y guardar datos. El tope diario empieza en 100 consultas y se reinicia a medianoche del servidor. Cuentan las pruebas de conversación, las tarjetas, los intentos fallidos y las consultas para mejorar la búsqueda. **Parar** deja de esperar la respuesta. Una consulta enviada puede seguir en curso.

Para Ollama y LM Studio, la dirección se interpreta desde el servidor. En Docker, localhost es el propio contenedor. HTTP solo se admite en la máquina local, direcciones privadas RFC1918 o ULA y `host.docker.internal`. HTTP deja el tráfico sin cifrar. Usa HTTPS en internet y evita redirecciones.

Para Codex o Claude, conecta primero el equipo en Máquinas. En ese equipo, con el usuario conectado, comprueba `codex exec --help` o `claude --help`. Usa una versión reciente e inicia sesión con `codex login` o `claude auth login`. Las credenciales se quedan allí. El programa recibe el texto por la entrada estándar en una carpeta temporal vacía.

Los ajustes se guardan en `progress/.ai/provider.json` con permisos 0600 dentro de una carpeta 0700, fuera de la copia privada. Protege ese disco. Los ajustes guardados tienen prioridad sobre el entorno, incluso al desconectar. Si aún no has guardado nada, puedes configurar una API compatible con OpenAI con estas variables.

```sh
STUDY_AI_URL=https://provider.example/v1
STUDY_AI_LAN=1  # solo si es un nombre de tu red con https
STUDY_AI_MODEL=nombre-del-modelo
STUDY_AI_KEY=...
```

Con la configuración por entorno, `STUDY_EMBED_MODEL` mejora la búsqueda y `STUDY_TUTOR_PROMPT` marca el estilo del tutor. El proveedor recibe tus preguntas y extractos de tu material, y puede cobrarte.

Con un modelo local, deja en `models/` un `llama-cli` que funcione dentro del contenedor y un modelo, legibles por el usuario 10001:

```sh
STUDY_LLAMA=/models/llama-cli
STUDY_GGUF=/models/model.gguf
```

## Conectores

En **Crear curso → Tu material**, abre la biblioteca en [este equipo](http://127.0.0.1:8010/portable/index.html?view=create&mode=own&library=1). Ajusta el puerto si lo has cambiado.

- **Udemy**. Carga `tools/udemy-extension` en Chrome desde `chrome://extensions` → Modo desarrollador → Cargar descomprimida. Recarga Study Lab en localhost o 127.0.0.1. Inicia sesión en www.udemy.com, pega el enlace del curso y pulsa **Solicitar descarga**. Confirma la dirección local y el curso. Solo se importan archivos descargables de tu matrícula, sin DRM. Los enlaces temporales se procesan en memoria. Si se interrumpe el servidor, vuelve a solicitar el curso.
- **Nextcloud 29 o posterior**. Comparte únicamente la carpeta autorizada en modo lectura. En **Carpeta compartida** pega el enlace HTTPS de carpeta `https://dominio/s/…` y la contraseña del enlace si existe. La app la envía al servidor de Study Lab durante la consulta. Usa tu instalación local o una conexión HTTPS de confianza. Pulsa **Explorar** y **Añadir** para copiar un archivo o carpeta. Se admiten hasta 100 carpetas, 2000 archivos y 4 GiB por archivo. Para servidores privados o sin WebDAV público usa **Abrir para descargar** y sube los archivos, o sincroniza la carpeta en tu equipo.
- **Biblioteca y solicitudes**. Define `STUDY_LIBRARY_PATH` en .env con una carpeta local o sincronizada de solo lectura (por defecto `./library`). Usa un índice de material autorizado `_catalogo/catalogo.json.gz` y, opcionalmente, un catálogo de metadatos `oreilly.json`. Los cambios se leen al buscar. Las solicitudes se guardan en este servidor y no se envían a terceros. Consulta [formatos y conectores](../adapters/README.md).

## Copias

Lo más cómodo es **Más → Copia privada**, en el menú: un repositorio Git privado que se actualiza solo. No incluye la clave de acceso, las máquinas, los borradores ni los ficheros originales.

Para copiar los cursos y el progreso, cierra las pestañas de estudio y espera a que terminen las tareas. Usa una carpeta nueva fuera de la instalación, distinta en cada copia. La copia contiene la clave de acceso y puede incluir claves SSH. Guárdala en privado.

```sh
mkdir ../study-backup
docker compose cp study:/app/courses ../study-backup/
docker compose cp study:/app/progress ../study-backup/
```

Comprueba que están las dos carpetas. Guarda aparte `.env`, `inbox`, `models` y cualquier carpeta externa que uses.

Si dos dispositivos cambian lo mismo, **Cuaderno → Copias locales** guarda las diez últimas versiones.

**Desinstalar.** Desde la carpeta original, `docker compose down` quita los contenedores y conserva los volúmenes. Para borrar también los cursos, el progreso y las claves de esos volúmenes, usa `docker compose down -v` solo tras comprobar la copia. Los archivos de tu equipo siguen en su sitio. Revisa la carpeta antes de eliminarla.

## Actualizar

Cuando hay una versión nueva, el menú lo dice. En **Más → Actualizaciones** lees qué trae y la instalas con un botón. Study Lab comprueba que está firmada, la arranca aparte para ver que funciona, guarda una copia de tu progreso y cambia. Si no arranca, vuelve sola a la que tenías, y desde la misma página puedes volver atrás cuando quieras.

**Actualizar con un ZIP.** Haz una [copia](#copias). En la carpeta original ejecuta `docker compose down`. Descomprime la nueva versión aparte. Cambia el nombre de la carpeta antigua y coloca la nueva en la misma ruta con el mismo nombre. Recupera `.env`, `inbox`, `models` y `vm/.vagrant` de la anterior si los usabas. Así Compose encuentra los mismos volúmenes. Abre un terminal nuevo junto al nuevo `compose.yml` y ejecuta `docker compose up -d --build`. Comprueba tus cursos antes de retirar la carpeta anterior. Si la academia aparece vacía, revisa la ruta y el nombre del proyecto de Compose.

Si instalaste con Git y tienes acceso al repositorio, puedes usar `git pull --ff-only` y luego `docker compose up -d --build`.

- `STUDY_UPDATES=0` en `.env` apaga la búsqueda diaria y el botón.
- `STUDY_UPDATE_SOURCE` cambia de dónde salen las versiones: una dirección HTTPS o una carpeta del contenedor con `release.json`, `release.json.sig` y `study-lab.tar.gz`. Tienen que estar firmadas con la misma clave.

## Cambiar la clave de acceso

Pon `STUDY_API_TOKEN` en `.env`, o borra la automática para que se cree otra:

```sh
docker compose exec study rm progress/.access-key
docker compose restart
docker compose exec study cat progress/.access-key
```

Habrá que volver a entrar en todos los dispositivos.

## Sin Docker

En Linux con Python 3.13, y Poppler para los PDF, arranca con `python3 core/start.py 8010`. Queda abierta para cualquiera en ese equipo salvo que pongas `STUDY_API_TOKEN`. NumPy y Pillow son opcionales.
