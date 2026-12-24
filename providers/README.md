# Providers / Proveedores de laboratorio

[Español](#español) · [English](#english)

## Español

`providers/` unifica los seis adaptadores de laboratorio de `study-lab` (`theory`, `ssh`, `docker`, `kubernetes`, `openshift` y `proxmox`) bajo una única CLI:

```sh
python3 -m providers <curso|perfil> <plan|preflight|status|prepare|check|cleanup> [--confirm <objetivo>:<accion>]
```

### Variables para Proxmox

Se aceptan también con el prefijo antiguo `RHCSA_`, que tiene prioridad:
- `STUDY_PVE_URL` (p. ej. `https://pve.example.internal:8006`)
- `STUDY_PVE_NODE` (por defecto `proxmox`)
- `STUDY_PVE_TOKEN` (`user@realm!tokenid=secret`, siempre redactado en errores)
- `STUDY_PVE_CA` (ruta al certificado CA)
- `STUDY_PVE_UI` (URL base para enlaces noVNC)
- `STUDY_LAB_SNAPSHOT` (por defecto `clean`)

También incluye `read_conf(path)` para leer `KEY="value"` tipo `examples/lab.conf.example` sin ejecutar shell.

### Resolución `<curso|perfil>` y seguridad

1. `theory` funciona offline sin perfil.
2. Si existe `<profiles>/<objetivo>.json`, se carga exigiendo directorio `0700` del usuario actual, fichero regular (sin symlinks), modo `0600` y `< 4 KiB` (`~/.config/study-lab/labs` o `STUDY_LAB_PROFILES`).
3. Si no hay perfil directo, se consulta `courses/<id>/course-meta.json` y `courses/<id>/pack.json` (`labProfile` / `labProvider` / `lab`).
4. `plan` es siempre offline y nunca lanza comandos reales.
5. `prepare` y `cleanup` exigen confirmación exacta `--confirm <objetivo>:<accion>` antes de contactar con ningún destino.
6. Para Proxmox API desde CLI puedes pasar `--conf /ruta/a/lab.conf` (o `STUDY_LAB_CONF`), `--vm vm1` y `--vm-action rollback`.

### Ejemplos de perfiles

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

`providers/` unifies all six `study-lab` lab adapters (`theory`, `ssh`, `docker`, `kubernetes`, `openshift`, and `proxmox`) behind one CLI:

```sh
python3 -m providers <course|profile> <plan|preflight|status|prepare|check|cleanup> [--confirm <target>:<action>]
```

- **Proxmox**: set `STUDY_PVE_URL`, `STUDY_PVE_NODE`, `STUDY_PVE_TOKEN`, `STUDY_PVE_CA`, `STUDY_PVE_UI` and `STUDY_LAB_SNAPSHOT`. Tokens are redacted in every error.
- **Course resolution**: checks `theory`, private profiles under `~/.config/study-lab/labs/<id>.json` (`0700`/`0600`, no symlinks), and finally `courses/<id>/course-meta.json` / `pack.json`.
- **Safe execution**: `plan` is strictly offline; `prepare` and `cleanup` require `--confirm <target>:<action>`; Docker enforces `--pull=never --network=none --read-only --cap-drop=ALL`; SSH enforces `BatchMode=yes` and `StrictHostKeyChecking=yes`; Kubernetes/OpenShift patch only owned `study.lab` ConfigMaps with conditional `uid`/`resourceVersion` tests.
- **Never commit secrets**: use `providers/examples/` templates with placeholder addresses only (`pve.example.internal`, `*.invalid`).
