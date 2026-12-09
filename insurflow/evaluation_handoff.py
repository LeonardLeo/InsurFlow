"""Package synthetic evaluation materials with strictly separated audiences.

Generating these files does not freeze an actual cohort or perform an evaluation.
"""
import argparse
import json
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZipInfo
from tempfile import TemporaryDirectory
from .evaluation_kit import generate
from .evidence import fingerprint

PARTICIPANT={"TASK.md","case-A.json","case-B.json","scenario-A.csv","scenario-B.csv","decision-note.md"}
ASSESSOR={"RUBRIC.md","reference-A.json","reference-B.json","allocation.json","observations.json",
          "result-template.json","protocol-configuration.json","attempts.json","START.md"}

def write_archive(folder,target,names):
    if set(p.name for p in folder.iterdir())!=names:
        raise ValueError("Unexpected audience files")
    with target.open("xb") as handle, ZipFile(handle,"w",compression=ZIP_DEFLATED) as z:
        for name in sorted(names):
            p=folder/name
            if p.is_symlink() or not p.is_file():
                raise ValueError("Unsafe audience file")
            info=ZipInfo(name,date_time=(2026,1,1,0,0,0))
            info.compress_type=ZIP_DEFLATED
            info.external_attr=0o100644<<16
            z.writestr(info,p.read_bytes())

def build(folder):
    folder=Path(folder)
    if not folder.is_dir():raise ValueError("Create the candidate directory first")
    names=("participant-kit.zip","assessor-kit.zip")
    if any((folder/name).exists() for name in names):
        raise ValueError("Audience archives already exist")
    with TemporaryDirectory() as tmp:
        kit=Path(tmp)/"kit"
        generate(kit)
        public,private=kit/"participant",kit/"assessor"
        ids={}
        for letter in ("A","B"):
            case=json.loads((public/f"case-{letter}.json").read_text(encoding="utf-8"))
            cid=case.pop("case_id")
            if fingerprint(case)!=cid:raise ValueError("Invalid case fingerprint")
            ids[letter]=cid
        if ids["A"]==ids["B"]:raise ValueError("Identical case identities")
        (public/"decision-note.md").write_text("""# Synthetic management decision note

Participant code:
Case:
Dataset identity:
Plan identity:

## Recorded problem and workload
## Four base alternatives
## Adverse conditions and product/customer safeguards
## Expenditure versus released capacity
## Constructed pilot fixtures and their limits
## Decision and remaining evidence

Use this same format for both workflows. Do not name the tool in this note. No real customer information, measured commercial benefit or deployment authorisation.
""",encoding="utf-8")
        config={"participants":[],"case_ids":ids,"time_budget_seconds":None,"orientation":"","assistance":""}
        (private/"protocol-configuration.json").write_text(json.dumps(config,indent=2)+"\n",encoding="utf-8")
        (private/"attempts.json").write_text("[]\n",encoding="utf-8")
        (private/"START.md").write_text("""# Assessor-only setup

Keep this archive private. Share only participant-kit.zip with participants, and do not include tool identity in the submitted note. There are no observations or frozen participants in this package.

1. Confirm the baseline workflow, case equivalence, consent, proposed hurdles and prospective sample size. Fill in protocol-configuration.json with coded participants, time budget, equivalent orientation and assistance. The case digests are already populated.
2. Freeze the prospective configuration using the installed package:
   python -m insurflow.evaluation_protocol freeze protocol-configuration.json protocol.json
3. Keep the frozen digest independently. Record actual periods and all stops, deviations and critical flags in attempts.json, using evaluation-protocol-v2.md. Grade the neutral notes with the rubric and reference files; document blinding failures.
4. After collecting observations:
   python -m insurflow.evaluation_protocol account protocol.json attempts.json accounting.json
5. Review the full ledger, attrition, reviewer effort and critical flags before interpreting the compliant paired subset.

Do not populate missing observations or report a commercial pass from synthetic fixtures. The cases have equivalent structure but their empirical equivalence is unverified. The separate archives reduce accidental disclosure; they are not an access-control system.
""",encoding="utf-8")
        write_archive(public,folder/names[0],PARTICIPANT)
        write_archive(private,folder/names[1],ASSESSOR)

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    a=p.parse_args();build(a.folder)
if __name__=="__main__":main()
