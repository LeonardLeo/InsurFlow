"""Reproducible investigation priorities and a selected-option evidence dossier."""
from collections import defaultdict
from hashlib import sha256
import json
from .audit import dataset_identity
from .diagnosis import REASONS, INTERVENTIONS
from .linked import validate_linked
from .options import illustrative_options, compare_options
from .verification import simulate_pilot

SCHEMA = 'insurflow-evidence-v1'
OPTIONS = ('digital_repair', 'assisted_digital', 'combined')


def priorities(book, records):
    cases = validate_linked(book, records)
    starts = {'support': 0, 'other': 0}
    by_reason = defaultdict(list)
    for events in cases.values():
        first = events[0]
        if first['channel'] != 'web':
            continue
        cohort = 'support' if first['support_required'] else 'other'
        starts[cohort] += 1
        failure = next((r for r in events if r['activity'] == 'digital_incomplete'), None)
        if failure:
            by_reason[failure['failure_reason']].append((first, sum(r['duration_minutes'] for r in events if r['activity'] == 'contact_received')))
    rows = []
    total_starts = sum(starts.values())
    for reason, items in by_reason.items():
        support = sum(r['support_required'] for r, _ in items)
        counts = {'support': support, 'other': len(items) - support}
        rows.append({'reason': reason, 'cases': len(items),
                     'policies': len({r['policy_id'] for r, _ in items}),
                     'contact_minutes': sum(m for _, m in items),
                     'digital_start_rate': len(items)/total_starts,
                     'cohorts': {k: {'affected': counts[k], 'digital_starts': n,
                                     'rate': counts[k]/n if n else None} for k,n in starts.items()},
                     'investigation': INTERVENTIONS[reason], 'model_available': reason != 'unknown'})
    rows.sort(key=lambda r: (-r['contact_minutes'], -r['cases'], r['reason']))
    for i, row in enumerate(rows, 1):
        row['rank'] = i
    return {'digital_starts': total_starts, 'failed_cases': sum(r['cases'] for r in rows),
            'contact_minutes': sum(r['contact_minutes'] for r in rows), 'priorities': rows,
            'ranking_rule': 'Recorded fallback handling minutes descending, case count descending, reason ascending.',
            'limitations': ['Descriptive workload priority only, not causal evidence or avoidable cost.',
                            'Cases may share a policy. Cohort rates use all digital starts in that cohort.',
                            'Unknown reasons require instrumentation, not an intervention estimate.']}


def fingerprint(payload):
    return sha256(json.dumps(payload, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def build_dossier(book, records, reason, option, runs=30, seed=42):
    if reason not in REASONS[:-1] or option not in OPTIONS:
        raise ValueError('Choose a known reason and supported intervention')
    records = list(records)
    ranked = priorities(book, records)
    selected = next((r for r in ranked['priorities'] if r['reason'] == reason), None)
    if selected is None:
        raise ValueError('No recorded cases for this reason')
    configs = illustrative_options()
    config = configs[option]
    configs.pop('no_change')
    comparison = compare_options(records, reason, configs, runs=runs, seed=seed)
    chosen = next(o for o in comparison['options'] if o['option'] == option)
    pilot = simulate_pilot(book, records, reason, seed, config=config)
    if chosen['guardrail'] != 'within_assumed_limit':
        status = 'planning_outcomes_review'
    elif pilot['status'] == 'customer_outcomes_review':
        status = 'pilot_outcomes_review'
    elif pilot['status'] == 'benefit_not_demonstrated':
        status = 'pilot_benefit_not_demonstrated'
    elif pilot['status'] != 'benefit_demonstrated_under_assumptions':
        status = 'pilot_evidence_incomplete'
    elif chosen['downside_capacity_value']:
        status = 'financial_downside_review'
    else:
        status = 'simulated_checks_met'
    result = {'schema': SCHEMA, 'dataset_id': dataset_identity(book, records),
              'reason': reason, 'option': option, 'status': status,
              'observed_workload': selected, 'comparison': comparison,
              'selected_option': chosen, 'pilot': pilot,
              'assumptions': chosen['assumptions'],
              'limitations': ['All source records and outcomes are synthetic.',
                              'The pilot uses the selected planning assumptions, not independent deployment observations.',
                              'Planning estimates cover all service cases; the pilot selects one eligible case per policy. Their resolution denominators and thresholds differ.',
                              'Capacity value is not cash savings. A dossier never authorises deployment.']}
    result['evidence_id'] = fingerprint(result)
    return result
