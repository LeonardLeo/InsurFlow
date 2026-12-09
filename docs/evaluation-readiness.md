# Evaluation readiness gate

Status: development candidate, not released. No independent participant observations, real-insurer data, commercial impact or production authorisation.

The exact Round 44 baseline 25c4ebe1549dc5a28da1486c2604c0d5d583652a passed 396 regression tests on Python 3.10 and 3.12 and seven Chromium acceptance tests. Its screenshot artifact 16305050188 had SHA-256 98b4307c76042422ee7ec69fc6eb5ce5a183c85aaa60eb8a13535f9d2ffc781f. Desktop and mobile screen captures were visually reviewed; priority actions were too far below the fold, the mobile source boundary was not prominent, and the standalone story used older styling. Corrective design changes must pass final acceptance and visual inspection. These historical results do not certify the current commit.

## Gates before evaluation handoff

- Exact candidate commit, full regression, installed Linux and Windows packages, cross-platform identity, all browser tasks and calculation failure/recovery.
- Inspect actual desktop and mobile screenshots, including the complete guided and review lifecycle. Retain original artifact digest.
- Verify the complete evaluation manifest and original Actions artifact identity. Separate participant and assessor archives; no actual participants or observations in the generated kit.
- Confirm baseline task and sponsor, pre-register cohort and assignment, agree equivalent orientation and assistance, measure both workflows with real volunteer attempts using synthetic data only.
- Keep the proposed 20% paired median improvement descriptive and conditional on zero critical errors, comparable completeness and no greater reviewer rework. Inspect all attempts, missing periods and blinding failures.

No release decision until the relevant engineering and evaluation gates are met. Real data, network deployment, commercial licensing or insurer integration require separate approval and review. The quality target is 19/20; automated passing results alone do not establish that score.

## Independent installed baseline check

Round 45 downloaded the Round 44 **push** evaluation artifact 16304230741 from run 48340667396. Its ZIP SHA-256 matched bb70f3badf8a311180cf03cb2941e7261d60c9e55ea87b186c6b9c5f0a6bfe34. Installed offline in a fresh local virtual environment outside the source checkout. Manifest V1 verified with exact commit 25c4ebe1549dc5a28da1486c2604c0d5d583652a. Nested story identities checked and rendered HTML exactly matched the shipped HTML. An independent HTTP exercise verified all ten viewer reports, anonymous denial, analyst-only recording, isolated calculation identity against the shipped plan, separate reviewer assessment, adverse fictional pilot invalidation of that review, stale review rejection and keyed audit verification. All records were in memory and discarded. This test is now reproduced by tests/installed_decision_smoke.py in the installed-wheel workflow. The exercise is not an external penetration test or human commercial evaluation.

Pull-request artifacts may embed a GitHub-generated merge SHA in the manifest rather than the branch head; use the push-built artifact when binding an evaluation handoff to an exact development commit. Do not confuse PR artifact head metadata with the manifest build SHA.
