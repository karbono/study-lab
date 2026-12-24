<div align="center">
  <p><a href="README.md"><img src="https://img.shields.io/badge/Read_in-English-3b6fe0.svg?style=for-the-badge" alt="Read in English"></a></p>
  <img src="core/web/portable/icon.svg" alt="" width="88" height="88">
  <h1>Study Lab</h1>
  <p><strong>Convierte tus apuntes, libros y vídeos en un curso que puedas estudiar.</strong><br>
  En tu propio equipo, privado, en el móvil y en el ordenador. Sin cuenta de IA.</p>
  <p>
    <a href="https://github.com/karbono/study-lab/actions/workflows/ci.yml"><img src="https://github.com/karbono/study-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/licencia-AGPL--3.0-3b6fe0.svg" alt="AGPL-3.0"></a>
    <img src="https://img.shields.io/badge/Docker-Compose-2496ed.svg" alt="Docker Compose">
  </p>
</div>

<p align="center"><img src="docs/screenshots/es-academy-desktop.webp" alt="La academia con un curso en marcha" width="100%"></p>

| Hoy | Un capítulo | Práctica | Modo claro |
| :---: | :---: | :---: | :---: |
| <img src="docs/screenshots/es-today.webp" alt="Lo que toca hoy"> | <img src="docs/screenshots/es-chapter.webp" alt="Un capítulo con su teoría"> | <img src="docs/screenshots/es-practice.webp" alt="Práctica"> | <img src="docs/screenshots/es-chapters-light.webp" alt="Lista de capítulos en modo claro"> |

<sub>Capturas del ejemplo inventado que trae la app.</sub>

## Arranque

Necesitas [Docker](https://docs.docker.com/get-docker/) con Compose.

```sh
git clone https://github.com/karbono/study-lab.git
cd study-lab
docker compose up -d --build
docker compose exec study cat progress/.access-key
```

La última orden enseña tu clave de acceso, creada en el primer arranque. Abre <http://127.0.0.1:8010> e introdúcela. La página sale en el idioma de tu navegador, español o inglés.

## Tu primer curso

La academia empieza vacía y te guía:

1. **Reúne tu material.** Pega apuntes, sube hasta 12 archivos (16 MB en total) o deja una carpeta en `inbox/`. Lee PDF con texto, EPUB sin protección, Markdown, HTML, texto y subtítulos VTT o SRT. Si no tienes nada a mano, **Buscar material libre** consulta Internet Archive, Wikibooks, Wikiversity, GitHub y PeerTube, y enseña autor y licencia.
2. **Cuenta para qué lo quieres.** Un examen, el trabajo o curiosidad, tu tiempo y lo que ya sabes. «No lo sé» también vale.
3. **Lee el informe.** Qué cubren tus fuentes, qué se repite, en qué se contradicen y qué falta.
4. **Revisa, publica y estudia.** Nada entra en un curso hasta que lo apruebas. **+ Añadir material** lo hace crecer después y conserva tu progreso.

¿Prefieres verlo antes? La app trae un [ejemplo guiado](examples/README.md) con fuentes inventadas.

## Qué hace

- **Capítulos a partir de tus fuentes**, con teoría, ejemplos, práctica y la referencia de dónde sale cada cosa.
- **Ejercicios, tarjetas y exámenes de prueba** sacados de tu material. Si no hay bastante para un capítulo, lo dice en vez de inventárselo.
- **A tu ritmo**: una sesión encadena capítulo, repaso y práctica, sin límite de tiempo salvo que lo quieras.
- **Pensada para el móvil**: se instala, funciona sin conexión y mantiene el progreso igual en todos tus dispositivos.
- **Práctica real, opcional**: comprobaciones en un entorno tuyo por SSH, Docker, Kubernetes, OpenShift o Proxmox. Mira [laboratorios](providers/README.md).
- **IA, opcional**: sin ella, la búsqueda y el tutor trabajan con extractos de tu material. Puedes conectar un modelo local o cualquier API compatible con OpenAI.
- **Bot de Telegram, opcional**: reto diario y tarjetas de repaso. Mira [bot](core/bot/README.md).

## Privacidad

Todo se queda en tu equipo. La app no tiene telemetría y es para una persona por instalación. Solo contacta con otros cuando buscas material libre (reciben las palabras que escribes), cuando configuras un proveedor de IA (recibe preguntas y extractos) o cuando activas un conector o el bot.

Usa material que tengas permiso para usar. Un curso hecho con el libro o el vídeo de otra persona es para ti, no para publicarlo.

## Más

- [Configuración](docs/configuracion.md): móvil y HTTPS, carpetas grandes y NAS, IA, transcripción, conectores, copias y actualizaciones.
- [Contribuir](CONTRIBUTING.es.md) · [Seguridad](SECURITY.es.md) · [Créditos](CREDITS.md)

## Licencia

[AGPL-3.0](LICENSE). Puedes usarla, cambiarla y compartirla. Si ofreces por red una versión modificada, tienes que ofrecer su código a quienes la usan. Tus cursos son tuyos: la licencia cubre solo la app. Las fotos y las fuentes conservan [sus licencias](CREDITS.md).
