<div align="center">
  <p><a href="README.es.md"><img src="https://img.shields.io/badge/Leer_en-espa%C3%B1ol-c60b1e.svg?style=for-the-badge" alt="Leer en español"></a></p>
  <img src="core/web/portable/icon.svg" alt="" width="88" height="88">
  <h1>Study Lab</h1>
  <p><strong>Turn your own notes, books and videos into a course you can study.</strong><br>
  The IT academy you run on your own computer: courses, practice machines and exams. No AI account needed.</p>
  <p>
    <a href="https://github.com/karbono/study-lab/actions/workflows/ci.yml"><img src="https://github.com/karbono/study-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-3b6fe0.svg" alt="AGPL-3.0"></a>
    <img src="https://img.shields.io/badge/Docker-Compose-2496ed.svg" alt="Docker Compose">
  </p>
</div>

<p align="center"><img src="docs/screenshots/en-academy-desktop.webp" alt="The academy with one course in progress" width="100%"></p>

| Today | A chapter |
| :---: | :---: |
| <img src="docs/screenshots/en-today.webp" alt="What is up for today"> | <img src="docs/screenshots/en-chapter.webp" alt="A chapter with its practice beside it"> |
| **Practice** | **Review** |
| <img src="docs/screenshots/en-practice.webp" alt="A Linux exercise"> | <img src="docs/screenshots/en-session.webp" alt="Full-screen review"> |

<sub>Screenshots of the sample courses that come with the app.</sub>

## Start

Install [Docker](https://docs.docker.com/get-docker/) with Compose v2. On Windows or macOS, open Docker Desktop and wait for it to start. On Linux, check that Docker is running and your account can use it.

Extract the ZIP to a permanent folder. Open PowerShell or a terminal **in the folder containing `compose.yml`**. Run each command separately. Stop if one fails.

```sh
docker info
docker compose version
docker compose up -d --build
docker compose exec study cat progress/.access-key
```

The last command prints your access key, made on the first start. Open <http://127.0.0.1:8010> and enter it. The page follows the language of your browser, English or Spanish.

### If it does not start

- If `docker info` fails, check your installation and start Docker. If `docker compose version` fails, install the Compose v2 plugin.
- If the port is in use, add `STUDY_PORT=8011` to `.env` next to `compose.yml`. Use a text editor and save as UTF-8 without a `.txt` extension. Repeat the startup steps and open <http://127.0.0.1:8011>.
- If the key is missing, wait a few seconds and repeat the last command. If you set `STUDY_API_TOKEN`, use that value. If startup still fails, check the service state with `docker compose ps -a` and the logs with `docker compose logs --tail 40 study`. Keep the logs private.
- For help, run `.\study.cmd --help` in PowerShell or `sh study --help` on macOS and Linux. Replace `./study` in examples with `.\study.cmd` or `sh study`. Run `.\study.cmd report` or `sh study report` to create a local report without sending anything. Review the file before sharing it.

[Backup and removal](docs/configuration.md#backup) · [Update from a ZIP](docs/configuration.md#update)

## Your first course

The academy starts empty. In **Create course** you choose where to begin:

- **A ready-made course.** One click publishes it, with exercises that are prepared and checked by themselves. [The ones there are](#ready-made-courses).
- **A learning path.** About 60 of them: systems, networks, security, programming, databases, data and AI, containers, automation, cloud, monitoring, storage, virtualization and web. It brings the objectives, looks for free material with you and proposes the machine to practise on.
- **Your material.** Whatever you already have.

Any subject will do, about computers or not. With a path or with your material, the way is the same:

1. **Gather your material.** Paste notes, upload up to 12 files (16 MB in total) or leave a folder in `inbox/`. It reads PDF with text, unprotected EPUB, Word, PowerPoint, OpenDocument, Anki decks, Markdown, HTML, plain text and VTT or SRT subtitles. Then it asks whether to **look for more**: official documentation, free material (Internet Archive, Wikipedia, Wikibooks, Wikiversity, GitHub and PeerTube) and forums (Stack Exchange and Hacker News). You can also bring any page you find. It shows author and licence, and you choose what goes in. Only the subject you type leaves your computer.
2. **Say what it is for.** An exam, work or curiosity, your time and what you already know. «I do not know» is a valid answer.
3. **Confirm what is in doubt.** When a document does not look like part of the subject, it shows you an excerpt and asks: in, out or for another course. Nothing is created until you answer.
4. **Read the report.** What your sources cover, what repeats, where they contradict each other and what is missing.
5. **Review, publish and study.** Nothing enters a course until you approve it. **+ Add material** makes it grow later and keeps your progress.

## Ready-made courses

Written for Study Lab, in English and Spanish, with theory, exercises, incidents and a final project: Linux, networks, Python, SQL and PostgreSQL, Git and containers, monitoring, storage, Kubernetes, automation, cloud and security. [What each one brings](examples/README.md).

## Practise on real machines

Open **Practise → Machines** and choose:

| Machine | How | Good for |
| --- | --- | --- |
| **The one from Study Lab** | Set `COMPOSE_PROFILES=lab` in `.env` and `docker compose up -d --build` | Files, users, permissions, network, web |
| **Virtual machines on your computer** | `cd vm` and `vagrant up` ([guide](vm/README.md)) | Everything: services, disks, SELinux, firewall |
| **Virtual machines on your Proxmox** | Write its address and [enter once](vm/README.md#on-your-proxmox). Then create, start and clean them from the web, also from your own ISOs | The same, on your server |
| **One you already have** | In VMware, Nutanix, XCP-ng, oVirt, Hyper-V, the cloud or a mini PC: choose it from the list or write its address. [Step by step](providers/README.md#connect-your-machine-from-the-web) | Any Linux with SSH |
| **A container** | In Docker, Podman, LXC, Incus, Kubernetes or OpenShift. [Step by step](providers/README.md#a-container) | Files, users, packages and programs |

<details>
<summary>All platforms, step by step</summary>

1. In **Practise → Machines**, choose a route below and find the host.
2. Verify its fingerprint in a trusted console. Search the list by name and select **Use this one**.
3. For Linux, choose an IP, verify the SSH fingerprint and use a private key, password or the command shown. [Machine guide](providers/README.md#connect-your-machine-from-the-web).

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

</details>

| Machines | Checked by itself |
| :---: | :---: |
| <img src="docs/screenshots/en-machines.webp" alt="Choosing the system and the software of a new machine"> | <img src="docs/screenshots/en-checked.webp" alt="An exercise checked over SSH"> |
| **Hands-on exam** | **Firewalls, switches and databases** |
| <img src="docs/screenshots/en-exam.webp" alt="An exam against the clock"> | <img src="docs/screenshots/en-equipment.webp" alt="Connecting a firewall"> |

Choose the system (AlmaLinux, Rocky, CentOS, Fedora, Debian or Ubuntu) and the software (Docker, Kubernetes, PostgreSQL, GitLab, Grafana… 57 in the list, and any other), and everything is installed without asking. The same can be done [from the terminal](vm/README.md#from-the-terminal): `./study create web --system debian-13 --software docker`.

### And what is not Linux

On the same page you connect **firewalls** (FortiGate, Palo Alto, OPNsense, Check Point), **switches and routers** (Cisco, Juniper, Arista, MikroTik, VyOS, Aruba, Huawei…), **databases** (PostgreSQL, MySQL, MariaDB, SQL Server, Oracle, MongoDB, Redis) and **Windows Server**. Kubernetes, AWS, Azure and Google Cloud are asked from a connected Linux machine. The app gives you what to paste to create an account that can only look: it checks by asking and never changes the configuration of a device. If it cannot reach it, you paste the output and it is checked just the same.

### How it is checked

The first three machines connect themselves. From then on every exercise has **Prepare** and **Check**, and the exam page offers a hands-on one. The app has its own SSH key, and confirms the identity of each machine. It only keeps passwords of the devices and databases that accept no key, in a file of the server that no page or copy ever shows. Use machines that are only for practice: exercises need administrator rights.

## Your private copy

**More → Private copy** in the menu guides you to create a private repository on GitHub, GitLab, Codeberg or your own server. It keeps your courses, progress and notes there, updated every half an hour, and brings them back on another computer. It refuses public repositories and never uploads your access key.

## What it does

- **Chapters from your sources**, with theory, examples, practice and the reference of where each thing comes from.
- **Exercises, cards and mock exams** taken from your material. When there is not enough for a chapter, it says so instead of making it up.
- **The photo of the course is your progress**: it starts dimmed and each chapter you finish lights its piece. What you have not reviewed for a while loses its colour.
- **Study at your own pace**: a full-screen session chains chapter, review and practice, with no time limit unless you want one. When it ends, it tells what you finished and leaves you a question from the next chapter.
- **Made to work on a computer**, with the theory, the practice and the terminal in view. On the phone, for reviews and quizzes: it installs, works offline and keeps the same progress everywhere.
- **Practice on real machines**: connect one and the app prepares each exercise there and checks the result over SSH. [How](#practise-on-real-machines).
- **Machines ready to use**: choose a system and its software, on your computer or on your Proxmox. [Guide](vm/README.md).
- **Hands-on exams**: against the clock, without hints, and corrected by the machine.
- **A private copy that is yours**: courses, progress and notes in your own Git repository. [How](#your-private-copy).
- **Updates from its own page**: it checks the signature, tries the new version before using it and returns to the one before if anything fails. [How](docs/configuration.md#update).
- **AI, optional**: without it, search and tutor work with excerpts of your material. You can connect a local model or any API compatible with OpenAI.
- **Telegram bot, optional**: daily challenge and review cards. See [bot](core/bot/README.md).

## Privacy

Everything stays on your computer. The app has no telemetry and one learner per installation. Once a day it looks on GitHub for a new version, sending nothing ([you can turn it off](docs/configuration.md#update)). Apart from that, it contacts others only when you ask it to look for more material (they get the words you type), when you configure an AI provider (it gets questions and excerpts) or when you enable a connector or the bot.

Use material you are allowed to use. A course made from someone else's book or video is for you, not for publishing.

## More

- [Configuration](docs/configuration.md): phone and HTTPS, machines, large folders and NAS, AI, transcription, connectors, backup and updates.
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Credits](CREDITS.md)

## Licence

[AGPL-3.0](LICENSE). You can use, change and share it. If you offer a changed version over a network, you must offer its source to the people who use it. Your courses are yours: the licence covers the app only. Photos and fonts keep [their own licences](CREDITS.md).
