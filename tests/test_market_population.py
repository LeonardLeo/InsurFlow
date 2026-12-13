import unittest
from collections import Counter
from insurflow.market_population import PROFILE, PREMIUM_PENCE, generate_population, generate_servicing, population_summary
from insurflow.lifecycle import generate_book
from insurflow.interchange import check_book, pack
from insurflow.ledger import report, summary
from insurflow.amendments import portfolio_projection
from insurflow.rebilling import portfolio_rebilling
from insurflow.workspace import make_server
from threading import Thread
from urllib.request import urlopen
import json

class MarketPopulationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = generate_population(2000, 42)
        cls.records = generate_servicing(cls.book, 2000, 42)

    def test_reproducible_population_and_service_events(self):
        self.assertEqual(self.book, generate_population(2000, 42))
        self.assertEqual(self.records, generate_servicing(self.book, 2000, 42))
        self.assertNotEqual(self.book, generate_population(2000, 43))

    def test_multi_product_relationships_and_seasonality(self):
        check_book(self.book)
        self.assertEqual(len(self.book['customers']), 2000)
        self.assertEqual(len(self.book['quotes']), 2400)
        self.assertEqual(sum(q['purchased'] for q in self.book['quotes']), len(self.book['policies']))
        owners = Counter(p['customer_id'] for p in self.book['policies'])
        self.assertGreater(sum(n > 1 for n in owners.values()), 50)
        self.assertEqual(len({q['date'][:7] for q in self.book['quotes']}), 12)
        self.assertGreater(len({r['timestamp'][:7] for r in self.records}), 12)
        for policy in self.book['policies']:
            self.assertIn(policy['product'], PREMIUM_PENCE)

    def test_purchased_premium_anchors_are_close_not_forced(self):
        data = population_summary(self.book, self.records)
        self.assertEqual(data['servicing_cases'], 2000)
        self.assertGreater(data['service_events'], 6000)
        self.assertEqual(data['profile'], PROFILE)
        for product, target in PREMIUM_PENCE.items():
            self.assertLess(abs(data['annual_purchased_premium_means_pence'][product] / target - 1), .08)
        self.assertIn('illustrative', data['boundary'])

    def test_adjustments_do_not_conflict_on_same_day(self):
        for seed in (42, 43, 44):
            book = generate_population(2000, seed)
            keys = [(a['policy_id'], a['date']) for a in book['adjustments']]
            self.assertEqual(len(keys), len(set(keys)))
            self.assertEqual(portfolio_projection(book)['totals']['policies'], len(book['policies']))
            self.assertEqual(portfolio_rebilling(book)['totals']['policies'], len(book['policies']))

    def test_batched_ledger_exact_totals_and_preview_order(self):
        for book in (generate_book(200, 42), self.book):
            full = report(book)
            for size in (100, 1000):
                bounded = summary(book, size)
                self.assertEqual(bounded['totals'], full['totals'])
                self.assertEqual(bounded['terms'], full['terms'][:20])
                self.assertEqual(bounded['invoices'], full['invoices'][:30])
                self.assertEqual(bounded['limitations'], full['limitations'])

    def test_legacy_population_unchanged_and_bounds(self):
        self.assertEqual(len(generate_book(200)['quotes']), 200)
        for n in (True, 99, 75001, 100.5):
            with self.assertRaises(ValueError):
                generate_population(n)
        with self.assertRaises(ValueError):
            make_server(100, population_profile='unknown')

    def test_actual_workspace_population_and_ledger(self):
        with make_server(1000, port=0, population_profile=PROFILE) as server:
            thread = Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                base = f'http://127.0.0.1:{server.server_port}'
                def get(path):
                    with urlopen(base+path, timeout=30) as response:
                        return json.load(response)
                overview = get('/api/overview')
                self.assertEqual(overview['record_counts']['customers'], 1000)
                self.assertEqual(overview['population']['servicing_cases'], 1000)
                ledger = get('/api/ledger')['totals']
                self.assertEqual(ledger['net_billed_pence']-ledger['collected_pence'], ledger['outstanding_pence']-ledger['credit_balance_pence'])
            finally:
                server.shutdown()
                thread.join()

if __name__ == '__main__':
    unittest.main()
