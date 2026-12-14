"""Independent invariants for the supplemental risk desk and deferred projections."""
import json
import unittest
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from threading import Thread, Barrier
from urllib.error import HTTPError
from urllib.request import urlopen
from insurflow.market_population import PROFILE, generate_population
from insurflow.market_risk import report, claim_events, claim_summary, demand_summary, CATEGORIES
from insurflow.market_history import claim_history
from insurflow.market_projections import MarketProjectionDesk
from insurflow.amendments import portfolio_projection
from insurflow.rebilling import portfolio_rebilling
from insurflow.ledger import summary as ledger_summary
from insurflow.snapshot import manifest_for
from insurflow.evidence import fingerprint
from insurflow.workspace import make_server


class MarketRiskTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_population(2000,42)

    def test_claim_stages_do_not_expose_future_cash(self):
        policies={p['id']:p for p in self.book['policies']}
        for c in self.book['claims']:
            p=policies[c['policy_id']];first=date.fromisoformat(c['reported_date']);last=date(2026,12,31)
            full=claim_events(p,c,last,42)
            self.assertIsNone(claim_events(p,c,first-timedelta(days=1),42))
            for cutoff in (first,first+timedelta(days=20),last):
                row=claim_events(p,c,cutoff,42)
                self.assertEqual(row['events'],[e for e in full['events'] if e['date']<=str(cutoff)])
                self.assertEqual(row['status'],claim_history(p,c,cutoff,42)['status'])
                self.assertEqual(row['case_reserve_pence'],sum(e['reserve_change_pence'] for e in row['events']))
                self.assertEqual(row['paid_pence'],sum(e['paid_pence'] for e in row['events']))
                self.assertEqual(row['incurred_pence'],row['paid_pence']+row['case_reserve_pence'])
                self.assertEqual(row['paid_pence']>0,row['status']=='settled')
                self.assertEqual(row['case_reserve_pence']>0,row['status'] in ('open','accepted_pending'))

    def test_claim_rollforward_and_source_identity(self):
        cutoff=date(2025,12,31);before=manifest_for(self.book)['snapshot_id']
        d=report(self.book,cases=2000);self.assertEqual(d,report(self.book,cases=2000))
        self.assertEqual(before,manifest_for(self.book)['snapshot_id']);self.assertEqual(d['source_snapshot_id'],before)
        self.assertEqual(d['scenario_id'],fingerprint({k:v for k,v in d.items() if k!='scenario_id'}))
        c=d['claims'];self.assertEqual(len(c['by_category']),sum(map(len,CATEGORIES.values())))
        balances=defaultdict(int);paid=defaultdict(int)
        for month in c['monthly']:
            p=month['product'];self.assertEqual(month['opening_reserve_pence'],balances[p]);balances[p]+=month['reserve_change_pence'];paid[p]+=month['paid_pence'];self.assertEqual(month['closing_reserve_pence'],balances[p]);self.assertGreaterEqual(balances[p],0)
        for p,g in c['by_product'].items():
            self.assertEqual(g['case_reserve_pence'],balances[p]);self.assertEqual(g['paid_pence'],paid[p]);self.assertEqual(g['reported'],sum(g[k] for k in ('open','declined','accepted_pending','settled')))
            for k in ('reported','paid_pence','case_reserve_pence','incurred_pence'):
                self.assertEqual(g[k],sum(v[k] for v in c['by_category'] if v['product']==p))
        t=c['totals'];self.assertEqual(t['incurred_pence'],t['paid_pence']+t['case_reserve_pence']);self.assertEqual(t['reported'],sum(v['reported_date']<=str(cutoff) for v in self.book['claims']))
        self.assertEqual(t['stressed_case_reserve_pence'],(t['case_reserve_pence']*125+50)//100)
        self.assertNotEqual(d['scenario_id'],report(self.book,seed=43,cases=2000)['scenario_id'])

    def test_paired_demand_reconciles_cohorts_and_repeated_customers(self):
        d=demand_summary(self.book,date(2025,12,31),42,2000)
        self.assertEqual(sum(d['trait_counts'].values()),2000);self.assertEqual(sum(d['monthly_cases'].values()),2000)
        self.assertEqual(d['distinct_customers']+d['repeat_cases'],2000);self.assertGreater(d['repeat_customers'],0)
        groups=d['groups']
        for name in ('base','stress'):
            a=groups['all'][name];self.assertEqual(a['cases'],2000)
            self.assertEqual(a['contacts'],a['cases']-a['digital_starts']+a['fallbacks'])
            for k in a:
                self.assertEqual(a[k],sum(groups[g][name][k] for g in ('support','other')))
                self.assertEqual(a[k],sum(groups[g][name][k] for g in ('digital_first','mixed','assisted')))
        for g in groups.values():
            self.assertEqual(g['base']['cases'],g['stress']['cases']);self.assertEqual(g['base']['digital_starts'],g['stress']['digital_starts'])
            self.assertLessEqual(g['base']['fallbacks'],g['stress']['fallbacks']);self.assertGreaterEqual(g['base']['resolved'],g['stress']['resolved'])
        self.assertGreater(groups['all']['stress']['fallbacks'],groups['all']['base']['fallbacks'])

    def test_empty_cutoff_and_invalid_inputs(self):
        d=report(self.book,'2023-12-31',cases=2000)
        self.assertEqual(d['claims']['totals']['reported'],0);self.assertEqual(d['demand']['groups']['all']['base']['cases'],0)
        self.assertEqual(d['claims']['monthly'],[])
        for args in ({'cases':True},{'cases':100001},{'seed':True},{'as_of':'9999-12-31'},{'as_of':'2025-1-1'}):
            with self.assertRaises(ValueError):report(self.book,**args)

    def test_deferred_projection_matches_full_portfolio_and_concurrent_reads(self):
        desk=MarketProjectionDesk(self.book);self.assertEqual(desk.cache.stats()['computations'],0)
        c=portfolio_projection(self.book);b=portfolio_rebilling(self.book);l=ledger_summary(self.book)
        cp=sorted(c['reports'],key=lambda r:(not bool(r['adjustments']),-abs(r['net_adjustment_pence']),r['policy_id']))[:30]
        bp=sorted(b['reports'],key=lambda r:(not bool(r['revisions']),-abs(r['net_adjustment_pence']),r['policy_id']))[:30]
        expected={'contracts':dict(totals=c['totals'],limitations=c['limitations'],preview=[dict(policy_id=r['policy_id'],versions=len(r['versions']),adjustments=len(r['adjustments']),net_adjustment_pence=r['net_adjustment_pence']) for r in cp]),'rebilling':dict(totals=b['totals'],preview=[dict(policy_id=r['policy_id'],net_adjustment_pence=r['net_adjustment_pence'],amendments=len(r['revisions'])) for r in bp]),'ledger':dict(totals=l['totals'],limitations=l['limitations'],term_preview=l['terms'][:20],invoice_preview=l['invoices'][:30])}
        barrier=Barrier(4)
        def task(_):barrier.wait();return desk.summary('contracts')
        with ThreadPoolExecutor(max_workers=4) as pool:
            for result in pool.map(task,range(4)):self.assertEqual(json.dumps(result),json.dumps(expected['contracts']))
        self.assertEqual(desk.cache.stats()['computations'],1)
        for key,result in expected.items():self.assertEqual(json.dumps(desk.summary(key)),json.dumps(result))
        for i in (0,10,-1):
            self.assertEqual(desk.contract(c['reports'][i]['policy_id']),c['reports'][i]);self.assertEqual(desk.rebill(b['reports'][i]['policy_id']),b['reports'][i])
        self.assertIsNone(desk.contract('unknown'));self.assertIsNone(desk.rebill('unknown'))

    def test_market_risk_http_lazy_and_legacy_rejected(self):
        for profile in ('legacy',PROFILE):
            with make_server(1000,port=0,population_profile=profile) as server:
                worker=Thread(target=server.serve_forever,daemon=True);worker.start()
                try:
                    base=f'http://127.0.0.1:{server.server_port}'
                    def get(path):
                        with urlopen(base+path,timeout=60) as response:return json.load(response)
                    get('/api/overview');self.assertEqual(server.calculations.stats()['computations'],0)
                    if profile=='legacy':
                        with self.assertRaises(HTTPError) as e:get('/api/market-risk')
                        self.assertEqual(e.exception.code,422)
                    else:
                        a=get('/api/market-risk');self.assertEqual(a,report(generate_population(1000),cases=1000));self.assertEqual(a,get('/api/market-risk'))
                        self.assertEqual(server.calculations.stats()['computations'],1);self.assertEqual(server.calculations.stats()['hits'],1)
                        self.assertEqual(get('/api/history?limit=1')['entries'],[])
                        with self.assertRaises(HTTPError) as e:get('/api/market-risk?seed=43')
                        self.assertEqual(e.exception.code,422)
                finally:server.shutdown();worker.join()

if __name__=='__main__':unittest.main()
