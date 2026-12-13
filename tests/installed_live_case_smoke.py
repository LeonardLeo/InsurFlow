"""Exercise live case checks against the installed candidate, never a real study."""
import json
from pathlib import Path
import subprocess
import sys
from threading import Thread
from zipfile import ZipFile

from insurflow.workspace import make_server

folder = Path(sys.argv[1]).resolve()
manifest = json.loads((folder / "evaluation-manifest.json").read_text(encoding="utf-8"))
wheel = "insurflow-" + manifest["version"] + "-py3-none-any.whl"
flags = ["--expected-commit", manifest["commit"],
         "--expected-wheel-sha256", manifest["files"][wheel]["sha256"]]
command = [sys.executable, "-I", "-m", "insurflow.evaluation_live_check", str(folder)]
with ZipFile(folder / "participant-kit.zip") as archive:
    cases = {name: json.loads(archive.read(f"case-{name}.json")) for name in ("A", "B")}

for name, case in cases.items():
    with make_server(customers=case["customers"], seed=case["seed"], port=0) as server:
        worker = Thread(target=server.serve_forever, daemon=True)
        worker.start()
        try:
            args = ["--port", str(server.server_port)] + flags
            cold = json.loads(subprocess.check_output(command + [name] + args, text=True))
            assert cold["status"] == "dataset_matched" and cold["plan_evidence_id"] is None
            wrong = "A" if name == "B" else "B"
            rejection = subprocess.run(command + [wrong] + args, capture_output=True, text=True)
            assert rejection.returncode != 0 and "dataset identity differs" in rejection.stderr
            conflict = subprocess.run(command + [name] + args + ["--scratch-preview"],
                                      capture_output=True, text=True)
            assert conflict.returncode == 2
            preview = json.loads(subprocess.check_output(
                command + [name] + flags + ["--scratch-preview"], text=True))
            assert preview["scratch_workspace_closed"] is True
            assert preview["status"] == "plan_matched"
            assert preview["dataset_id"] == case["dataset_id"]
            assert preview["plan_evidence_id"] == case["plan_id"]
            assert preview["participant_observations"] == 0
            # The still-running timed server is independent of the preview server.
            after = json.loads(subprocess.check_output(command + [name] + args, text=True))
            assert after == cold
        finally:
            server.shutdown()
            worker.join()
    print(f"Installed live case {name}: dataset, preview identity and wrong-case rejection passed.")

print("Both disposable scratch workspaces closed; no participant observations.")
