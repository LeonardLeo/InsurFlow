"""Replay the two fixed synthetic cases before a comparative evaluation.

This is an assessor setup check, not a participant observation, independent
model validation, or a commercial result. No study files are modified.
"""
import argparse
import json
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

def preflight(folder):
    folder=Path(folder)
    manifest=json.loads((folder/"evaluation-manifest.json").read_text(encoding="utf-8"))
    if manifest.get("schema")!=COMPLETE_SCHEMA or manifest.get("version")!=version("insurflow"):
        raise ValueError("Expected complete candidate matching installed version")
    verify(folder,manifest)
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
            "version":manifest["version"],"installation":installation,"cases":cases,"participant_observations":0,
            "limitations":["Manifest identity is not publisher authentication.",
                           "Source and asset comparison is not bytecode, interpreter or environment attestation.",
                           "Replaying the packaged models is not independent model calibration.",
                           "No participant task, timing or commercial evaluation was performed.",
                           "Check the live workspace dataset and plan identities before each timed period."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    a=p.parse_args()
    print(json.dumps(preflight(a.folder),indent=2))
if __name__=="__main__":main()
