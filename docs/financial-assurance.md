# Financial projection assurance

The ledger and amendment-aware projection deliberately use different rounding conventions: floor for the original pro-rata ledger and nearest penny (halves away from zero) for the fictional contract projection. Neither is a real insurer accounting convention. The ledger now validates exact instalment dates, charges and cancellation adjustments as well as total amounts; projected accepted renewals must retain the original premium and a 365-day successor term. Terms shorter than 12 scheduled days are unsupported by the twelve-period ledger.

Independent hand-authored cases cover full-term and renewal receipts, cancellation ten days into a 365-day term, the one-penny rounding difference between the models, a mid-term doubling of premium and aggregate-preserving alterations to invoices and renewal premiums. Source records are never rewritten. Tax, fees, finance, actual invoices, refund execution and real contract rules remain outside scope.

Additional known-answer cases separate failed initial payment attempts from successful retries and reconcile a premium amendment followed by early cancellation. The portable source rejects unsupported multi-instalment histories rather than silently mapping all recorded payments to the first projected invoice.

A separate [knowledge-time replay](temporal-billing.md) now covers late recording, forward-known cancellation, explicit paid and failed cash events, linked refunds, preserved earlier modelled charges, and independent daily earned-premium checks. It is deliberately not a replacement for the source-based projection, because recording timestamps are not available in the original book.
