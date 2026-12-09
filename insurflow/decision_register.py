"""Point-in-time management register derived from the existing decision bundles."""
from .decision_record import bundle
from .evidence import fingerprint

def project(snapshot,dataset_id):
    rows=[]
    for item in snapshot["rows"]:
        meta={"id":item["id"],"recorded_at":item["recorded_at"]}
        if "unavailable" in item:
            rows.append({**meta,"state":"evidence_unavailable","reason":None,"blockers":[item["unavailable"]]})
            continue
        entry=item["entry"];plan=entry["result"]
        try:
            if entry["dataset_id"]!=dataset_id or plan["dataset_id"]!=dataset_id:
                raise ValueError("Dataset mismatch")
            b=bundle(plan,item["id"],item["pilots"],item["reviews"],entry.get("actor"),item["sensitivities"])
            checks=[v for s in plan["checks"] for v in s["checks"].values()]
            blockers=[]
            if plan["status"]!="planning_checks_met":blockers.append("planning_checks_unmet")
            if plan["strategy"]=="roster_only":blockers.append("workforce_observations_required")
            elif not b["pilots"]:blockers.append("pilot_missing")
            elif any(e["result"]["decision_status"]!="candidate_for_further_review" for e in b["pilots"]):blockers.append("pilot_checks_unmet")
            if b["sensitivity_status"]!="modelled_checks_met":blockers.append(b["sensitivity_status"])
            if b["status"]=="review_pending":blockers.append("independent_review_missing")
            elif b["status"]=="review_outdated":blockers.append("review_outdated")
            elif b["status"]=="needs_work":blockers.append("review_requires_work")
            state="further_review_candidate" if b["status"]=="candidate_for_further_review" and not blockers else "action_required"
            latest=max(b["reviews"],key=lambda x:x["id"]) if b["reviews"] else None
            rows.append({**meta,"state":state,"reason":plan["reason"],"strategy":plan["strategy"],
                         "planning_status":plan["status"],"checks_met":sum(v["status"]=="met" for v in checks),
                         "checks_total":len(checks),"pilot_count":len(b["pilots"]),
                         "sensitivity_status":b["sensitivity_status"],"sensitivity_count":len(b["sensitivities"]),
                         "review_status":b["status"],"review_current":b["review_current"],
                         "latest_review_id":latest["id"] if latest else None,"blockers":blockers,
                         "evidence_id":plan["evidence_id"],"bundle_id":b["bundle_id"]})
        except (ValueError,TypeError,KeyError,IndexError,StopIteration,AttributeError):
            rows.append({**meta,"state":"evidence_unavailable","reason":None,"blockers":["invalid_linked_evidence"]})
    result={"schema":"insurflow-decision-register-v1","dataset_id":dataset_id,
            "sealed":snapshot["sealed"],"total_recorded":snapshot["total"],"returned":len(rows),
            "truncated":snapshot["truncated"],"rows":rows,
            "counts":{state:sum(r["state"]==state for r in rows) for state in ("action_required","further_review_candidate","evidence_unavailable")},
            "limitations":["Counts describe returned investigations only, not the entire history when truncated.",
                           "Only the latest ten recorded investigations at most are included; oversized or invalid linked evidence is explicitly unavailable.",
                           "Recorded evidence only. No model is rerun and no decision or deployment is authorised.",
                           "Fingerprints are point-in-time identities, not independent proof of commercial results."]}
    result["register_id"]=fingerprint(result)
    return result
