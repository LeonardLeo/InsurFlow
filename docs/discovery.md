# Finding operational problems

Run `python -m insurflow.discovery --cases 10000 --seed 42` from the repository root. Run the regression suite with `python -m unittest discover -s tests -v`.

The report compares unresolved requests, exceptions and incomplete digital journeys across synthetic support cohorts. Digital rates use web starts, not all requests. The report also lists observed activity paths and transition counts.

A signal requires at least 30 eligible cases per cohort, an absolute rate gap of at least five percentage points and non-overlapping 95% Wilson intervals. These are screening rules, not a formal causal or multiple-testing procedure. Repeated policies may violate independence assumptions. Inspect the eligible counts and all comparisons before interpreting a signal.

The current generator deliberately encodes different digital completion probabilities. Discovery of that difference verifies a known synthetic pattern, not an operational finding about any insurer. The event schema does not yet record failure reasons, so root cause identification remains outstanding. Transition counts are occurrences, not unique customers.

Before proposing an intervention, investigate the underlying records, check whether the data is complete and assess whether the observed difference persists across time and relevant segments.
