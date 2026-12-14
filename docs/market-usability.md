# Prospective large-market workspace usability review

Status: task pack only; no participant observations, external assessment or approval. This is separate from the frozen Case A/B comparison. Do not change or reuse those evaluation records. Obtain explicit approval and consent before recruiting or observing volunteers; use only fictional data and coded records. Do not use employer staff, systems, branding, or records without written authorisation.

## Setup and selection

An independent facilitator selects a fully accepted exact wheel, records the original artifact digest, commit and wheel digest, verifies the candidate and installs it offline in a fresh environment. Start `python -m insurflow.workspace --demo --population-profile uk-market-2024-v1 --customers 75000 --seed 42 --audit-db :memory:`. Record setup and startup time separately. Keep the assessor reference JSON outside the participant's workspace. Generate reference outputs from the exact selected source independently; do not supply answers during tasks. Pre-agree task order, time budget, assistance, eligibility, accessibility preferences, grading and consent. Do not score automated tests as human observations.

## Neutral participant tasks

1. Find the actual number of distinct customer records, original policies and policyholders. Explain why they differ.
2. In payment and claims history, locate the home-only monthly net closing balance and explain why a credit is not a refund and an uncollected balance is not necessarily arrears.
3. Find the alternative claims-risk scenario, identify its base and stressed reported-case reserve, compare product paid-severity means with the historical anchors, and explain why this scenario must not be added to V2 ledger payouts.
4. Compare the paired servicing base and stress scenarios for overall, support and other customers. Identify the denominator of the digital fallback rate and state what the model does not establish.
5. Return to the guided investigation, run the original scenario and describe what evidence would still be required before an operational decision. Do not record any real-world outcome or use personal information.

## Assessor-only scoring instructions

Obtain original reference responses from the exact build, independently verify all financial balances and denominators, and record the reference commit/seed/schema IDs. Record task start/end, cold versus cached task state, completion (complete/partial/stopped/not attempted), correct numerical and conceptual answers, assistance, critical errors, recovery/rework, accessibility friction, and reviewer time. Capture observed problems without recording unnecessary personal data. Give each task one point for correct navigation, one for correct numerical interpretation and one for boundaries; missing or assisted answers must remain visible. Report both full and unassisted results. Treat conflation of projected and original receipts, invented paid claims or reserves with actual outcomes, unsupported regulatory/solvency claims, or recommendations to deploy based solely on the synthetic data as critical errors. The proposed exercise is descriptive, not a statistical sample or commercial benefit claim. A separate comparison against an approved baseline and independent assistive-technology/security review remain required.

Use representative desktop and mobile widths, keyboard-only navigation and the participant's preferred assistive technology. Record unmet tasks and negative findings, not just successful paths. Stop on material safety or confidentiality issues. Keep the unfilled task pack separate from actual consent and observation records. No software release follows from generating this document.
