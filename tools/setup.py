"""One-time Compose setup on the operator's private terminal."""
from getpass import getpass
import os
from pathlib import Path
import secrets
from urllib.parse import urlsplit


def setup():
    if Path(".env").exists():
        raise SystemExit("Ya hay un .env: cámbialo o bórralo antes. / There is a .env already: edit it or delete it first.")
    lang = input("Idioma / Language [es/en] ").strip() or "es"
    if lang not in ("es","en"):
        raise ValueError("es/en")
    def ask(es,en,default="",hidden=False):
        prompt = (es if lang=="es" else en) + (f" [{default}]" if default else "")+" "
        return (getpass if hidden else input)(prompt).strip() or default
    env = dict(STUDY_LANGUAGE=lang,STUDY_NAME=ask("Nombre","Name","Study Lab"))
    token = ask("Clave de administrador único (mín. 16, vacío para generar)",
                "Single admin key (min 16, blank to generate)",hidden=True)
    if token and (len(token)<16 or token!=ask("Repite la clave","Repeat key",hidden=True)):
        raise ValueError("Clave / Key")
    env["STUDY_API_TOKEN"]=token or secrets.token_urlsafe(32)
    mode = ask("Tutor (offline/local/api)","Tutor (offline/local/api)","offline").lower()
    if mode=="api":
        url=ask("API HTTPS (recibirá extractos)","HTTPS API (will receive excerpts)")
        u=urlsplit(url)
        model=ask("Modelo","Model")
        if u.scheme!="https" or not u.hostname or u.username is not None or u.query or u.fragment or not model:
            raise ValueError("API")
        env.update(STUDY_AI_URL=url,STUDY_AI_MODEL=model,STUDY_AI_KEY=ask("Clave API opcional","Optional API key",hidden=True))
    elif mode=="local":
        env.update(STUDY_LLAMA="/models/llama-cli",STUDY_GGUF="/models/model.gguf")
        print("models/llama-cli + models/model.gguf")
    elif mode!="offline":
        raise ValueError("offline / local / api")
    if mode!="offline":
        env["STUDY_TUTOR_PROMPT"]=ask("Instrucciones opcionales","Optional prompt")
    folder=ask("Carpeta de materiales","Materials folder","./inbox")
    if folder!="./inbox" and (not Path(folder).is_absolute() or not Path(folder).is_dir() or ":" in folder):
        raise ValueError("Absolute directory required")
    lab=ask("Laboratorio (ssh/docker/kubernetes/openshift/proxmox)","Lab (ssh/docker/kubernetes/openshift/proxmox)","theory")
    if lab not in ("theory","ssh","docker","kubernetes","openshift","proxmox"):
        raise ValueError("Lab")
    env.update(STUDY_INBOX_PATH=folder,STUDY_DEFAULT_LAB=lab)
    library = ask("Carpeta de la biblioteca, vacía para omitirla", "Library folder, blank to skip")
    if library:
        if not Path(library).is_absolute() or not Path(library).is_dir() or any(c in library for c in ":\"'\\\r\n\0"):
            raise ValueError("Absolute directory required")
        env["STUDY_LIBRARY_PATH"] = library
    if any(any(c in v for c in "'\\\r\n\0") for v in env.values()):
        raise ValueError("Invalid character")
    with open(".env","x",opener=lambda path,flags:os.open(path,flags,0o600)) as f:
        for k,v in env.items():
            f.write(f"{k}='{v}'\n")
    print(".env → STUDY_API_TOKEN · docker compose up -d --build")


if __name__=="__main__":
    setup()
