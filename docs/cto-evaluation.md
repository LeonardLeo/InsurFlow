# CTO evaluation brief

## Architecture

- **Source boundary:** independently generated eight-table synthetic book, portable JSON envelope, pinned snapshot manifests and a local revision registry. Servicing events are still generated locally; this is not a live insurer connector.
- **Model boundary:** deterministic connected servicing and skill-based workforce scenarios, paired adverse scenarios, bounded roster search, holdout seed stream and alternative routing/duration sensitivity. Existing plan calculations are replayed before sensitivity. Models are uncalibrated.
- **Evidence boundary:** content fingerprints, transaction-based duplicate prevention, dataset-scoped history, local analyst/reviewer/viewer roles and keyed audit seals. Guided reviewer V2 binds the exact evidence bundle, including recorded sensitivity. V1 reviews are preserved but require reassessment.
- **Execution boundary:** loopback-only Python HTTP service and SQLite, explicit demo or authenticated mode, bounded local calculation cache. No production transport, network ingress, tenant isolation or distributed execution.
- **Delivery boundary:** dependency-free Python runtime package, installed-wheel and browser acceptance on CI, checksummed candidate evaluation bundle. No public package publication or production deployment.

## Reproduce

Install the provided wheel in a clean Python 3.10 or 3.12 virtual environment without dependencies. Verify the bundle manifest before installation using the documented standard-library check in release-evaluation.md. Run the standalone executive story, verify a portable fictional source and start the local demo. For authenticated review, follow the local credential setup and account lifecycle documentation. Never use real data.

## Questions to challenge

1. Do proposed source fields and timestamps reconcile with the insurer's authorised event definitions and permitted linkage?
2. Is the chosen model a faithful baseline? What calibration and holdout evidence would be required?
3. How does the decision workflow compare with existing Guidewire, process intelligence, BI and workforce tools?
4. Can the organisation establish secure network boundaries, managed identities, data protection, key rotation, external audit anchors and retention controls?
5. Does sustained diverse concurrency meet an agreed service objective? The existing repeated-request benchmark is not a production capacity test.

## Go/no-go

Proceed only to a prospective synthetic evaluation if the problem and ownership are agreed. Further integration requires an approved minimal data contract and independent security, privacy, model and operational review. No customer records or production endpoints are required to evaluate this candidate. Local hashes are not signatures, account separation is not external independence, and passing automated tests is not commercial validation.

## Additional candidate boundaries

The management decision register reads a bounded, dataset-scoped evidence snapshot and does not rerun models. Its summaries are projections, not additional authority. Experimental child-process calculation isolation terminates a timed-out direct child; it is not a sandbox, hard memory/CPU quota, or production execution service. The complete evaluation manifest V2 includes separate audience archives and supporting methods. The verifier checks integrity, not publisher authenticity or evaluator independence.
