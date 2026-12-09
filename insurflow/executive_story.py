"""A reproducible decision narrative, not a favourable-result showcase."""
from html import escape
from .snapshot import MemorySource,import_snapshot
from .lifecycle import generate_book
from .linked import generate_linked
from .evidence import priorities,fingerprint
from .investigation import build,assess,template,check_integrity
from .connected_workforce import example_inputs
from .roster_search import search
from .numerics import PORTABLE,LEGACY
from .executive import table,money,pct,label

SCHEMA="insurflow-executive-story-v1"

def blockers(plan):
    groups={"service":0,"abandonment":0,"expenditure":0,"breaks":0,"resolution":0}
    for scenario in plan["checks"]:
        for key,value in scenario["checks"].items():
            if value["status"]=="met":continue
            group="resolution" if key.endswith("_pp") else "expenditure" if key=="cost" else "breaks" if key=="breaks" else "abandonment" if key.endswith("abandonment") else "service"
            groups[group]+=1
    return groups

def build_story(customers=1000,seed=42,*,numerical_profile=PORTABLE):
    if type(customers) is not int or not 1000<=customers<=10000 or type(seed) is not int:
        raise ValueError("Story requires 1000..10000 customers and integer seed")
    book,manifest,snapshot=import_snapshot(MemorySource(generate_book(customers,seed)).get)
    records=generate_linked(book,customers,seed)
    ranking=priorities(book,records)
    priority=next((p for p in ranking["priorities"] if p["model_available"]),None)
    if priority is None:raise ValueError("No supported investigation in generated story")
    inputs=example_inputs()
    inputs["reason"]=priority["reason"]
    # Fix the intervention, strategy, search budget and stress before seeing results.
    plan=build(book,records,inputs,"combined",stress=.2,runs=20,seed=seed,numerical_profile=numerical_profile)
    roster=search(book,records,inputs,"combined",stress=.2,budget=4,runs=10,seed=seed,numerical_profile=numerical_profile)
    fixtures={name:assess(plan,template(plan,name)) for name in ("harm","small","no_benefit","safe")}
    counts=blockers(plan)
    actions=[]
    for category,question,owner in (
        ("service","Reconcile offered demand, interval arrival patterns and compatible staffing with an independently measured baseline.","Operations and workforce planning"),
        ("abandonment","Distinguish abandonment from transfers, repeat contacts and closing-time outcomes; test the patience distribution.","Operations and customer service"),
        ("expenditure","Obtain a costed technology proposal and distinguish released capacity from genuinely avoidable expenditure.","Finance and technology"),
        ("breaks","Check paid time, break policy and feasible intraday cover against the actual operating constraints.","Workforce planning"),
        ("resolution","Agree outcome measures and acceptable loss by product and support cohort; size a controlled pilot.","Customer outcomes and risk")):
        if counts[category]:actions.append({"category":category,"failed_checks":counts[category],"question":question,"suggested_owner":owner})
    story={"schema":SCHEMA,"customers":customers,"seed":seed,"snapshot":snapshot,"manifest":manifest,
           "selection_rule":"Highest recorded fallback handling workload among supported failure categories; default combined strategy selected before simulation.",
           "plan":plan,"roster_search":roster,"benchmark_fixtures":fixtures,"blockers":counts,"next_evidence":actions,
           "decision":"do_not_progress_to_deployment",
           "review_status":"external_review_not_performed",
           "limitations":["Fictional source records and assumed operating parameters. No actual insurer data or realised benefits.",
                          "The pilot cases are deterministic benchmark fixtures, not independent pilot observations.",
                          "The roster search evaluates a bounded neighbourhood, not a global optimum. A selected roster would require a fresh recorded plan.",
                          "Existing enterprise analytics, process intelligence and workforce tools may support equivalent work. Comparative usefulness has not been measured.",
                          "No investment approval, compliance assessment or deployment authorisation."]}
    if numerical_profile!=LEGACY:
        story["numerical_profile"]=numerical_profile
    story["story_id"]=fingerprint(story)
    return story

def check_story(story):
    if story.get("schema")!=SCHEMA or fingerprint({k:v for k,v in story.items() if k!="story_id"})!=story.get("story_id"):
        raise ValueError("Story fingerprint mismatch")
    p=story["plan"];check_integrity(p)
    r=story["roster_search"]
    if r["dataset_id"]!=p["dataset_id"] or r["inputs"]!=p["inputs"] or r["strategy"]!=p["strategy"] or r["stress"]!=p["stress"] or fingerprint({k:v for k,v in r.items() if k!="search_id"})!=r["search_id"]:
        raise ValueError("Search evidence mismatch")
    profile=story.get("numerical_profile",LEGACY)
    if p.get("numerical_profile",LEGACY)!=profile or r.get("numerical_profile",LEGACY)!=profile:raise ValueError("Story numerical profile mismatch")
    for f in story["benchmark_fixtures"].values():
        if f["plan_id"]!=p["plan_id"] or f["dataset_id"]!=p["dataset_id"] or f["investment_evidence_id"]!=p["evidence_id"] or fingerprint({k:v for k,v in f.items() if k!="evidence_id"})!=f["evidence_id"]:
            raise ValueError("Pilot fixture evidence mismatch")
    if blockers(p)!=story["blockers"]:raise ValueError("Blocker summary mismatch")
    if story["decision"]!="do_not_progress_to_deployment" or story["review_status"]!="external_review_not_performed":
        raise ValueError("Invalid demonstration decision")

def render_story(story):
    check_story(story)
    esc=lambda v:escape(str(v),quote=True)
    p=story["plan"];w=p["workload"];search_report=story["roster_search"]
    checks=[v for s in p["checks"] for v in s["checks"].values()]
    passed=sum(v["status"]=="met" for v in checks)
    def bound(m,k,b):return m[k][b] if m[k] else None
    rows=[]
    for o in p["scenarios"][0]["report"]["options"]:
        m=o["metrics"]
        rows.append([label(o["option"]),pct(bound(m,"service_level","p05")),pct(bound(m,"abandonment_rate","p95")),money(bound(m,"annual_cost_change","p95")),sum(v["status"]=="met" for v in o["checks"].values())])
    stress=[]
    for s in p["scenarios"]:
        o=next(o for o in s["report"]["options"] if o["option"]==p["strategy"]);m=o["metrics"]
        stress.append([label(s["name"]),pct(bound(m,"service_level","p05")),pct(bound(m,"abandonment_rate","p95")),money(bound(m,"annual_cost_change","p95")),sum(v["status"]=="met" for v in o["checks"].values())])
    roster_rows=[[r["name"],r["checks_failed"],pct(r["worst_service"]),money(r["worst_cost_change"])] for r in search_report["candidates"]]
    fixture_rows=[[label(name),label(f["products"]["home"]["evaluation"]["status"]),label(f["products"]["motor"]["evaluation"]["status"]),label(f["decision_status"])] for name,f in story["benchmark_fixtures"].items()]
    actions="".join('<li><strong>'+esc(label(a["category"]))+' · '+str(a["failed_checks"])+' unmet checks</strong><span>'+esc(a["question"])+'</span><small>'+esc(a["suggested_owner"])+'</small></li>' for a in story["next_evidence"]) or "<li>All modelled checks met. Establish independent observations and accountable review.</li>"
    decision="Revise the proposal" if p["status"]!="planning_checks_met" else "Seek independent verification"
    return f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>InsurFlow | Investment decision demonstration</title><style>
*{{box-sizing:border-box}}body{{margin:0;background:#f6f3ee;color:#392033;font:15px/1.5 system-ui,sans-serif}}main{{max-width:1060px;margin:28px auto;background:#fff;padding:42px 48px}}header{{display:flex;justify-content:space-between;align-items:center;border-bottom:2px solid #512e43;padding-bottom:14px;gap:12px}}.brand{{font-weight:750;font-size:25px;letter-spacing:-1px}}.brand span{{color:#9c502f}}.kicker{{font-size:11px;letter-spacing:1.4px;text-transform:uppercase;color:#665b60;font-weight:700}}h1{{font:42px/1.12 Georgia,serif;letter-spacing:-1px;margin:24px 0 8px}}h2{{font:25px/1.2 Georgia,serif;margin:30px 0 10px}}p{{margin:7px 0 14px}}.lead{{background:#512e43;color:#fff;padding:22px 24px;margin:18px 0;display:grid;grid-template-columns:1.6fr 1fr;gap:18px}}.lead h2{{margin:4px 0 8px;font-size:31px}}.lead .kicker,.lead small{{color:#eadde4}}.lead strong{{display:block;font-size:32px;font-variant-numeric:tabular-nums}}.lead aside{{border-left:1px solid #9b788b;padding-left:18px;align-self:center}}.measures{{display:grid;grid-template-columns:repeat(3,1fr);gap:0;border-top:1px solid #ded6cf;border-bottom:1px solid #ded6cf;margin:18px 0}}.measures div{{padding:14px;border-right:1px solid #ded6cf}}.measures div:last-child{{border:0}}.measures strong{{display:block;font:29px Georgia,serif}}.measures small,.note{{font-size:12px;color:#665b60}}table{{border-collapse:collapse;width:100%;font-size:13px;margin:8px 0 16px}}th,td{{text-align:left;padding:9px 8px;border-bottom:1px solid #ded6cf;vertical-align:top;overflow-wrap:anywhere}}th{{background:#eee7e4;font-size:11px}}td:not(:first-child){{font-variant-numeric:tabular-nums}}.table-wrap{{overflow:auto}}.actions{{list-style:none;margin:0;padding:0}}.actions li{{border-top:1px solid #ded6cf;padding:10px 0}}.actions span,.actions small{{display:block}}.actions small{{color:#665b60}}footer{{border-top:2px solid #512e43;margin-top:26px;padding-top:14px;overflow-wrap:anywhere}}@media(max-width:680px){{main{{padding:18px;margin:0}}header{{align-items:flex-start}}h1{{font-size:31px}}.lead{{grid-template-columns:1fr;padding:15px}}.lead aside{{border-left:0;border-top:1px solid #9b788b;padding:10px 0 0}}.measures div{{padding:8px}}.measures strong{{font-size:22px}}table{{font-size:11px}}th,td{{padding:6px 4px}}}}@media print{{body{{background:white}}main{{padding:0;margin:0}}.lead{{color:#392033;background:#f6f3ee}}.lead .kicker,.lead small{{color:#392033}}tr,li,.lead,.measures{{break-inside:avoid}}h2{{break-after:avoid}}}}
</style></head><body><main><header><div class="brand">Insur<span>Flow</span></div><div class="kicker">Synthetic investment demonstration</div></header>
<h1>Should we invest in this servicing change?</h1><p>{esc(label(p["reason"]))} · Technology and workforce comparison · Fixed synthetic assumptions</p>
<section class="lead"><div><div class="kicker">Synthetic management position</div><h2>{decision}</h2><p>Do not progress to deployment. No independent operational review or benefit measurement has been performed.</p></div><aside><strong>{passed}/{len(checks)}</strong><small>Planning checks met across four conditions</small></aside></section>
<h2>01 / Recorded problem</h2><p>{esc(story["selection_rule"])} The selected failure category is an investigation priority, not proof of the underlying cause.</p><div class="measures"><div><strong>{w["cases"]}</strong><small>Affected cases</small></div><div><strong>{w["policies"]}</strong><small>Distinct policies</small></div><div><strong>{w["contact_minutes"]/60:.2f}h</strong><small>Recorded fallback handling</small></div></div>
<h2>02 / Alternative investments</h2><p>{p["inputs"]["demand"]["contacts"]} assumed daily contacts, {p["inputs"]["annual_shifts"]} representative annual shifts. Costs are modelled expenditure changes, not realised savings.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Modelled evidence table">{table(["Strategy","Service P05","Abandonment P95","Annual cost change P95","Checks met / 14"],rows)}</div>
<h2>03 / Stress the selected proposal</h2><p>{p["stress"]:.0%} adverse scenario magnitude. Every scenario has its own current-operation comparator.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Modelled evidence table">{table(["Condition","Service P05","Abandonment P95","Annual cost change P95","Checks met / 14"],stress)}</div>
<h2>04 / Search for a better roster</h2><p>{search_report["evaluated"]} of {search_report["neighbourhood_size"]} neighbouring rosters evaluated. Result: <strong>{esc(label(search_report["status"]))}</strong>. No alternative is adopted automatically.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Modelled evidence table">{table(["Neighbour","Unmet checks","Worst service P05","Worst annual cost P95"],roster_rows)}</div>
<h2>05 / Challenge the verification logic</h2><p>These four constructed benchmark fixtures exercise the verification engine. They are not measured pilot results and cannot override failed planning.</p><div class="table-wrap" tabindex="0" role="region" aria-label="Modelled evidence table">{table(["Fixture","Home screen","Motor screen","Decision"],fixture_rows)}</div>
<h2>06 / Evidence required next</h2><ul class="actions">{actions}</ul><p class="note">Compare the time, rework and decision completeness of this workflow against the insurer's existing approved tools before proposing adoption.</p>
<footer><div class="kicker">Provenance and limits</div><p class="note">Source: {story["customers"]} generated customers; seed {story["seed"]}. Dataset: {esc(p["dataset_id"])}<br>Plan: {esc(p["evidence_id"])}<br>Story: {esc(story["story_id"])}</p><p class="note">{esc(" ".join(story["limitations"]))}</p></footer></main></body></html>"""
