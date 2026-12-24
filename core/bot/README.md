# Core Bot / Bot multicurso de Telegram

[Español](#español) · [English](#english)

## Español

`core/bot/` generaliza el bot de estudio a cualquier curso dentro de `courses/<id>/`, usando únicamente la biblioteca estándar de Python (con **Pillow opcional** para tarjetas PNG y gráficas semanales). El comando `/lab` muestra el plan. Si configuras la API, los botones de los escenarios permiten solicitar la preparación y comprobación de una VM al servidor. La preparación requiere confirmación.

### Estructura y fuentes de datos

- Descubre cursos en `courses/<id>/` leyendo `course-meta.json`, `pack.json` (formato `course-base`) y `data/*.json` opcionales (`scenarios`, `phases`, `ex200-objectives`, `objectives`, `recall`, `map`, `pills`).
- Lee y guarda progreso aislado por curso en `progress/<id>.json` (con `fcntl.flock` y escritura atómica `0600`) o mediante `--api` (`/api/progress?course=<id>` con reintento ante `409`).
- Mantiene el estado interno de cada curso separado (`quiz`, `pills`, `msgs`, `cur`, `skipped`). Cambiar de curso en mitad de un `/quiz` no mezcla ni puntúa tarjetas en otro curso.

### Comandos

| Comando | Descripción |
|---|---|
| `/courses` | Lista los cursos con botones para cambiar de curso activo |
| `/course <id>` | Cambia el curso activo |
| `/challenge` | Envía el reto práctico del día (o ejercicio `pack.json` si no hay escenarios) |
| `/quiz [n]` | Quiz Leitner (1/3/7/16/35 días) de 1 a 20 tarjetas |
| `/pill` | Envía una píldora de repaso ahora (sin consumir slot programado) |
| `/pills [off\|2\|3]` | Configura ritmo de píldoras (L-V 2 o 3, finde 1, silencio 22:00-08:00) |
| `/lab` | Muestra proveedor y comando seguro `python3 -m providers <id> plan` |
| `/progress` | Resumen de progreso, racha y cobertura del curso activo |
| `/lang <es\|en>` | Cambia el idioma del bot |
| `/pause` / `/resume` | Pausa o reactiva retos y píldoras |
| `/help` | Lista los comandos disponibles |

### Uso y prueba sin credenciales

```sh
# Vista previa JSON offline (no requiere token ni chat ID, no escribe disco)
python3 -m core.bot --dry-run
python3 -m core.bot --dry-run --course devops --weekly --lang es
```

### Variables de entorno (nunca en el repo)

- `STUDY_TG_TOKEN` / `TG_TOKEN` o `STUDY_TG_TOKEN_FILE` (fichero regular `0600`).
- `STUDY_TG_CHAT_ID` / `TG_CHAT_ID` (entero, solo chat privado del propietario).
- `STUDY_API` (opcional, p. ej. `http://127.0.0.1:8010`) y `STUDY_API_TOKEN` (opcional Bearer).
- `STUDY_PUBLIC_URL` (base para enlaces de retos, por defecto `http://127.0.0.1:8010`).
- `STUDY_BOT_STATE` (ruta al estado; guardado con modo `0600` y bloqueo `flock`).
- `STUDY_FONT_DIR` (directorio TTF opcional para tarjetas PNG con Pillow).

## English

`core/bot/` provides a stdlib-only multi-course Telegram study bot (optional Pillow for PNG cards) that reads `courses/<id>/{course-meta.json,pack.json,data/*.json}` and stores isolated progress in `progress/<id>.json` (or via `--api`).

- `/lab` displays the plan. With a lab API configured, scenario buttons can request VM setup after confirmation and run checks through the server.
- **Safe by default**: private-chat owner allowlist (`chat.id == from.id`), whitelisted callback data (`<= 64` bytes, course-indexed so switching courses mid-quiz never grades the wrong course), token redaction on every error path, atomic `0600` state files with `fcntl.flock`, and offline `--dry-run` mode needing no credentials.
- **Run preview**: `python3 -m core.bot --dry-run`.
