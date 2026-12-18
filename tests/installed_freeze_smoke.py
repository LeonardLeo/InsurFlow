"""Installed candidate freeze/accounting smoke test, never a real study."""
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from insurflow.evaluation_protocol import freeze

folder = Path(sys.argv[1]).resolve()
preflight_path = Path(sys.argv[2]).resolve()
preflight = json.loads(preflight_path.read_text(encoding="utf-8"))
case_ids = {case["case"]: case["case_id"] for case in preflight["cases"]}
protocol = freeze(["TEST-A", "TEST-B", "TEST-C", "TEST-D"], case_ids, 900,
                  "Test-only orientation", "Test-only assistance")
flags = ["--expected-commit", preflight["commit"],
         "--expected-wheel-sha256", preflight["installation"]["wheel_sha256"]]
command = [sys.executable, "-I", "-m", "insurflow.evaluation_freeze"]

with TemporaryDirectory(prefix="insurflow-freeze-smoke-") as directory:
    root = Path(directory)
    p = root / "protocol.json"
    baseline = root / "baseline.txt"
    attempts = root / "attempts.json"
    receipt = root / "receipt.json"
    output = root / "account.json"
    p.write_text(json.dumps(protocol), encoding="utf-8")
    baseline.write_text("Synthetic test-only baseline, not an approved workflow.", encoding="utf-8")
    attempts.write_text("[]", encoding="utf-8")
    inputs = list(map(str, (folder, preflight_path, p, baseline)))
    subprocess.run(command + ["freeze"] + inputs + [str(receipt)] + flags, check=True)
    account = command + ["account"] + inputs
    options = ["--receipt", str(receipt), "--attempts", str(attempts)] + flags
    subprocess.run(account + [str(output)] + options, check=True)
    report = json.loads(output.read_text(encoding="utf-8"))
    assert report["freeze_id"] == json.loads(receipt.read_text(encoding="utf-8"))["freeze_id"]
    assert report["accounting"]["observed_attempts"] == 0
    assert report["accounting"]["missing_periods"] == 8
    assert report["accounting"]["status"] == "no_observations"
    baseline.write_text("Changed test-only baseline.", encoding="utf-8")
    rejected = root / "must-not-exist.json"
    failure = subprocess.run(account + [str(rejected)] + options, capture_output=True, text=True)
    assert failure.returncode != 0 and "receipt or bound input mismatch" in failure.stderr
    assert not rejected.exists()

print("Installed freeze receipt, zero-observation accounting and changed-baseline rejection passed.")
