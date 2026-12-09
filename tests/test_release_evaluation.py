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
