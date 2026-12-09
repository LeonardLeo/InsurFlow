# Prospective evaluation accounting (V2)

The original decision-assembly kit and its V1 analyser remain available. V2 adds a frozen planned cohort and period-level accounting; it does not conduct a study or authenticate an evaluator.

1. Generate the existing evaluation kit. Use the case_id values in participant/case-A.json and participant/case-B.json.
2. Before collecting any observations, create a private configuration JSON with keys participants (ordered list of coded IDs), case_ids (A/B mapped to case fingerprints), time_budget_seconds, orientation and assistance (written rules). Do not include names or real insurance data.
3. Run `python -m insurflow.evaluation_protocol freeze configuration.json protocol.json`. Retain the protocol and its digest independently before the exercise. The digest detects accidental changes but is not a trusted timestamp or signature.
4. Record actual attempts in a JSON array. Every attempt has participant, period (1 or 2), actual tool, actual case, case_id, status (complete or stopped), reason (required for stopped), observation (the V1 result record for a completed attempt; null for stopped), critical (same flags as the observation for completed attempts, or observed flags/null for stopped), reviewer_seconds and blinded (boolean or null if unknown; required for complete). Record actual order, not intended order. Missing periods have no attempt; do not invent them.
5. Run `python -m insurflow.evaluation_protocol account protocol.json attempts.json accounting.json`. Outputs are written exclusively to new paths.

The period ledger retains every prospectively allocated period, including entirely missing participants, stops, wrong case fingerprints, deviations from assignment, budget overruns, and all reported critical flags. The paired summary is explicitly restricted to complete allocation-consistent pairs within the agreed active time budget. All-attempt counters retain critical flags and distinguish unknown assessment from zero flags. Reviewer time and blinding status are reported by tool; four sequence summaries show planned and eligible counts and descriptive median time reduction. Neither a favourable median nor absence of known critical flags is a commercial pass. Review attrition, case equivalence, blinding failures, uncertainty, and whether the baseline reflects actual approved tooling. No participants have been observed as part of this implementation.

Keep configuration, protocol and observations out of the public repository. This software has no independent evaluator identity verification or signed timestamping.
