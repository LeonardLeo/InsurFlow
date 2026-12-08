import unittest
from insurflow.model import generate
from insurflow.metrics import analyse
from datetime import datetime
class FoundationTests(unittest.TestCase):
    def test_reproducible(self): self.assertEqual(list(generate(20)),list(generate(20)))
    def test_unique_ids(self):
        es=list(generate(100)); self.assertEqual(len(es),len({e.event_id for e in es}))
    def test_counts(self):
        r=analyse(generate(100)); self.assertEqual(r['all']['cases'],100); self.assertEqual(r['support_required']['cases']+r['other']['cases'],100)
    def test_empty(self): self.assertIsNone(analyse([])['all']['resolution_rate'])
    def test_duplicate(self):
        e=next(generate(1)); self.assertRaises(ValueError,analyse,[e,e])
    def test_order(self):
        es=list(generate(100)); self.assertEqual(analyse(es),analyse(reversed(es)))
    def test_negative(self): self.assertRaises(ValueError,list,generate(-1))
    def test_timestamps(self):
        self.assertTrue(all(datetime.fromisoformat(e.timestamp).utcoffset() is not None for e in generate(100)))
