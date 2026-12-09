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

## Round 46 verified baseline

Exact push commit 4ffd5c4476d5444db8e1b7fd75c0906f1117aa30: 398 regression methods on Python 3.10 and 3.12, seven Chromium acceptance tests, both installed-wheel lifecycle checks, both Windows jobs and seven reported push/PR workflows succeeded. The specialist workflows use path filters, so their absence on this packaging-only commit is not a failure or a fresh pass. Updating this readiness checkpoint now also triggers all six specialist workflows, permitting a full candidate-head run without an unrelated code change.

Downloaded push artifacts 16305940773 (Python 3.12, SHA-256 e1424eec095cfa89fda7c721930c58dbd6a121fa57daa057bf702c4fa851b6aa), 16306056984 (Python 3.10, SHA-256 11de0fd4d8e18108ec589690381f10e3431b95ef632e2db2e1639c00bf9f4e9a), and screenshot archive 16306585562 (SHA-256 c8b872f7480d316c3f2c89130969830a084f4e99448b11e2f2c067a5af2e926b). All archive digests and all 16 manifest-listed files per package matched. Both manifests bound the exact push commit. All 81 unpacked wheel entries matched, but wheel binary archives differed. Executive JSON/HTML and both audience archives matched byte-for-byte between builds. A fresh offline installed wheel verified the manifest and reproduced the story HTML exactly. The two case identities matched their assessor references and unfilled configuration; attempts and observations were empty. A test-only four-code allocation and no-attempt accounting exercised missing periods without creating study observations. This was a technical check, not a human evaluation.

Reviewed actual desktop captures of all ten workspaces plus mobile overview, planning, login, viewer and register and the guided stages and standalone story. Desktop priority placement and consistent story branding improved. Small screens still have dense introductory content and advanced assumptions remain lengthy. The new handoff verifier checks internal case, CSV and reference consistency independently of the outer file inventory, rejects unsafe or duplicate ZIP entries, and requires an empty study configuration. Its implementation and newly triggered specialist workflows still require final-head acceptance.

Round 47 engineering checkpoint: the complete Round 46 commit cad9355dfd9b8feba63f2141eda91072c3ae8640 passed all ten push and three pull-request workflows. Subsequent hardening adds Linux child quotas and restricted environment, pinned and repeated wheel builds with exact cross-Python byte comparison, and a dedicated accessibility rules-engine report. A local attempt to independently run the installed baseline browser scan was blocked by container browser policy; it was not counted as a pass. The new checks require exact-head acceptance and review of all findings. External evaluation remains unperformed.
