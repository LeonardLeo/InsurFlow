# Investment evidence and supplied pilot observations

## Recorded plan

The investment strategy workspace passes the exact configuration from the completed comparison to the server. The server validates the complete demand and intervention schemas, staffing levels, servicing share and annual shifts, then recomputes the paired simulation. The plan also captures three user-defined gates: minimum service level, maximum abandonment and maximum annual expenditure change. These are illustrative thresholds, not Hastings targets or regulatory requirements.

The lower fifth percentile of service and upper 95th percentiles of abandonment and annual cost change are compared to the gates. These are conditional simulated bounds, not calibrated confidence bounds or predictions. Customer outcomes use the existing cohort screen. The simulated pilot uses the exact intervention in the plan. A plan can remain inconclusive even with attractive financial projections.

The plan fingerprint hashes canonical JSON containing the schema, dataset fingerprint, normalised inputs, seed and run count. The evidence fingerprint additionally covers the resulting report. Preview requests do not mutate history. A recording request must supply the same evidence fingerprint and the server recomputes the report. Idempotent local recording is limited to the application process and SQLite database, not a distributed transaction protocol.

## Supplied pilot file

The evaluator accepts a CSV of at most 600,000 UTF-8 bytes and 5,000 observations. The header must be:

```csv
plan_id,policy_id,arm,support_required,fallback_contact,resolved,handling_minutes
```

Use the exact recorded plan fingerprint in every row, synthetic identifiers of the form SYN-A001 (uppercase letters/digits only after SYN-), control or treatment for arm, 0 or 1 for the three binary indicators, and finite handling minutes from 0 to 1440. A policy can appear only once. The application is deliberately restricted to synthetic research fixtures; no real customer information is permitted.

Each supplied file is parsed, validated and sorted by synthetic policy ID. The observation fingerprint identifies the canonical parsed observations rather than their original order. Reports retain counts, cohort statistics, plan linkage and fingerprints; raw CSV rows are not retained in the audit database. The supplied file should be kept separately if reproducibility is needed. The file's provenance, assignment process, eligibility, delivery of treatment and handling-time definition cannot be established by this parser.

The benchmark generator is independent of the intervention probability parameters. It provides deliberately extreme known-answer scenarios for strong benefit, support cohort harm, insufficient sample and no benefit. These are tests of the evaluator, not forecasts or independently gathered data. The conservative screening intervals and existing sample and customer outcome thresholds are reused. A favourable supplied-pilot screen does not erase failed planning gates; a candidate for further review is not deployment approval. The earlier simulated pilot remains separately identifiable.

## Local prototype boundaries

The application is loopback-only and does not implement authentication, access control, verified data provenance or a tamper-proof audit ledger. A plan ID declares an association, not evidence of randomisation. The local history is scoped to the current synthetic dataset. Up to 100 recorded plans can be selected in the interface. These controls are not intended to process live insurance data.
