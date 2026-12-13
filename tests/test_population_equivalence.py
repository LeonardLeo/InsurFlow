"""Independent checks of the original paired draw semantics and historical boundaries."""
import json
import random
import unittest
from collections import Counter
from datetime import date
from hashlib import sha256
from threading import Thread
from urllib.error import HTTPError
from urllib.request import urlopen
from insurflow.scenario import Intervention, TrialPopulation, trial
from insurflow.market_population import PROFILE, generate_population
from insurflow.market_history import report, payment_history, claim_history
from insurflow.snapshot import manifest_for
from insurflow.workspace import make_server


def reference(rows, cfg, seed):
    rng=random.Random(seed)
    groups={g:[0]*5 for g in ('all','support','other')}
    attempts=0
    for support,fallback,resolved,_,contact in rows:
        u,v,w=(rng.random() for _ in range(3))
        attempted=fallback and u<(cfg.support_reach if support else cfg.reach)
        avoided=attempted and v<cfg.success
        lost=avoided and resolved and w<cfg.extra_failure_risk
        attempts+=int(attempted)
        saved=(contact if avoided else 0)-(cfg.review_minutes if attempted else 0)
        for g in ('all','support' if support else 'other'):
            a=groups[g];a[0]+=1;a[1]+=int(avoided);a[2]+=saved;a[3]+=int(resolved);a[4]+=int(lost)
    result={}
    for g,(n,avoided,saved,resolved,lost) in groups.items():
        result[g]={'cases':n,'avoided_contacts':avoided,'hours_released':saved/60,'baseline_resolution':resolved/n if n else None,'scenario_resolution':(resolved-lost)/n if n else None,'resolution_change_pp':-100*lost/n if n else None}
    a=result['all'];value=a['hours_released']*(cfg.monthly_cases/a['cases'])*cfg.hourly_cost*12
    a['annual_capacity_value']=value;a['first_year_capacity_less_costs']=value-cfg.investment-cfg.monthly_cost*12
    return result,attempts

class PopulationEquivalence(unittest.TestCase):
    def test_random_stream_and_fractional_review_match_original(self):
        rng=random.Random(99)
        full=[(rng.random()<.2,rng.random()<.12,rng.random()<.9,10,rng.randint(1,45)) for _ in range(3000)]
        for rows in (full,[r for r in full if not r[0]],[(False,False,True,0,0)],[(True,True,False,10,3)]):
            prepared=TrialPopulation(rows)
            for cfg in (Intervention(),Intervention(reach=0,support_reach=0),Intervention(reach=1,support_reach=1,review_minutes=.3,extra_failure_risk=.4),Intervention(success=0,review_minutes=0.7)):
                for seed in (0,42,43):
                    expected=reference(rows,cfg,seed)
                    self.assertEqual(json.dumps(prepared.run(cfg,seed),sort_keys=True),json.dumps(expected,sort_keys=True))
                    self.assertEqual(trial(rows,cfg,seed),expected[0])

class MarketHistoryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_population(1000,42)

    def test_source_unchanged_rows_bound_and_exact_balances(self):
        original=manifest_for(self.book)['snapshot_id']
        lines=[];d=report(self.book,emit=lines.append);t=d['totals']
        self.assertEqual(d['source_snapshot_id'],original)
        self.assertEqual(manifest_for(self.book)['snapshot_id'],original)
        self.assertEqual(d,report(self.book))
        self.assertEqual(t['payment_rows']+t['reported_claims'],len(lines))
        h=sha256();h.update(json.dumps([d['schema'],original,d['as_of'],d['seed']],separators=(',',':')).encode()+b'\n')
        for line in lines:h.update(line.encode())
        self.assertEqual(h.hexdigest(),d['history_id'])
        rows=[json.loads(line)['row'] for line in lines if json.loads(line)['table']=='payment_history']
        self.assertEqual(t['original_payment_rows'],len(self.book['payments']))
        self.assertEqual(len(rows),len({r['id'] for r in rows}))
        self.assertTrue(all(r['date']<=d['as_of'] for r in rows))
        self.assertEqual(t['billed_pence'],sum(r['amount_pence'] for r in rows if r['kind']=='charge'))
        self.assertEqual(t['collected_pence'],sum(r['amount_pence'] for r in rows if r['kind'] in ('receipt','recovery')))
        for g in (t,*d['by_product'].values()):
            self.assertEqual(g['billed_pence']-g['collected_pence'],g['outstanding_pence']-g['credit_pence'])
            self.assertEqual(g['reported_claims'],sum(g[k] for k in ('open','declined','accepted_pending','settled')))

    def test_cutoff_is_prefix_of_later_payment_history(self):
        early=date(2024,9,30);late=date(2025,12,31)
        for p in self.book['policies'][:200]:
            payments=[r for r in self.book['payments'] if r['policy_id']==p['id']]
            a=list(payment_history(p,payments,early,42));b=list(payment_history(p,payments,late,42))
            self.assertEqual(a,[r for r in b if r['date']<=str(early)])
        d=report(self.book,'2023-12-31')
        self.assertEqual(d['totals']['payment_rows'],0);self.assertEqual(d['totals']['reported_claims'],0)
        self.assertNotEqual(d['history_id'],report(self.book)['history_id'])

    def test_claim_status_never_exposes_future_decision_or_cash(self):
        policies={p['id']:p for p in self.book['policies']}
        for claim in self.book['claims']:
            p=policies[claim['policy_id']];reported=date.fromisoformat(claim['reported_date'])
            self.assertEqual(claim_history(p,claim,reported,42)['status'],'open')
            for cutoff in (reported,date(2025,12,31)):
                row=claim_history(p,claim,cutoff,42)
                if row is None:continue
                for k in ('decision_date','settled_date'):
                    self.assertTrue(row[k] is None or row[k]<=str(cutoff))
                self.assertEqual(row['payout_pence']>0,row['status']=='settled')

    def test_market_history_is_lazy_cached_and_legacy_rejects(self):
        for profile in ('legacy',PROFILE):
            with make_server(1000,port=0,population_profile=profile) as server:
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    base=f'http://127.0.0.1:{server.server_port}'
                    def get(path):
                        with urlopen(base+path,timeout=30) as r:return json.load(r)
                    get('/api/overview')
                    self.assertEqual(server.calculations.stats()['computations'],0)
                    if profile=='legacy':
                        with self.assertRaises(HTTPError) as e:get('/api/market-history')
                        self.assertEqual(e.exception.code,422)
                    else:
                        a=get('/api/market-history');b=get('/api/market-history')
                        self.assertEqual(a,b);self.assertEqual(a['source_snapshot_id'],manifest_for(self.book)['snapshot_id'])
                        self.assertEqual(server.calculations.stats()['computations'],1)
                        self.assertEqual(server.calculations.stats()['hits'],1)
                        with self.assertRaises(HTTPError) as e:get('/api/market-history?seed=43')
                        self.assertEqual(e.exception.code,422)
                finally:server.shutdown();worker.join()

if __name__=='__main__':unittest.main()
