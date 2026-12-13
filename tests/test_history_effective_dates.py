"""Independent effective-date, successor and monthly cash-flow checks."""
from collections import defaultdict
from datetime import date, timedelta
from fractions import Fraction
import json
import unittest
from insurflow.market_history import report, payment_history
from insurflow.market_history_terms import successor, term_rows
from insurflow.market_population import generate_population
from insurflow.amendments import projected_contract, rounded_pence
from insurflow.snapshot import manifest_for


def policy(end='2024-01-31'):
    return dict(id='PO0000001', product='home', start='2024-01-01',end=end,
                scheduled_end='2024-12-31',status='cancelled' if end!='2024-12-31' else 'expired',annual_premium_pence=120001)


class HistoryEffectiveDates(unittest.TestCase):
    def test_cancellation_does_not_rewrite_prior_charges(self):
        p=policy(); payments=[dict(id='PY0000001',date=p['start'],amount_pence=10000,status='failed')]
        before=list(payment_history(p,payments,date(2024,1,30),42))
        after=list(payment_history(p,payments,date(2024,1,31),42))
        self.assertEqual(before,[r for r in after if r['date']<'2024-01-31'])
        self.assertEqual(before[0]['amount_pence'],10000)
        correction=[r for r in after if r['origin']=='generated_cancellation_adjustment']
        self.assertEqual(len(correction),1)
        self.assertEqual(correction[0]['date'],'2024-01-31')
        self.assertEqual(sum(r['amount_pence'] for r in after if r['kind']=='charge'),rounded_pence(Fraction(120001*30,365)))

    def test_amendment_top_up_and_cancellation_reconcile_to_contract(self):
        for end in ('2024-06-01','2024-12-31'):
            p=policy(end)
            changes=[dict(id='AD0000001',policy_id=p['id'],date='2024-03-15',kind='address',status='completed'),dict(id='AD0000002',policy_id=p['id'],date='2024-04-01',kind='cover_change',status='completed')]
            expected=projected_contract(p,changes)['amended_earned_pence']
            full=list(payment_history(p,[],date(2025,1,1),42,adjustments=changes))
            for cutoff in (date(2024,3,14),date(2024,3,15),date(2024,4,1),date.fromisoformat(end)):
                actual=list(payment_history(p,[],cutoff,42,adjustments=changes))
                self.assertEqual(actual,[r for r in full if r['date']<=str(cutoff)])
            self.assertEqual(sum(r['amount_pence'] for r in full if r['kind']=='charge'),expected)
            charges=[r for r in full if r['origin']=='generated_amendment_adjustment']
            self.assertEqual([r['date'] for r in charges],['2024-03-15','2024-04-01'])
            self.assertEqual([r['source_adjustment_ids'] for r in charges],[['AD0000001'],['AD0000002']])

    def test_successor_only_on_accepted_non_cancelled_offer(self):
        offer=dict(id='RE0000001',outcome='accepted')
        self.assertIsNone(successor(policy(),offer,42))
        p=policy('2024-12-31')
        self.assertIsNone(successor(p,{**offer,'outcome':'declined'},42))
        renewed=successor(p,offer,42)
        self.assertEqual(renewed['start'],p['scheduled_end'])
        self.assertEqual(term_rows(renewed,[],date(2024,12,30),42,offer_id=offer['id']),[])
        rows=term_rows(renewed,[],date(2025,12,31),42,offer_id=offer['id'])
        self.assertTrue(all(r['term_id']==p['id']+'-R1' and r['renewal_offer_id']==offer['id'] and r['origin']!='original_synthetic_source' for r in rows))
        self.assertEqual(sum(r['amount_pence'] for r in rows if r['kind']=='charge'),renewed['annual_premium_pence'])
        self.assertEqual(len([r for r in rows if r['kind']=='charge']),12)

    def test_sparse_product_months_have_zero_flow_and_carry_balance(self):
        book=generate_population(100,42)
        p=next(p for p in book['policies'] if p['product']=='home')
        keep={'customers':p['customer_id'],'quotes':p['quote_id'],'policies':p['id']}
        small={k:[r for r in rows if r['id']==keep[k]] if k in keep else [r for r in rows if r['policy_id']==p['id']] for k,rows in book.items()}
        result=report(small)
        motor=[r for r in result['monthly'] if r['product']=='motor']
        self.assertTrue(motor)
        self.assertTrue(all(v==0 for r in motor for k,v in r.items() if k not in ('month','product')))

    def test_monthly_flow_independently_reconciles_and_source_unchanged(self):
        book=generate_population(1000,42)
        before=manifest_for(book)['snapshot_id']; rows=[]
        result=report(book,emit=lambda s:rows.append(json.loads(s)))
        self.assertEqual(before,manifest_for(book)['snapshot_id'])
        self.assertEqual(result['schema'],'insurflow-market-history-v2')
        by_month=defaultdict(lambda:[0]*7); term=defaultdict(lambda:[0,0]); ids=set()
        for entry in rows:
            r=entry['row']; p=r['product']
            if entry['table']=='payment_history':
                self.assertNotIn(r['id'],ids);ids.add(r['id']); m=by_month[(p,r['date'][:7])]; t=term[r['term_id']]
                if r['kind']=='charge':m[0]+=r['amount_pence'];t[0]+=r['amount_pence']
                elif r['kind']=='failed':m[2]+=1
                else:m[1]+=r['amount_pence'];t[1]+=r['amount_pence'];m[3]+=int(r['kind']=='recovery')
            else:
                by_month[(p,r['reported_date'][:7])][4]+=1
                if r['status']=='settled':
                    m=by_month[(p,r['settled_date'][:7])];m[5]+=1;m[6]+=r['payout_pence']
        keys=('charge_pence','receipt_pence','failed_attempts','recoveries','claims_reported','claims_settled','payout_pence')
        running=defaultdict(int)
        self.assertEqual(len(result['monthly']),2*len({month for _,month in by_month}))
        for m in result['monthly']:
            p=m['product'];self.assertEqual([m[k] for k in keys],by_month[(p,m['month'])]);self.assertEqual(m['opening_net_pence'],running[p]);running[p]+=m['charge_pence']-m['receipt_pence'];self.assertEqual(m['closing_net_pence'],running[p])
        self.assertEqual(result['totals']['outstanding_pence'],sum(max(0,a-b) for a,b in term.values()))
        self.assertEqual(result['totals']['credit_pence'],sum(max(0,b-a) for a,b in term.values()))
        self.assertGreater(result['totals']['renewal_terms'],0)
        self.assertGreater(result['totals']['amendment_charges'],0)
        self.assertEqual(result['totals']['original_payment_rows'],len(book['payments']))

if __name__=='__main__':unittest.main()
