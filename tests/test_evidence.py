import copy
import unittest
from insurflow.lifecycle import generate_book
from insurflow.linked import generate_linked
from insurflow.diagnosis import diagnose
from insurflow.evidence import priorities, build_dossier, fingerprint, OPTIONS
from insurflow.options import illustrative_options
from insurflow.verification import simulate_pilot

class EvidenceTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book=generate_book(1000)
        cls.records=generate_linked(cls.book,1000)
    def test_priority_reconciliation(self):
        r=priorities(self.book,self.records)
        d=diagnose(self.records)
        self.assertEqual(r['digital_starts'],d['digital_starts'])
        self.assertEqual(r['failed_cases'],d['failed_cases'])
        self.assertEqual(r['contact_minutes'],sum(x['contact_minutes'] for x in d['reasons']))
        self.assertEqual([x['contact_minutes'] for x in r['priorities']],sorted([x['contact_minutes'] for x in r['priorities']],reverse=True))
        for x in r['priorities']:
            self.assertLessEqual(x['policies'],x['cases'])
            self.assertEqual(sum(g['affected'] for g in x['cohorts'].values()),x['cases'])
    def test_unknown_and_empty(self):
        r=priorities(self.book,self.records)
        self.assertFalse(next(x for x in r['priorities'] if x['reason']=='unknown')['model_available'])
        self.assertEqual(priorities(generate_book(0),[])['priorities'],[])
        with self.assertRaises(ValueError):
            build_dossier(self.book,self.records,'unknown','digital_repair')
    def test_selected_option_matches_pilot(self):
        for option in OPTIONS:
            with self.subTest(option=option):
                r=build_dossier(self.book,self.records,'address_lookup',option,runs=3)
                self.assertEqual(r['pilot'],simulate_pilot(self.book,self.records,'address_lookup',42,config=illustrative_options()[option]))
                self.assertEqual(r['selected_option']['option'],option)
                self.assertEqual(r['assumptions'],r['selected_option']['assumptions'])
                self.assertEqual(r['pilot']['eligible_policies'],r['observed_workload']['policies'])
                self.assertNotEqual(r['status'],'simulated_checks_met')
    def test_fingerprint_and_repeatability(self):
        r=build_dossier(self.book,self.records,'address_lookup','digital_repair',runs=3)
        self.assertEqual(r,build_dossier(self.book,self.records,'address_lookup','digital_repair',runs=3))
        body=copy.deepcopy(r)
        identifier=body.pop('evidence_id')
        self.assertEqual(identifier,fingerprint(body))
        body['status']='changed'
        self.assertNotEqual(identifier,fingerprint(body))
        self.assertNotEqual(identifier,build_dossier(self.book,self.records,'address_lookup','assisted_digital',runs=3)['evidence_id'])
    def test_invalid_option_and_empty_reason(self):
        with self.assertRaises(ValueError):
            build_dossier(self.book,self.records,'address_lookup','no_change')
        with self.assertRaises(ValueError):
            build_dossier(self.book,[],'address_lookup','digital_repair')

    def test_dossier_history_is_idempotent(self):
        from insurflow.audit import AuditStore
        d=build_dossier(self.book,self.records,'address_lookup','digital_repair',runs=3)
        store=AuditStore()
        try:
            first=store.record(d['dataset_id'],'decision',d)
            second=store.record(d['dataset_id'],'decision',d)
            self.assertEqual(first['id'],second['id'])
            self.assertTrue(second['already_recorded'])
            self.assertEqual(len(store.history(d['dataset_id'],'decision')),1)
            self.assertEqual(store.history(d['dataset_id'],'decision')[0]['result'],d)
        finally:
            store.close()
