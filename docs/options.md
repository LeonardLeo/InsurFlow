# Comparing responses to a recorded problem

Run `python -m insurflow.options --reason address_lookup --cases 10000 --runs 100 --seed 42`.

The report compares a no-change control with three illustrative interventions on the same synthetic customer population. Monthly volume and hourly cost must match across options. The random draws are paired through shared seeds. The 5th and 95th percentiles describe conditional simulation variability, not uncertainty about real-world intervention effectiveness.

The customer outcome screen checks the lower simulated resolution-change percentile for the whole population and both support cohorts. The default tolerance is 0.1 percentage points. This is an illustrative threshold, not an FCA requirement. Missing cohort estimates produce an insufficient-evidence status. Small cohorts and rare events require further investigation before any decision.

Capacity value less costs is not cash savings. The options are assumptions, not implemented workflow changes. No option is automatically approved or recommended. Investigate recorded failure reasons, estimate effects using authorised evidence, and review customer outcomes before any pilot.
