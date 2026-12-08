from collections import defaultdict
from datetime import datetime
from statistics import mean


def analyse(events):
    cases = defaultdict(list)
    seen = set()
    for e in events:
        if e.event_id in seen: raise ValueError('duplicate event id')
        seen.add(e.event_id)
        cases[e.case_id].append(e)
    result = {}
    for label, support in [('all',None),('support_required',True),('other',False)]:
        subset = [sorted(es,key=lambda e: datetime.fromisoformat(e.timestamp)) for es in cases.values() if support is None or es[0].support_required == support]
        n = len(subset)
        resolved = [es for es in subset if es[-1].activity == 'resolved']
        digital = [es for es in subset if es[0].channel == 'web']
        fallback = sum(any(e.activity=='digital_incomplete' for e in es) for es in digital)
        result[label] = {'cases':n,'resolved':len(resolved),'resolution_rate':len(resolved)/n if n else None,'digital_starts':len(digital),'digital_fallback_rate':fallback/len(digital) if digital else None,'mean_elapsed_minutes_resolved':mean((datetime.fromisoformat(es[-1].timestamp)-datetime.fromisoformat(es[0].timestamp)).total_seconds()/60 for es in resolved) if resolved else None,'handling_minutes':sum(e.duration_minutes for es in subset for e in es)}
    return result
