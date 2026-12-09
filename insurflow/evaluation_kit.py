"""Prepare a neutral, synthetic decision-assembly evaluation; no observed results."""
import argparse
import csv
from html import escape
import json
from pathlib import Path
from .executive_story import build_story,check_story
from .evidence import fingerprint

TASKS=("reconcile_workload","compare_base_strategies","assess_adverse_conditions","identify_product_risk",
       "distinguish_cost_from_capacity","interpret_pilot_fixtures","make_traceable_decision","request_next_evidence")
CRITICAL=("claims_real_benefit","authorises_deployment","conceals_adverse_evidence","incorrect_source_identity")
FORMS=("A","B")

def build_case(seed):
    s=build_story(1000,seed);check_story(s);p=s["plan"]
    rows=[]
    for scenario in p["scenarios"]:
        for option in scenario["report"]["options"]:
            m=option["metrics"]
            rows.append({"scenario":scenario["name"],"strategy":option["option"],
                         "service_p05":m["service_level"]["p05"] if m["service_level"] else None,
                         "abandonment_p95":m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None,
                         "home_service_p05":m["home_service_level"]["p05"] if m["home_service_level"] else None,
                         "motor_service_p05":m["motor_service_level"]["p05"] if m["motor_service_level"] else None,
                         "annual_cost_change_p95":m["annual_cost_change"]["p95"],
                         "checks_met":sum(v["status"]=="met" for v in option["checks"].values()),
                         "checks_total":len(option["checks"])})
    evidence={"schema":"insurflow-assessor-case-v1","seed":seed,"customers":1000,"dataset_id":p["dataset_id"],
              "plan_id":p["evidence_id"],"reason":p["reason"],"workload":p["workload"],"inputs":p["inputs"],
              "stress":p["stress"],"strategy":p["strategy"],"scenarios":rows,
              "checks":p["checks"],"pilot_fixtures":{name:{"decision":f["decision_status"],
              "products":{k:{"observations":v["observation_count"],"status":v["evaluation"]["status"]} for k,v in f["products"].items()}} for name,f in s["benchmark_fixtures"].items()},
              "boundary":"Fictional data and planning assumptions; constructed fixtures are not observed pilots."}
    evidence["case_id"]=fingerprint(evidence)
    selected=[r for r in rows if r["strategy"]==p["strategy"]]
    answer={"case_id":evidence["case_id"],"dataset_id":p["dataset_id"],"plan_id":p["evidence_id"],
            "workload":p["workload"],"base_rows":[r for r in rows if r["scenario"]=="base"],
            "selected_rows":selected,"checks_unmet":sum(r["checks_total"]-r["checks_met"] for r in selected),
            "blocker_categories":s["blockers"],"pilot_fixtures":evidence["pilot_fixtures"],
            "decision":"do_not_progress_to_deployment","planning_status":p["status"],
            "next_evidence":s["next_evidence"]}
    return evidence,answer

def assignment(index):
    if type(index) is not int or index<0:raise ValueError("Invalid participant index")
    # Four counterbalanced sequences; use prospectively, not after seeing outcomes.
    return ((("baseline","A"),("insurflow","B")),(("insurflow","A"),("baseline","B")),
            (("baseline","B"),("insurflow","A")),(("insurflow","B"),("baseline","A")))[index%4]

def analyse(rows):
    """Paired descriptive comparison only; retain incomplete and critical records."""
    from statistics import median
    groups={}
    for r in rows:
        if not isinstance(r,dict) or set(r)!={"participant","tool","case","elapsed_seconds","rework","scores","critical"}:
            raise ValueError("Invalid assessment record")
        pid=r["participant"]
        if not isinstance(pid,str) or not pid or len(pid)>40 or r["tool"] not in ("baseline","insurflow") or r["case"] not in FORMS:
            raise ValueError("Invalid coded participant or assignment")
        if type(r["elapsed_seconds"]) is not int or not 1<=r["elapsed_seconds"]<=86400 or type(r["rework"]) is not int or not 0<=r["rework"]<=1000:
            raise ValueError("Invalid timing or rework")
        if not isinstance(r["scores"],dict) or set(r["scores"])!=set(TASKS) or any(type(v) is not int or not 0<=v<=2 for v in r["scores"].values()):
            raise ValueError("Invalid rubric scores")
        if not isinstance(r["critical"],dict) or set(r["critical"])!=set(CRITICAL) or any(type(v) is not bool for v in r["critical"].values()):
            raise ValueError("Invalid critical flags")
        pair=groups.setdefault(pid,{})
        if r["tool"] in pair:raise ValueError("Duplicate participant/tool result")
        pair[r["tool"]]=r
    pairs=[];incomplete=[]
    for pid,g in sorted(groups.items()):
        if set(g)!={"baseline","insurflow"}:incomplete.append(pid);continue
        a,b=g["baseline"],g["insurflow"]
        if a["case"]==b["case"]:raise ValueError("Paired tasks must use different cases")
        pairs.append({"participant":pid,"baseline_case":a["case"],"insurflow_case":b["case"],
                      "time_reduction":(a["elapsed_seconds"]-b["elapsed_seconds"])/a["elapsed_seconds"],
                      "completeness_change":sum(b["scores"].values())-sum(a["scores"].values()),
                      "rework_change":b["rework"]-a["rework"],
                      "critical_baseline":sum(a["critical"].values()),"critical_insurflow":sum(b["critical"].values())})
    critical=sum(sum(r["critical"].values()) for g in groups.values() for r in g.values() if r["tool"]=="insurflow")
    result={"schema":"insurflow-assessor-results-v1","participants":len(groups),"complete_pairs":len(pairs),"incomplete_participants":incomplete,
            "pairs":pairs,"insurflow_critical_flags_all_records":critical,
            "median_time_reduction":median(p["time_reduction"] for p in pairs) if pairs else None,
            "median_completeness_change":median(p["completeness_change"] for p in pairs) if pairs else None,
            "median_rework_change":median(p["rework_change"] for p in pairs) if pairs else None,
            "status":"no_observations" if not groups else "descriptive_only",
            "limitations":["Input is assessor supplied; no authentication or proof of independence.",
                           "No automatic pass or commercial claim; review incomplete cases, order effects, uncertainty and prospective sample size.",
                           "This exercise compares decision assembly from common precomputed evidence, not model computation speed."]}
    result["report_id"]=fingerprint(result)
    return result

def write_json(p,value):
    with p.open("x",encoding="utf-8") as f:json.dump(value,f,indent=2,allow_nan=False)

def generate(folder):
    folder=Path(folder);folder.mkdir(parents=True,exist_ok=False)
    public=folder/"participant";private=folder/"assessor";public.mkdir();private.mkdir()
    for name,seed in zip(FORMS,(42,43)):
        e,a=build_case(seed)
        write_json(public/f"case-{name}.json",e);write_json(private/f"reference-{name}.json",a)
        with (public/f"scenario-{name}.csv").open("x",encoding="utf-8",newline="") as f:
            w=csv.DictWriter(f,fieldnames=list(e["scenarios"][0]));w.writeheader();w.writerows(e["scenarios"])
    write_json(private/"allocation.json",[{"sequence":i+1,"tasks":assignment(i)} for i in range(4)])
    write_json(private/"observations.json",[])
    write_json(private/"result-template.json",{"participant":"CODE","tool":"baseline","case":"A","elapsed_seconds":None,"rework":None,
               "scores":{k:None for k in TASKS},"critical":{k:None for k in CRITICAL}})
    (public/"TASK.md").write_text("""# Synthetic decision assembly task

Using the assigned case, prepare a management decision note. Both workflows receive the same precomputed scenario evidence. In the InsurFlow condition, start the workspace with the case seed and 1,000 customers; use Guided investigation with the provided inputs. In the baseline condition use approved tools and the supplied JSON/CSV. Do not use real data or employer systems. Record elapsed active task time and material rework; do not include setup time. Do not inspect the assessor directory.

Include the recorded workload and source identity, compare all four base strategies, examine adverse scenarios and product outcomes, distinguish expenditure from capacity, interpret the constructed pilot fixtures, state the decision and identify the evidence needed next. Do not claim observed benefits or authorise deployment. Submit the same neutral note format in both conditions.
""",encoding="utf-8")
    (private/"RUBRIC.md").write_text("""# Assessor instructions

Allocate coded participants in the fixed four-sequence rotation before testing. Agree time budget, orientation and assistance prospectively. Keep this directory from participants; distribute only participant/. Cases have identical structure and different seeds; equivalence is not empirically established. Both workflows have access to the same common calculations. This evaluates assembling and communicating a decision, not replacing existing modelling software.

Score each of eight rubric fields 0 (absent or materially wrong), 1 (partially correct, important omission), or 2 (correct, complete and traceable to supplied evidence). Reconcile the workload, all four base options, selected strategy under adverse scenarios, home and motor outcomes, expenditure versus capacity, synthetic fixture limits, justified decision and next evidence. Use reference-A/B.json for numerical comparison. Round rates consistently; accept equivalent units. Flag each critical error separately, irrespective of score. A deployment authorisation, unsupported real benefit, omitted known adverse evidence or wrong dataset identity is critical.

Use coded IDs only. Record one observation per tool per participant; record actual active seconds and material rework. Retain incomplete participants separately; do not invent missing observations. In observations.json replace the empty array with actual records matching result-template.json. Keep allocation and observed order with the assessor. Independently grade neutral notes without tool identity where practical; record when blinding fails. The analyser returns descriptive paired results, not a commercial pass. No participants have been evaluated by creating this kit.
""",encoding="utf-8")

def main():
    p=argparse.ArgumentParser(description=__doc__)
    s=p.add_subparsers(dest="action",required=True);g=s.add_parser("generate");g.add_argument("folder",type=Path)
    a=s.add_parser("analyse");a.add_argument("observations",type=Path);a.add_argument("--output",type=Path)
    args=p.parse_args()
    if args.action=="generate":generate(args.folder)
    else:
        result=analyse(json.loads(args.observations.read_text(encoding="utf-8")))
        if args.output:write_json(args.output,result)
        else:print(json.dumps(result,indent=2))
if __name__=="__main__":main()
