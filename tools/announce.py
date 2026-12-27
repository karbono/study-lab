"""Tells a Telegram chat about a version, with the notes of its release.json. The chat can be a channel, as @name.

  python3 tools/announce.py release.json --repo OWNER/NAME [--previous vX.Y.Z] [--dry-run]

It reads TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID and, for a topic of a group, TELEGRAM_THREAD_ID.
A note that starts with «Nuevo:», «Mejorado:» or «Corregido:» goes under that heading.
"""
import argparse
import html
import http.client
import json
import os
from pathlib import Path
import sys
import urllib.error
import urllib.request

GROUPS = {"nuevo":"✨ Novedades","mejorado":"⚡ Mejoras","corregido":"🐞 Arreglos","":"📋 Qué cambia"}
LIMIT = 4000  # Telegram takes 4096


def message(release):
    groups = {key:[] for key in GROUPS}
    for note in release["notes"]["es"]:
        head,colon,rest = note.partition(":")
        key = head.strip().lower() if colon and rest.strip() else ""
        if key and key in GROUPS:
            note = rest.strip()
            note = note[0].upper()+note[1:]
        else:
            key = ""
        groups[key].append("• "+html.escape(note,quote=False))
    out = [f"🚀 <b>Study Lab {html.escape(release['version'])}</b> ya está disponible"]
    end = ["","Para instalarla: <b>Más → Actualizaciones</b>.","¿Algo falla? Cuéntalo en el grupo «Mesa de bugs»: qué hacías, qué esperabas y qué pasó."]
    # Whole notes only: a cut tag would make Telegram refuse the message.
    room = LIMIT-len("\n".join(out+end))-40
    left = 0
    for key,title in GROUPS.items():
        head = f"\n<b>{title}</b>"
        for line in groups[key]:
            add = [head,line] if head else [line]
            size = sum(len(x)+1 for x in add)
            if size>room:
                left += 1
                continue
            out += add
            room -= size
            head = ""
    if left:
        out.append(f"…y {left} más en GitHub.")
    return "\n".join(out+end)


def buttons(repo,version,previous):
    base = "https://github.com/"+repo
    row = [{"text":"Ver en GitHub","url":f"{base}/releases/tag/v{version}"}]
    if previous:
        row.append({"text":"Ver el código cambiado","url":f"{base}/compare/{previous}...v{version}"})
    return {"inline_keyboard":[row]}


def send(token,body):
    request = urllib.request.Request(f"https://api.telegram.org/bot{token}/sendMessage",json.dumps(body).encode(),{"Content-Type":"application/json"})
    try:
        with urllib.request.urlopen(request,timeout=30) as answer:
            json.load(answer)
    # The address holds the token: never let it reach the log.
    except urllib.error.HTTPError as error:
        sys.exit(f"Telegram refused the message: {error.code} {error.read(300).decode(errors='replace')}")
    except (http.client.HTTPException,urllib.error.URLError,OSError,ValueError):
        sys.exit("Telegram did not answer. The message may or may not have arrived: look before sending it again.")


def main():
    cli = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("release",type=Path)
    cli.add_argument("--repo",required=True)
    cli.add_argument("--previous",default="")
    cli.add_argument("--dry-run",action="store_true")
    o = cli.parse_args()
    release = json.loads(o.release.read_text(encoding="utf-8"))
    body = dict(text=message(release),parse_mode="HTML",reply_markup=buttons(o.repo,release["version"],o.previous),link_preview_options={"is_disabled":True})
    if o.dry_run:
        print(json.dumps(body,ensure_ascii=False,indent=1))
        return
    token,chat = os.environ.get("TELEGRAM_BOT_TOKEN","").strip(),os.environ.get("TELEGRAM_CHAT_ID","").strip()
    if not token or not chat:
        sys.exit("Set TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID")
    body["chat_id"] = chat
    if thread := os.environ.get("TELEGRAM_THREAD_ID","").strip():
        body["message_thread_id"] = int(thread)
    send(token,body)
    print("Sent",release["version"])


if __name__=="__main__":
    main()
