"""Fail on any difference in portable evidence, without ignoring fingerprints."""
import json
from pathlib import Path

def differences(a,b,path=""):
    if type(a)!=type(b):return [(path,repr(a),repr(b))]
    if isinstance(a,dict):
        if a.keys()!=b.keys():return [(path+"/keys",repr(sorted(a)),repr(sorted(b)))]
        return [d for k in sorted(a) for d in differences(a[k],b[k],path+"/"+k)]
    if isinstance(a,list):
        if len(a)!=len(b):return [(path+"/length",len(a),len(b))]
        return [d for i,(x,y) in enumerate(zip(a,b)) for d in differences(x,y,path+"/"+str(i))]
    return [] if a==b else [(path,a,b)]

def main():
    root=Path("platform-downloads")
    report={}
    for version in ("3.10","3.12"):
        linux=root/("platform-ubuntu-24.04-"+version)
        windows=root/("platform-windows-2022-"+version)
        rows={}
        for filename in ("legacy-libm-v1.json","decimal-log-v1.json","story.json","sensitivity-42.json","sensitivity-43.json","sensitivity-71.json","temporal-billing.json"):
            a=linux/filename;b=windows/filename
            diff=differences(json.loads(a.read_text(encoding="utf-8")),json.loads(b.read_text(encoding="utf-8")))
            rows[filename]={"difference_count":len(diff),"differences":diff[:100],"exact_bytes":a.read_bytes()==b.read_bytes()}
        report[version]=rows
    Path("platform-comparison.json").write_text(json.dumps(report,indent=2),encoding="utf-8")
    print(json.dumps(report,indent=2))
    if any(not row[name]["exact_bytes"] for row in report.values() for name in ("decimal-log-v1.json","story.json","sensitivity-42.json","sensitivity-43.json","sensitivity-71.json","temporal-billing.json")):
        raise SystemExit("Portable evidence must match exactly within each Python version")
if __name__=="__main__":main()
