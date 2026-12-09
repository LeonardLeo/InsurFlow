"""Retain complete candidate reports to diagnose any nested platform difference."""
import json
from pathlib import Path
from insurflow.executive_story import build_story
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.investigation import build
from insurflow.numerics import PORTABLE,LEGACY

def main():
    out=Path("platform-evidence");out.mkdir(exist_ok=True)
    story=build_story()
    b=generate_book(1000);r=generate_linked(b,1000)
    from copy import deepcopy
    s=story["roster_search"]
    candidate=s["candidates"][-1]
    x=deepcopy(s["inputs"]);x["proposal"]=candidate["proposal"]
    for profile in (LEGACY,PORTABLE):
        plan=build(b,r,x,s["strategy"],s["stress"],runs=s["runs"],seed=s["seed"],numerical_profile=profile)
        if profile==PORTABLE:assert plan["evidence_id"]==candidate["evidence_id"]
        (out/(profile+".json")).write_text(json.dumps(plan,sort_keys=True,separators=(",",":")),encoding="utf-8",newline="\n")
    (out/"story.json").write_text(json.dumps(story,sort_keys=True,separators=(",",":")),encoding="utf-8",newline="\n")
if __name__=="__main__":main()
