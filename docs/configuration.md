# Configuration

[Español](configuracion.md)

Settings go in a file called `.env` next to `compose.yml`. After changing it, run `docker compose up -d`. If you prefer questions, `python3 tools/setup.py` writes the file for you.

| Variable | What it does | Default |
| --- | --- | --- |
| `STUDY_API_TOKEN` | Your own access key, 16 characters or more | One is made on the first start |
| `STUDY_LANGUAGE` | `auto`, `en` or `es` | `auto` (that of the browser) |
| `STUDY_NAME` | Name of your academy | Study Lab |
| `STUDY_PORT` | Port on your computer | `8010` |
| `STUDY_LISTEN` | Address it listens on | `127.0.0.1` (this computer only) |
| `STUDY_HOSTS` | Other names or addresses you open it with, separated by commas | None |
| `STUDY_INBOX_PATH` | Folder with your material | `./inbox` |
| `STUDY_DEFAULT_LAB` | Suggested practice: `theory`, `ssh`, `docker`, `kubernetes`, `openshift` or `proxmox` | `theory` |
| `COMPOSE_PROFILES` | `lab` adds the practice machine | None |
| `STUDY_ENABLE_CHECKS` | `0` forbids running anything on machines. `1` also allows it with the profiles of [labs](../providers/README.md) | Only on connected machines |

## On your phone

Installing the app and using it offline needs HTTPS. The usual ways are a VPN with certificates, such as Tailscale Serve, or a reverse proxy of your own, such as Caddy or Nginx. Send it to `127.0.0.1:8010`, pass the `X-Forwarded-Proto` header and add the name to `STUDY_HOSTS`:

```sh
STUDY_HOSTS=study.example.com
```

To try it inside your home network, without installing it, open it by address. This is plain HTTP, so the key travels unencrypted: only on a network you trust.

```sh
STUDY_LISTEN=0.0.0.0
STUDY_HOSTS=192.0.2.10
```

Do not expose it to the internet without HTTPS.

## Practice machines

They are connected in **Practise → Machines**. What to know:

- **From Docker to a virtual machine.** Study Lab must reach the address you write. `127.0.0.1` is the container itself: use the address of the machine in your network.
- **Permissions.** The command you paste creates the user `study` with administrator rights and leaves there the public key of the app. The private key never leaves the volume `progress`.
- **Identity.** If a machine shows another identity, the app stops talking to it. If you made it again, connect it once more.
- **What an exercise may do.** A course never brings commands: it chooses among fixed checks and preparations. A preparation only touches the exercise folder and what an earlier one made in `/srv`, `/opt`, `/var/www` or `/tmp`. Whatever you already had there stays as it is.
- **From a terminal.** `./study --help` creates, connects and cleans them. [Guide](../vm/README.md#from-the-terminal).
- **Equipment.** Firewalls, switches, routers, Windows and databases are connected on the same page, or with `./study device`. The password stays on this server. Use an account that can only read. `STUDY_ENABLE_CHECKS=0` also closes `/api/devices`.

For Kubernetes, OpenShift and other lab profiles, see [labs](../providers/README.md).

## Large folders and NAS

Each subfolder of `inbox/` appears as an option in **Create course**. For another place, set `STUDY_INBOX_PATH` to an absolute path. It is mounted read-only, and user 10001 of the container must be able to read it. Originals are never changed: only the extracted text is saved.

## Transcribing video and audio

Subtitles are used as they are. To transcribe what has none, build with Whisper and tick the option when you create the course. It needs memory and time, and downloads a model.

```sh
echo WHISPER=1 >> .env
docker compose up -d --build
```

## AI

Optional. With an API compatible with OpenAI:

```sh
STUDY_AI_URL=https://provider.example/v1
STUDY_AI_MODEL=model-name
STUDY_AI_KEY=...
```

`STUDY_EMBED_MODEL` improves search and `STUDY_TUTOR_PROMPT` sets the style of the tutor. The provider receives your questions and excerpts of your material, and may charge you.

With a local model, leave a `llama-cli` that runs inside the container and a model in `models/`, readable by user 10001:

```sh
STUDY_LLAMA=/models/llama-cli
STUDY_GGUF=/models/model.gguf
```

## Connectors

The app does not download from course platforms and brings no tools to do so. If you have a program of your own that you are allowed to use, you can connect it: name its sources in `STUDY_DOWNLOADERS` (accepted names: `github`, `youtube`, `udemy`, `oreilly`, `learnworlds`) and put one executable per name in a private folder, outside the app and the inbox.

Each executable receives an HTTPS address and an empty folder. It must check the address and its redirects, save the files there and end with code 0 only if it worked. The web app only writes requests down. A separate process, without privileges, carries them out:

```sh
python3 core/importer/downloads.py --queue /path/to/queue --inbox /path/to/inbox --adapters /path/to/adapters
```

The queue is the folder `.queue` of the progress volume, which belongs to user 10001. With Docker, that process needs access to the volume and to a writable inbox.

## Backup

The easy way is **More → Private copy**, in the menu: a private Git repository that updates itself. It leaves out the access key, the machines, the drafts and the original files.

Courses and progress live in two Docker volumes. To copy everything, access key and any lab SSH keys included, so keep the copy private:

```sh
mkdir -p backup
docker compose cp study:/app/courses backup/
docker compose cp study:/app/progress backup/
```

`docker compose down` keeps them. `docker compose down -v` deletes them. When two devices change the same thing, **Notebook → Local copies** keeps the last ten versions.

## Update

When there is a new version, the menu says so. In **More → Updates** you read what it brings and install it with one button. Study Lab checks that it is signed, starts it apart to see that it works, keeps a copy of your progress and changes over. If it does not start, the one you had comes back by itself, and you can return to it from the same page at any time.

Now and then a version needs new programs in the image. The page tells you, and then it is done by hand, in the folder of Study Lab:

```sh
git pull
docker compose up -d --build
```

- `STUDY_UPDATES=0` in `.env` turns off the daily look and the button.
- `STUDY_UPDATE_SOURCE` changes where versions come from: an HTTPS address or a folder of the container with `release.json`, `release.json.sig` and `study-lab.tar.gz`. They have to be signed with the same key.

## Change the access key

Set `STUDY_API_TOKEN` in `.env`, or delete the automatic one so that another is made:

```sh
docker compose exec study rm progress/.access-key
docker compose restart
docker compose exec study cat progress/.access-key
```

Every device has to sign in again.

## Without Docker

On Linux with Python 3.13, and Poppler for PDF, `python3 core/start.py 8010` starts it. It is open to anybody on that computer unless you set `STUDY_API_TOKEN`. NumPy and Pillow are optional.
