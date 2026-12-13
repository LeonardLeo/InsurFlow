"""Check a local synthetic case without recording an investigation.

Scratch preview starts and closes its own disposable local workspace.
Neither mode attests the identity of the serving process or performs a study.
"""
import argparse
import json
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from zipfile import ZipFile

from .evaluation_handoff import verify_handoff
from .evaluation_preflight import check_expected_identity
from .installed_identity import verify_installed_files
from .investigation import check_integrity
from .numerics import PORTABLE
from .release_evaluation import verify, COMPLETE_SCHEMA


def request_json(port, path, body=None):
    if type(port) is not int or not 1 <= port <= 65535:
        raise ValueError("Expected a local TCP port")
    conn = HTTPConnection("127.0.0.1", port, timeout=120)
    try:
        headers = {"Accept": "application/json"}
        if body is not None:
            headers.update({"Content-Type": "application/json", "Origin": f"http://127.0.0.1:{port}"})
        conn.request("GET" if body is None else "POST", path,
                     body=None if body is None else json.dumps(body, allow_nan=False).encode("utf-8"),
                     headers=headers)
        response = conn.getresponse()
        if response.status != 200 or response.getheader("Content-Type", "").split(";")[0] != "application/json":
            raise ValueError(f"Unexpected local response: {response.status}")
        raw = response.read(8_000_001)
        if len(raw) > 8_000_000:
            raise ValueError("Local response exceeds size limit")
        result = json.loads(raw)
        if not isinstance(result, dict):
            raise ValueError("Expected local JSON object")
        return result
    finally:
        conn.close()


def check_workspace(port, case, *, preview=False):
    if request_json(port, "/api/session").get("secure") is not False:
        raise ValueError("Expected unauthenticated synthetic demo")

    def clean_history():
        history = request_json(port, "/api/history?limit=1")
        if history.get("dataset_id") != case["dataset_id"]:
            raise ValueError("Live dataset identity differs from assigned case")
        if history.get("entries") != []:
            raise ValueError("Expected empty investigation history")

    clean_history()
    result = {"schema": "insurflow-live-case-check-v1", "case_id": case["case_id"],
              "dataset_id": case["dataset_id"], "plan_evidence_id": None,
              "mode": "scratch_preview" if preview else "dataset_only",
              "status": "dataset_matched", "participant_observations": 0,
              "boundary": "Local response consistency only; not serving-process attestation or a participant result."}
    if preview:
        plan = request_json(port, "/api/investigation-plan", {
            "inputs": case["inputs"], "strategy": case["strategy"],
            "stress": case["stress"], "numerical_profile": PORTABLE})
        check_integrity(plan)
        if plan.get("dataset_id") != case["dataset_id"] or plan.get("evidence_id") != case["plan_id"]:
            raise ValueError("Live preview differs from assigned plan evidence")
        clean_history()
        result.update(status="plan_matched", plan_evidence_id=plan["evidence_id"],
                      boundary=result["boundary"] + " Preview may warm caches; discard this scratch workspace before timing.")
    return result


def scratch_preview(case):
    """Own the server lifecycle; never submit a preview to a caller's port."""
    from .workspace import make_server
    with make_server(customers=case["customers"], seed=case["seed"], port=0,
                     audit_db=":memory:", calculation_cache=False) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            result = check_workspace(server.server_port, case, preview=True)
        finally:
            server.shutdown()
            worker.join()
    result["scratch_workspace_closed"] = True
    return result


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("candidate", type=Path)
    p.add_argument("case", choices=("A", "B"))
    mode = p.add_mutually_exclusive_group(required=True)
    mode.add_argument("--port", type=int, help="Dataset-only check of a fresh timed workspace")
    p.add_argument("--expected-commit", required=True)
    p.add_argument("--expected-wheel-sha256", required=True)
    mode.add_argument("--scratch-preview", action="store_true", help="Create, check and close a disposable workspace")
    a = p.parse_args()
    manifest = json.loads((a.candidate / "evaluation-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema") != COMPLETE_SCHEMA:
        raise ValueError("Expected complete evaluation candidate")
    verify(a.candidate, manifest)
    if not check_expected_identity(manifest, a.expected_commit, a.expected_wheel_sha256):
        raise ValueError("Expected candidate identity is mandatory")
    wheel = a.candidate / ("insurflow-" + manifest["version"] + "-py3-none-any.whl")
    verify_installed_files(wheel, Path(__file__).parent)
    verify_handoff(a.candidate)
    with ZipFile(a.candidate / "participant-kit.zip") as archive:
        case = json.loads(archive.read(f"case-{a.case}.json"))
    result = scratch_preview(case) if a.scratch_preview else check_workspace(a.port, case)
    result.update(commit=manifest["commit"], wheel_sha256=a.expected_wheel_sha256)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
