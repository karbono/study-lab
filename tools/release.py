"""Makes the three files of a version: study-lab.tar.gz, release.json and its signature.

  python3 tools/release.py OUT --key KEY --notes NOTES.json [--rev HEAD]

NOTES.json: {"es": ["…"], "en": ["…"]}. It packs what is versioned in this repository, never the working folder.
"""
import argparse
import datetime
import gzip
import hashlib
import io
import json
from pathlib import Path
import subprocess
import sys
import tarfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"core"))
import update


def main():
    cli = argparse.ArgumentParser(description=__doc__,formatter_class=argparse.RawDescriptionHelpFormatter)
    cli.add_argument("out")
    cli.add_argument("--key",required=True)
    cli.add_argument("--notes",required=True)
    cli.add_argument("--rev",default="HEAD")
    cli.add_argument("--private",action="store_true",help="for one's own servers, from a repository that also holds what is not published")
    o = cli.parse_args()
    if (ROOT/"distribution").is_dir() and not o.private:
        sys.exit("This repository is not the public one: run it there, or add --private for your own servers")
    git = lambda *a:subprocess.run(["git","-C",str(ROOT),*a],check=True,capture_output=True).stdout
    version = git("show",o.rev+":core/VERSION").decode().strip()
    notes = json.loads(Path(o.notes).read_text())
    if update.number(version)==(0,0,0) or not notes.get("es") or not notes.get("en"):
        sys.exit("Check core/VERSION and the notes in both languages")
    source,packed = tarfile.open(fileobj=io.BytesIO(git("archive",o.rev,"core","providers","examples"))),io.BytesIO()
    with gzip.GzipFile(fileobj=packed,mode="wb",mtime=0) as z, tarfile.open(fileobj=z,mode="w") as tar:
        for m in source:
            if m.isfile() or m.isdir():
                m.uid = m.gid = 0
                m.uname = m.gname = ""
                m.pax_headers = {}
                m.name = m.name.rstrip("/")
                tar.addfile(m,source.extractfile(m) if m.isfile() else None)
    raw,out = packed.getvalue(),Path(o.out)
    out.mkdir(parents=True,exist_ok=True)
    (out/"study-lab.tar.gz").write_bytes(raw)
    (out/"release.json").write_text(json.dumps(dict(version=version,date=datetime.date.today().isoformat(),runtime=update.RUNTIME,sha256=hashlib.sha256(raw).hexdigest(),size=len(raw),notes=notes),ensure_ascii=False,indent=1)+"\n")
    (out/"release.json.sig").unlink(missing_ok=True)
    subprocess.run(["ssh-keygen","-q","-Y","sign","-f",o.key,"-n","study-lab-release",str(out/"release.json")],check=True)
    if not update.signed((out/"release.json").read_bytes(),(out/"release.json.sig").read_bytes()):
        sys.exit("Signed with a key that Study Lab does not know: nobody could install this version")
    print(version,len(raw))


if __name__=="__main__":
    main()
