# Joint investment and policy billing

## Decision logic

The servicing dataset records phone starts and digital fallback contacts. The current generator contains at most one represented phone contact per case. A targeted intervention is applied to eligible recorded failures using paired random draws. The simulated avoided-contact fraction is divided by all represented contact cases, then multiplied by the declared share of the contact centre queue that the servicing sample represents. This is an assumed transfer, not a linkage by customer or policy ID. Independent paired random numbers thin the same queue arrivals for both digital alternatives. The remaining contacts retain their original simulated arrival, handling and patience values.

Four strategies are compared. The current and staffing-only strategies use unchanged demand. The digital and combined strategies use the same diverted demand. First-year expenditure includes shift staffing and overtime costs, one-time investment, twelve months of technology costs and separately costed review time. Released handling capacity is not monetised again. The model extrapolates a representative shift; it cannot predict the timing of actual staffing savings. The support and other cohort outcome screen applies to the original servicing sample, not the entire queue. The illustrative tolerance is 0.1 percentage points; it is not a regulatory requirement or automatic approval.

Peak profiles allocate the fixed total contact count to four equal-duration bands. Uniform: 25/25/25/25%; morning peak: 45/30/15/10%; split peak: 35/15/15/35%. Customer patience and handling durations are independent exponential draws. Constant staffing, single skill, no breaks, no transfers, and no repeat attempts are assumed. Percentile ranges describe conditional simulation variability only.

## Policy and billing projection

Original term dates, premium and source payments come from the validated fictional book. Accepted renewal offers project one successor term at the same premium. The projection is explicitly separate from source API records. It does not recreate changes to cover or policy versions within a term. Instalments use equal-length time bands rather than calendar-month due dates, with integer-pence rounding allocated to the final instalment. A cancellation adjustment aligns net billed premium to a simple daily pro-rata amount. This does not model tax, fees, premium finance, refunds or real insurer-specific rules. All payments beyond the original first instalment are assumed paid. The validator checks source receipt identity, term ownership, predecessor continuity, invoice relationships and assumed receipts.

The billing identity is net billed minus collected = outstanding minus credits. The report combines original and projected terms; it must not be interpreted as observed revenue. The UI previews only the first 20 terms and 30 invoices. It is a research model, not a financial ledger for production use.
