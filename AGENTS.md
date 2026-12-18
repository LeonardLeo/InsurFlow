# InsurFlow development governance

Read docs/release-evaluation.md, docs/evaluation-readiness.md, docs/enterprise-design.md and relevant specialist documents before implementation. Preserve their requirements and the 19/20 acceptance gate.

## Mandatory development continuity and termination protocol

1. Recover the exact branch head, previous work, outstanding defects and workflow results before changing code.
2. Prioritise related substantive product improvements. Do not substitute documentation or test-only changes for implementation when product defects remain actionable.
3. Work on independent actionable defects while CI runs. A commit or pending workflow is not a stopping condition.
4. Run regression, integration, performance and browser checks appropriate to the changes. Inspect actual screenshots at desktop, tablet and mobile widths for visual work. Preserve exact monetary amounts and access to all records.
5. Investigate failures, correct causes and repeat validation within the available execution budget. Never weaken acceptance checks to manufacture a pass.
6. Reassess the entire project against existing criteria. Report exact commit, verified results, remaining limitations and decisions made without explicit guidance. Do not inflate scores.
7. End a development cycle only when actionable authorised work is exhausted, an external dependency genuinely blocks further progress, or a hard execution limit intervenes. Distinguish an interrupted cycle from a completed one. Do not ask for permission already granted.

## Boundaries

Keep the draft development branch separate from main. No merge, release, deployment, real insurer records, confidential employer material, unapproved spending or participant recruitment without appropriate authorisation. Independent security, accessibility and human evaluation remain distinct gates; automated checks do not replace them.
