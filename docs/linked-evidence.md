# Linked evidence and pilot verification

## Source boundaries

The management workspace imports the original fictional insurance book through the mock reconciliation contract. It then generates policy-linked service cases. Every event has a customer key, policy key, product, customer support flag, UTC timestamp and activity duration. The validator checks ownership, support consistency, dates, duplicate event identifiers, overlap and fallback ordering. The legacy standalone servicing CLI retains its original generator for reproducibility. Servicing cases are separate from the billing-contact records already present in the source book; adding those volumes together would not establish unique contacts.

Monthly measures use case start month. The digital incomplete rate uses digital starts as the denominator, and resolution uses all represented cases. Policy investigations join source payments, claims, adjustments, renewals and case starts. Completed adjustments create effective-date version markers; same-day changes are grouped. No contractual before-and-after cover values exist in the generator. The timeline uses daily granularity and does not establish causation or intra-day ordering across source systems.

## Controlled verification

A pilot first selects the earliest eligible recorded digital failure per policy. It then stratifies by customer support requirement and randomly assigns eligible policies to treatment or control. Eligibility precedes assignment. The intervention targets recovery from an already-recorded digital failure, so control fallback is 100% by construction. The treatment uses the illustrative digital-repair assumptions. One case per policy prevents multiple cases from one policy being counted as independent observations. No real deployment or independent validation of assumed intervention effectiveness is represented.

Fallback and resolution differences use treatment minus control, in percentage points. Screening bounds subtract separate Wilson proportion bounds; they are conservative screening ranges, not a calibrated simultaneous confidence interval. The default gate requires at least 30 observations per arm in each cohort, an upper fallback-change bound no higher than -5 pp, and a lower resolution-change bound at least -2 pp for every cohort. These thresholds are illustrative, not regulatory requirements. A sample count threshold is not a statistical power calculation. Lack of sufficient evidence never authorises an intervention.

Handling time includes review work. The expected diversion rate is derived from assumed reach and success, not measured intervention effects. Repeated runs with the same seed are reproducible and do not generate independent evidence.

## Recorded investigations

GET requests preview results and read history without recording new investigations. POST /api/incident and POST /api/verification record controlled reports in SQLite transactions. Reports include a UTC timestamp, investigation kind, status, numeric ID and SHA-256 fingerprint of the ordered synthetic source book and linked event records. The application retrieves history only for its current dataset fingerprint. The default command-line database persists across restarts; programmatic test servers default to in-memory storage. An export includes the most recent returned history entries, not the entire database.

The history is append-only through the application API, not cryptographically tamper-proof. It does not provide authentication, author identity, retention enforcement, regulatory audit certification or a production security boundary. The server binds to loopback and accepts same-origin JSON writes from the local workspace. Do not use real customer data or expose the prototype to a network.
