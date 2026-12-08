# Product scope and research — 8 December 2026

## Positioning
A decision laboratory for personal-lines policy servicing: compare process redesigns against operational cost, queue performance and customer support outcomes. Start with mid-term adjustments, then consider renewals and claims. Existing dashboards, predictive models and AI assistants are not differentiation in themselves.

## Evidence
- Guidewire Explore: https://www.guidewire.com/products/analytics/explore — operational analytics already exists.
- Guidewire Predict: https://www.guidewire.com/products/analytics/predict — insurance predictive analytics already exists.
- Guidewire Data Studio: https://www.guidewire.com/products/analytics/data-studio — curated data and BI already exist.
- Guidewire AI: https://www.guidewire.com/products/technology/insurance-ai-from-guidewire — advisor assistance overlaps.
- Celonis: https://www.celonis.com/solutions/insurance — established insurance process mining competitor.
- FCA insurance outcomes monitoring: https://www.fca.org.uk/publications/multi-firm-reviews/insurance-multi-firm-review-outcomes-monitoring-under-consumer-duty — rationale for outcome monitoring, not certification.
- Hastings public results: https://www.hastingsgroup.uk/news-announcements/hastings-group-reports-first-half-year-results-2026 — strategic context only.
- Guidewire API: https://www.guidewire.com/developers/apis/cloud-apis — public integration reference; actual deployment and permissions unknown.

## Proposed build gates
1. Extend fictional domain with policy versions, adjustment types, billing and audit relationships; validate lifecycle invariants and event schemas.
2. Add an independent mock adapter with explicit contracts, idempotency and reconciliation. Do not claim Guidewire compatibility without authorised testing.
3. Reconstruct process variants and baseline service measures with clear denominators and missing-data handling.
4. Implement discrete-event simulation with reproducible replications, queue capacity, exceptions, support safeguards, uncertainty and sensitivity analysis. Compare digital-only, assisted and unchanged scenarios. No causal or commercial savings claims from synthetic data.
5. Build a decision workspace with accessible process maps, scenario comparison, drill-down and exportable evidence. Validate in browsers.
6. Security, performance and independent review; target 18/20 with no critical failures before portfolio publication.

## Boundaries
Use only public sources and independently generated data. No employer material, access credentials, production endpoints, internal metrics or workflow details. Review employment and IP obligations before publication or executive outreach. Market differentiation remains a hypothesis; competitor feature coverage has not been exhaustively verified. Keep the project private pending review.
