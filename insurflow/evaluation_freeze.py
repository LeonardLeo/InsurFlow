"""Bind a prospective synthetic evaluation to a selected candidate and baseline.

The receipt detects inconsistent inputs. It is not a signature, trusted
timestamp, participant observation, or approval to conduct a study.
"""
import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZipFile

from .evaluation_kit import write_json
from .evaluation_protocol import check_protocol, account
from .evaluation_preflight import check_expected_identity
from .evaluation_handoff import verify_handoff
from .release_evaluation import verify, COMPLETE_SCHEMA
from .evidence import fingerprint


SCHEMA = "insurflow-study-freeze-v1"


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def make_receipt(folder, preflight, protocol, baseline, *, expected_commit,
                 expected_wheel_sha256):
    folder = Path(folder)
    manifest = load(folder / "evaluation-manifest.json")
    if manifest.get("schema") != COMPLETE_SCHEMA:
        raise ValueError("Complete candidate required")
    verify(folder, manifest)
    if not check_expected_identity(manifest, expected_commit, expected_wheel_sha256):
        raise ValueError("Expected candidate identity is mandatory")
    handoff = verify_handoff(folder)
    check_protocol(protocol)
    if protocol["case_ids"] != handoff["case_ids"]:
        raise ValueError("Protocol cases differ from candidate cases")
    if (not isinstance(preflight, dict)
            or preflight.get("schema") != "insurflow-evaluation-preflight-v2"
            or preflight.get("status") != "setup_replayed"
            or preflight.get("commit") != expected_commit
            or preflight.get("version") != manifest["version"]
            or preflight.get("expected_identity_checked") is not True
            or type(preflight.get("participant_observations")) is not int
            or preflight["participant_observations"] != 0):
        raise ValueError("Expected candidate-bound, observation-free preflight")
    installation = preflight.get("installation")
    if (not isinstance(installation, dict)
            or installation.get("status") != "source_and_assets_match"
            or installation.get("wheel_sha256") != expected_wheel_sha256
            or type(installation.get("package_files")) is not int
            or not 1 <= installation["package_files"] <= 1000):
        raise ValueError("Preflight installation identity mismatch")
    expected_cases = []
    with ZipFile(folder / "participant-kit.zip") as archive:
        for letter in ("A", "B"):
            case = json.loads(archive.read("case-" + letter + ".json"))
            expected_cases.append({
                "case": letter, "seed": case["seed"], "customers": case["customers"],
                "case_id": case["case_id"], "dataset_id": case["dataset_id"],
                "plan_evidence_id": case["plan_id"],
                "workspace_command": ["python", "-m", "insurflow.workspace", "--demo",
                                      "--customers", str(case["customers"]), "--seed",
                                      str(case["seed"]), "--audit-db", ":memory:"]})
    if preflight.get("cases") != expected_cases:
        raise ValueError("Preflight case or launch identity mismatch")
    if not isinstance(baseline, bytes) or not 1 <= len(baseline) <= 65536:
        raise ValueError("Supply a bounded UTF-8 baseline specification")
    try:
        baseline_text = baseline.decode("utf-8")
    except UnicodeError as exc:
        raise ValueError("Baseline specification must be UTF-8") from exc
    if not baseline_text.strip():
        raise ValueError("Baseline specification must not be blank")
    result = {
        "schema": SCHEMA, "commit": expected_commit, "version": manifest["version"],
        "manifest_id": manifest["manifest_id"], "wheel_sha256": expected_wheel_sha256,
        "preflight_id": fingerprint(preflight), "protocol_id": protocol["protocol_id"],
        "case_ids": dict(protocol["case_ids"]),
        "baseline_sha256": hashlib.sha256(baseline).hexdigest(),
        "baseline_bytes": len(baseline),
        "planned_participants": len(protocol["allocations"]),
        "boundary": "Input consistency only; no trusted timestamp, signature, independent collection or study approval."
    }
    result["freeze_id"] = fingerprint(result)
    return result


def verify_receipt(receipt, folder, preflight, protocol, baseline, **expected):
    if make_receipt(folder, preflight, protocol, baseline, **expected) != receipt:
        raise ValueError("Study freeze receipt or bound input mismatch")
    return True


def account_bound(receipt, folder, preflight, protocol, baseline, attempts, **expected):
    verify_receipt(receipt, folder, preflight, protocol, baseline, **expected)
    result = {
        "schema": "insurflow-bound-accounting-v1", "freeze_id": receipt["freeze_id"],
        "accounting": account(protocol, attempts),
        "boundary": "Descriptive accounting; no automatic commercial or release decision."
    }
    result["report_id"] = fingerprint(result)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="action", required=True)
    for name in ("freeze", "account"):
        p = sub.add_parser(name)
        for field in ("candidate", "preflight", "protocol", "baseline", "output"):
            p.add_argument(field, type=Path)
        p.add_argument("--expected-commit", required=True)
        p.add_argument("--expected-wheel-sha256", required=True)
        if name == "account":
            p.add_argument("--receipt", type=Path, required=True)
            p.add_argument("--attempts", type=Path, required=True)
    a = parser.parse_args()
    with a.baseline.open("rb") as stream:
        baseline = stream.read(65537)
    args = (a.candidate, load(a.preflight), load(a.protocol), baseline)
    expected = {"expected_commit": a.expected_commit,
                "expected_wheel_sha256": a.expected_wheel_sha256}
    if a.action == "freeze":
        result = make_receipt(*args, **expected)
    else:
        result = account_bound(load(a.receipt), *args, load(a.attempts), **expected)
    write_json(a.output, result)


if __name__ == "__main__":
    main()
