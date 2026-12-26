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
| `STUDY_DEFAULT_LAB` | Práctica sugerida: `theory`, `ssh`, `docker`, `kubernetes`, `openshift` o `proxmox` | `theory` |
| `COMPOSE_PROFILES` | `lab` añade la máquina de prácticas | Ninguno |
| `STUDY_ENABLE_CHECKS` | `0` prohíbe ejecutar nada en las máquinas. `1` lo permite también con los perfiles de [laboratorios](../providers/README.md) | Solo en máquinas conectadas |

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

Se conectan en **Practicar → Máquinas**. Lo que conviene saber:

- **De Docker a una máquina virtual.** Study Lab tiene que llegar a la dirección que escribas. `127.0.0.1` es el propio contenedor: usa la dirección de la máquina en tu red.
- **Permisos.** La orden que pegas crea el usuario `study` con permisos de administrador y deja ahí la clave pública de la app. La clave privada no sale del volumen `progress`.
- **Identidad.** Si una máquina muestra otra identidad, la app deja de hablar con ella. Si la has vuelto a crear, conéctala otra vez.
- **Qué puede hacer un ejercicio.** Un curso nunca trae órdenes: elige entre comprobaciones y preparaciones fijas. Una preparación solo toca la carpeta del ejercicio y lo que creó otra anterior en `/srv`, `/opt`, `/var/www` o `/tmp`. Lo que ya tuvieras ahí se queda como está.
- **Desde un terminal.** `./study --help` las crea, las conecta y las limpia. [Guía](../vm/README.md#desde-la-terminal).
- **Equipos.** Firewalls, switches, routers, Windows y bases de datos se conectan en la misma página, o con `./study device`. La contraseña se queda en este servidor. Usa una cuenta que solo pueda leer. `STUDY_ENABLE_CHECKS=0` también cierra `/api/devices`.

Para Kubernetes, OpenShift y otros perfiles, mira [laboratorios](../providers/README.md).

## Carpetas grandes y NAS

Cada subcarpeta de `inbox/` aparece como opción en **Crear curso**. Para usar otro sitio, pon una ruta absoluta en `STUDY_INBOX_PATH`. Se monta en solo lectura y el usuario 10001 del contenedor tiene que poder leerla. Los originales no se tocan: solo se guarda el texto extraído.

## Transcribir vídeo y audio

Los subtítulos se usan tal cual. Para transcribir lo que no los tenga, construye con Whisper y marca la opción al crear el curso. Necesita memoria y tiempo, y descarga un modelo.

```sh
echo WHISPER=1 >> .env
docker compose up -d --build
```

## IA

Opcional. Con una API compatible con OpenAI:

```sh
STUDY_AI_URL=https://provider.example/v1
STUDY_AI_MODEL=nombre-del-modelo
STUDY_AI_KEY=...
```

`STUDY_EMBED_MODEL` mejora la búsqueda y `STUDY_TUTOR_PROMPT` marca el estilo del tutor. El proveedor recibe tus preguntas y extractos de tu material, y puede cobrarte.

Con un modelo local, deja en `models/` un `llama-cli` que funcione dentro del contenedor y un modelo, legibles por el usuario 10001:

```sh
STUDY_LLAMA=/models/llama-cli
STUDY_GGUF=/models/model.gguf
```

## Conectores

La app no descarga de plataformas de cursos ni trae herramientas para hacerlo. Si tienes un programa tuyo que puedas usar, puedes conectarlo: indica sus fuentes en `STUDY_DOWNLOADERS` (nombres admitidos: `github`, `youtube`, `udemy`, `oreilly`, `learnworlds`) y pon un ejecutable por nombre en una carpeta privada, fuera de la app y de la entrada.

Cada ejecutable recibe una dirección HTTPS y una carpeta vacía. Debe comprobar la dirección y sus redirecciones, guardar ahí los archivos y terminar con código 0 solo si ha ido bien. La web solo apunta las peticiones. Un proceso aparte, sin privilegios, las hace:

```sh
python3 core/importer/downloads.py --queue /ruta/a/la/cola --inbox /ruta/a/inbox --adapters /ruta/a/los/conectores
```

La cola es la carpeta `.queue` del volumen de progreso, que pertenece al usuario 10001. Con Docker, ese proceso necesita acceso al volumen y una carpeta de entrada en la que pueda escribir.

## Copias

Lo más cómodo es **Más → Copia privada**, en el menú: un repositorio Git privado que se actualiza solo. No incluye la clave de acceso, las máquinas, los borradores ni los ficheros originales.

Los cursos y el progreso están en dos volúmenes de Docker. Para copiarlo todo (llevan la clave de acceso y las claves SSH de laboratorio que tengas, así que guarda la copia en privado):

```sh
mkdir -p backup
docker compose cp study:/app/courses backup/
docker compose cp study:/app/progress backup/
```

`docker compose down` los conserva. `docker compose down -v` los borra. Si dos dispositivos cambian lo mismo, **Cuaderno → Copias locales** guarda las diez últimas versiones.

## Actualizar

Cuando hay una versión nueva, el menú lo dice. En **Más → Actualizaciones** lees qué trae y la instalas con un botón. Study Lab comprueba que está firmada, la arranca aparte para ver que funciona, guarda una copia de tu progreso y cambia. Si no arranca, vuelve sola a la que tenías, y desde la misma página puedes volver atrás cuando quieras.

De vez en cuando una versión necesita programas nuevos en la imagen. La página lo avisa y entonces se hace a mano, en la carpeta de Study Lab:

```sh
git pull
docker compose up -d --build
```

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
