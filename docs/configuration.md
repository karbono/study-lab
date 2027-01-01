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
| `STUDY_LIBRARY_PATH` | Course and book library, read-only. Empty, the button stays hidden | `./library` |
| `STUDY_DEFAULT_LAB` | Suggested practice: `theory`, `ssh`, `docker`, `kubernetes`, `openshift` or `proxmox` | `theory` |
| `COMPOSE_PROFILES` | `lab` adds the practice machine | None |
| `STUDY_ENABLE_CHECKS` | `0` forbids running anything on machines. `1` also allows it with the profiles of [labs](../providers/README.md#for-administrators-profiles-and-command-line) | Only on connected machines |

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

1. In **Practise → Machines**, choose a route below and find the host.
2. Verify its fingerprint in a trusted console. Search the list by name and select **Use this one**.
3. For Linux, choose an IP, verify the SSH fingerprint and use a private key, password or the command shown. [Machine guide](../providers/README.md#connect-your-machine-from-the-web).

| Where it runs | Choose in Machines | Next step |
| --- | --- | --- |
| Proxmox VE | On my Proxmox | Verify the fingerprint and pick a VM or LXC. Use **Prepare and connect** only to enable creation |
| vCenter, vSphere, ESXi, Nutanix AHV, XCP-ng, XenServer, oVirt, OLVM, RHV | Virtualisation platform | Select the service and verify its certificate |
| Hyper-V | Virtualisation platform | Check SSH on Windows and use a local or domain account |
| OpenStack | Virtualisation platform | Enter the Keystone and Nova URLs and verify both fingerprints |
| KVM/libvirt, VirtualBox, VMware Workstation or Fusion | Machines on another host | Connect the Linux host over SSH and browse the list |
| Docker, Podman, Proxmox LXC, LXD, Incus, Kubernetes, OpenShift, k3s | Machines on another host | Connect the host that manages them and select a container |
| AWS, Azure, Google Cloud, Hetzner, DigitalOcean, Oracle Cloud, OVH | Any other machine | Open the address and user guide, select the provider and use the image key |
| WSL 2, Multipass, UTM, OrbStack or any Linux with SSH | Any other machine | Open the guide, find the IP and check that Study Lab can reach it |
| Local computer without guests | The one from Study Lab or A new one on this computer | Follow the Docker or Vagrant command on screen |

They are connected in **Practise → Machines**, with no file to edit: [step by step](../providers/README.md#connect-your-machine-from-the-web). What to know:

- **From Docker to a virtual machine.** Study Lab must reach the address you write. `127.0.0.1` is the container itself: use the address of the machine in your network.
- **Permissions.** The command you paste creates the user `study` with administrator rights and leaves there the public key of the app. The private key never leaves the volume `progress`.
- **Identity.** If a machine shows another identity, the app stops talking to it. If you made it again, connect it once more.
- **What an exercise may do.** A course never brings commands: it chooses among fixed checks and preparations. A preparation only touches the exercise folder and what an earlier one made in `/srv`, `/opt`, `/var/www` or `/tmp`. Whatever you already had there stays as it is.
- **From a terminal.** `./study --help` creates, connects and cleans them. [Guide](../vm/README.md#from-the-terminal).
- **Equipment.** Firewalls, switches, routers, Windows and databases are connected on the same page, or with `./study device`. The password stays on this server. Use an account that can only read. `STUDY_ENABLE_CHECKS=0` also closes `/api/devices`.

For Kubernetes, OpenShift and other lab profiles, see [the profiles](../providers/README.md#for-administrators-profiles-and-command-line).

## Large folders and NAS

Each subfolder of `inbox/` appears as an option in **Create course**. For another place, set `STUDY_INBOX_PATH` to an absolute path. It is mounted read-only, and user 10001 of the container must be able to read it. Originals are never changed: only the extracted text is saved.

`STUDY_LIBRARY_PATH` is the library. It is mounted read-only too. If the folder is missing or has no courses or books, **From my library** stays hidden. On a small disk, copy the text first with `python3 core/importer/corpus.py mirror` and pass only the folders you want (leave out `books/archive`, for example). The gathered syllabus is saved in the progress volume, not in the library or in `inbox/`.

## Transcribing video and audio

Subtitles are used as they are. To transcribe what has none, build with Whisper and tick the option when you create the course. It needs memory and time, and downloads a model.

Set `WHISPER=1` in `.env` and rebuild the image.

```sh
docker compose up -d --build
```

## Reddit

Reddit does not let applications search without its permission. **Search in Reddit** opens the search in your browser, with your account. To use a conversation, paste its address and its text in **Bring any page**.

If Reddit has approved you an application of type “script”, enter it in **I have an application approved by Reddit**: its conversations will come out with the other forums. The key is kept in `progress/.reddit/key.json` with permissions 0600, outside the private copy.

## AI

Sign in with your Study Lab access key and open **More → Your AI**. Open servers cannot change these settings. Without AI you can search in English or Spanish and read course excerpts.

1. Choose a service, AI on your network or a connected computer. For an API, check the address before entering the key. **See the models** sends the key to request available models. If no list is available, enter a name manually.
2. Select **Test** to see a short arithmetic answer, the model and elapsed seconds. Testing leaves the active provider unchanged. **Save** applies the settings server-wide, including generated cards. **Disconnect** forgets the saved key and keeps excerpt search available.
3. Open an exercise and expand **Help**. Request a hint, explanation or review. You can paste commands and attach a check result. Type a follow-up and choose **Explain it**. Only the last six messages in that panel are used while it stays on the page. Check answers against the sources, especially with the small model or when the course lacks evidence.

The provider can receive your question, exercise, recent messages, pasted or attached output and course excerpts. Recognised secrets are masked. Review what you send. The provider may retain data and charge you. The daily limit starts at 100 and resets at server midnight. Chat tests, cards, failed attempts and search expansion count. **Stop** ends the wait. Requests already sent may keep running.

Ollama and LM Studio addresses are relative to the server. In Docker, localhost means the container. Plain HTTP is allowed only on loopback, RFC1918 or ULA addresses and `host.docker.internal`. HTTP traffic is unencrypted. Use HTTPS on the internet and avoid redirects.

For Codex or Claude, connect the computer in Machines. On that computer, as the connected user, check `codex exec --help` or `claude --help`. Use a recent version and sign in with `codex login` or `claude auth login`. Credentials stay there. The program receives text on standard input in an empty temporary folder.

Settings live in `progress/.ai/provider.json` with mode 0600 in a 0700 directory outside the private copy. Protect the disk. Saved settings override the environment even after disconnecting. Before saving any settings you can configure an OpenAI-compatible API with these variables.

```sh
STUDY_AI_URL=https://provider.example/v1
STUDY_AI_LAN=1  # only for a name of your own network with https
STUDY_AI_MODEL=model-name
STUDY_AI_KEY=...
```

With environment settings, `STUDY_EMBED_MODEL` improves search and `STUDY_TUTOR_PROMPT` sets the style of the tutor. The provider receives your questions and excerpts of your material, and may charge you.

With a local model, leave a `llama-cli` that runs inside the container and a model in `models/`, readable by user 10001:

```sh
STUDY_LLAMA=/models/llama-cli
STUDY_GGUF=/models/model.gguf
```

## Connectors

Open **Create course → Your material** or the [local library](http://127.0.0.1:8010/portable/index.html?view=create&mode=own&library=1). Adjust the port if needed.

- **Udemy**. Load `tools/udemy-extension` unpacked in Chrome developer mode. Reload Study Lab on localhost or 127.0.0.1. Sign in at www.udemy.com, paste the course link, request a download and confirm the local address. Only downloadable files from your enrollment without DRM are imported. Temporary links stay in memory. Retry after a server interruption.
- **Nextcloud 29 or later**. Share only an authorised read-only folder. Paste its HTTPS link and optional share password in **Shared folder** on a trusted local or HTTPS installation. Study Lab receives these for each request. Browse and add files or folders (100 folders, 2000 files, 4 GiB per file). For private networks or disabled public WebDAV, open the link, download and upload the files or sync locally.
- **Library and requests**. Set `STUDY_LIBRARY_PATH` in .env to a read-only local or synced folder (default `./library`). Use a curated `_catalogo/catalogo.json.gz` and optional `oreilly.json` metadata. Searches refresh automatically. Requests stay on this server. See [formats and connectors](../adapters/README.md).

## Backup

The easy way is **More → Private copy**, in the menu: a private Git repository that updates itself. It leaves out the access key, the machines, the drafts and the original files.

To back up courses and progress, close your study tabs and wait for pending jobs to finish. Use a new folder outside the installation, a different one each time. Keep it private. It contains the access key and may include SSH keys.

```sh
mkdir ../study-backup
docker compose cp study:/app/courses ../study-backup/
docker compose cp study:/app/progress ../study-backup/
```

Check that both folders are present. Back up `.env`, `inbox`, `models` and any external folders separately.

When two devices change the same thing, **Notebook → Local copies** keeps the last ten versions.

**Uninstall.** In the original folder, `docker compose down` removes the containers and keeps the volumes. To delete the courses, progress and keys in those volumes too, use `docker compose down -v` only after verifying your backup. Local files remain on your computer. Check the installation folder before deleting it.

## Update

When there is a new version, the menu says so. In **More → Updates** you read what it brings and install it with one button. Study Lab checks that it is signed, starts it apart to see that it works, keeps a copy of your progress and changes over. If it does not start, the one you had comes back by itself, and you can return to it from the same page at any time.

**Update from a ZIP.** Make a [backup](#backup). Run `docker compose down` in the original folder. Extract the new release separately. Rename the old folder and put the new one at the same path with the same name. Bring over `.env`, `inbox`, `models` and `vm/.vagrant` if you used them. This lets Compose find the same volumes. Open a new terminal next to the new `compose.yml` and run `docker compose up -d --build`. Check your courses before removing the old folder. If the academy looks empty, check the path and Compose project name.

If you installed with Git and have repository access, you can run `git pull --ff-only` followed by `docker compose up -d --build`.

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
