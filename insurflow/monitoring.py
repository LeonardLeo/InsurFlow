"""Descriptive period-over-period surveillance of linked synthetic service cases."""
from collections import Counter
from datetime import date,timedelta
from .linked import validate_linked

def period_metrics(cases):
    cases=list(cases)
    web=[es for es in cases if es[0]["channel"]=="web"]
    failures=[es for es in web if any(r["activity"]=="digital_incomplete" for r in es)]
    reasons=Counter(r["failure_reason"] for es in failures for r in es if r["activity"]=="digital_incomplete")
    return {"cases":len(cases),"policies":len({es[0]["policy_id"] for es in cases}),
            "digital_starts":len(web),"digital_policies":len({es[0]["policy_id"] for es in web}),
            "incomplete":len(failures),"resolved":sum(es[-1]["activity"]=="resolved" for es in cases),
            "fallback_minutes":sum(r["duration_minutes"] for es in cases for r in es if r["activity"]=="contact_received"),
            "incomplete_rate":len(failures)/len(web) if web else None,
            "resolution_rate":sum(es[-1]["activity"]=="resolved" for es in cases)/len(cases) if cases else None,
            "reasons":dict(sorted(reasons.items()))}

def screen(previous,current,metric,min_policies=30,threshold_pp=5):
    if metric not in ("incomplete_rate","resolution_rate"):
        raise ValueError("Unknown metric")
    count="digital_policies" if metric=="incomplete_rate" else "policies"
    a,b=previous[metric],current[metric]
    change=None if a is None or b is None else 100*(b-a)
    enough=min(previous[count],current[count])>=min_policies and change is not None
    deterioration=change if metric=="incomplete_rate" else -change if change is not None else None
    status="insufficient_evidence" if not enough else "investigate" if deterioration>=threshold_pp-1e-9 else "improved" if deterioration<=-threshold_pp+1e-9 else "within_threshold"
    return {"metric":metric,"previous":a,"current":b,"change_pp":change,
            "status":status,"min_distinct_policies":min_policies,"threshold_pp":threshold_pp}

def monitor(book,records,days=28,product="all",cohort="all",end=None):
    if type(days) is not int or days not in (14,28,56):
        raise ValueError("Choose 14, 28 or 56 days")
    if product not in ("all","home","motor") or cohort not in ("all","support","other"):
        raise ValueError("Unknown monitoring filter")
    all_cases=list(validate_linked(book,records).values())
    dated=[(date.fromisoformat(es[0]["timestamp"][:10]),es) for es in all_cases]
    latest=max((d for d,_ in dated),default=None)
    earliest=min((d for d,_ in dated),default=None)
    if end is not None:
        if not isinstance(end,str):
            raise ValueError("Invalid end date")
        end=date.fromisoformat(end)
        if latest is None or end>latest+timedelta(days=1) or end<earliest:
            raise ValueError("End date outside observed history")
    else:
        end=latest+timedelta(days=1) if latest else date(1970,1,1)
    split=end-timedelta(days=days)
    start=split-timedelta(days=days)
    filtered=[(d,es) for d,es in dated if start<=d<end and
              (product=="all" or es[0]["product"]==product) and
              (cohort=="all" or es[0]["support_required"]==(cohort=="support"))]
    previous=period_metrics(es for d,es in filtered if d<split)
    current=period_metrics(es for d,es in filtered if d>=split)
    signals=[screen(previous,current,m) for m in ("incomplete_rate","resolution_rate")]
    full_span=earliest is not None and earliest<=start
    if not full_span:
        for signal in signals:
            signal["status"]="insufficient_evidence"
    weeks=[]
    for i in range(0,days*2,7):
        a=start+timedelta(days=i);b=a+timedelta(days=7)
        weeks.append({"start":str(a),"end_exclusive":str(b),**period_metrics(es for d,es in filtered if a<=d<b)})
    drivers=[]
    for reason in sorted(set(previous["reasons"])|set(current["reasons"])):
        a,b=previous["reasons"].get(reason,0),current["reasons"].get(reason,0)
        drivers.append({"reason":reason,"previous_cases":a,"current_cases":b,"case_change":b-a,
                        "previous_rate":a/previous["digital_starts"] if previous["digital_starts"] else None,
                        "current_rate":b/current["digital_starts"] if current["digital_starts"] else None})
    drivers.sort(key=lambda r:(-r["case_change"],r["reason"]))
    return {"days":days,"product":product,"cohort":cohort,"start":str(start),"split":str(split),
            "end_exclusive":str(end),"latest_case_date":str(latest) if latest else None,
            "history_spans_windows":full_span,"previous":previous,"current":current,"signals":signals,
            "weekly":weeks,"drivers":drivers,
            "limitations":["Windows are anchored to historical case starts, not today's date. The final observed day is not proven complete.",
            "Rates use cases; repeated policies may contribute multiple cases. Distinct policy counts are a screening floor, not a power calculation.",
            "Five percentage points is an illustrative descriptive trigger, not a statistical significance test.",
            "Changes may reflect population mix, seasonal exposure or incomplete capture. Zero recorded cases does not establish zero demand."]}
