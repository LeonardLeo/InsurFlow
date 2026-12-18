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

## Round 48 verified baseline

Exact Round 47 commit 1d814d4b89d01e5a40f521de26c71264affd19d8 passed all 14 reported workflows, 401 regression methods on each Python version and seven Chromium tests. Both repeated Linux wheel builds and the cross-Python comparison produced SHA-256 fe125467a81a94815565a956b05648c4bada3dcb5fe5f0abf13ce6ed3cd54706. Downloaded candidate 16305443905 matched its published archive digest c40486a03cb4f77d855283d0fedbaad0fb13ecffa47fa36091445956cb51dd29, exact commit and all 16 manifest entries. An independent fresh offline install verified the internal handoff and reproduced Linux memory/file enforcement in a child and exact restricted-worker report parity. Downloaded accessibility report 16308795392 matched digest 3454bff71f122e64e43b0c720ebc9d9f17dd132dc0ef9df10e35c47ee4a00aad. It reports 35 states, 31 with the same two desktop violations (contrast and nested landmark) and four mobile states without detected violations. Initial semantic gate passed, not a full clean accessibility audit. Round 48 corrections and stricter all-violation gate require new acceptance.

Round 48 local request-boundary inspection of the installed Round 47 package reproduced acceptance of absolute-form targets, duplicate Content-Type plus mismatched loopback origin on a demo write, a malformed absolute URL causing handler termination without a response, and numeric exponent overflow becoming infinity. Corrective implementation restricts targets to origin form, returns structured 400 on malformed targets, requires a single UTF-8 JSON media type, matches supplied Origin to the actual validated Host (secure mode still requires Origin), and rejects overflowed JSON floats. New unit and raw-socket HTTP tests cover rejection and normal recovery. This is not an external security audit.

## Round 49 checkpoint

Final Round 48 commit d32625e21d4386ab3b5c9b30a193301ad707d684 passed all six reported push/PR workflows, 403 regression tests on each supported Python and seven browser tests. All four controlled Linux builds matched wheel SHA-256 8dfac26a30fdf7c55b7c98dfda1c5b9344094d6f031bac2908699e6e9e98b20d. The earlier accessibility correction d971d1c8f666acad708a367d72aae9d6752d366b passed all 35 strict audit states with no detected violations. The new checkpoint adds exported-report accessibility and decision-bundle integrity checks. No external evaluation has been performed.

Round 49 independently downloaded exact Round 48 push artifact 16310661615, verified archive SHA-256 1a61e650235b4b16c6320f6158aa89e9a258f8b824a356a9d6c2a66c2cd41b00 and all 16 manifest files, installed offline in a fresh environment and verified both manifests/contracts. The two participant cases were replayed from generated source records with the shipped assumptions, exact plan and dataset identities, workload and gate values. Case A met 8 of 56 checks, B 20 of 56. The new assessor setup command repeats complete case and reference generation on the installed wheel before an actual study, without writing observations or choosing participants. This is technical reproducibility, not independent evaluation.

## Round 50 verified baseline

Exact Round 49 commit 94d2b1e3aee8c8eee78a9faa2f8cc9f149815d46 passed 14 workflows, 407 tests on each supported Python and seven Chromium tests. Four controlled Linux builds matched wheel SHA-256 ccdc4aae60dff6e4ecf672adc41af176a54f1996f2cfd7235884df19e3ed4eb9. Both installed preflight jobs replayed the case packs with zero observations. Downloaded candidate 16312331956 (SHA-256 6e7a180246150fca37012d9b59e86b623942fb17c23ccb23cdd20c150e30e2c1), report audit 16309349424 (9a4b868eeee76c5ec361b8773d656e9d28b9a9af7ff5f657f288dafb702f38c1), browser archive 16310859283 (884ad12f22222ce70f9b4e1f20ae66441fd0f16a3ea89945715c771905bebd4f) and five specialist artifacts all matched published digests. Audit V3 recorded 45 exact states, no violations, five mobile incomplete contrast findings. Reviewed report screenshot contact sheets of all five variants at both widths. An independent local installation/preflight attempt timed out; do not count it as an independent preflight pass. The Round 50 changes address visible mobile table affordances and independently test explicit cell contrast and keyboard scrolling. Final-head acceptance remains required.

The [Round 49 candidate assurance record](candidate-assurance-round49.md) preserves exact artifact identities, measured specialist results, limitations and prospective evaluation freeze gates without attributing them to later commits.


## Round 51 continuation and exact-head evidence

Recovered development head `2ed35ca1b5fae5ff3e0ee73558e9c5e1c675bb09` (Round 50) passed all 13 reported workflows (ten push and three PR), with 407 regression methods on each of Python 3.10 and 3.12, seven Chromium tests and four identical controlled Linux wheel builds (SHA-256 `9549a7002eea4e0c7762e9d76c86d2e427cb45102644bb15f13a0c31ac00af6c`). Both installed assessor preflight jobs logged setup_replayed with the same case, dataset and plan identities and zero observations. Native Windows package acceptance was not triggered on this documentation-only head; do not confuse the passing cross-platform report comparison with native Windows package acceptance.

Independently downloaded and compared SHA-256 of the following exact push archives:

| Run | Artifact | Archive SHA-256 |
| --- | --- | --- |
| 48364047943 | 16314631864, candidate 3.12 | 9dabdc8efbbf7faa98024aaf62964f9e100cd867e9b97676e3b2174280114b8c |
| 48364048046 | 16314652936, accessibility and exports | 85a4be16104d868d52a6c23a52b14cf33184e1a602ebaff1842fc0e0efa8159d |
| 48364048477 | 16314528887, workspace screenshots | 44e4be23186802905fd0990316281b069738be6b9fd41c30ecb4d8e88157126f |

All 16 manifest-listed files match their digests and lengths, and the manifest binds the exact recovered commit. Fresh offline wheel installation outside the checkout verified both the inventory and audience archive contract. Full local setup replay timed out; it is not a local replay pass. The accessibility archive reports 45 unique expected states, zero detected violations and zero incomplete checks, with explicit cell contrast minimum 6.50095 across all ten export/viewport combinations. This is selected automated coverage, not assistive-technology or WCAG conformance.

Actual report and selected workspace screenshot review found that the mobile export screenshots could retain horizontal scrolling from the keyboard test, obscuring leading table labels. Independent local Chromium renders of the five archived HTML reports at 320px confirmed zero initial horizontal offset, no document overflow, and 21 successful native keyboard-scroll checks (5+5+4+3+4); fresh screenshots show the initial reading state. The capture script now saves before keyboard interaction, asserts initial offsets and records the number of regions scrolled. It is an acceptance-evidence correction, not a new product feature. CI must validate the revised script. The native Windows workflow now also triggers on this readiness checkpoint; the installed Linux package workflow now retains assessor preflight JSON separately from the manifest-bound candidate. No change to study data, assumptions or the evaluation protocol.

The recovered head remains a reference baseline, not an approved study freeze. This checkpoint deliberately triggers the full workflow set; check actual final-head logs, archives and fresh screenshots before accepting it. Human evaluation, independent security and assistive-technology review remain unmet. Keep the development PR draft and main unchanged. No participants, commercial results, deployment or release authorised.


## Round 52 accepted evidence and Round 53 candidate-bound freeze

Exact Round 52 head `4a812fb5b1caa331ca038780c5a058dad5b583f7` passed all six triggered workflows (three push and three PR). Actual push logs show 416 regression tests on each supported Python version, seven Chromium tests, four identical controlled Linux builds with wheel SHA-256 `0a99ee495fa796d8286a0e2a3f3b56b429151e810d00c063c1dbda1e4810529f`, 78 matching installed source/asset files, explicit expected identity checks and successful installed two-case replay with zero participant observations. These results are not complete exact-head Windows or specialist acceptance.

Round 53 independently downloaded and verified these exact push archives from run 48416165351:

| Artifact | SHA-256 |
| --- | --- |
| 16341781223, candidate 3.12 | a79a3ecb56de9db28ce462cef53fdd69ff0d9f29eebf80b8951cb50b69dd8d3c |
| 16341015737, candidate 3.10 | 6cb5df0e5be1a3eee75452c3be1ebd907143fc49345af9946e986bec0330330c |
| 16341566646, preflight 3.12 | 556aec348caa9aa6f85276f5223ff505952dca436e14059b13e66c6898490171 |
| 16338729755, preflight 3.10 | 3705febb97342ff43701e698b606bf01af11f9f83105b7af5255181223320b7c |
| 16340417699, wheel comparison | efc52c48ca6a06e796f12e134893f0c918b53168fc1d67dfff4bbb200eb80053 |

All 32 manifest entries across the two candidates matched digest and size; both manifests bind the exact head. Both preflight JSON files and both installation identity JSON files matched byte-for-byte. A fresh offline local install of the exact 3.12-produced wheel verified the complete inventory, audience contract and all 78 installed package files. No new independent full model replay of this head is claimed; both CI jobs did complete it.

The new evaluation_freeze module binds the intended candidate commit and wheel digest, manifest, candidate-bound preflight, case and launch identities, prospective V2 allocation and separately retained baseline specification to a receipt. It verifies the receipt before bound accounting. The existing V2 accounting and common synthetic case packs are unchanged. Seven regression methods cover receipt round trip, mismatched identities, baseline and protocol changes, preflight changes, candidate tampering and validation. A separate installed CLI smoke test uses four test-only codes, empty attempts and temporary files, and requires changed-baseline rejection. The actual new module source (Git blob `ffa323aec423e4ee97ff3f0f87021ea86b0b6117`) was locally exercised against the downloaded Round 52 candidate and preflight: receipt and empty accounting, both CLI commands, rejection of altered preflight/case/launch identities and invalid or changed baseline inputs. No real protocol, participant or approval was created. Full new regression and package CI are required before accepting this change.

This checkpoint deliberately triggers the full workflow set. The receipt is a consistency control rather than a signature or trusted timestamp. Human evaluation, independent security and assistive-technology assessment, actual approved baseline, recruitment/consent and case equivalence remain outstanding. Keep the PR draft and main unchanged. No deployment or release authorised.


## Round 53 accepted push evidence and Round 54 live case checks

Exact Round 53 head `ded7e5f1f6e000f51bb17c9403e8b1203cb480da` passed all eleven push workflows. Push logs show 423 regression tests on each supported Python version, seven Chromium tests, both native Windows installations, both Linux installed freeze/accounting smoke tests, and both candidate-bound preflights with zero participant observations. At the last inspection two of three PR workflows had passed and the PR package job was queued. Do not describe this as fourteen completed workflows. Both controlled Linux wheels match SHA-256 `bb4f30d0343628dc0aa26e392e4696d6ac02f695f73e11409c2f2ec53bad7393`; the native Windows installation reports match wheel SHA-256 `2b3c1c9f552c9ae4e73fe8270904aa592ae3ed9875ac7d28372dd83f4d1a1138`. Both platforms reported 79 matching source and asset files.

Round 54 independently downloaded and checked the following exact push archives:

| Run | Artifact | SHA-256 |
| --- | --- | --- |
| 49168559501 | 16699570511, Windows 3.10 | 61191150aefa619239fa478cad2dc8ad881439146a98401a380459e10055e3db |
| 49168559501 | 16699211980, Windows 3.12 | d7e14fbd4e00e2507843c86b13afae681260c22550fc7ebd7cd7fc74ac6b89db |
| 49168559512 | 16697984178, accessibility | 63d53b2cbcb4d2e1126cd70fe27fbd2ab8471250ac3240de3d13132fc64a536e |
| 49168559516 | 16698529390, candidate 3.12 | 931d2526c9894c2def2e86a7c93a9f1bc565bb0633b60059250a0a54808bdd3d |
| 49168559516 | 16699086657, candidate 3.10 | d00e670cd3cc57b68c2491812d5ca88e411597157ad0119e1c6ef3f4775072e0 |
| 49168559516 | 16698953003, preflight 3.12 | 69b27b7b601b0f97b2acb8285c75f0b4f49549d20df2d28a0e5c1fb7c03eeb18 |
| 49168559516 | 16698413646, preflight 3.10 | b0d352f46caceeb3bb8ed91184cf78aef9f01e465cb2181d98db6ee644238ef5 |
| 49168559516 | 16699670107, wheel comparison | 27a3027d376e1057a22110636c967ca4168c881c7e3c3f66f1e5535ec927e1fc |
| 49168559509 | 16698533410, browser screenshots | 3f8a48336b52aab0aec02a530810ba9d55aeba4c85c2c25e4bb7a22298e8fbda |

Both manifests bind the exact push head and all 32 listed file entries across the two candidates match their digests and lengths. Both preflight and both installation identity JSON outputs match byte-for-byte. A fresh local offline Python 3.13.5 installation of the exact Linux wheel independently completed the candidate-bound two-case replay, producing a preflight JSON file byte-identical to both CI artifacts. Python 3.13.5 is the local verification environment, not an expansion of the supported CI matrix. Accessibility evidence reports all 45 expected states, zero detected violations/incomplete findings and 21 successful mobile table scrolls, with zero initial offsets. A representative visual review of six screenshots (overview, guided challenge and mobile exports) was performed; the long mobile reports remain dense. This is not exhaustive visual or assistive-technology acceptance.

The new evaluation_live_check module separates disposable scratch preview verification from GET-only dataset/history checks on a fresh timed workspace. The scratch check uses the portable numerical profile and compares the actual returned plan fingerprint to the assigned case, with empty history checked before and after. It must not be used to warm the timed workspace. The client is restricted to loopback and bounded JSON responses, and rejects secure mode, wrong dataset, nonempty history, wrong or invalid plan and unexpected HTTP responses. This is response consistency, not serving-process attestation.

The exact committed module blob `0363ed6c6656bffaf15444613df17a47d170afb6` was independently exercised against the installed Round 52 wheel using both genuine packaged cases and local HTTP servers. Both dataset and plan identities matched; both swapped-case attempts were rejected; no investigation records were created. The nine new regression methods in exact test blob `76222ee95aba217d4b5b64829c01b400851a3d90` passed locally with the module loaded separately against the installed Round 53 wheel. The new installed CLI smoke test and updated packaged assessor guide require fresh exact-head CI acceptance. The guide now explicitly uses candidate-bound freeze/accounting and distinguishes scratch preview from timed setup. No modelling assumptions, case identities, participant allocations or actual observations were changed or created.

This checkpoint triggers the full workflow set. The previously accepted push head remains an engineering reference, not an approved study freeze. Independent human evaluation, approved baseline, consent, case equivalence, external security and assistive-technology assessment are still outstanding. Keep the PR draft and main unchanged; no release, production deployment or commercial benefit is authorised.


## Round 54 accepted push evidence and Round 55 scratch lifecycle isolation

Exact Round 54 head `d179fb6e059c44e4c3aa160e4656081ee8ad8fbe` passed all eleven push workflows. The push logs confirm 432 regression methods on each of Python 3.10 and 3.12, seven Chromium tests, both native Windows installations, both installed Linux freeze/accounting and live-case CLI smoke tests, and both candidate-bound preflights. At inspection two PR workflows had passed and the PR package workflow was queued. The controlled Linux wheels matched SHA-256 `0f7614aad0bd4cc02a6287a1a4c7644e9d864f124816bf02181d1beab9fdabd5`. Native Windows installation reports matched wheel SHA-256 `3fe979674b188fb112626b30b02ac241ee421a51744cd9c21d2f66cc51098504`. Both platforms reported 80 matching installed source/asset files. The current portable numerical profile and five other report categories matched byte-for-byte across platforms for both Python versions; the legacy libm report retains five documented differences per comparison.

Independently checked SHA-256 of ten original push archives:

| Run | Artifact | Archive SHA-256 |
| --- | --- | --- |
| 49169731486 | 16699597352, Windows 3.10 | 474c4538749031e16eab0b93dd790976b011b2c3b7ee0594b7bbb544fdfd87f0 |
| 49169731486 | 16698858661, Windows 3.12 | 513ea9ec0121fc00f68dc694244dce675de3785a3871d991b0d019a445cae6dc |
| 49169731527 | 16699117588, accessibility | 16f6113cb4276273b3defee76b4e5c714830e9a84b77ca32b266083930cefdf4 |
| 49169731526 | 16699456915, browser screenshots | f489665992e5369cef425dc60b6d15c7d80fd2d53f525fe97158f27c708b3028 |
| 49169731564 | 16699262469, platform comparison | d731b12dd5e18bce4f38cd1321062251da3d6fa1778f4b94d71992d6cdaea2ad |
| 49169731521 | 16698694374, candidate 3.12 | 6f99225510a87776728f36f3ef90bf1b54cf963d93910aaccf1abd95af24f933 |
| 49169731521 | 16699622718, candidate 3.10 | f1f54ec86f5f21bea27da7d0b5ec14de973746b67e8a4920e172c5f91bd1a431 |
| 49169731521 | 16698818937, preflight 3.12 | 376c33c4c905e5ef4aa0d0e147e2b12e71fbcf5ae93f3b289b36701dc07acd42 |
| 49169731521 | 16699702897, preflight 3.10 | b0c88a049290e5e577752985eb94314769932827a4537fe729958bb638251ef5 |
| 49169731521 | 16698849187, wheel comparison | 9f4d1c7536762779c332a3000b1fceb4760238100b49410e2f26861cbef37096 |

All 32 manifest entries across the two candidate archives matched lengths and digests; both manifest IDs are `383a8d02d8a237b843ff1fb4f50d19b6f23d6603e0ed9e5201fa312d1f5fe2a5` and both bind the exact push commit. Both preflight and installation records match byte-for-byte. A fresh local offline Python 3.13.5 install verified the inventory, audience contract and all 80 installed files, and completed an independent preflight replay byte-identical to both CI outputs. This does not expand supported Python versions. Accessibility evidence confirms 45 states, zero detected violations or incomplete findings, 21 successful keyboard scroll checks, and no nonzero initial table offsets. Reviewed representative desktop/mobile first-fold screenshot contact sheets; mobile density remains a limitation. This is not exhaustive visual or assistive-technology review.

Round 55 closes a procedural weakness in the scratch-preview command: it previously accepted the port of an existing workspace and relied on the assessor to discard the correct process. The CLI now requires exactly one of dataset-only --port or self-contained --scratch-preview. Scratch mode creates its own demo with an OS-assigned loopback port, in-memory history and disabled calculation cache; the server and worker thread are closed even on preview failure. The updated preflight output, packaged assessor instructions and release/protocol documentation no longer instruct assessors to precompute on a timed workspace. The installed CLI smoke now tests contradictory arguments and confirms the separate timed workspace remains usable and its GET-only result unchanged.

All twelve targeted live-check regression methods passed locally against the installed Round 54 wheel with the new source loaded separately; exact module blob `195b0af52e29d51a41cfc28ecc8adf1eefa47e39` and test blob `f1529a07197b84939fb43d70489ee7a0e33790ad` were verified against Git. An actual local HTTP exercise using both genuine packaged cases and the same new module ran simultaneous scratch and timed servers. Each scratch plan matched the packaged identity, scratch and timed ports were distinct, only the scratch server received a planning POST, both scratch sockets stopped accepting connections after closure, and each timed server's dataset/history check remained unchanged. Zero participant observations; no investigation recording. This is targeted integration against the previous installed reference, not acceptance of a newly built Round 55 wheel. The full updated CLI smoke and regenerated handoff require fresh CI.

Retain the verified Round 54 push candidate as an engineering reference. After the next exact-head acceptance and artifact review, prefer selecting a stable candidate rather than adding further internal evaluation infrastructure without a demonstrated defect. Actual approved baseline, eligibility and consent, empirical case equivalence, independent human evaluation/grading, external security and assistive-technology assessment still require independent work. No release, merger, production deployment or commercial result is approved.


## Market population scale milestone

The owner requested a minimum 50,000–75,000-record demonstration. The target is defined as 75,000 distinct synthetic customer records, including prospects, with 50,000 as the minimum large-scale test. See docs/market-population.md for the implemented historical premium anchors, behavioural assumptions, source boundaries, local scale results and remaining calibration/CI gates. The fixed legacy evaluation cases and underlying decision assumptions have not been replaced. The new profile is an opt-in generated demonstration; no production or commercial claim is made.


## Market population accepted reference and consolidated extension

Exact push head `c2bf19b19f0ff7c4469dbe7a60042acfd3919f66` passed 11/11 push and 3/3 PR workflows. Logs confirmed 442 tests per supported Python version and eight Chromium tests. Seven original archives were independently digest-checked, including both complete candidates (16 entries each), both preflights (byte-identical), Linux wheel comparison, scale performance and actual 75,000-customer browser screenshots. Both manifests bind the same exact commit; Linux wheel SHA-256 `eddfca15cd0aac85b4c34896800b41698c378858961cba99c601bbefa0e7f9de`. CI scale report artifact 16700788654 confirms actual 50k and 75k populations, exact source counts, reconciled billing, ten report routes and 12 consistent concurrent reads per size. 75k startup 33.32 seconds in that runner. Browser artifact 16701041860 contains actual 75k desktop and mobile screenshots. No study or calibration claim.

The next consolidated change adds exact simulation acceleration and a separate lazy synthetic payment/claim history task, without changing existing source and projected ledger contracts or study population. Local full-population report comparison was byte-identical for decision, joint and guided reports; five targeted regression tests passed. The scale and browser acceptance now exercise the supplementary history and the scale acceptance also exercises full-population modelling. See docs/market-population.md for assumptions, verified timings and remaining boundaries. Retain the previous accepted push reference until fresh acceptance passes. No release or merge approved.


## Financial history V2 and compact overview milestone

Exact reference head `ea93550d9e822e05fbd85abcdd089bead7832a61` passed 11/11 push and 3/3 PR workflows. Logs confirm 447 regression tests per supported Python and 8 Chromium tests. Seven original artifact ZIP digests verified: performance 16701689400, browser 16701921895, candidate 3.10 16701689375, candidate 3.12 16701962353, preflight 3.10 16702320856, preflight 3.12 16701918085, wheel comparison 16702600151. Both 16-entry candidate manifests bind exact head, both installed identity and preflight JSON records match byte-for-byte, controlled Linux wheel SHA-256 `60c27bac0cbab2e4cd5462e3b163725f675edbfe4539282fd37c69070a7d7922`. Actual 75k V1 CI history first request 11.10 s, decision 3.06 s and guided planning 11.78 s. Actual desktop/mobile history screenshots inspected as previous reference only.

The next consolidated change corrects future cancellation backdating, adds effective-date amendment top-ups and one hypothetical successor term, exact product-month cash-flow accounting, a product-filtered monthly history task and compact population context. See docs/market-population.md for V2 scope and local measured counts. No source, legacy study case or decision model changed. Five new and five existing targeted tests passed; fresh exact-head installed, browser and accessibility acceptance remains required. No real data, commercial result, merger or release approved.


## Claims risk, customer-demand and startup milestone

Reference `923441e2723c61f57de3696ce41673005ef104c3` passed 11/11 push and 3/3 PR workflows, with 452 regression tests per Python version and eight Chromium tests. Three original artifacts independently digest-checked (candidate 16702537923, performance 16702323041, browser 16702741503); 16 manifest entries verified, wheel SHA-256 `8b54ecd0c62e0d99926574fc77a55050e7e1ef34a0575ef2e00735c7ac1e816c`. Exact CI performance reports confirm 50k and 75k V2 history/model acceptance. New source overlay implements separate risk and demand scenario and bounded lazy market projections; exact measured results and limitations in docs/market-population.md. Six targeted tests passed; entire 75k risk HTTP response matched standalone result, six existing raw report responses matched before/after, no recorded investigations. JavaScript syntax checks passed; local Chromium loopback navigation was blocked by environment policy. Fresh exact-head installed, browser and 51-state accessibility acceptance remain required. Prospective independent usability tasks are documented separately and not conducted. No external evaluation, real records, empirical calibration, release or merge approved.
