"""Compare wheel bytes and diagnose unpacked differences; no tolerance."""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

def compare(left,right):
    paths=[]
    for folder in (left,right):
        wheels=list(Path(folder).glob("*.whl"))
        if len(wheels)!=1:raise ValueError("Expected exactly one wheel per build")
        paths.append(wheels[0])
    a,b=paths
    if a.name!=b.name:raise ValueError("Wheel filename mismatch")
    sha=lambda path:hashlib.sha256(path.read_bytes()).hexdigest()
    def members(path):
        with ZipFile(path) as z:
            names=z.namelist()
            if len(names)!=len(set(names)):raise ValueError("Duplicate wheel members")
            return {name:hashlib.sha256(z.read(name)).hexdigest() for name in names}
    x,y=members(a),members(b)
    different=sorted(k for k in x.keys()|y.keys() if x.get(k)!=y.get(k))
    return {"filename":a.name,"left_sha256":sha(a),"right_sha256":sha(b),
            "members_left":len(x),"members_right":len(y),"different_members":different,
            "identical_bytes":sha(a)==sha(b),
            "scope":"controlled Linux build comparison; not a universal reproducible-build guarantee"}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("left",type=Path);p.add_argument("right",type=Path);p.add_argument("--output",type=Path)
    args=p.parse_args();result=compare(args.left,args.right)
    raw=json.dumps(result,indent=2)
    if args.output:args.output.write_text(raw+"\n",encoding="utf-8")
    print(raw)
    if not result["identical_bytes"] or result["different_members"]:raise SystemExit(1)
if __name__=="__main__":main()
