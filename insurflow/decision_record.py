"""Review and portable decision briefs for recorded guided investigations."""
from html import escape
from .evidence import fingerprint
from .investigation import check_integrity
from .numerics import PORTABLE,LOGNORMAL_PROFILE
from .executive import REPORT_TABLE_CSS,REPORT_SCROLL_HINT

def valid_pilot(plan,pilot):
    return (pilot.get("schema")=="insurflow-investigation-pilot-v1"
            and pilot.get("dataset_id")==plan["dataset_id"]
            and pilot.get("plan_id")==plan["plan_id"]
            and pilot.get("investment_evidence_id")==plan["evidence_id"]
            and pilot.get("evidence_id")==fingerprint({k:v for k,v in pilot.items() if k!="evidence_id"}))

def pilot_refs(pilots):
    return [{"id":e["id"],"evidence_id":e["result"]["evidence_id"]} for e in sorted(pilots,key=lambda e:e["id"])]

def sensitivity_refs(plan,entries):
    if len(entries)>=100:raise ValueError("Incomplete sensitivity history")
    refs=[]
    for e in sorted(entries,key=lambda e:e["id"]):
        r=e["result"]
        if (r.get("schema") not in ("insurflow-plan-sensitivity-v1","insurflow-plan-sensitivity-v2") or r.get("dataset_id")!=plan["dataset_id"]
            or r.get("plan_id")!=plan["plan_id"] or r.get("investment_evidence_id")!=plan["evidence_id"]
            or r.get("scenario") not in ("base","compound_pressure") or r.get("strategy")!=plan["strategy"]
            or r.get("reference_replayed") is not True
            or r.get("report_id")!=fingerprint({k:v for k,v in r.items() if k!="report_id"})):
            raise ValueError("Invalid sensitivity evidence")
        if r["schema"]=="insurflow-plan-sensitivity-v2":
            if plan.get("numerical_profile")!=PORTABLE or r.get("lognormal_profile")!=LOGNORMAL_PROFILE:
                raise ValueError("Invalid sensitivity numerical profile")
        elif "lognormal_profile" in r:raise ValueError("Legacy sensitivity cannot declare a new profile")
        reference=next(s["report"] for s in plan["scenarios"] if s["name"]==r["scenario"])
        if r["reference_report_id"]!=reference["report_id"]:
            raise ValueError("Sensitivity reference differs from recorded scenario")
        expected={(d,p) for d in ("exponential","lognormal") for p in ("reservation","fcfs","home_priority")}
        variants=r["variants"]
        if len(variants)!=6 or {(v["distribution"],v["routing"]) for v in variants}!=expected:
            raise ValueError("Incomplete sensitivity variants")
        failed=any(v["unmet_checks"] for v in variants)
        if r["status"]!=("sensitivity_review_required" if failed else "modelled_checks_met"):
            raise ValueError("Sensitivity status differs from checks")
        refs.append({"id":e["id"],"report_id":r["report_id"],"scenario":r["scenario"]})
    return refs

def sensitivity_state(entries):
    if any(e["result"]["status"]!="modelled_checks_met" for e in entries):return "sensitivity_review_required"
    if {e["result"]["scenario"] for e in entries}!={"base","compound_pressure"}:return "sensitivity_incomplete"
    return "modelled_checks_met"

def review(plan,investigation_id,pilots,pilot_id,verdict,note,actor,plan_author,sensitivities=(),reviewed_bundle_id=None):
    check_integrity(plan)
    if actor==plan_author or not isinstance(actor,str) or not actor:
        raise ValueError("Review requires a different authenticated author")
    if verdict not in ("needs_work","candidate_for_further_review") or not isinstance(note,str) or not 1<=len(note.strip())<=500:
        raise ValueError("Invalid review decision or note")
    if pilot_id is not None and (type(pilot_id) is not int or pilot_id<1):
        raise ValueError("Invalid pilot ID")
    if len(pilots)>=100 or any(not valid_pilot(plan,e["result"]) for e in pilots):
        raise ValueError("Incomplete or invalid linked pilot history")
    if any(e.get("actor")==actor for e in pilots):
        raise ValueError("Reviewer must not have authored the underlying pilot evidence")
    if reviewed_bundle_id is not None and (not isinstance(reviewed_bundle_id,str) or len(reviewed_bundle_id)!=64):raise ValueError("Invalid reviewed bundle identity")
    refs=sensitivity_refs(plan,sensitivities)
    if any(e.get("actor")==actor for e in sensitivities):raise ValueError("Reviewer must not have authored sensitivity evidence")
    selected=next((e for e in pilots if e["id"]==pilot_id),None)
    if pilot_id is not None and selected is None:
        raise ValueError("Pilot belongs to a different investigation or dataset")
    if verdict=="candidate_for_further_review" and (
        plan["strategy"]=="roster_only" or plan["status"]!="planning_checks_met" or not selected
        or any(e["result"]["decision_status"]!="candidate_for_further_review" for e in pilots)
        or sensitivity_state(sensitivities)!="modelled_checks_met"):
        raise ValueError("Unmet or incomplete planning, pilot or sensitivity checks cannot be cleared")
    result={"schema":"insurflow-investigation-review-v2","dataset_id":plan["dataset_id"],
            "plan_id":plan["plan_id"],"investment_evidence_id":plan["evidence_id"],"investigation_id":investigation_id,
            "reason":plan["reason"],"option":plan["option"],"pilot_id":pilot_id,
            "pilot_evidence_id":selected["result"]["evidence_id"] if selected else None,
            "pilot_refs":pilot_refs(pilots),"sensitivity_refs":refs,"reviewed_bundle_id":reviewed_bundle_id,"status":verdict,"reviewer":actor,"note":note.strip(),
            "limitations":["Review is of recorded synthetic evidence only. No deployment authorised.",
                           "A subsequent pilot or sensitivity record makes this review historical until the expanded evidence is reviewed."]}
    result["evidence_id"]=fingerprint(result)
    return result

def bundle(plan,investigation_id,pilots,reviews,author=None,sensitivities=()):
    check_integrity(plan)
    if len(pilots)>=100 or len(reviews)>=100:
        raise ValueError("Linked history exceeds review limit; no complete brief can be produced")
    if any(not valid_pilot(plan,e["result"]) for e in pilots):
        raise ValueError("Invalid pilot evidence")
    refs=sensitivity_refs(plan,sensitivities)
    for e in reviews:
        r=e["result"]
        if (r.get("schema") not in ("insurflow-investigation-review-v1","insurflow-investigation-review-v2") or r.get("dataset_id")!=plan["dataset_id"]
            or r.get("plan_id")!=plan["plan_id"] or r.get("investment_evidence_id")!=plan["evidence_id"]
            or r.get("investigation_id")!=investigation_id
            or r.get("evidence_id")!=fingerprint({k:v for k,v in r.items() if k!="evidence_id"})):
            raise ValueError("Invalid review evidence")
    latest=max(reviews,key=lambda e:e["id"]) if reviews else None
    current=bool(latest and latest["result"]["schema"]=="insurflow-investigation-review-v2" and latest["result"]["pilot_refs"]==pilot_refs(pilots) and latest["result"]["sensitivity_refs"]==refs)
    status="review_pending" if latest is None else "review_outdated" if not current else latest["result"]["status"]
    result={"schema":"insurflow-decision-record-v2","investigation_id":investigation_id,"dataset_id":plan["dataset_id"],
            "plan_author":author,"plan":plan,"pilots":pilots,"reviews":reviews,"sensitivities":list(sensitivities),"sensitivity_status":sensitivity_state(sensitivities),"review_current":current,"status":status,
            "limitations":["This is a point-in-time export of synthetic research evidence, not authorisation or verified commercial impact.",
                           "Record fingerprints detect accidental changes; external recipients do not possess the keyed audit secret.",
                           "Pilot outcomes do not verify annual staffing costs, workforce schedules or actual queue performance."]}
    result["bundle_id"]=fingerprint(result)
    return result

def decision_position(b):
    """Shared summary of a validated bundle; no new decision gate or approval."""
    p=b["plan"]
    checks=[v for s in p["checks"] for v in s["checks"].values()]
    blockers=[]
    if p["status"]!="planning_checks_met":blockers.append("planning_checks_unmet")
    if p["strategy"]=="roster_only":blockers.append("workforce_observations_required")
    elif not b["pilots"]:blockers.append("pilot_missing")
    elif any(e["result"]["decision_status"]!="candidate_for_further_review" for e in b["pilots"]):blockers.append("pilot_checks_unmet")
    if b["sensitivity_status"]!="modelled_checks_met":blockers.append(b["sensitivity_status"])
    if b["status"]=="review_pending":blockers.append("independent_review_missing")
    elif b["status"]=="review_outdated":blockers.append("review_outdated")
    elif b["status"]=="needs_work":blockers.append("review_requires_work")
    elif b["status"]!="candidate_for_further_review":raise ValueError("Unknown review status")
    return {"state":"further_review_candidate" if b["status"]=="candidate_for_further_review" and not blockers else "action_required",
            "checks_met":sum(v["status"]=="met" for v in checks),"checks_total":len(checks),"blockers":blockers}

def verify_bundle(b):
    """Rebuild the recorded projection and reject an altered export."""
    if not isinstance(b,dict) or b.get("schema")!="insurflow-decision-record-v2":
        raise ValueError("Invalid decision bundle")
    try:
        expected=bundle(b["plan"],b["investigation_id"],b["pilots"],b["reviews"],b["plan_author"],b["sensitivities"])
    except (KeyError,TypeError) as exc:
        raise ValueError("Invalid decision bundle fields") from exc
    if expected!=b:raise ValueError("Decision bundle or fingerprint mismatch")
    return True

def html_brief(b):
    """Self-contained printable HTML; every interpolated field is escaped."""
    verify_bundle(b)
    esc=lambda v:escape(str(v),quote=True)
    label=lambda v:esc(str(v).replace("_"," "))
    cash=lambda v:"Not available" if v is None else esc(f"£{v:,.2f}")
    pct=lambda v:"Not available" if v is None else esc(f"{v*100:.1f}%")
    p=b["plan"];w=p["workload"];position=decision_position(b)
    rows=[]
    alternative_rows=[]
    for s in p["scenarios"]:
        for o in s["report"]["options"]:
            m=o["metrics"];checks=o["checks"]
            if s["name"]=="base":
                alternative_rows.append(f'<tr><th scope="row">{label(o["option"])}</th><td>{pct(m["service_level"]["p05"] if m["service_level"] else None)}</td><td>{pct(m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None)}</td><td>{cash(m["annual_cost_change"]["p95"])}</td><td>{sum(v["status"]=="met" for v in checks.values())}/{len(checks)}</td></tr>')
            if o["option"]!=p["strategy"]:continue
            rows.append(f'<tr><th scope="row">{label(s["name"])}</th><td>{pct(m["service_level"]["p05"] if m["service_level"] else None)}</td><td>{pct(m["abandonment_rate"]["p95"] if m["abandonment_rate"] else None)}</td><td>{cash(m["annual_cost_change"]["p95"])}</td><td>{sum(v["status"]=="met" for v in checks.values())}/{len(checks)}</td></tr>')
    failed=[]
    for s in p["checks"]:
        for key,value in s["checks"].items():
            if value["status"]!="met":
                failed.append(f'<li>{label(s["scenario"])}: {label(key)} ({label(value["status"])})</li>')
    pilot_rows=[]
    for entry in b["pilots"]:
        r=entry["result"]
        for product,values in r["products"].items():
            pilot_rows.append(f'<tr><th scope="row">#{entry["id"]}</th><td>{label(product)}</td><td>{values["observation_count"]}</td><td>{label(values["evaluation"]["status"])}</td><td>{label(r["decision_status"])}</td></tr>')
    sensitivity_rows=[]
    for entry in b.get("sensitivities",[]):
        r=entry["result"]
        sensitivity_rows.append(f'<tr><th scope="row">#{entry["id"]}</th><td>{label(r["scenario"])}</td><td>{label(r["status"])}</td><td>{sum(len(v["unmet_checks"]) for v in r["variants"])}</td></tr>')
    blocker_rows="".join(f"<li>{label(v)}</li>" for v in position["blockers"]) or "<li>No listed gates outstanding; further review only.</li>"
    cohort_rows="".join(f'<tr><th scope="row">{label(k)}</th><td>{v["affected"]}</td><td>{v["digital_starts"]}</td><td>{pct(v["rate"])}</td></tr>' for k,v in w["cohorts"].items())
    review_rows=[]
    for entry in b["reviews"]:
        r=entry["result"]
        review_rows.append(f'<article><b>#{entry["id"]} · {esc(r["reviewer"])} · {label(r["status"])}</b><p>{esc(r["note"])}</p><small>{esc(entry["recorded_at"])} · {esc(r["evidence_id"])}</small></article>')
    return f'''<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>InsurFlow | Decision brief</title><style>
    *{{box-sizing:border-box}}body{{font:15px/1.5 system-ui,sans-serif;color:#392033;background:#f6f3ee;margin:0}}main{{max-width:1040px;margin:32px auto;background:white;padding:44px}}header{{border-bottom:2px solid #512e43;padding-bottom:18px}}h1{{font:36px Georgia,serif;margin:10px 0}}h2{{font:23px Georgia,serif;margin:28px 0 10px}}small,.note{{color:#665b60;overflow-wrap:anywhere}}.eyebrow{{font-size:12px;font-weight:700;letter-spacing:2px;color:#665b60}}.verdict{{background:#eee7e4;border-left:4px solid #9c502f;padding:16px;margin:20px 0}}.verdict h2{{margin:4px 0 8px}}.brief-table{{overflow-x:auto;max-width:100%}}.brief-table:focus-visible{{outline:3px solid #9c502f}}table{{width:100%;border-collapse:collapse;font-size:13px}}th,td{{border-bottom:1px solid #ded6cf;padding:9px;text-align:left;vertical-align:top}}th{{background:#eee7e4}}article{{border-top:1px solid #ded6cf;padding:10px 0}}ul{{columns:2;padding-left:20px}}li{{break-inside:avoid}}@media(max-width:700px){{main{{padding:20px;margin:0}}ul{{columns:1}}table{{font-size:11px}}th,td{{padding:5px}}}}@media print{{body{{background:white}}main{{margin:0;padding:0}}tr,article{{break-inside:avoid}}}}
    {REPORT_TABLE_CSS}</style></head><body><main><header><div class="eyebrow">INSURFLOW / INDEPENDENT SYNTHETIC RESEARCH</div><h1>Decision brief</h1><div>Investigation #{b["investigation_id"]} · {label(p["reason"])}</div></header>
    <div class="verdict"><div class="eyebrow">CURRENT DECISION POSITION</div><h2>{label(position["state"])}</h2><b>Review state: {label(b["status"])}</b><p>Planning: {label(p["status"])} · Selected strategy: {label(p["strategy"])} · {position["checks_met"]}/{position["checks_total"]} modelled checks met.</p><p>Outstanding evidence:</p><ul>{blocker_rows}</ul><p>No deployment authorised. This is a synthetic research record, not verified commercial impact.</p></div>
    <h2>01 / Recorded workload</h2><p>{w["cases"]} affected cases, {w["policies"]} distinct policies and {w["contact_minutes"]/60:.1f} recorded fallback handling hours. Descriptive workload, not estimated savings.</p>{REPORT_SCROLL_HINT}<div class="brief-table report-table" tabindex="0" role="region" aria-label="Recorded workload by cohort"><table><caption>Recorded workload by cohort</caption><thead><tr><th scope="col">Cohort</th><th scope="col">Affected</th><th scope="col">Digital starts</th><th scope="col">Recorded rate</th></tr></thead><tbody>{cohort_rows}</tbody></table></div>
    <h2>02 / Stress-tested proposal</h2><p>{p["inputs"]["demand"]["contacts"]} assumed daily contacts; {p["inputs"]["annual_shifts"]} representative annual shifts; {p["stress"]:.0%} stress magnitude; {p["runs"]} paired runs per scenario.</p>
    <h3>Base alternatives (conditional model)</h3>{REPORT_SCROLL_HINT}<div class="brief-table report-table" tabindex="0" role="region" aria-label="Base alternatives"><table><caption>Base alternatives</caption><thead><tr><th scope="col">Option</th><th scope="col">Queue service P05</th><th scope="col">Abandonment P95</th><th scope="col">Annual cost change P95</th><th scope="col">Checks met</th></tr></thead><tbody>{"".join(alternative_rows)}</tbody></table></div><h3>Selected strategy under pressure</h3>
    {REPORT_SCROLL_HINT}<div class="brief-table report-table" tabindex="0" role="region" aria-label="Selected strategy stress tests"><table><caption>Selected strategy stress tests</caption><thead><tr><th scope="col">Scenario</th><th scope="col">Queue service P05</th><th scope="col">Abandonment P95</th><th scope="col">Annual cost change P95</th><th scope="col">Checks met</th></tr></thead><tbody>{"".join(rows)}</tbody></table></div>
    <h2>03 / Unmet or insufficient checks</h2><ul>{"".join(failed) or "<li>All modelled checks met.</li>"}</ul>
    <h2>04 / Supplied synthetic pilot evidence</h2>{REPORT_SCROLL_HINT}<div class="brief-table report-table" tabindex="0" role="region" aria-label="Supplied synthetic pilot evidence"><table><caption>Supplied synthetic pilot evidence</caption><thead><tr><th scope="col">Record</th><th scope="col">Product</th><th scope="col">Observations</th><th scope="col">Outcome</th><th scope="col">Decision screen</th></tr></thead><tbody>{"".join(pilot_rows) or '<tr><td colspan="5">No recorded pilot.</td></tr>'}</tbody></table></div>
    <h2>05 / Recorded assumption challenges</h2><p>{label(b.get("sensitivity_status","sensitivity_incomplete"))}. Synthetic alternatives do not establish actual outcomes.</p>{REPORT_SCROLL_HINT}<div class="brief-table report-table" tabindex="0" role="region" aria-label="Recorded assumption challenges"><table><caption>Recorded assumption challenges</caption><thead><tr><th scope="col">Record</th><th scope="col">Scenario</th><th scope="col">Outcome</th><th scope="col">Unmet checks across variants</th></tr></thead><tbody>{"".join(sensitivity_rows) or '<tr><td colspan="4">No recorded sensitivity.</td></tr>'}</tbody></table></div>
    <h2>06 / Independent account review</h2>{"".join(review_rows) or "<p>No recorded reviewer assessment.</p>"}
    <h2>07 / Evidence provenance</h2><p class="note">Plan author: {esc(b["plan_author"] or "Unsealed demonstration")}<br>Dataset: {esc(b["dataset_id"])}<br>Plan: {esc(p["evidence_id"])}<br>Bundle: {esc(b["bundle_id"])}</p><p class="note">{esc(" ".join(b["limitations"]))}</p></main></body></html>'''
