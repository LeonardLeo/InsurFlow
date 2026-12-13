# Prospective evaluation accounting (V2)

The original decision-assembly kit and its V1 analyser remain available. V2 adds a frozen planned cohort and period-level accounting; it does not conduct a study or authenticate an evaluator.

1. Generate the existing evaluation kit. Use the case_id values in participant/case-A.json and participant/case-B.json.
2. Before collecting any observations, create a private configuration JSON with keys participants (ordered list of coded IDs), case_ids (A/B mapped to case fingerprints), time_budget_seconds, orientation and assistance (written rules). Do not include names or real insurance data.
3. Run `python -m insurflow.evaluation_protocol freeze configuration.json protocol.json`. Retain the protocol and its digest independently before the exercise. The digest detects accidental changes but is not a trusted timestamp or signature.
4. Record actual attempts in a JSON array. Every attempt has participant, period (1 or 2), actual tool, actual case, case_id, status (complete or stopped), reason (required for stopped), observation (the V1 result record for a completed attempt; null for stopped), critical (same flags as the observation for completed attempts, or observed flags/null for stopped), reviewer_seconds and blinded (boolean or null if unknown; required for complete). Record actual order, not intended order. Missing periods have no attempt; do not invent them.
5. Run `python -m insurflow.evaluation_protocol account protocol.json attempts.json accounting.json`. Outputs are written exclusively to new paths.

The period ledger retains every prospectively allocated period, including entirely missing participants, stops, wrong case fingerprints, deviations from assignment, budget overruns, and all reported critical flags. The paired summary is explicitly restricted to complete allocation-consistent pairs within the agreed active time budget. All-attempt counters retain critical flags and distinguish unknown assessment from zero flags. Reviewer time and blinding status are reported by tool; four sequence summaries show planned and eligible counts and descriptive median time reduction. Neither a favourable median nor absence of known critical flags is a commercial pass. Review attrition, case equivalence, blinding failures, uncertainty, and whether the baseline reflects actual approved tooling. No participants have been observed as part of this implementation.

Keep configuration, protocol and observations out of the public repository. This software has no independent evaluator identity verification or signed timestamping.


## Candidate-bound freeze receipt

Before using the V2 protocol for an actual evaluation, select an accepted push-built candidate and retain its original archive, full commit and wheel SHA-256 from an independently verified record. Work in a fresh offline environment. Run the installed assessor preflight with both `--expected-commit` and `--expected-wheel-sha256`; save the JSON output privately. Do not rely on the shared version number. The candidate wheel and assessor files must not be distributed to participants as part of the participant pack.

Create a private UTF-8 baseline specification (up to 64 KiB) agreed with the assessor and relevant sponsor before timing. Describe the approved tools and versions, exact workflow, common evidence, orientation, assistance, reviewer rubric, stopping rules and any required authorisations. A nonblank file is not evidence that a baseline has actually been approved. Retain the original document and prospective protocol separately from the editable observation ledger. For the selected candidate, use its installed interpreter:

```sh
python -m insurflow.evaluation_freeze freeze candidate preflight.json protocol.json baseline.txt freeze.json --expected-commit FULL_COMMIT --expected-wheel-sha256 WHEEL_SHA256
python -m insurflow.evaluation_freeze account candidate preflight.json protocol.json baseline.txt bound-accounting.json --receipt freeze.json --attempts attempts.json --expected-commit FULL_COMMIT --expected-wheel-sha256 WHEEL_SHA256
```

Replace the placeholders with the independently checked identities. The freeze command binds the complete manifest, wheel, candidate-bound preflight, two case and launch identities, prospective allocation and baseline file digest. Retain the receipt and digest independently before collecting observations. The account command verifies the same original inputs before invoking the V2 period ledger and labels its result with the freeze ID. If anything changes, stop and document the deviation; never regenerate a receipt to conceal a mid-study change. Output files are exclusive-create, not overwritten.

The receipt is not a signature or trusted timestamp; it cannot authenticate a reviewer, validate an actual baseline's quality, establish case equivalence, or prove the study was prospective. The assessor must separately retain evidence of independent collection, actual live workspace identities, approval, eligibility, consent and grading. The original V2 commands remain available for historical inputs; use the bound procedure for a new evaluation. Installed CI exercises only four test codes, zero observations and temporary files, then rejects a changed test baseline. No human study has taken place.


## Live workspace identity and cache isolation

Verify both packaged cases on disposable scratch workspaces before timing anyone. Use the candidate interpreter; the command creates its own local server on an OS-assigned port with in-memory history and calculation caching disabled. Do not launch or supply an existing workspace for this step. Run:

```sh
python -m insurflow.evaluation_live_check candidate A --expected-commit FULL_COMMIT --expected-wheel-sha256 WHEEL_SHA256 --scratch-preview
```

Repeat the command with B; the seed and customer count are taken from the verified case. The command checks the verified package and case archive, demo mode, dataset identity and empty history, then submits a preview using the fixed portable numerical profile. The returned plan is checked for internal integrity and exact evidence identity, and history must remain empty. The preview is not a recorded decision. The command owns the scratch server lifecycle and closes it even on failure; it reports successful closure. The CLI rejects a combination of --port and --scratch-preview.

For each timed InsurFlow period, start a fresh demo with the assigned case seed and in-memory history. Run the command for the assigned case with `--port 8090` (or the actual timed workspace port) **instead of** `--scratch-preview`. This makes only GET requests for session and history; it does not calculate the plan. Retain the dataset-only result privately before timing. Confirm the plan evidence identity produced during the task rather than precomputing it on the timed server. Record all setup deviations and stop on a mismatch. Any alternative cache/warm-up policy must be declared prospectively and applied consistently.

These checks validate returned local responses and installed client files, not the identity or integrity of the serving process. The assessor must control the launch, ensure the intended interpreter and wheel are used, and keep both conditions' setup comparable. No real participants or observations are produced by these commands.
