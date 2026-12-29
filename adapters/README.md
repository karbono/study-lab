# Downloader adapters (`adapters/`)

Study Lab keeps course downloaders **outside** the main web image so no account cookies,
tokens or private tools are ever bundled into releases.

## Contract

Place one executable file per provider inside `adapters/` (e.g. `adapters/udemy`,
`adapters/oreilly`):

```sh
adapters/<provider> "<https://url>" "<output-dir>"
```

- Exit `0` after writing at least one regular file (no symlinks) into `<output-dir>`.
- On failure, exit non-zero; Study Lab marks the job as `failed`.
- No secrets are printed or stored by Study Lab.

## Enable with Docker Compose

```sh
STUDY_DOWNLOADERS=udemy,oreilly \
  docker compose -f compose.yml -f compose.downloaders.yml up -d
```

The `downloaders` sidecar runs `core/importer/downloads.py --watch 15` against the
shared `progress/.queue` and `inbox` volumes. Study Lab checks `STUDY_DOWNLOADERS_DIR`
(default `/app/adapters`) and reports each provider as ready or missing in
**Create course → Your material**.
