"""Separate synthetic severity, reported-case reserves and correlated demand scenarios."""
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import date, timedelta
from itertools import accumulate
import argparse
import json
import random
from .market_history import claim_history, AS_OF
from .interchange import check_book
from .snapshot import manifest_for
from .evidence import fingerprint

SCHEMA = 'insurflow-market-risk-v1'
ANCHORS = {'home': 600200, 'motor': 490000}
SOURCES = {'home': 'https://www.abi.org.uk/media-hub/news-post/year-to-date-property-claims-payouts-hit-41-billion',
           'motor': 'https://www.abi.org.uk/media-hub/news-post/motor-claims-hit-record-117-billion-in-2024'}
# (category, selection weight, severity relativity); illustrative, not observed mix.
CATEGORIES = {'home': [('water_escape',30,80),('weather',25,90),('accidental_damage',22,35),('theft',13,65),('fire',5,600),('subsidence',5,300)],
              'motor': [('glass',25,12),('vehicle_damage',55,80),('theft',8,230),('injury',12,300)]}
ORIENTATIONS = ('digital_first','mixed','assisted')


def round_ratio(n,d):
    return (2*n+d)//(2*d)


def claim_events(policy, claim, cutoff, seed):
    known=claim_history(policy,claim,cutoff,seed)
    if known is None:return None
    product=policy['product']; options=CATEGORIES[product]
    rng=random.Random(f'{seed}:risk-category:{claim["id"]}')
    category,_,relativity=rng.choices(options,weights=[x[1] for x in options])[0]
    mean=round_ratio(ANCHORS[product]*relativity*sum(x[1] for x in options),sum(w*r for _,w,r in options))
    # Probability-weighted initial reported-case estimate, not a known eventual payout.
    initial=round_ratio(mean*(68 if product=='home' else 95),100)
    events=[dict(date=known['reported_date'],stage='reported',reserve_change_pence=initial,paid_pence=0)]
    reserve=initial; paid=0
    if known['decision_date'] is not None:
        estimate=0 if known['status']=='declined' else round_ratio(mean*rng.choice((60,85,100,125,150)),100)
        events.append(dict(date=known['decision_date'],stage='decision',reserve_change_pence=estimate-reserve,paid_pence=0))
        reserve=estimate
    if known['status']=='settled':
        # A distinct, right-skewed severity draw; no future amount in open-case fields.
        multiplier=rng.choices((20,50,100,200,700),weights=(10,45,30,12,3))[0]
        paid=round_ratio(mean*multiplier*100,9950)
        events.append(dict(date=known['settled_date'],stage='settlement',reserve_change_pence=-reserve,paid_pence=paid))
        reserve=0
    return dict(claim_id=claim['id'],policy_id=policy['id'],product=product,category=category,status=known['status'],
                paid_pence=paid,case_reserve_pence=reserve,incurred_pence=paid+reserve,events=events)


def claim_summary(book, cutoff, seed):
    policies={p['id']:p for p in book['policies']}
    def blank():return dict(reported=0,open=0,declined=0,accepted_pending=0,settled=0,paid_pence=0,case_reserve_pence=0,incurred_pence=0)
    groups={p:blank() for p in CATEGORIES}; categories={(p,c):blank() for p,options in CATEGORIES.items() for c,_,_ in options}
    months=defaultdict(lambda:dict(reported=0,settled=0,paid_pence=0,reserve_change_pence=0))
    amounts=defaultdict(list)
    rows=[]
    for claim in book['claims']:
        row=claim_events(policies[claim['policy_id']],claim,cutoff,seed)
        if row is None:continue
        rows.append(row); p=row['product']; c=row['category']
        for g in (groups[p],categories[p,c]):
            g['reported']+=1;g[row['status']]+=1
            for k in ('paid_pence','case_reserve_pence','incurred_pence'):g[k]+=row[k]
        if row['status']=='settled':amounts[p].append(row['paid_pence'])
        for e in row['events']:
            m=months[p,e['date'][:7]];m['reported']+=int(e['stage']=='reported');m['settled']+=int(e['stage']=='settlement')
            for k in ('paid_pence','reserve_change_pence'):m[k]+=e[k]
    monthly=[]
    dates=sorted({m for _,m in months})
    for p,g in groups.items():
        reserve=0
        for month in dates:
            flow=months[p,month];opening=reserve;reserve+=flow['reserve_change_pence']
            if reserve<0:raise ValueError('Negative reported-case reserve')
            monthly.append(dict(product=p,month=month,opening_reserve_pence=opening,closing_reserve_pence=reserve,**flow))
        if reserve!=g['case_reserve_pence']:raise ValueError('Reserve roll-forward mismatch')
        if sum(m['paid_pence'] for m in monthly if m['product']==p)!=g['paid_pence']:raise ValueError('Paid roll-forward mismatch')
        vals=sorted(amounts[p]);g['paid_mean_pence']=round_ratio(sum(vals),len(vals)) if vals else None
        g['paid_p50_pence']=vals[(len(vals)-1)//2] if vals else None
        g['paid_p95_pence']=vals[(len(vals)-1)*95//100] if vals else None
    totals={k:sum(g[k] for g in groups.values()) for k in blank()}
    totals['stressed_case_reserve_pence']=round_ratio(totals['case_reserve_pence']*125,100)
    return dict(totals=totals,by_product=groups,by_category=[dict(product=p,category=c,**g) for (p,c),g in categories.items()],monthly=monthly,claims_id=fingerprint(rows))


def demand_summary(book, cutoff, seed, cases):
    # Persistent fictional customer traits, independent of support status. Exposure
    # and intensity weight repeat selection across the same underlying policies.
    traits={};support={c['id']:c['support_required'] for c in book['customers']}
    traits_count=Counter()
    for customer in support:
        rng=random.Random(f'{seed}:behaviour:{customer}')
        orientation=rng.choices(ORIENTATIONS,weights=(55,30,15))[0]
        intensity=rng.choices((45,100,350),weights=(55,35,10))[0]
        traits[customer]=(orientation,intensity);traits_count[orientation]+=1
    candidates=[];weights=[];failed={}
    for payment in book['payments']:
        if payment['status']=='failed':
            pid=payment['policy_id'];day=date.fromisoformat(payment['date'])
            if pid not in failed or day<failed[pid]:failed[pid]=day
    for p in book['policies']:
        start=date.fromisoformat(p['start']);end=min(date.fromisoformat(p['end']),cutoff+timedelta(days=1))
        exposure=(end-start).days
        if exposure>0:candidates.append((p,start,exposure));weights.append(exposure*traits[p['customer_id']][1])
    cumulative=list(accumulate(weights));rng=random.Random(f'{seed}:demand')
    def blank():return dict(cases=0,digital_starts=0,fallbacks=0,contacts=0,resolved=0,handling_minutes=0)
    groups={k:{'base':blank(),'stress':blank()} for k in ('all','support','other',*ORIENTATIONS)}
    customers=Counter();month_counts=Counter()
    for _ in range(cases if candidates else 0):
        p,start,exposure=candidates[bisect_right(cumulative,rng.randrange(cumulative[-1]))]
        cid=p['customer_id'];orientation,_=traits[cid];customers[cid]+=1
        day=start+timedelta(days=rng.randrange(exposure));month_counts[str(day)[:7]]+=1
        digital=rng.randrange(100)<{'digital_first':85,'mixed':55,'assisted':15}[orientation]
        winter=day.month in (11,12,1,2); payment=p['id'] in failed and failed[p['id']]<=day
        failure_draw,resolution_draw=rng.randrange(100),rng.randrange(100)
        minutes=rng.randint(6,30)
        for name,extra in (('base',0),('stress',12)):
            fallback=digital and failure_draw<({'digital_first':10,'mixed':18,'assisted':28}[orientation]+8*winter+10*payment+extra)
            contact=not digital or fallback
            resolved=resolution_draw<96-6*payment-(4 if extra else 0)
            for group in ('all','support' if support[cid] else 'other',orientation):
                g=groups[group][name];g['cases']+=1;g['digital_starts']+=digital;g['fallbacks']+=fallback;g['contacts']+=contact;g['resolved']+=resolved;g['handling_minutes']+=minutes if contact else 0
    return dict(requested_cases=cases,eligible_policies=len(candidates),distinct_customers=len(customers),repeat_customers=sum(n>1 for n in customers.values()),
                repeat_cases=sum(n-1 for n in customers.values()),trait_counts=dict(traits_count),monthly_cases=dict(sorted(month_counts.items())),groups=groups)


def report(book, as_of=AS_OF, seed=42, cases=75000):
    if type(seed) is not int or type(cases) is not int or not 0<=cases<=100000 or not isinstance(as_of,str) or date.fromisoformat(as_of).isoformat()!=as_of:raise ValueError('Invalid scenario inputs')
    check_book(book);cutoff=date.fromisoformat(as_of)
    if cutoff>=date.max:raise ValueError('Cutoff exceeds supported range')
    out=dict(schema=SCHEMA,as_of=as_of,seed=seed,source_snapshot_id=manifest_for(book)['snapshot_id'],severity_anchors_pence=ANCHORS,severity_sources=SOURCES,
             claims=claim_summary(book,cutoff,seed),demand=demand_summary(book,cutoff,seed,cases),
             boundary='Alternative synthetic scenario, not the financial history ledger. Home Q3 2024 and motor full-year 2024 paid-claim anchors; category weights, severity shape, reserves, behavioural traits and stress effects are illustrative. Reported-case reserves only; no IBNR, expenses, reinsurance, actual cash, solvency or empirical calibration. Payment failure affects demand only on or after its recorded date; recovery does not erase historical failure exposure. Demand is fictional, not a classification of real customers.')
    out['scenario_id']=fingerprint(out);return out


def main():
    from .market_population import generate_population
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--customers',type=int,default=75000);p.add_argument('--seed',type=int,default=42);p.add_argument('--as-of',default=AS_OF);a=p.parse_args()
    print(json.dumps(report(generate_population(a.customers,a.seed),a.as_of,a.seed,a.customers),indent=2))

if __name__=='__main__':main()
