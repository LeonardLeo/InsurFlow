"""Allowlisted, JSON-only synthetic calculation worker.

Never import the workspace or audit store, open user-specified paths, or execute
arbitrary functions. The parent remains responsible for identity and records.
"""
import json
import sys
from .worker_limits import apply_limits

INPUT_LIMIT=64_000_000
OUTPUT_LIMIT=16_000_000
OPERATIONS=frozenset(("investigation","roster-search","plan-sensitivity","connected-workforce","workforce","stress-search"))
SCHEMA="insurflow-calculation-ipc-v1"

def dispatch(operation,book,records,seed,inputs):
    from .investigation import build
    from .roster_search import search as roster_search
    from .plan_sensitivity import assess_sensitivity
    from .connected_workforce import experiment
    from .workforce import compare
    from .optimisation import search as stress_search
    if operation=="investigation":
        return build(book,records,**inputs,runs=20,seed=seed)
    if operation=="roster-search":
        return roster_search(book,records,**inputs,runs=10,seed=seed)
    if operation=="plan-sensitivity":
        return assess_sensitivity(book,records,inputs["plan"],inputs["scenario"])
    if operation=="connected-workforce":
        return experiment(book,records,**inputs,runs=20,seed=seed)
    if operation=="workforce":
        return compare(**inputs,runs=20,seed=seed)
    if operation=="stress-search":
        return stress_search(records,inputs["plan"],inputs["agents"],runs=20,seed=seed,
                             stress=inputs["stress"],dataset_id=inputs["dataset_id"])
    raise ValueError("Unknown calculation operation")

def execute(payload):
    if (not isinstance(payload,dict) or set(payload)!={"schema","operation","book","records","seed","inputs"}
        or payload["schema"]!=SCHEMA or payload["operation"] not in OPERATIONS
        or not isinstance(payload["book"],dict) or not isinstance(payload["records"],list)
        or type(payload["seed"]) is not int or not isinstance(payload["inputs"],dict)):
        raise ValueError("Invalid calculation request")
    return dispatch(payload["operation"],payload["book"],payload["records"],payload["seed"],payload["inputs"])

def encode(value):
    return json.dumps(value,allow_nan=False,separators=(",",":")).encode("utf-8")

def main():
    # Set limits before parsing inputs or importing model implementations.
    if len(sys.argv)!=2 or not sys.argv[1].isascii() or not sys.argv[1].isdigit():
        raise SystemExit(2)
    try:apply_limits(int(sys.argv[1]),OUTPUT_LIMIT)
    except (ValueError,OSError,RuntimeError):raise SystemExit(3)
    try:
        raw=sys.stdin.buffer.read(INPUT_LIMIT+1)
        if len(raw)>INPUT_LIMIT:raise ValueError("Calculation input exceeds worker limit")
        value=execute(json.loads(raw))
        result={"schema":SCHEMA,"status":"ok","result":value}
        encoded=encode(result)
        if len(encoded)>OUTPUT_LIMIT:
            encoded=encode({"schema":SCHEMA,"status":"unavailable","error":"Calculation result exceeds worker limit"})
    except (ValueError,TypeError,KeyError,OverflowError,RecursionError) as exc:
        encoded=encode({"schema":SCHEMA,"status":"invalid","error":str(exc)[:400]})
    except Exception:
        encoded=encode({"schema":SCHEMA,"status":"unavailable","error":"Calculation worker failed"})
    sys.stdout.buffer.write(encoded)
    sys.stdout.buffer.flush()

if __name__=="__main__":main()
