import copy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from insurflow.evaluation_kit import TASKS,CRITICAL,assignment,analyse,generate
from insurflow.evidence import fingerprint

def row(tool,case,seconds):
    return {"participant":"P01","tool":tool,"case":case,"elapsed_seconds":seconds,"rework":1,
            "scores":dict.fromkeys(TASKS,2),"critical":dict.fromkeys(CRITICAL,False)}

class EvaluationKitTests(unittest.TestCase):
    def test_balance(self):
        seq=[assignment(i) for i in range(4)]
        self.assertEqual(sum(s[0][0]=="baseline" for s in seq),2)
        self.assertEqual(sum(s[0][1]=="A" for s in seq),2)
        self.assertEqual(len(set(seq)),4)
    def test_empty_and_incomplete(self):
        self.assertEqual(analyse([])["status"],"no_observations")
        r=analyse([row("baseline","A",100)])
        self.assertEqual(r["incomplete_participants"],["P01"])
        self.assertIsNone(r["median_time_reduction"])
    def test_paired_and_critical(self):
        a=row("baseline","A",100);b=row("insurflow","B",80);b["critical"][CRITICAL[0]]=True
        r=analyse([a,b])
        self.assertAlmostEqual(r["median_time_reduction"],.2)
        self.assertEqual(r["insurflow_critical_flags_all_records"],1)
        self.assertEqual(r["status"],"descriptive_only")
        self.assertEqual(r["report_id"],fingerprint({k:v for k,v in r.items() if k!="report_id"}))
        for bad in ([a,a],[a,{**b,"case":"A"}],[{**a,"elapsed_seconds":True}], [ {**a,"scores":{}} ]):
            with self.assertRaises(ValueError):analyse(bad)
    def test_generate_two_cases(self):
        with TemporaryDirectory() as d:
            p=Path(d)/"kit";generate(p)
            cases=[json.loads((p/"participant"/f"case-{name}.json").read_text()) for name in ("A","B")]
            self.assertNotEqual(cases[0]["dataset_id"],cases[1]["dataset_id"])
            for name,e in zip(("A","B"),cases):
                self.assertEqual(len(e["scenarios"]),16)
                self.assertEqual(e["case_id"],fingerprint({k:v for k,v in e.items() if k!="case_id"}))
                self.assertEqual(json.loads((p/"assessor"/f"reference-{name}.json").read_text())["case_id"],e["case_id"])
            self.assertEqual(json.loads((p/"assessor"/"observations.json").read_text()),[])
            self.assertFalse((p/"participant"/"reference-A.json").exists())
