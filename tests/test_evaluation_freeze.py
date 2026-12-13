import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from insurflow.evaluation_freeze import make_receipt, verify_receipt, account_bound
from insurflow.evaluation_protocol import freeze
from insurflow.release_evaluation import COMPLETE_REQUIRED, REQUIRED, inventory


class StudyFreezeTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.commit = "a" * 40
        self.version = "0.4.0rc3"
        self.wheel = "insurflow-" + self.version + "-py3-none-any.whl"
        for name in REQUIRED | COMPLETE_REQUIRED | {self.wheel}:
            (self.folder / name).write_bytes(name.encode())
        self.cases = []
        with ZipFile(self.folder / "participant-kit.zip", "w") as z:
            for letter, seed, digest in (("A", 42, "b"), ("B", 43, "c")):
                case = {"seed": seed, "customers": 1000, "case_id": digest * 64,
                        "dataset_id": "d" * 64, "plan_id": "e" * 64}
                z.writestr("case-" + letter + ".json", json.dumps(case))
                self.cases.append({"case": letter, "seed": seed, "customers": 1000,
                    "case_id": case["case_id"], "dataset_id": case["dataset_id"],
                    "plan_evidence_id": case["plan_id"],
                    "workspace_command": ["python", "-m", "insurflow.workspace", "--demo",
                        "--customers", "1000", "--seed", str(seed), "--audit-db", ":memory:"]})
        self.manifest = inventory(self.folder, self.commit, self.version, complete=True)
        (self.folder / "evaluation-manifest.json").write_text(json.dumps(self.manifest))
        self.expected = {"expected_commit": self.commit,
                         "expected_wheel_sha256": self.manifest["files"][self.wheel]["sha256"]}
        self.case_ids = {c["case"]: c["case_id"] for c in self.cases}
        # Isolate receipt validation from the separate audience-contract tests.
        handoff = patch("insurflow.evaluation_freeze.verify_handoff",
                        return_value={"case_ids": self.case_ids, "observations": 0})
        handoff.start()
        self.addCleanup(handoff.stop)
        self.protocol = freeze(["TEST-ONLY"], self.case_ids, 900, "Test orientation", "Test assistance")
        self.preflight = {"schema": "insurflow-evaluation-preflight-v2",
            "status": "setup_replayed", "commit": self.commit, "version": self.version,
            "installation": {"status": "source_and_assets_match", "package_files": 78,
                             "wheel_sha256": self.expected["expected_wheel_sha256"]},
            "expected_identity_checked": True, "participant_observations": 0,
            "cases": self.cases}
        self.baseline = b"Test fixture only; no approved operational baseline."

    def args(self):
        return (self.folder, self.preflight, self.protocol, self.baseline)

    def receipt(self):
        return make_receipt(*self.args(), **self.expected)

    def test_roundtrip_and_empty_accounting(self):
        receipt = self.receipt()
        self.assertEqual(receipt, self.receipt())
        self.assertTrue(verify_receipt(receipt, *self.args(), **self.expected))
        report = account_bound(receipt, *self.args(), [], **self.expected)
        self.assertEqual(report["freeze_id"], receipt["freeze_id"])
        self.assertEqual(report["accounting"]["observed_attempts"], 0)
        self.assertEqual(report["accounting"]["missing_periods"], 2)

    def test_baseline_and_protocol_changes_rejected(self):
        receipt = self.receipt()
        changed = freeze(["OTHER-TEST"], self.case_ids, 900, "Test orientation", "Test assistance")
        for protocol, baseline in ((changed, self.baseline), (self.protocol, self.baseline + b" Changed")):
            with self.subTest(protocol=protocol["protocol_id"]), self.assertRaisesRegex(ValueError, "receipt"):
                verify_receipt(receipt, self.folder, self.preflight, protocol, baseline, **self.expected)

    def test_expected_identity_required_and_exact(self):
        for commit, digest in ((None, None), ("f" * 40, self.expected["expected_wheel_sha256"]),
                               (self.commit, "f" * 64)):
            with self.subTest(commit=commit, digest=digest), self.assertRaises(ValueError):
                make_receipt(*self.args(), expected_commit=commit, expected_wheel_sha256=digest)

    def test_preflight_status_and_case_mismatch(self):
        for key, value in (("participant_observations", 1), ("participant_observations", False),
                           ("expected_identity_checked", False), ("status", "failed"),
                           ("commit", "f" * 40), ("version", "0.0.0")):
            changed = {**self.preflight, key: value}
            with self.subTest(key=key, value=value), self.assertRaisesRegex(ValueError, "preflight"):
                make_receipt(self.folder, changed, self.protocol, self.baseline, **self.expected)
        for key, value in (("dataset_id", "f" * 64), ("plan_evidence_id", "f" * 64),
                           ("workspace_command", ["other"])):
            changed = copy.deepcopy(self.preflight)
            changed["cases"][0][key] = value
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "case or launch"):
                make_receipt(self.folder, changed, self.protocol, self.baseline, **self.expected)

    def test_installation_and_protocol_case_mismatch(self):
        changed = copy.deepcopy(self.preflight)
        changed["installation"]["wheel_sha256"] = "f" * 64
        with self.assertRaisesRegex(ValueError, "installation"):
            make_receipt(self.folder, changed, self.protocol, self.baseline, **self.expected)
        changed_protocol = freeze(["TEST-ONLY"], {"A": "f" * 64, "B": "c" * 64}, 900,
                                  "Test orientation", "Test assistance")
        with self.assertRaisesRegex(ValueError, "Protocol cases"):
            make_receipt(self.folder, self.preflight, changed_protocol, self.baseline, **self.expected)

    def test_tampered_candidate_and_receipt(self):
        receipt = self.receipt()
        with self.assertRaisesRegex(ValueError, "receipt"):
            account_bound({**receipt, "freeze_id": "f" * 64}, *self.args(), [], **self.expected)
        (self.folder / self.wheel).write_bytes(b"changed")
        with self.assertRaisesRegex(ValueError, "manifest or content mismatch"):
            verify_receipt(receipt, *self.args(), **self.expected)

    def test_baseline_validation(self):
        for baseline in (b"", b" \n", b"\xff", b"x" * 65537, "not bytes"):
            with self.subTest(baseline_type=type(baseline)), self.assertRaises(ValueError):
                make_receipt(self.folder, self.preflight, self.protocol, baseline, **self.expected)


if __name__ == "__main__":
    unittest.main()
