# Evaluation candidate 0.4.0rc3

This is an unmerged development candidate for local synthetic evaluation. No Git tag, GitHub release or PyPI publication is created. A successful build is not release approval.

The package workflow collects the wheel, independently constructed source acceptance, executive HTML and JSON, CEO/CTO handoff notes and an SHA-256 inventory bound to the workflow commit. The manifest is self-declared, not signed. Confirm the original GitHub artifact digest and workflow commit using a trusted channel before using the files.

Before installation, from the extracted evaluation directory, use Python's standard library to verify the listed files:

```python
import hashlib, json
from pathlib import Path
m = json.loads(Path("evaluation-manifest.json").read_text())
for name, entry in m["files"].items():
    assert Path(name).name == name
    raw = Path(name).read_bytes()
    assert len(raw) == entry["bytes"]
    assert hashlib.sha256(raw).hexdigest() == entry["sha256"]
print("Listed files match the manifest; authenticity is not established.")
```

Create a clean local environment:

```sh
python -m venv .venv
# Linux/macOS (replace .venv/bin/python with .venv\\Scripts\\python.exe on Windows)
.venv/bin/python -m pip install --no-deps insurflow-0.4.0rc3-py3-none-any.whl
.venv/bin/python -m insurflow.release_evaluation . --verify
.venv/bin/python -m insurflow.demo --story --output reproduced-story.json --html reproduced-story.html
.venv/bin/python -m insurflow.workspace --demo --audit-db :memory:
```

Activate the virtual environment or use its Python executable for every command after creation. Open the printed loopback address. For secure mode consult the existing setup documentation. Do not expose the server to a network or import real records.

The CEO and CTO briefs are discussion guides, not endorsements. To evaluate the candidate use the prospective commercial-validation.md protocol in the repository. An independent reviewer must assess usability, decision correctness and reproducibility before any release decision.

## Complete evaluation handoff (manifest V2)

The complete candidate inventory additionally covers the commercial protocol, V2 accounting instructions, design, register, calculation-isolation and evaluation-readiness notes and two separately generated ZIP archives. Give only participant-kit.zip to participants. Keep assessor-kit.zip, the original complete candidate bundle and actual study records restricted to the assessor. The participant archive contains common case evidence and a neutral decision-note template. The assessor archive contains references, an unfilled prospective configuration bound to both case IDs, and empty observations/attempts. No study has been conducted. The archives are separate files, not an authentication boundary. The verifier continues to support existing V1 manifests; V2 requires every additional listed file.

After verifying the complete outer inventory, run `python -m insurflow.evaluation_handoff . --verify` to verify the audience archive contracts, matching case/reference identities, CSV equality and empty study configuration. This does not establish publisher authenticity or case equivalence. The readiness checkpoint triggers all specialist acceptance workflows when updated.

## Controlled reproducible wheel build

The Linux candidate workflow pins the build frontend, setuptools and wheel, sets SOURCE_DATE_EPOCH to the checked-out commit timestamp and PYTHONHASHSEED=0, and compares a repeated clean build against the first wheel. It also compares the actual Python 3.10 and 3.12 wheel bytes in a separate downstream job. Different bytes fail the gate even when unpacked members match. Windows uses the same pinned tooling and source timestamp, but no cross-OS byte equality is claimed. This controls the tested builder configuration, not every transitive build dependency or external environment; no universal reproducibility or signature is claimed. Final results must be read from the exact candidate workflow.

## Assessor setup replay

Before recruiting or timing participants, run `python -m insurflow.evaluation_preflight .` using the candidate virtual environment. It verifies the complete inventory and audience contract, regenerates both fixed case packs and references and fails on any difference. The output lists each case's expected dataset and planning evidence identity and a fresh local demo command. Use the candidate interpreter in that command. Verify each plan with the self-contained scratch-preview command documented in evaluation-protocol-v2.md, then check only dataset identity and empty history on a fresh timed workspace before starting each assigned period. Confirm the plan produced during the task; do not warm the timed workspace. Setup is excluded from active task time. A setup mismatch must stop the session rather than silently changing assumptions or assigning another case. Keep the assessor materials and output private. This replay is not empirical case equivalence, independent calibration, participant evidence or a commercial result.
