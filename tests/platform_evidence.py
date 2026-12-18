"""Retain complete candidate reports to diagnose any nested platform difference."""
import json
from pathlib import Path
from insurflow.executive_story import build_story
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.investigation import build
from insurflow.numerics import PORTABLE,LEGACY
from insurflow.plan_sensitivity import assess_sensitivity
from insurflow.connected_workforce import example_inputs
from insurflow.temporal_billing import example as billing_example, replay, verify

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
    for seed in (42,43,71):
        b=generate_book(1000,seed);r=generate_linked(b,1000,seed)
        inputs=example_inputs();inputs["demand"]["contacts"]=100
        plan=build(b,r,inputs,"combined",runs=10,seed=seed,numerical_profile=PORTABLE)
        reports={name:assess_sensitivity(b,r,plan,name) for name in ("base","compound_pressure")}
        (out/f"sensitivity-{seed}.json").write_text(json.dumps({"plan":plan,"reports":reports},sort_keys=True,separators=(",",":")),encoding="utf-8",newline="\n")
    temporal=[replay(**billing_example(),as_of=d) for d in ("2024-04-10","2024-04-11","2024-06-20","2024-06-21","2024-06-24","2024-06-25")]
    assert all(verify(r) for r in temporal)
    (out/"temporal-billing.json").write_text(json.dumps(temporal,sort_keys=True,separators=(",",":")),encoding="utf-8",newline="\n")
    (out/"story.json").write_text(json.dumps(story,sort_keys=True,separators=(",",":")),encoding="utf-8",newline="\n")
if __name__=="__main__":main()
