"""Replay the two fixed synthetic cases before a comparative evaluation.

This is an assessor setup check, not a participant observation, independent
model validation, or a commercial result. No study files are modified.
"""
import argparse
import json
import re
from pathlib import Path
from zipfile import ZipFile
from importlib.metadata import version
from .release_evaluation import verify,COMPLETE_SCHEMA
from .evaluation_handoff import verify_handoff
from .evaluation_kit import build_case
from .installed_identity import verify_installed_files

def replay_case(letter,case,reference):
    seed={"A":42,"B":43}.get(letter)
    if seed is None or case.get("seed")!=seed or case.get("customers")!=1000:
        raise ValueError("Unexpected fixed case assignment")
    actual,answer=build_case(seed)
    if actual!=case or answer!=reference:
        raise ValueError("Packaged evidence differs from replayed case "+letter)
    return {"case":letter,"seed":seed,"customers":1000,"case_id":case["case_id"],
            "dataset_id":case["dataset_id"],"plan_evidence_id":case["plan_id"],
            "workspace_command":["python","-m","insurflow.workspace","--demo","--customers","1000",
                                 "--seed",str(seed),"--audit-db",":memory:"]}

def check_expected_identity(manifest, expected_commit=None, expected_wheel_sha256=None):
    if expected_commit is None and expected_wheel_sha256 is None:
        return False
    if (not isinstance(expected_commit,str) or not re.fullmatch(r"[0-9a-f]{40}",expected_commit)
            or not isinstance(expected_wheel_sha256,str) or not re.fullmatch(r"[0-9a-f]{64}",expected_wheel_sha256)):
        raise ValueError("Supply both the full expected commit and SHA-256 of the intended wheel")
    wheel_name="insurflow-"+manifest["version"]+"-py3-none-any.whl"
    if manifest["commit"]!=expected_commit or manifest["files"][wheel_name]["sha256"]!=expected_wheel_sha256:
        raise ValueError("Candidate does not match supplied commit and wheel identity")
    return True


def preflight(folder, *, expected_commit=None, expected_wheel_sha256=None):
    folder=Path(folder)
    manifest=json.loads((folder/"evaluation-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema")!=COMPLETE_SCHEMA or manifest.get("version")!=version("insurflow"):
        raise ValueError("Expected complete candidate matching installed version")
    verify(folder,manifest)
    identity_checked=check_expected_identity(manifest,expected_commit,expected_wheel_sha256)
    wheel=folder/("insurflow-"+manifest["version"]+"-py3-none-any.whl")
    installation=verify_installed_files(wheel,Path(__file__).parent)
    verify_handoff(folder)
    cases=[]
    with ZipFile(folder/"participant-kit.zip") as public,ZipFile(folder/"assessor-kit.zip") as private:
        for letter in ("A","B"):
            case=json.loads(public.read(f"case-{letter}.json"))
            reference=json.loads(private.read(f"reference-{letter}.json"))
            cases.append(replay_case(letter,case,reference))
    return {"schema":"insurflow-evaluation-preflight-v2","status":"setup_replayed","commit":manifest["commit"],
            "version":manifest["version"],"installation":installation,"expected_identity_checked":identity_checked,"cases":cases,"participant_observations":0,
            "limitations":["Manifest identity is not publisher authentication.",
                           "Source and asset comparison is not bytecode, interpreter or environment attestation.",
                           "Replaying the packaged models is not independent model calibration.",
                           "No participant task, timing or commercial evaluation was performed.",
                           "Verify plan identities on self-contained scratch workspaces; check only dataset and empty history before each timed period."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--expected-commit",help="Full commit obtained from the selected acceptance record")
    p.add_argument("--expected-wheel-sha256",help="Wheel SHA-256 obtained from the same trusted record")
    a=p.parse_args()
    print(json.dumps(preflight(a.folder,expected_commit=a.expected_commit,expected_wheel_sha256=a.expected_wheel_sha256),indent=2))
if __name__=="__main__":main()
