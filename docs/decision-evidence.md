# Decision evidence

## Investigation order

The executive priority list sorts digital failure categories by recorded fallback handling minutes, then case count and reason. Distinct policy counts and support-cohort rates provide context; the cohort denominator is all digital starts in that cohort. No causal or monetary ranking is implied. Unknown reasons require instrumentation rather than a modelled intervention.

## Dossier

A selected known failure and predefined intervention join the observed workload summary, the same option comparison used in the decision laboratory, and a simulated pilot with that exact intervention configuration. The evidence screen flags planning outcome concerns first, then pilot outcome or sufficiency concerns, then negative P05 net capacity value. The selected option and every pilot gate are retained separately. Even if all simulated checks are met, deployment is not authorised.

The planning model measures resolution over the full servicing sample; the controlled pilot selects one eligible failed case per policy. Their thresholds and denominators differ. The pilot is not independent evidence because treatment effects are generated from the planning assumptions. The dossier does not yet incorporate a custom intervention or an investment strategy staffing scenario.

The dataset fingerprint identifies the ordered source book and linked records. The evidence fingerprint is SHA-256 of the canonical JSON report excluding its evidence_id field. The schema version, simulation seed, inputs, comparison, pilot results and caveats are included. The local application can record the same exact dossier idempotently under the decision history kind. The GET preview does not write. POST recomputes or retrieves the server-generated report rather than trusting client results. The history database is not tamper-proof and is scoped to the current dataset. The browser JSON export contains the complete report.
