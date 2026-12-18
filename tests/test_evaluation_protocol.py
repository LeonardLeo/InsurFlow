import copy
import unittest
from insurflow.evaluation_kit import TASKS, CRITICAL
from insurflow.evaluation_protocol import freeze, account, check_protocol
from insurflow.evidence import fingerprint


class ProtocolTests(unittest.TestCase):
    def setUp(self):
        self.p = freeze(["P01", "P02", "P03", "P04"], {"A": "a"*64, "B": "b"*64},
                        900, "Equal orientation", "Equivalent assistance")

    def attempt(self, pid="P01", period=1, status="complete"):
        allocation = next(a for a in self.p["allocations"] if a["participant"] == pid)
        task = allocation["periods"][period-1]
        flags = dict.fromkeys(CRITICAL, False)
        row = {"participant": pid, "tool": task["tool"], "case": task["case"],
               "elapsed_seconds": 100 if period == 1 else 80, "rework": 1,
               "scores": dict.fromkeys(TASKS, 2), "critical": flags}
        return {"participant": pid, "period": period, "tool": task["tool"], "case": task["case"],
                "case_id": self.p["case_ids"][task["case"]], "status": status,
                "reason": "" if status == "complete" else "Voluntary stop",
                "observation": row if status == "complete" else None,
                "critical": flags if status == "complete" else None,
                "reviewer_seconds": 10 if status == "complete" else None,
                "blinded": True if status == "complete" else None}

    def test_protocol_integrity(self):
        check_protocol(self.p)
        tampered = copy.deepcopy(self.p)
        tampered["allocations"][0]["periods"][0]["case"] = "B"
        tampered["protocol_id"] = fingerprint({k:v for k,v in tampered.items() if k != "protocol_id"})
        with self.assertRaises(ValueError): check_protocol(tampered)

    def test_empty_retains_planned_cohort(self):
        r = account(self.p, [])
        self.assertEqual(r["planned_periods"], 8)
        self.assertEqual(r["missing_periods"], 8)
        self.assertEqual(len(r["excluded_participants"]), 4)
        self.assertEqual(r["status"], "no_observations")

    def test_paired_descriptive_result_and_sequence(self):
        r = account(self.p, [self.attempt(), self.attempt(period=2)])
        self.assertEqual(r["eligible_pairs"], 1)
        self.assertAlmostEqual(r["compliant_pair_summary"]["median_time_reduction"], .2)
        self.assertEqual(r["sequence_breakdown"][0]["eligible_pairs"], 1)
        self.assertEqual(r["status"], "descriptive_only")
        self.assertEqual(r["report_id"], fingerprint({k:v for k,v in r.items() if k!="report_id"}))

    def test_stopped_unknown_not_imputed(self):
        a = self.attempt(period=2, status="stopped")
        r = account(self.p, [self.attempt(), a])
        self.assertEqual(r["eligible_pairs"], 0)
        self.assertEqual(r["all_attempts_by_tool"]["insurflow"]["critical_unknown"], 1)
        self.assertEqual(r["all_attempts_by_tool"]["insurflow"]["blinding_unknown"], 1)

    def test_adverse_flags_retained_after_deviation(self):
        a = self.attempt(period=2)
        a["case_id"] = "c"*64
        a["critical"][CRITICAL[0]] = True
        a["blinded"] = False
        r = account(self.p, [self.attempt(), a])
        self.assertEqual(r["eligible_pairs"], 0)
        self.assertIn("case_identity_deviation", r["excluded_participants"][0]["reasons"])
        self.assertEqual(r["all_attempts_by_tool"]["insurflow"]["critical_flags"], 1)
        self.assertEqual(r["all_attempts_by_tool"]["insurflow"]["unblinded"], 1)

    def test_budget_exceeded_retained(self):
        a = self.attempt(period=2)
        a["observation"]["elapsed_seconds"] = 901
        r = account(self.p, [self.attempt(), a])
        self.assertEqual(r["eligible_pairs"], 0)
        self.assertIn("time_budget_exceeded", r["excluded_participants"][0]["reasons"])

    def test_invalid_attempts(self):
        a = self.attempt()
        for attempts in ([a,a], [{**a,"participant":"P99"}], [{**a,"period":True}],
                         [{**a,"reviewer_seconds":None}], [{**a,"critical":None}]):
            with self.subTest(attempts=attempts), self.assertRaises(ValueError):
                account(self.p, attempts)

    def test_invalid_protocol_inputs(self):
        for ids in ([], ["P01","P01"], ["real name"]):
            with self.assertRaises(ValueError):
                freeze(ids, self.p["case_ids"], 900, "Equal", "Equal")
