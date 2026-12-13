# Historical market-informed demonstration population

The new `uk-market-2024-v1` population is the recommended large-scale demonstration. It defaults to 75,000 distinct customer records (including quote-only prospects); 50,000 is the minimum large-scale acceptance population. The older 1,000-customer generator and fixed evaluation packs remain unchanged for reproducibility.

```sh
python -m insurflow.workspace --demo --population-profile uk-market-2024-v1 --audit-db :memory:
python -m insurflow.workspace --demo --population-profile uk-market-2024-v1 --customers 50000 --audit-db :memory:
python -m insurflow.market_population --customers 75000 --seed 42 --output synthetic-book.json
python -m insurflow.interchange verify synthetic-book.json
```

The last two commands generate and verify the original eight-table source book, not the derived service-event stream or projections. The exact market dashboard is reconstructed with the profile and seed. The source import/registry contract does not encode the population profile; do not equate a legacy imported-source workspace with the market-profile demonstration.

## Reference values and assumptions

The published ABI 2024 average premiums for comprehensive motor (£622) and combined buildings/contents home (£395) are used as historical distribution mean anchors, not as current prices or a fit to individual policies:

- https://www.abi.org.uk/media-hub/news-post/motor-claims-hit-record-117-billion-in-2024
- https://www.abi.org.uk/media-hub/news-post/more-action-needed-to-protect-properties-as-adverse-weather-takes-record-toll-on-insurance-claims-in-2024

The FCA's general insurance value measures (https://www.fca.org.uk/data/general-insurance-value-measures-data-2024) are relevant to future empirical validation. This profile does not calibrate claim frequency, claim severity or acceptance using that data. The five-band premium distribution, product mix, quote volume and conversion, support status, latent payment stress, payment recovery, amendments, renewal outcomes, seasonality and servicing failure probabilities are invented and explicitly separate from these two public premium means. Payment stress is not inferred from the support flag. No insurer or employer records are used.

Exactly 20% of distinct customer records receive a second quote for the other product. Each purchased quote creates its own policy; customer and policyholder counts are distinct. Quotes span 2024, original policies can extend into 2025, and servicing events occur within policy terms. The synthetic winter and initial-payment-failure associations are scenario assumptions, not observed causal effects. Amendments have distinct effective dates per policy. Payment history still represents only the initial instalment and optional retry. Later invoices and receipts remain projections; claims have no claim severity or payout history. Do not describe projected receipts as real or simulated observed cash.

## Scaling and reconciliation

The workspace accepts 100–75,000 customer records; the market profile is explicitly selected, preserving programmatic and CLI legacy defaults for existing tests. Dashboard headline cards display the actual population, case and event counts, unique multi-policy customers and synthetic boundary. The eight-table snapshot still has its existing per-table 100,000-record limit and the portable envelope is limited to 50 MB. The new profile stays within those bounds at seed 42; the registry's previous 10,000-customer staging limit is unchanged.

The dashboard ledger computes the original validated projections in bounded batches, sums all integer-pence totals and retains only the same 20 term and 30 invoice preview rows. Full ledger APIs/functions remain available as before; the workspace summary no longer retains all projected invoice and receipt dictionaries. Batch-equivalence tests compare totals and exact preview ordering on both legacy and market source books.

Local Linux Python 3.13.5 checks at seed 42 (source overlay on the earlier installed reference, not a newly accepted wheel) completed both full 50,000- and 75,000-customer workspace startups, ten report routes, policy detail and twelve repeated concurrent reads with exact response fingerprints. Both ledger totals reconciled. 50,000: 41,204 policies, 173,174 service events, 831,700 projected invoices; 75,000: 62,107 policies, 54,973 distinct policyholders, 7,134 multi-policy customers, 260,048 service events, 1,256,734 projected invoices. The 75,000-customer compact source envelope (43,276,232 bytes) also verified using the existing importer. Timings are local only (31.14 and 49.09 seconds startup in the tested environment); no production scalability or latency claim. The automated large-population acceptance script and browser test require fresh CI. The 1,000-customer study cases are deliberately unchanged; no new study or external validation has occurred.
