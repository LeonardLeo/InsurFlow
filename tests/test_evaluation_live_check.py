import unittest
from unittest.mock import call, patch

from insurflow.evaluation_live_check import check_workspace, request_json
from insurflow.numerics import PORTABLE


class LiveCaseCheckTests(unittest.TestCase):
    def setUp(self):
        self.port = 8090
        self.case = {"case_id": "a"*64, "dataset_id": "b"*64, "plan_id": "c"*64,
                     "inputs": {}, "strategy": "combined", "stress": .2}
        self.session = {"secure": False}
        self.history = {"dataset_id": self.case["dataset_id"], "entries": []}
        self.plan = {"dataset_id": self.case["dataset_id"], "evidence_id": self.case["plan_id"]}

    def test_dataset_only_does_not_submit_preview(self):
        with patch("insurflow.evaluation_live_check.request_json",
                   side_effect=[self.session, self.history]) as request:
            result = check_workspace(self.port, self.case)
        self.assertEqual(request.call_args_list, [
            call(self.port, "/api/session"), call(self.port, "/api/history?limit=1")])
        self.assertEqual(result["status"], "dataset_matched")
        self.assertIsNone(result["plan_evidence_id"])
        self.assertEqual(result["participant_observations"], 0)

    def test_secure_or_unidentified_server_rejected(self):
        for session in ({"secure": True}, {}, {"secure": 0}):
            with self.subTest(session=session), patch("insurflow.evaluation_live_check.request_json",
                                                        return_value=session) as request:
                with self.assertRaisesRegex(ValueError, "synthetic demo"):
                    check_workspace(self.port, self.case)
                request.assert_called_once_with(self.port, "/api/session")

    def test_dataset_and_history_must_match_before_preview(self):
        for history in ({"dataset_id": "x", "entries": []},
                        {"dataset_id": self.case["dataset_id"], "entries": [1]},
                        {"dataset_id": self.case["dataset_id"]}):
            with self.subTest(history=history), patch("insurflow.evaluation_live_check.request_json",
                    side_effect=[self.session, history]) as request:
                with self.assertRaises(ValueError):
                    check_workspace(self.port, self.case, preview=True)
                self.assertEqual(request.call_count, 2)

    def test_preview_is_portable_and_never_records(self):
        with patch("insurflow.evaluation_live_check.request_json",
                   side_effect=[self.session, self.history, self.plan, self.history]) as request, \
                patch("insurflow.evaluation_live_check.check_integrity") as integrity:
            result = check_workspace(self.port, self.case, preview=True)
        integrity.assert_called_once_with(self.plan)
        self.assertEqual(request.call_args_list[2], call(self.port, "/api/investigation-plan",
            {"inputs": {}, "strategy": "combined", "stress": .2, "numerical_profile": PORTABLE}))
        self.assertEqual(request.call_args_list[3], call(self.port, "/api/history?limit=1"))
        self.assertEqual(result["status"], "plan_matched")
        self.assertEqual(result["plan_evidence_id"], self.case["plan_id"])
        self.assertIn("warm caches", result["boundary"])

    def test_preview_requires_integrity_and_exact_evidence(self):
        for plan in ({**self.plan, "dataset_id": "x"}, {**self.plan, "evidence_id": "x"}):
            with self.subTest(plan=plan), patch("insurflow.evaluation_live_check.request_json",
                    side_effect=[self.session, self.history, plan]), \
                    patch("insurflow.evaluation_live_check.check_integrity"):
                with self.assertRaisesRegex(ValueError, "assigned plan evidence"):
                    check_workspace(self.port, self.case, preview=True)
        with patch("insurflow.evaluation_live_check.request_json",
                   side_effect=[self.session, self.history, self.plan]), \
                patch("insurflow.evaluation_live_check.check_integrity", side_effect=ValueError("bad integrity")):
            with self.assertRaisesRegex(ValueError, "bad integrity"):
                check_workspace(self.port, self.case, preview=True)

    def test_reject_history_change_after_preview(self):
        with patch("insurflow.evaluation_live_check.request_json",
                   side_effect=[self.session, self.history, self.plan, {**self.history, "entries": [1]}]), \
                patch("insurflow.evaluation_live_check.check_integrity"):
            with self.assertRaisesRegex(ValueError, "empty investigation history"):
                check_workspace(self.port, self.case, preview=True)

    def test_invalid_ports_rejected_before_connection(self):
        with patch("insurflow.evaluation_live_check.HTTPConnection") as conn:
            for port in (True, 0, -1, 65536, "8090"):
                with self.subTest(port=port), self.assertRaises(ValueError):
                    request_json(port, "/api/session")
            conn.assert_not_called()

    def test_http_rejects_redirects_and_non_json(self):
        for status, media in ((302, "application/json"), (200, "text/html"), (403, "application/json")):
            with self.subTest(status=status, media=media), patch("insurflow.evaluation_live_check.HTTPConnection") as conn:
                response = conn.return_value.getresponse.return_value
                response.status = status
                response.getheader.return_value = media
                with self.assertRaisesRegex(ValueError, "Unexpected local response"):
                    request_json(self.port, "/api/session")
                conn.return_value.close.assert_called_once()

    def test_http_bounds_response_and_requires_object(self):
        for raw in (b"x"*8_000_001, b"[]", b"invalid json"):
            with patch("insurflow.evaluation_live_check.HTTPConnection") as conn:
                response = conn.return_value.getresponse.return_value
                response.status = 200
                response.getheader.return_value = "application/json; charset=utf-8"
                response.read.return_value = raw
                with self.assertRaises(ValueError):
                    request_json(self.port, "/api/session")
                response.read.assert_called_once_with(8_000_001)
                conn.return_value.close.assert_called_once()


    def test_scratch_preview_owns_disposable_server_lifecycle(self):
        from insurflow.evaluation_live_check import scratch_preview
        with patch("insurflow.workspace.make_server") as factory, \
                patch("insurflow.evaluation_live_check.Thread") as thread, \
                patch("insurflow.evaluation_live_check.check_workspace",
                      return_value={"status": "plan_matched"}) as check:
            server = factory.return_value.__enter__.return_value
            server.server_port = 12345
            case = {**self.case, "customers": 1000, "seed": 42}
            result = scratch_preview(case)
            factory.assert_called_once_with(customers=1000, seed=42, port=0,
                                            audit_db=":memory:", calculation_cache=False)
            thread.assert_called_once_with(target=server.serve_forever, daemon=True)
            thread.return_value.start.assert_called_once()
            check.assert_called_once_with(12345, case, preview=True)
            server.shutdown.assert_called_once()
            thread.return_value.join.assert_called_once()
            factory.return_value.__exit__.assert_called_once()
            self.assertIs(result["scratch_workspace_closed"], True)

    def test_scratch_server_closed_on_failed_preview(self):
        from insurflow.evaluation_live_check import scratch_preview
        case = {**self.case, "customers": 1000, "seed": 42}
        with patch("insurflow.workspace.make_server") as factory, \
                patch("insurflow.evaluation_live_check.Thread") as thread, \
                patch("insurflow.evaluation_live_check.check_workspace",
                      side_effect=ValueError("mismatch")):
            server = factory.return_value.__enter__.return_value
            with self.assertRaisesRegex(ValueError, "mismatch"):
                scratch_preview(case)
            server.shutdown.assert_called_once()
            thread.return_value.join.assert_called_once()
            factory.return_value.__exit__.assert_called_once()

    def test_cli_modes_are_mutually_exclusive_before_package_access(self):
        from insurflow.evaluation_live_check import main
        from contextlib import redirect_stderr
        from io import StringIO
        for mode in ([], ["--port", "8090", "--scratch-preview"]):
            args = ["live-check", "nonexistent", "A", "--expected-commit", "a"*40,
                    "--expected-wheel-sha256", "b"*64] + mode
            with self.subTest(mode=mode), patch("sys.argv", args), redirect_stderr(StringIO()):
                with self.assertRaises(SystemExit) as result:
                    main()
                self.assertEqual(result.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
