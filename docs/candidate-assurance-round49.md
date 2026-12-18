# Candidate assurance record — Round 49 baseline

Status: independently inspected technical artifacts; local synthetic evaluation candidate, not production-approved. This record describes the immutable push commit `94d2b1e3aee8c8eee78a9faa2f8cc9f149815d46`, not later development commits. The quality threshold remains 19/20. No merge, publication, participant recruitment, commercial result or employer-system access is implied.

## Acceptance identity

- Version: 0.4.0rc3.
- All 11 push workflows and three pull-request workflows passed for the recorded head.
- 407 regression methods passed on each of Python 3.10 and 3.12. Seven Chromium tests passed.
- All four controlled Linux wheel builds matched SHA-256 `ccdc4aae60dff6e4ecf672adc41af176a54f1996f2cfd7235884df19e3ed4eb9`.
- Both installed case-preflight CI jobs succeeded with zero participant observations.
- The eight downloaded push artifact ZIP digests below were independently compared with GitHub Actions metadata. The candidate manifest contains the recorded commit and all 16 listed file lengths/digests match. The independent local offline installation/preflight attempt timed out; no independent execution pass is asserted for this exact wheel.

| Artifact | Actions run | Artifact ID | SHA-256 |
| --- | --- | --- | --- |
| Complete candidate, Python 3.12 | 48358804571 | 16312331956 | 6e7a180246150fca37012d9b59e86b623942fb17c23ccb23cdd20c150e30e2c1 |
| Accessibility and exported report screenshots | 48358804706 | 16309349424 | 9a4b868eeee76c5ec361b8773d656e9d28b9a9af7ff5f657f288dafb702f38c1 |
| Browser screenshots | 48358804640 | 16310859283 | 884ad12f22222ce70f9b4e1f20ae66441fd0f16a3ea89945715c771905bebd4f |
| Authenticated workload | 48358804721 | 16311173188 | bf41d2f460e2c0d468e7a797a5a1e4ecaa26210db754b534c6961f0ff5cf1b2e |
| Local performance | 48358804778 | 16312380112 | c2f9d9b7a5fdd3e6984be73f9a0d04bc942843e48daeea5b2c67166bac7fd9b7 |
| Routing sensitivity | 48358804746 | 16312346145 | d3fd7c19f34a11251bdb126d5577b459757eaecd7f5cbf482a802e8c1ce3c8ed |
| Diverse workload/recovery | 48358804566 | 16309249474 | da3d3b00d33b2176e28a736df90ba0bed8ac52e953b404017ec6c9390d7c88ed |
| Cross-platform comparison | 48358804602 | 16310049371 | 58f86ea6a4f417f4fb0ac3f0afbfa73eb983e0dc06fbd30fbb659fcce994bcff |

The digests identify the retrieved archives, not a cryptographically authenticated publisher. Actions artifacts have retention limits; retain the original archives in an approved assessor-controlled location before relying on them for a study.

## Observed engineering results and boundaries

| Check | Observed result | Boundary |
| --- | --- | --- |
| Accessibility | 45 exact states, zero detected violations; five mobile exports returned incomplete contrast checks | Not WCAG conformance; clipped/short cell text still requires separate checking |
| Report appearance | Five report variants at desktop and mobile widths visually inspected from actual screenshots | Small-screen table affordances and currency wrapping need improvement |
| Cross-platform | Six of seven reports byte-identical for each Python version across Linux/Windows | Legacy libm output differs at five paths per comparison, including floating-point values and derived IDs; current portable profile matches |
| Local read workload, 1,000 customers | 24 requests, four workers; median 5.48 ms, P95 8.86 ms | Local synthetic request benchmark, not production latency |
| Local read workload, 10,000 customers | 24 requests, four workers; median 10.63 ms, P95 61.59 ms; startup 5.0871 s | Same constraints; startup and request latency are separate |
| Repeated authenticated mixed workload | 16 requests, four workers; measured wall time 12.391 s uncached versus 0.361 s warm cached; exact evidence identity | Repeated identical plans; warm setup and cold burst measured separately, no commercial saving or SLA |
| Diverse workload | Six waves, 24 distinct plans; 12 initial rejections, all 12 retries recovered; 12 sealed entries verified; median planning latency 2305.46 ms | Controlled local saturation/recovery, no sustained multi-tenant guarantee |
| Routing sensitivity | Six distribution/routing alternatives | Hypothetical dispatch assumptions, no operational calibration |

## Freeze recommendation and entry gates

Retain this verified commit as a reference candidate, rather than rewriting its historical evidence when a later commit passes. Select the evaluation build only after its exact-head acceptance and actual exported-report inspection. The Round 50 mobile report remediation is not yet accepted.

Before a comparative exercise, the assessor must record the exact chosen artifact and wheel SHA-256, verify the complete inventory and audience contract, execute the installed preflight, confirm each live case's dataset and plan evidence identities, and agree the baseline, consent, eligibility, prospective sample size, timing and equal assistance. Use the existing four-sequence counterbalanced allocation and retain all attempts, including stopped and missing periods. Case A and B are structurally equivalent but empirical equivalence remains unverified. Do not change model assumptions or code mid-study; any necessary change must be versioned and the evaluation implications documented.

The remaining gates are actual human task evaluation and independent grading, independent security assessment, assistive-technology review, and any necessary authorised operational calibration. No favourable commercial result may be inferred from build success, synthetic fixtures, cache speed or replay. No production, insurer data, commercial licensing, merger or release approval is included. The validated technical baseline is distinct from the unachieved 19/20 quality target.
