"""Package synthetic evaluation materials with strictly separated audiences.

Generating these files does not freeze an actual cohort or perform an evaluation.
"""
import argparse
import csv
import io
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

Keep this archive private. Share only participant-kit.zip with participants. Preserve the original complete candidate unchanged; extract assessor working files into a separate private directory. There are no observations or frozen participants in this package.

1. Select the accepted push-built candidate, independently check its archive digest, commit and wheel digest, and install offline in a fresh environment. Run the installed preflight with both expected identities and retain its JSON output. Follow evaluation-protocol-v2.md in the complete candidate for the exact commands.
2. Agree the approved baseline workflow and versions, common evidence, orientation, assistance, case equivalence, eligibility, consent, sample size and stopping rules. Write the private baseline specification and prospective configuration, then generate protocol.json with evaluation_protocol freeze.
3. Run evaluation_freeze freeze with the candidate, preflight, protocol, baseline document and independently checked commit/wheel identities. Retain the original receipt and inputs separately from attempts.json.
4. Before timing, run evaluation_live_check with --scratch-preview and no --port for each case. It creates and closes its own disposable workspace with caching disabled, verifying both dataset and plan identities. Start a fresh demo with the assigned seed and in-memory history for each timed period; run the dataset-only live check (omit --scratch-preview) before starting the clock. Stop setup on mismatch. Record the plan evidence identity produced by the timed task; never prewarm the timed workspace to obtain it.
5. Give both conditions equivalent orientation and common precomputed evidence. Record actual periods, stops, deviations and critical flags in attempts.json. Grade neutral notes without tool identity where practical; document blinding failures.
6. After collection, use evaluation_freeze account with the same original inputs, retained receipt and actual attempts. Do not use unbound accounting for a new study. Review the entire ledger, attrition, reviewer effort and critical flags before interpreting the compliant paired subset.

Do not populate missing observations or infer commercial success from synthetic fixtures. The receipt detects inconsistent inputs but is not a signature, timestamp or proof of independent collection. Live checks do not attest the serving process. Case equivalence and human evaluation remain unverified. Archive separation is not an access-control system.
""",encoding="utf-8")
        write_archive(public,folder/names[0],PARTICIPANT)
        write_archive(private,folder/names[1],ASSESSOR)

def verify_handoff(folder):
    """Check the audience archives' actual contents, not just outer file digests.

    No modelling or study is performed. Compare both case identities, shared CSV
    evidence, reference fields and the unpopulated prospective study templates.
    """
    folder=Path(folder)
    def read(z,name):
        return json.loads(z.read(name).decode("utf-8"))
    def ensure(ok,detail):
        if not ok:raise ValueError("Invalid evaluation handoff: "+detail)
    with ZipFile(folder/"participant-kit.zip") as public,ZipFile(folder/"assessor-kit.zip") as private:
        for archive,allowed in ((public,PARTICIPANT),(private,ASSESSOR)):
            infos=archive.infolist()
            ensure(len(infos)==len(allowed) and {i.filename for i in infos}==allowed,"unexpected or duplicate audience entries")
            ensure(all(not i.is_dir() and i.file_size<=2_000_000 and (i.external_attr>>16)&0o170000 in (0,0o100000) for i in infos),"unsafe archive member")
            ensure(sum(i.file_size for i in infos)<=8_000_000,"archive size budget exceeded")
            ensure(archive.testzip() is None,"invalid ZIP checksum")
        ids={}
        for letter in ("A","B"):
            case=read(public,f"case-{letter}.json")
            reference=read(private,f"reference-{letter}.json")
            identity=case.get("case_id")
            ensure(identity==fingerprint({k:v for k,v in case.items() if k!="case_id"}),"case fingerprint mismatch")
            ensure(reference.get("case_id")==identity,"reference identity mismatch")
            for key in ("dataset_id","plan_id","workload","pilot_fixtures"):
                ensure(reference.get(key)==case.get(key),"reference differs: "+key)
            scenarios=case["scenarios"]
            ensure(len(scenarios)==16 and len({(r["scenario"],r["strategy"]) for r in scenarios})==16,"incomplete scenario matrix")
            base=[r for r in scenarios if r["scenario"]=="base"]
            selected=[r for r in scenarios if r["strategy"]==case["strategy"]]
            ensure(len(base)==len(selected)==4,"missing base or selected alternatives")
            ensure(reference["base_rows"]==base and reference["selected_rows"]==selected,"reference scenarios differ")
            ensure(reference["checks_unmet"]==sum(r["checks_total"]-r["checks_met"] for r in selected),"reference gate count differs")
            stream=io.StringIO(newline="")
            writer=csv.DictWriter(stream,fieldnames=list(scenarios[0]));writer.writeheader();writer.writerows(scenarios)
            ensure(public.read(f"scenario-{letter}.csv")==stream.getvalue().encode("utf-8"),"CSV differs from common case evidence")
            ids[letter]=identity
        ensure(ids["A"]!=ids["B"],"case identities must differ")
        config=read(private,"protocol-configuration.json")
        ensure(config=={"participants":[],"case_ids":ids,"time_budget_seconds":None,"orientation":"","assistance":""},"prospective configuration must remain unfilled")
        ensure(read(private,"observations.json")==[] and read(private,"attempts.json")==[],"candidate must contain no observations")
    return {"case_ids":ids,"status":"handoff_verified","observations":0,
            "limitations":["Archive separation is not access control.","Empirical case equivalence and human evaluation are not established."]}

def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("folder",type=Path)
    p.add_argument("--verify",action="store_true")
    a=p.parse_args()
    if not a.verify:build(a.folder)
    print(json.dumps(verify_handoff(a.folder),indent=2))
if __name__=="__main__":main()
