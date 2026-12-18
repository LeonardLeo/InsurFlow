"""Compare alternative responses to the same recorded operational problem."""
from dataclasses import replace
import argparse
import json
import math
from .decision import prepare_decision
from .diagnosis import synthetic_records, REASONS
from .scenario import Intervention, experiment_prepared

def illustrative_options():
    return {
        "no_change": Intervention(reach=0, support_reach=0, investment=0, monthly_cost=0),
        "digital_repair": Intervention(reach=.65, support_reach=.25, success=.8,
                                       investment=18000, monthly_cost=400),
        "assisted_digital": Intervention(reach=.3, support_reach=.65, success=.65,
                                        extra_failure_risk=.005, review_minutes=5,
                                        investment=8000, monthly_cost=700),
        "combined": Intervention(reach=.7, support_reach=.65, success=.8,
                                 extra_failure_risk=.01, review_minutes=4,
                                 investment=24000, monthly_cost=900),
    }

def compare_options(records, reason, options, runs=100, seed=42,
                    max_resolution_loss_pp=.1):
    if not math.isfinite(max_resolution_loss_pp) or max_resolution_loss_pp < 0:
        raise ValueError("Invalid customer outcome threshold")
    if not options:
        raise ValueError("At least one option is required")
    if "no_change" in options:
        raise ValueError("The no-change baseline is supplied automatically")
    volumes = {config.monthly_cases for config in options.values()}
    if len(volumes) != 1:
        raise ValueError("All options must use the same monthly volume")
    rates = {config.hourly_cost for config in options.values()}
    if len(rates) != 1:
        raise ValueError("All options must use the same hourly cost")
    baseline = Intervention(reach=0, support_reach=0, investment=0, monthly_cost=0,
                            monthly_cases=next(iter(volumes)), hourly_cost=next(iter(rates)))
    _, _, eligible, population = prepare_decision(records, reason)
    results = []
    for name, config in {"no_change": baseline, **options}.items():
        scenario = experiment_prepared(population, config, runs, seed)
        groups = scenario["results"]
        outcomes = {g: groups[g]["resolution_change_pp"] for g in ("all","support","other")}
        # Missing cohort evidence is not treated as a passed safeguard.
        guard = ("insufficient_evidence" if any(v is None for v in outcomes.values())
                 else "review_required" if any(v["p05"] < -max_resolution_loss_pp for v in outcomes.values())
                 else "within_assumed_limit")
        value = groups["all"]["first_year_capacity_less_costs"]
        results.append({"option":name,"eligible_cases":len(eligible),
                        "value":value,"avoided_contacts":groups["all"]["avoided_contacts"],
                        "hours_released":groups["all"]["hours_released"],
                        "resolution_change_pp":outcomes,"guardrail":guard,
                        "downside_capacity_value":value["p05"] < 0,
                        "assumptions":scenario["assumptions"]})
    return {"reason":reason,"runs":runs,"seed":seed,
            "max_resolution_loss_pp":max_resolution_loss_pp,"options":results,
            "limitations":"Illustrative assumptions, not measured intervention effects. Shared seeds pair random draws across options. Guardrails are screening rules, not regulatory approval. Capacity value is not cash savings. No automatic recommendation."}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--reason",choices=REASONS[:-1],default="address_lookup")
    p.add_argument("--cases",type=int,default=10000)
    p.add_argument("--runs",type=int,default=100)
    p.add_argument("--seed",type=int,default=42)
    a=p.parse_args()
    options=illustrative_options()
    options.pop("no_change")
    print(json.dumps(compare_options(synthetic_records(a.cases,a.seed),a.reason,
                                     options,a.runs,a.seed),indent=2))

if __name__ == "__main__":
    main()
