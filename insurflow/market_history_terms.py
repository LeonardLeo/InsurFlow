"""Effective-date supplemental transactions; source records remain immutable."""
from datetime import date, timedelta
from fractions import Fraction
import random
from .amendments import projected_contract, rounded_pence


def successor(policy, offer, seed):
    """One hypothetical successor only; do not create an original-source policy."""
    if not offer or offer['outcome'] != 'accepted' or policy['status'] == 'cancelled':
        return None
    start = date.fromisoformat(policy['scheduled_end'])
    end = start + timedelta(days=365)
    rng = random.Random(f"{seed}:renewal:{offer['id']}")
    premium = rounded_pence(Fraction(policy['annual_premium_pence']*rng.randint(95, 115),100))
    return {**policy, 'start':str(start), 'end':str(end), 'scheduled_end':str(end),
            'annual_premium_pence':premium, 'status':'expired'}


def term_rows(policy, payments, cutoff, seed, *, adjustments=(), offer_id=None):
    """Signed charges on their effective date; no future cancellation backdating.

    Model a fixed base instalment schedule with separate amendment top-ups/credits.
    Later receipts and successor payments are fictional. Credits are not refunds.
    """
    start,end,scheduled = (date.fromisoformat(policy[k]) for k in ('start','end','scheduled_end'))
    if cutoff < start:
        return []
    span = (scheduled-start).days
    premium = policy['annual_premium_pence']
    term = policy['id'] + ('-R1' if offer_id else '-T1')
    # Keep original synthetic payment IDs; distinguish generated term and invoice IDs.
    prefix = policy['id'] + ('-R1' if offer_id else '')
    rows = []
    billed = 0
    stressed = any(r['status']=='failed' for r in payments)
    rng = random.Random(f"{seed}:payments:{prefix}")
    def add(event_id, at, kind, amount, origin, invoice, source_ids=()):
        rows.append(dict(id=event_id,policy_id=policy['id'],term_id=term,product=policy['product'],
                         invoice_id=invoice,date=str(at),kind=kind,amount_pence=amount,origin=origin,
                         renewal_offer_id=offer_id,source_adjustment_ids=list(source_ids)))
    def attempt(iid, when, amount, stream, ids=()):
        if amount <= 0:
            return
        fail = stream.random()<(.22 if stressed else .045)
        recovered = stream.random()<(.62 if stressed else .86)
        retry_at = when+timedelta(days=stream.randint(2,14))
        add(iid+'-attempt',when,'failed' if fail else 'receipt',amount,'supplemental_scenario',iid,ids)
        if fail and recovered and retry_at<end and retry_at<=cutoff:
            add(iid+'-retry',retry_at,'recovery',amount,'supplemental_scenario',iid,ids)
    for i in range(12):
        when=start+timedelta(days=span*i//12)
        if when>=end or when>cutoff:
            break
        iid=f'{prefix}-H{i+1:02d}'
        amount=premium//12+(premium%12 if i==11 else 0)
        add(iid,when,'charge',amount,'generated_schedule',iid)
        billed+=amount
        if i==0 and not offer_id:
            for p in payments:
                at=date.fromisoformat(p['date'])
                if at<=cutoff:
                    add(p['id'],at,'failed' if p['status']=='failed' else 'recovery' if 'retry_of' in p else 'receipt',p['amount_pence'],'original_synthetic_source',iid)
        else:
            attempt(iid,when,amount,rng)
    # Use the established fictional contract rules on the scheduled term, not the
    # eventually shortened term. Reprice only once the source adjustment occurs.
    changes=projected_contract({**policy,'end':str(scheduled)},adjustments)['adjustments'] if adjustments else []
    cumulative=Fraction(0)
    earned=Fraction(premium*(end-start).days,span)
    for i,a in enumerate(changes):
        when=date.fromisoformat(a['effective_date'])
        if when>=end or when>cutoff:
            break
        delta=a['after']['annual_premium_pence']-a['before']['annual_premium_pence']
        old=rounded_pence(cumulative)
        cumulative+=Fraction(delta*(scheduled-when).days,span)
        charge=rounded_pence(cumulative)-old
        earned+=Fraction(delta*(end-when).days,span)
        if not charge:
            continue
        iid=f'{prefix}-A{i+1:02d}'
        ids=a['amendment_ids']
        add(iid,when,'charge',charge,'generated_amendment_adjustment',iid,ids)
        billed+=charge
        attempt(iid,when,charge,random.Random(f'{seed}:amendment:{iid}'),ids)
    if cutoff>=end and end<scheduled:
        correction=rounded_pence(earned)-billed
        if correction:
            iid=prefix+'-CANCEL'
            add(iid,end,'charge',correction,'generated_cancellation_adjustment',iid)
    # Stable chronological order guarantees earlier cutoffs are a filtered view
    # of the later event stream, including corrections and retries.
    return sorted(rows,key=lambda r:(r['date'],r['kind']!='charge',r['id']))
