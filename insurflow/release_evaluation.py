"""Generate and verify an inventory of evaluation artefacts, not a signed release."""
import argparse
import hashlib
import json
from importlib.metadata import version
from pathlib import Path
import re
from .evidence import fingerprint

SCHEMA="insurflow-evaluation-manifest-v1"
REQUIRED={"installed-source-acceptance.json","executive-demo.json","executive-story.json","executive-story.html","ceo-evaluation.md","cto-evaluation.md","release-evaluation.md"}

def file_digest(path):
    h=hashlib.sha256()
    with path.open("rb") as f:
        for data in iter(lambda:f.read(1024*1024),b""):h.update(data)
    return {"bytes":path.stat().st_size,"sha256":h.hexdigest()}

def inventory(folder,commit,package_version):
    folder=Path(folder)
    if not re.fullmatch(r"[0-9a-f]{40}",commit):raise ValueError("Expected full commit SHA")
    if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+rc[0-9]+",package_version):raise ValueError("Expected candidate version")
    wheel="insurflow-"+package_version+"-py3-none-any.whl"
    names=REQUIRED|{wheel}
    files={}
    for name in sorted(names):
        p=folder/name
        if p.is_symlink() or not p.is_file():raise ValueError("Missing or unsafe evaluation artifact: "+name)
        files[name]=file_digest(p)
    result={"schema":SCHEMA,"commit":commit,"version":package_version,"files":files,
            "classification":"synthetic evaluation candidate; not released or signed"}
    result["manifest_id"]=fingerprint(result)
    return result

def verify(folder,manifest):
    if not isinstance(manifest,dict) or set(manifest)!={"schema","commit","version","files","classification","manifest_id"}:
        raise ValueError("Invalid evaluation manifest")
    if inventory(folder,manifest["commit"],manifest["version"])!=manifest:
        raise ValueError("Evaluation manifest or content mismatch")
    return True

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--commit")
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    path=a.folder/"evaluation-manifest.json"
    if a.verify:
        verify(a.folder,json.loads(path.read_text(encoding="utf-8")))
        print("Evaluation inventory matches.")
    else:
        if not a.commit:p.error("--commit required")
        result=inventory(a.folder,a.commit,version("insurflow"))
        with path.open("x",encoding="utf-8") as f:json.dump(result,f,indent=2)
        print(result["manifest_id"])
if __name__=="__main__":main()
