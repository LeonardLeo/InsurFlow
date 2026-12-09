"""Reproducible executive demonstration, from source records to decision evidence."""
import argparse
import json
from pathlib import Path
from .lifecycle import generate_book
from .linked import generate_linked
from .evidence import priorities,fingerprint
from .connected_workforce import experiment,example_inputs
from .snapshot import MemorySource,import_snapshot

def build(customers=1000,seed=42):
    if type(customers) is not int or not 1000<=customers<=10000:
        raise ValueError("Demo customers must be 1000..10000")
    book,manifest,snapshot=import_snapshot(MemorySource(generate_book(customers,seed)).get)
    records=generate_linked(book,customers,seed)
    ranking=priorities(book,records)
    inputs=example_inputs()
    # Pick the highest ranked supported category, not a favourable result.
    first=next((p for p in ranking["priorities"] if p["model_available"]),None)
    if first is None:
        raise ValueError("No supported investigation in generated demo")
    inputs["reason"]=first["reason"]
    decision=experiment(book,records,**inputs,seed=seed)
    report={"schema":"insurflow-executive-demo-v1","customers":customers,"seed":seed,
            "snapshot":snapshot,"manifest":manifest,"priority":first,"decision":decision,
            "limitations":["All source records and assumptions are fictional.",
                           "Highest recorded fallback workload determines the selected problem; not a claim of causality.",
                           "The four-arm screen is a planning experiment, not a pilot or deployment approval."]}
    report["demo_id"]=fingerprint(report)
    return report

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--customers",type=int,default=1000)
    parser.add_argument("--seed",type=int,default=42)
    parser.add_argument("--output",type=Path)
    parser.add_argument("--story",action="store_true",help="Build the complete stress-tested decision demonstration")
    parser.add_argument("--html",type=Path,help="Write printable HTML for the decision story")
    a=parser.parse_args()
    if a.html and not a.story:parser.error("--html requires --story")
    if a.story:
        from .executive_story import build_story,render_story
        report=build_story(a.customers,a.seed)
        if a.html:a.html.write_text(render_story(report),encoding="utf-8")
    else:report=build(a.customers,a.seed)
    raw=json.dumps(report,indent=2,allow_nan=False)
    if a.output:
        a.output.write_text(raw+"\n",encoding="utf-8")
    else:
        print(raw)

if __name__=="__main__":
    main()
