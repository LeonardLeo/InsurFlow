# Commercial proposition and evaluation protocol

Research reviewed 9 December 2026. This is an independent synthetic portfolio project, not a product commissioned by or deployed at an insurer.

## Narrow proposition

Evaluate a personal-lines servicing change before committing technology spend or changing staffing: link recorded fallback workload to a comparable set of technology and roster alternatives; expose uncertainty, cost and customer outcome constraints; preserve the decision and the evidence that could change it.

This is a hypothesis about a useful workflow, not a claim that the underlying capabilities are new. The build competes against the insurer's existing approved combination of tools, including the option of using no additional software.

## Documented overlap

| Provider | Publicly documented capability | Implication |
| --- | --- | --- |
| Guidewire Explore, Data Studio and Analytics | Near-real-time InsuranceSuite analytics, business intelligence, operational and financial reporting, predictive models and embedded insights | Do not claim insurers lack analytics or need a substitute core platform. |
| Celonis | Insurance process intelligence and process visibility; process simulation and decision intelligence; claims-related marketplace presence | Do not claim cross-system diagnosis, simulation or process digital twins as unique. |
| NiCE IEX WFM | Skill-aware forecasting, scheduling, what-if planning and intraday resimulation | Do not pitch a replacement workforce management system. |
| Insurer's internal analytics / existing BI and spreadsheets | Specific implementation unknown | The comparison must include the existing workflow, not only vendor products. |

Sources (vendor descriptions, not independent product tests):
- Guidewire Analytics: https://www.guidewire.com/products/analytics
- Guidewire Explore: https://www.guidewire.com/products/analytics/explore
- Guidewire Data Studio: https://www.guidewire.com/products/analytics/data-studio
- Celonis Guidewire Marketplace profile: https://marketplace.guidewire.com/partner/0013n00001vzKYZAA2/celonis-inc
- Celonis process simulation: https://academy.celonis.com/courses/celonis-process-simulation
- Celonis scenario simulation: https://www.celonis.com/blog/from-insight-to-impact-operationalizing-ai-with-process-intelligence-at-celonis-garage
- NiCE forecasting: https://www.nice.com/products/workforce-management/nice-iex-wfm/forecasting
- NiCE scheduling: https://www.nice.com/products/workforce-management/nice-iex-wfm/scheduling

The FCA's insurance outcomes monitoring review and consumer support review provide context for checking outcomes by customer group: https://www.fca.org.uk/publications/multi-firm-reviews/insurance-multi-firm-review-outcomes-monitoring-under-consumer-duty and https://www.fca.org.uk/publications/good-and-poor-practice/consumer-support-outcome-good-practices-areas-improvement. The synthetic support flag is not a diagnosis of vulnerability; the prototype does not establish Consumer Duty compliance.

## Executive discovery before any pilot

Ask operations, finance, technology and customer-outcomes stakeholders how they currently identify a servicing failure, estimate investment costs, test alternatives, set outcome constraints and retain decisions. Establish which tools and artefacts they already use, who owns the decision, and whether the process actually creates avoidable work or inconsistency. Do not infer internal architecture, deficiencies, usage or budgets from public vendor information.

If there is no material decision problem, or the current tools solve it acceptably, stop. If the need exists, decide whether to implement the workflow with existing tooling rather than introduce another product.

## Proposed comparative usability exercise (not conducted)

Use two equivalent synthetic problem packs, the same available evidence and the same pre-agreed decision criteria. Assign comparable tasks to volunteer analysts using both their approved baseline workflow and InsurFlow, counterbalancing order and case assignment to reduce practice effects. Give equivalent orientation, time budgets and assistance. A reviewer blinded to tool identity grades the exported evidence. Do not use employer systems or records without explicit written authorisation.

Capture:
- elapsed task time, excluding scheduled breaks and documented setup;
- number of material rework steps and unsupported assumptions;
- reconciliation accuracy and whether each candidate uses an appropriate comparator;
- whether expenditure is separated from released capacity;
- whether all service, abandonment and product/support cohort safeguards are considered;
- whether negative, missing and conflicting evidence is preserved and the decision is traceable;
- reviewer effort and user-reported usability.

Suggested pre-agreed prototype hurdle: zero critical safety or provenance errors, at least the baseline's decision completeness, and a median paired task-time reduction of 20% with no increased reviewer rework. These are proposed acceptance targets, not observed results or statistically validated commercial thresholds. Select participants and sample size prospectively; report all paired outcomes, uncertainty, exclusions and order effects. Do not substitute automated tests for human evaluation.

## Subsequent calibration (requires authorisation)

Only after discovery and comparison justify further work, agree a minimal read-only data contract with data owners, security and customer-outcomes teams. Required fields include pseudonymous case/policy IDs, event timestamps, channel, failure category, product, resolution, repeat-contact window, permitted support grouping, queue arrivals, staffing availability, handling duration and actual cost assumptions. Establish missingness and linkage quality before fitting or validating a model. Keep real data out of this portfolio repository and local demonstration.

Use temporally separated calibration and evaluation data; validate baseline interval and cohort performance before comparing interventions. Estimate a prospectively specified pilot sample size and approved tolerances, monitor adverse outcomes, and retain an independent review and stop policy. Expenditure reductions must be verified against a finance-approved counterfactual. A synthetic fixture, model output, or favourable local reviewer record is not commercial adoption.

## Executive demonstration

Run `python -m insurflow.demo --story --output executive-story.json --html executive-story.html`. The story selects the largest supported recorded fallback category, holds the default strategy and search settings fixed, reports every stress outcome, and challenges the verification engine with four explicitly constructed fixtures. It shows why the proposal must be revised or independently verified, not why a purchase is justified. Suggested discussion: 1 minute problem and boundaries; 2 minutes alternatives and stress; 1 minute roster and pilot challenge; 1 minute evidence required and comparison request.

## Executable decision-assembly exercise

Run `python -m insurflow.evaluation_kit generate evaluation-kit` to create two fixed-seed cases, common precomputed scenario CSVs, participant instructions and separate assessor references, allocation sequences, scoring rubric and empty observation records. Distribute only participant/ to participants. This initial exercise isolates decision assembly from model computation. Cases share a structure but equivalence has not been empirically verified. The paired analyser reports time, completeness, rework and critical flags, retaining incomplete participants; it never declares commercial success. Run `python -m insurflow.evaluation_kit analyse evaluation-kit/assessor/observations.json` after actual observations. No evaluation is performed by generating the kit.

### Prospective allocation and attrition accounting

Use the [V2 accounting protocol](evaluation-protocol-v2.md) to freeze the cohort and case identities before observations, record actual task order, and retain all planned periods, missing attempts, stops, deviations, reviewer time and blinding failures. The restricted paired summary is descriptive and must be read alongside the full ledger. The V1 analyser remains available for historical inputs. No independent observations have been collected.
