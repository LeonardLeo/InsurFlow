import tempfile
from pathlib import Path
import unittest
from insurflow.release_evaluation import REQUIRED,inventory,verify

class ReleaseEvaluationTests(unittest.TestCase):
    def test_inventory_and_tampering(self):
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)
            for name in REQUIRED|{"insurflow-0.4.0rc1-py3-none-any.whl"}:(p/name).write_bytes(name.encode())
            m=inventory(p,"a"*40,"0.4.0rc1")
            self.assertTrue(verify(p,m))
            (p/"executive-story.html").write_text("changed")
            with self.assertRaises(ValueError):verify(p,m)
    def test_missing_and_invalid_identity(self):
        with tempfile.TemporaryDirectory() as directory:
            for commit,version in (("bad","0.4.0rc1"),("a"*40,"0.4.0"),("a"*40,"0.4.0rc1")):
                with self.assertRaises(ValueError):inventory(directory,commit,version)

    def test_complete_inventory_and_legacy_compatibility(self):
        from insurflow.release_evaluation import COMPLETE_REQUIRED,COMPLETE_SCHEMA,SCHEMA
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory)
            for name in REQUIRED|COMPLETE_REQUIRED|{"insurflow-0.4.0rc3-py3-none-any.whl"}:(p/name).write_bytes(name.encode())
            legacy=inventory(p,"a"*40,"0.4.0rc3")
            complete=inventory(p,"a"*40,"0.4.0rc3",complete=True)
            self.assertEqual(legacy["schema"],SCHEMA)
            self.assertEqual(complete["schema"],COMPLETE_SCHEMA)
            self.assertTrue(verify(p,legacy));self.assertTrue(verify(p,complete))
            (p/"assessor-kit.zip").unlink()
            self.assertTrue(verify(p,legacy))
            with self.assertRaises(ValueError):verify(p,complete)

    def test_audience_separation_and_empty_observations(self):
        from insurflow.evaluation_handoff import build,PARTICIPANT,ASSESSOR
        from zipfile import ZipFile
        import json
        with tempfile.TemporaryDirectory() as directory:
            p=Path(directory);build(p)
            with ZipFile(p/"participant-kit.zip") as public,ZipFile(p/"assessor-kit.zip") as private:
                self.assertEqual(set(public.namelist()),PARTICIPANT)
                self.assertEqual(set(private.namelist()),ASSESSOR)
                self.assertTrue(PARTICIPANT.isdisjoint(ASSESSOR))
                for name in ("observations.json","attempts.json"):
                    self.assertEqual(json.loads(private.read(name)),[])
                config=json.loads(private.read("protocol-configuration.json"))
                self.assertEqual(config["participants"],[])
                self.assertIsNone(config["time_budget_seconds"])
                for k in ("A","B"):
                    self.assertEqual(config["case_ids"][k],json.loads(public.read(f"case-{k}.json"))["case_id"])
                    self.assertEqual(config["case_ids"][k],json.loads(private.read(f"reference-{k}.json"))["case_id"])
            with self.assertRaises(ValueError):build(p)
