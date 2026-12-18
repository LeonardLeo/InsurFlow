# Source integrity and historical surveillance

## Source adapter

A source exposes a get(path) method. The in-process adapter takes a private copy of the fictional book; the HTTP adapter is fixed to loopback and uses the existing bounded retry client. The workspace imports through the same snapshot verifier in both modes. The historical standalone ingestion API remains available for compatibility; it does not perform content digest verification.

The /v1/snapshot manifest names all eight tables, their ordered canonical JSON SHA-256 digests, record counts and a manifest fingerprint. Pages declare that same snapshot ID. The verifier checks the initial manifest, count and revision on each page, existing pagination and cross-table rules, the resulting table digests and the final manifest. No analytics are released when verification fails during startup. Incident scenarios test copies, not the running dataset.

These checks establish consistency against a self-declared manifest. They do not prove source authenticity, source freshness or that the source supplied correct records. A malicious source that changes both the records and manifest coherently could evade the checks. An authenticated production connector, transport security, credentials, schema mapping and access control remain outstanding. Ordered table digests intentionally detect reordering. The source does not expose live Guidewire endpoints.

## Surveillance

Historical windows are adjacent and equal length. The default exclusive end is one day after the latest observed case start across the book, not the computer clock or a proven source watermark. Product and support filters share those date boundaries. Weekly bins partition both periods without overlap. Empty windows retain null rates rather than treating missing observations as success or failure.

Incomplete rate divides recorded incomplete web journeys by digital starts. Resolution divides resolved cases by all represented cases. Fallback workload is the sum of recorded fallback contact minutes. Failure drivers are descriptive counts and rates per digital start, not causes of change. Repeated policies can appear in either period or both. The 30-distinct-policy floor and five-percentage-point trigger are illustrative descriptive screening rules, not confidence intervals, power calculations or regulatory thresholds. If the overall observed history starts after the first window begins, the comparison remains insufficient. Even a full date span does not establish complete capture.

The known-answer test fixture creates 60 linked policies in two historical periods, with incomplete rates of 10% and 50%, and resolution rates of 100% and 90%. It is deliberately constructed independently of the ordinary generator to test deterioration detection. Additional tests cover empty windows, missing history, cohort reconciliation and a 10,000-customer verified import.
