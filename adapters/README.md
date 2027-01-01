# Study Lab sources

The standard Compose setup enables Udemy on localhost with the Chrome extension in
`tools/udemy-extension`. Use your own account. The extension requests approval per course.
The shared folder browser supports Nextcloud 29+ HTTPS folder links, read-only WebDAV and
manual download. No external account or network share is included.

## Local library

Only mount content and metadata everyone with this Study Lab login may access.
Never share an unfiltered private index. Inside the read-only library folder use:

- `_catalogo/catalogo.json.gz` — gzip JSON, e.g.
  `{"generated":1798670000,"items":[{"t":"books","p":"books/Networks","title":"Networks","author":"A. Reader","ids":["1234567890"]}]}`.
  Paths are relative to the library. Categories come from the parent folders or `category`.
  Supported roots are `books`, `cursos` and `audiolibros`.
- `oreilly.json` — optional metadata from a permitted catalog export, e.g.
  `{"entries":[{"type":"book","id":"1234567890","title":"Networks","authors":["A. Reader"],"category":"IT"}]}`.
  Use book/video/audiobook or libro/curso/audiolibro. Refresh the file to update the search.
  This file never grants access to files. Titles without a local copy can be requested.
  Requests are local to the authenticated installation.

## Optional adapters

For local JSON exports under `./udemy` or private executable adapters under `./adapters`,
set `STUDY_DOWNLOADERS` to a comma-separated list in .env and run
`docker compose -f compose.yml -f compose.downloaders.yml up -d --build`.
The worker writes to the private progress volume under `.free`. Only install trusted
programs since they share that volume. Never commit sessions or exports.
An executable named after a provider takes the HTTPS URL and an empty output directory.
Validate redirects, write regular files without symlinks, and exit 0 only on success.
