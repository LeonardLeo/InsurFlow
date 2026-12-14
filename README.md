# InsurFlow

InsurFlow is a servicing investment-evidence workbench for personal-lines insurance. It examines whether an operational change warrants further investigation by comparing technology expenditure, workforce consequences and customer outcomes. It uses a fictional insurance book and deliberately preserves adverse results.

For a five-minute executive walkthrough, generate the [decision story](docs/commercial-validation.md#executive-demonstration): `python -m insurflow.demo --story --output executive-story.json --html executive-story.html`. Open the HTML file in a browser. For interactive analysis, start with **Guided investigation** in the workspace. It ranks recorded workload, lets you design a connected technology and roster intervention, tests the selected strategy under four conditions, and records separately supplied product-specific pilot evidence. The nine specialist workspaces remain available for deeper exploration.

InsurFlow is a local insurance operations research prototype that links a fictional insurance book to servicing journeys, decision simulations, capacity planning and controlled verification. It is not a Hastings product, a Guidewire integration, or a compliance assessment.

## Run

Python 3.10+; no external packages required.

```sh
python -m insurflow --cases 10000 --seed 42 --events events.jsonl
python -m unittest discover -s tests -v
```

The generated event log contains no personal information. Probabilities and durations are invented, not estimates of any insurer's operations. Resolution rate is measured over the generated case population; elapsed time excludes unresolved cases. Digital fallback uses digital starts as its denominator. Handling time is a synthetic workload proxy, not payroll or realised savings.

See [research and product scope](docs/research.md) for the proposed next stages.

## Compare an intervention

```sh
python -m insurflow.compare --cases 10000 --runs 100 --seed 42
python -m insurflow.compare --reach 0.6 --support-reach 0.1 --success 0.8
```

The experiment compares the same fictional cases before and after an attempted digital recovery. Successful recovery removes recorded contact handling time. Every attempt incurs review work, including unsuccessful attempts. An assumed additional failure probability can reduce resolution rates. Results are split by support cohort.

The default experiment assumes 10,000 monthly cases, £20 per staff hour, £15,000 initial investment and £500 monthly operating costs. Reach is 40% for other customers and 20% for those requiring additional support. Success probability is 70%, additional resolution failure risk is 3% among successful diversions of previously resolved cases, and review takes two minutes per attempt.

The reported ranges describe conditional random variation across simulations, not confidence intervals for real-world effects. This model does not simulate queues, waiting times, staffing, causality or actual cash savings. It is not a basis for a live operational decision. See `docs/sample-intervention.json` for a reproducible example.

## Investigate a recorded failure

```sh
python -m insurflow.discovery --cases 10000
python -m insurflow.diagnosis --cases 10000
python -m insurflow.decision --reason address_lookup
python -m insurflow.options --reason address_lookup
```

The comparison report includes a no-change control, financial capacity estimates and customer outcome screens. See [discovery](docs/discovery.md) and [option comparison](docs/options.md) for interpretation and limitations.

## Import a synthetic insurance book

Start the local insurance API in one terminal:

```sh
python -m insurflow.integration --customers 10000 --port 8080
```

In another terminal:

```sh
python -m insurflow.ingestion --port 8080 --limit 100
```

The report contains a reconciliation manifest and cross-department analytics. Import rejects inconsistent page totals, duplicate identifiers, missing records detectable from reported counts and invalid record relationships. Temporary HTTP failures receive bounded retries. The source is a local, read-only synthetic API, not a Guidewire endpoint. The basic ingestion command does not establish independent source completeness. The management workspace additionally verifies stable snapshot manifests and content digests. Do not expose the mock server to external networks or use real customer records.

## Open the management workspace

For a large-scale, market-informed demonstration (75,000 customer records by default):

```sh
python -m insurflow.workspace --demo --population-profile uk-market-2024-v1 --audit-db :memory:
```

Use `--customers 50000` for the minimum large-scale test. The Claims risk and customer demand task adds a separate category-severity, reported-case reserve and paired fictional demand scenario; run `python -m insurflow.market_risk --customers 75000` for its report. See [market population and scaling](docs/market-population.md) for sources, boundaries and verification. The small legacy profile remains available for reproducible fixed tests. The market overview's Fictional payment and claims history task separately generates original and hypothetical successor-term instalments, signed effective-date amendments/cancellations, recoveries, monthly movements and original-term claim outcomes on demand. The V2 history is distinct from the previous V1 scenario; credits are not refunds. Export its dated synthetic rows with `python -m insurflow.market_history --customers 75000 --output market-history.jsonl`; keep them separate from the original source and projected renewal ledger.


```sh
python -m insurflow.workspace --demo --customers 1000 --port 8090 --audit-db insurflow-history.sqlite3
```

Open http://127.0.0.1:8090 in your browser. The specialist workspaces cover business performance, process intelligence, policy journeys, interventions, capacity planning, investment strategy, policy and billing, benefit verification and integration reliability. The management workspace links servicing events to the same fictional insurance policies and customers. Integration uses the mock API contract in process; the separate ingestion command demonstrates HTTP transport. The workspace is a local research prototype with explicit demo and authenticated modes. Demo history is unsealed. Do not expose it to external networks or use real customer information.

## Connected decisions and policy billing

The **Investment strategy** workspace compares the current operation, staffing changes, digital repair and a combined approach. It uses a selected servicing contact share to transfer an assumed diversion rate to the contact centre. It estimates expenditure, including technology and review costs, without adding the same released capacity as cash savings. The capacity planning and investment views support uniform, morning-peak and split-peak demand profiles.

The **Policy and billing** workspace builds a projected renewal chain and a twelve-instalment ledger. Original synthetic payment receipts are preserved; subsequent receipts are explicitly assumed paid. Cancellation is simplified to a daily pro-rata adjustment. The ledger reconciles in integer pence: billed minus collected equals outstanding minus credit balances. This is not actual insurance accounting, a complete administration system, or a live Guidewire integration.

Read [the modelling notes](docs/connected-decisions.md) before interpreting the figures. Browser acceptance captures the workspaces using Chromium on desktop and mobile. Intermediate runs may be superseded by newer commits on the same ref.

## Investigate a policy and verify a pilot

The Policy journeys workspace filters the linked servicing records by product and reports monthly service outcomes. A selected policy opens its source timeline, linked case history and adjustment-derived version markers. The Benefit verification workspace compares a fictional treatment group with a control group. It records insufficient evidence when sample or customer outcome requirements are not supported. The verification results and integration investigations can be recorded in the local SQLite history store and exported as JSON. The database is excluded from version control. Use a different database path for separate research environments.

See [linked evidence and verification](docs/linked-evidence.md) for the data provenance, screening rules and history boundaries. Pilot results are simulated, not evidence of a real operational deployment.

## Build a decision dossier

The executive overview ranks recorded fallback workload by handling minutes and shows affected cases, distinct policies and cohort rates. A known failure category opens the decision laboratory. Select a predefined intervention to build a dossier with its comparison, a matching simulated pilot, exact assumptions and evidence fingerprint. A dossier can be recorded once for the same dataset and configuration or exported as JSON. It does not authorise a deployment. See [decision evidence](docs/decision-evidence.md).

## Preserve an investment case and evaluate supplied pilot data

Run an Investment strategy comparison, then select Digital only or Combined technology and staffing in **Preserve this business case**. Preview the case, review its service, abandonment and expenditure thresholds, and record the exact configuration. The comparison and evidence record use the same model inputs. Export the record as JSON.

In Benefit verification, select the recorded investment and download a synthetic benchmark CSV or upload a compatible synthetic file. The evaluator uses the supplied outcomes directly. It does not regenerate them from the planning assumptions. Previewing does not record a result; recording checks the preview fingerprint again. Duplicate evidence is retained once. No real policy data or personal data should be uploaded. See [investment evidence and supplied pilot observations](docs/investment-evidence.md).

## Historical monitoring and verified source snapshots

The executive overview compares two historical servicing windows. Open Policy journeys to select a 14-, 28- or 56-day period, product, support cohort and optional exclusive end date. The descriptive trigger uses a five-percentage-point change and at least 30 distinct relevant policies per period. It is not a significance test or a live alarm.

The workspace now requires a stable source manifest and SHA-256 content digests for all eight insurance tables. The default source is an in-process synthetic adapter. To exercise a separate local source, run:

```sh
python -m insurflow.integration --customers 1000 --port 8080
python -m insurflow.workspace --demo --customers 1000 --port 8090 --source-port 8080
```

The integration centre can demonstrate changed content and mixed source revision failures even where record counts still match. See [source integrity and monitoring](docs/source-monitoring.md). This is not a live insurer or Guidewire adapter.

Recorded investment cases and supplied pilot evaluations can also be exported as a standalone printable management brief. The report includes all strategy comparisons, decision checks, selected assumptions, evidence fingerprints and limitations. Open the HTML file in a browser and use the browser print command for a paper or PDF copy. The report is not a deployment authorisation.

## Contract changes and robust investment search

Policy and billing includes a separate contract projection: effective-date cover, excess, risk and contact values with signed earned-premium adjustments. Choose an individual policy to inspect its versions or preview a hypothetical amendment. Source invoices and receipts remain untouched. The Investment strategy workspace can search up to six staffing levels, with and without the configured digital intervention, across a base scenario and three stress scenarios, including simultaneous demand and technology pressures. Candidates must satisfy the service, abandonment, expenditure and customer outcome screens in every scenario. The result may contain no feasible option. See [contract and stress modelling](docs/contracts-stress.md).

## Authenticated local research

Create an owner-only credential file outside version control. The setup command prompts for passwords and creates a random audit key. There are no built-in accounts.

```sh
python -m insurflow.security ./insurflow-access.json --account analyst:analyst --account reviewer:reviewer --account viewer:viewer
python -m insurflow.workspace --access-config ./insurflow-access.json --audit-db insurflow-secure.sqlite3
```

Use a new database for authenticated mode; existing unsealed demo records are not silently migrated. On Unix, both files must be owner-only. Do not use the example account names as passwords. Analysts record evidence, reviewers record separately attributable reviews, and viewers browse existing reports. The integration centre verifies the keyed record chain and exports a checkpoint that can be retained separately. This remains a loopback-only research prototype, not production authentication, external SSO or an immutable audit service. See [local access and evidence governance](docs/local-governance.md).

The workspace focus selector isolates a single report section without discarding its current results. Select All sections to restore the complete report. Desktop navigation is grouped by operational review, decisions and assurance.

## Recalculate projected instalments

Policy and billing now offers amendment-aware instalments. Inspect a policy's revised schedule, effective-date adjustments and source receipts. Earlier projected charges remain unchanged; later projected instalments are redistributed, or a signed correction is modelled where necessary. Hypothetical contract previews include the corresponding revised schedule. Outstanding amounts are obligations not covered by the limited recorded receipts, not arrears. See [billing and snapshot recovery](docs/rebilling-recovery.md).

## Stage, activate and roll back source revisions

```sh
python -m insurflow.revisions insurflow-snapshots.sqlite3 stage --customers 1000 --seed 42
python -m insurflow.revisions insurflow-snapshots.sqlite3 status
python -m insurflow.revisions insurflow-snapshots.sqlite3 activate FULL_STAGED_ID --expected none
python -m insurflow.workspace --demo --snapshot-db insurflow-snapshots.sqlite3
```

Replace FULL_STAGED_ID with the returned ID. Later activations and rollbacks require the current active full ID as --expected. Rollback only targets previously active snapshots. Restart the workspace to consume the selected revision. The owner-operated CLI does not expose remote mutation routes. Keep the registry outside version control.

## Measure local read performance

```sh
python -m insurflow.benchmark --customers 1000 10000 --workers 4 --repeats 4 --output performance.json
```

The benchmark measures workspace startup and concurrent read latency, and checks every response against the corresponding initial response digest. It is a local synthetic workload, not a production SLA. Expensive modelling and authenticated writes are outside this benchmark.

## Intraday roster experiments

Capacity planning includes a paired roster workbench alongside the original fixed-headcount model. Configure home, motor and flexible teams, shift start and end times, scheduled breaks, demand mix and handling assumptions. Compare the same generated contacts across both rosters. The report includes half-hour service, skill-level results, paid time, missed breaks, overtime, cost uncertainty and decision checks. Export the original fingerprinted JSON for reproducibility. This is a fictional operating-day experiment, not a workforce forecast or staffing instruction. See [intraday workforce methodology](docs/workforce.md).

## Development distribution

Build an installable wheel with `python -m build --wheel` (install the build tool first). The installed entry points are `insurflow-workspace --demo` and `insurflow-demo --output executive-demo.json`. CI installs the wheel outside the checkout and exercises its packaged assets. No package has been published to PyPI.

See [guided investigation methodology](docs/guided-investigation.md) for the new connected evidence lifecycle and boundaries.

### Guided review and roster search

Authenticated reviewer accounts can assess recorded guided investigations. The review is tied to the complete linked pilot set at the time of review; later evidence makes it outdated. Export a printable HTML management brief or the complete fingerprinted JSON decision record. Demo mode does not create reviewer assessments. The optional roster search evaluates a limited neighbourhood of break, shift and flexible-headcount changes and screens the selected feasible candidate with separate simulation seeds. It never authorises staffing changes. See [guided investigation](docs/guided-investigation.md).

### Model reference and authenticated workload checks

The workforce scheduler is cross-checked against a separately written integer-minute oracle. See [model validation](docs/model-validation.md) for the routing policy and limits. Run `python -m insurflow.workload_benchmark --output authenticated-workload.json` to measure a bounded mixed workload of authenticated planning previews and sealed record writes. The benchmark verifies identical outputs, duplicate prevention and the final audit chain; it does not establish production scalability.

### Bounded calculation reuse

Guided planning and roster search reuse deterministic calculations within one fixed synthetic workspace. Identical concurrent requests share one computation; distinct work is bounded, and recording continues to require a valid session and audit transaction. Compare uncached and cached execution with `python -m insurflow.workload_benchmark --compare --output authenticated-workload.json`. See [calculation cache boundaries](docs/calculation-cache.md).

## Commercial evaluation

Guidewire analytics, Celonis process intelligence and workforce platforms such as NiCE already cover overlapping capabilities. InsurFlow's focused decision workflow is a hypothesis to evaluate against approved existing tools, not a claim of superiority. The [commercial evaluation protocol](docs/commercial-validation.md) specifies a prospective paired usability exercise and independent evidence requirements. No evaluation has been conducted with insurer staff or real records.

## Portable synthetic sources and assumption sensitivity

Generate and verify a portable synthetic source with `python -m insurflow.interchange generate synthetic-book.json` and `python -m insurflow.interchange verify synthetic-book.json`. Use `--source-file synthetic-book.json` on the workspace or registry stage command. See [interchange contract](docs/interchange.md). Run `python -m insurflow.routing_sensitivity --output routing-sensitivity.json` to compare reservation and event-time routing under exponential and lognormal handling assumptions. See [routing sensitivity](docs/routing-sensitivity.md).

## Offline account administration

Stop every workspace using the credentials file before adding, resetting or disabling an account. Inspect `python -m insurflow.accounts credentials.json status`, then use the reported revision with `--expected` and explicitly confirm `--offline`. Passwords are prompted, never passed on the command line. The audit key and historical usernames are preserved. Restart the workspace to apply the change and invalidate old sessions. See [account lifecycle](docs/accounts.md).

The specialist workspaces open in focused task sections. Use the task navigation to inspect advanced calculations, or choose All sections for the original full report. The [workspace design notes](docs/workspace-design.md) describe the grouping. Installed-package acceptance also loads an independently constructed portable synthetic book and checks its direct and registry-backed workspace results.

## Evaluation candidate

The unmerged `0.4.0rc3` evaluation candidate is built and tested in CI; it is not a published release. Read the [CEO discussion guide](docs/ceo-evaluation.md), [CTO evaluation guide](docs/cto-evaluation.md) and [candidate verification instructions](docs/release-evaluation.md). Guided reviewer V2 requires recorded base and compound sensitivity checks for a favourable assessment; prior reviews are retained as historical evidence.

## Independent evaluation and workload recovery

Generate a neutral decision-assembly evaluation kit using `python -m insurflow.evaluation_kit generate evaluation-kit`. Distribute only the participant folder; the assessor folder contains reference evidence and an empty observation form. See [commercial evaluation](docs/commercial-validation.md). The [diverse workload benchmark](docs/diverse-workload.md) exercises repeated bursts of distinct plans, controlled admission and retry recovery rather than only repeated cache hits.


See [offline recovery](docs/recovery.md) and [financial projection assurance](docs/financial-assurance.md) for the new checkpoint-verified backup and exact ledger checks.

The [numerical reproducibility notes](docs/numerical-reproducibility.md) describe the versioned portable executive and roster calculation profile and exact cross-platform CI checks. Historical guided plans retain their original calculation profile.

## Prospective evaluation accounting and connection deadlines

The optional [V2 evaluation protocol](docs/evaluation-protocol-v2.md) freezes the coded participant allocation before observation and reports every planned period, including missing attempts, deviations and critical errors. It does not establish independent commercial validation. The loopback workspace also applies a configurable [transport lifetime deadline](docs/http-runtime.md) in addition to inactivity and admission limits; an expired connection does not cancel computation or roll back a sealed write.

### As-of policy and billing replay

In **Policy and billing → As-of billing replay**, compare explicit fictional effective and recording dates before and after late amendments, cancellation and refunds. The separate fixed journal preserves earlier modelled charges and separates earned premium, projected obligations and known cash. Export fingerprinted JSON or run `python -m insurflow.temporal_billing --as-of 2024-06-21`. See [knowledge-time billing](docs/temporal-billing.md). This example does not reconstruct the imported book, which lacks historical recording timestamps.

### Experimental isolated calculations

Run `python -m insurflow.workspace --demo --isolated-calculations --calculation-workers 2 --calculation-deadline 90` to execute six selected expensive model operations in bounded child processes. The existing in-process mode remains the default while acceptance is assessed. See [calculation isolation](docs/calculation-isolation.md) for scope, limits and recovery behaviour.

### Enterprise decision desk

The [enterprise workspace](docs/enterprise-design.md) distinguishes recorded synthetic observations, modelling scenarios, financial projections and governance evidence. The operating review includes explicit rate denominators and routes into the existing guided investigation. The planning form groups assumptions and keeps a live summary visible before a calculation is requested.

The [management decision register](docs/decision-register.md) summarises recorded guided investigations and outstanding evidence gates without rerunning models. The operating review can also carry an exact supported problem directly into guided planning.

For a controlled evaluation handoff, see [evaluation readiness](docs/evaluation-readiness.md). The complete candidate packages separate participant and assessor archives with the prospective evaluation protocol and checksummed inventory. No study results are generated by this process.
