<div align="center">
  <p><a href="README.es.md"><img src="https://img.shields.io/badge/Leer_en-espa%C3%B1ol-c60b1e.svg?style=for-the-badge" alt="Leer en español"></a></p>
  <img src="core/web/portable/icon.svg" alt="" width="88" height="88">
  <h1>Study Lab</h1>
  <p><strong>Turn your own notes, books and videos into a course you can study.</strong><br>
  Self-hosted, private, on your phone and your computer. No AI account needed.</p>
  <p>
    <a href="https://github.com/karbono/study-lab/actions/workflows/ci.yml"><img src="https://github.com/karbono/study-lab/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
    <a href="LICENSE"><img src="https://img.shields.io/badge/license-AGPL--3.0-3b6fe0.svg" alt="AGPL-3.0"></a>
    <img src="https://img.shields.io/badge/Docker-Compose-2496ed.svg" alt="Docker Compose">
  </p>
</div>

<p align="center"><img src="docs/screenshots/en-academy-desktop.webp" alt="The academy with one course in progress" width="100%"></p>

| Today | A chapter | Practice | Light mode |
| :---: | :---: | :---: | :---: |
| <img src="docs/screenshots/en-today.webp" alt="What to do today"> | <img src="docs/screenshots/en-chapter.webp" alt="A chapter with its theory"> | <img src="docs/screenshots/en-practice.webp" alt="Practice"> | <img src="docs/screenshots/en-chapters-light.webp" alt="List of chapters in light mode"> |

<sub>Screenshots with invented courses.</sub>

## Start

You need [Docker](https://docs.docker.com/get-docker/) with Compose.

```sh
git clone https://github.com/karbono/study-lab.git
cd study-lab
docker compose up -d --build
docker compose exec study cat progress/.access-key
```

The last command prints your access key, made on the first start. Open <http://127.0.0.1:8010> and enter it. The page follows the language of your browser, English or Spanish.

## Your first course

The academy starts empty and shows you the way:

1. **Gather your material.** Paste notes, upload up to 12 files (16 MB in total) or leave a folder in `inbox/`. It reads PDF with text, unprotected EPUB, Markdown, HTML, plain text and VTT or SRT subtitles. With nothing at hand, **Search for free material** asks Internet Archive, Wikibooks, Wikiversity, GitHub and PeerTube, and shows author and licence.
2. **Say what it is for.** An exam, work or curiosity, your time and what you already know. «I do not know» is a valid answer.
3. **Read the report.** What your sources cover, what repeats, where they contradict each other and what is missing.
4. **Review, publish and study.** Nothing enters a course until you approve it. **+ Add material** makes it grow later and keeps your progress.

Would you rather look first? The app brings a small [Linux course](examples/README.md) of its own, with exercises that prepare and check themselves.

## Practise on real machines

Open **Practise → Machines** and choose:

| Machine | How | Good for |
| --- | --- | --- |
| **The one from Study Lab** | `echo COMPOSE_PROFILES=lab >> .env` and `docker compose up -d --build` | Files, users, permissions, network, web |
| **Virtual machines on your computer** | `cd vm` and `vagrant up` ([guide](vm/README.md)) | Everything: services, disks, SELinux, firewall |
| **Virtual machines on your Proxmox** | Run [one script](vm/README.md#on-your-proxmox) there. Then create, start and clean them from the web, also from your own ISOs | The same, on your server |
| **One you already have** | Its address in the web, and one command to paste on it | Any Linux with SSH |

| Machines | Checked by itself | Hands-on exam |
| :---: | :---: | :---: |
| <img src="docs/screenshots/en-machines.webp" alt="Choosing the system and the software of a new machine"> | <img src="docs/screenshots/en-checked.webp" alt="An exercise checked over SSH"> | <img src="docs/screenshots/en-exam.webp" alt="An exam against the clock"> |

Choose the system (AlmaLinux, Rocky, CentOS, Fedora, Debian or Ubuntu) and the software (Docker, Kubernetes, PostgreSQL, GitLab, Grafana… 36 in the list, and any other), and everything is installed without asking. The same can be done [from the terminal](vm/README.md#from-the-terminal): `./study create web --system debian-13 --software docker`.

The first three connect themselves. From then on every exercise has **Prepare** and **Check**, and the exam page offers a hands-on one. The app has its own SSH key, confirms the identity of each machine and stores no passwords. Use machines that are only for practice: exercises need administrator rights.

## Your private copy

**Private copy**, at the foot of the academy, guides you to create a private repository on GitHub, GitLab, Codeberg or your own server. It keeps your courses, progress and notes there, updated every half an hour, and brings them back on another computer. It refuses public repositories and never uploads your access key.

## What it does

- **Chapters from your sources**, with theory, examples, practice and the reference of where each thing comes from.
- **Exercises, cards and mock exams** taken from your material. When there is not enough for a chapter, it says so instead of making it up.
- **Study at your own pace**: a session chains chapter, review and practice, with no time limit unless you want one.
- **Phone first**: installable, works offline and keeps your progress in step across devices.
- **Practice on real machines**: connect one and the app prepares each exercise there and checks the result over SSH. [How](#practise-on-real-machines).
- **Machines ready to use**: choose a system and its software, on your computer or on your Proxmox. [Guide](vm/README.md).
- **Hands-on exams**: against the clock, without hints, and corrected by the machine.
- **A private copy that is yours**: courses, progress and notes in your own Git repository. [How](#your-private-copy).
- **AI, optional**: without it, search and tutor work with excerpts of your material. You can connect a local model or any API compatible with OpenAI.
- **Telegram bot, optional**: daily challenge and review cards. See [bot](core/bot/README.md).

## Privacy

Everything stays on your computer. The app has no telemetry and one learner per installation. It contacts others only when you search for free material (they get the words you type), when you configure an AI provider (it gets questions and excerpts) or when you enable a connector or the bot.

Use material you are allowed to use. A course made from someone else's book or video is for you, not for publishing.

## More

- [Configuration](docs/configuration.md): phone and HTTPS, machines, large folders and NAS, AI, transcription, connectors, backup and updates.
- [Contributing](CONTRIBUTING.md) · [Security](SECURITY.md) · [Credits](CREDITS.md)

## Licence

[AGPL-3.0](LICENSE). You can use, change and share it. If you offer a changed version over a network, you must offer its source to the people who use it. Your courses are yours: the licence covers the app only. Photos and fonts keep [their own licences](CREDITS.md).
