# Intraday workforce methodology

The roster workbench compares two explicit rosters across 20 paired synthetic eight-hour operating days. Each roster permits one to six teams and at most 80 agents. Teams may serve home, motor or both products. Start and end minutes are relative to 08:00; the 480-minute horizon ends at 16:00. A break of zero duration means no scheduled break. The baseline and proposal share identical generated arrivals in each replication. Demand is a fixed daily count, a selected four-band profile, a home share and independent exponential handling and patience distributions. No actual contact centre observations are used.

## Routing and cost

Contacts are considered in arrival order (identifier breaks ties). The earliest compatible available start is selected; dedicated agents are preferred over flexible agents only when starts tie. Calls cannot begin during scheduled breaks or at or after shift end. A call can continue through a break or beyond shift end. Missed break time is not recovered; it is counted as additional paid time, as is overtime. These are explicit modelling conventions rather than labour rules. Contacts that cannot start within patience or before any compatible shift ends are classified as abandoned. This includes closing-time unserved contacts. The model does not simulate transfers, repeat calls, priorities, absence or heterogeneous agent productivity.

The planned coverage chart is the time-weighted average of scheduled availability within each half-hour. Interval service metrics use arrival time, not answer or completion time. All offered contacts are included in service level. Abandoned contacts count as failures. Costs include scheduled paid minutes, missed unpaid break minutes and overtime at the same base hourly rate. No additional premiums, overheads or employment terms are assumed.

## Decision screen

The proposal must meet the lower fifth-percentile service and upper 95th-percentile abandonment thresholds for the whole operation and each skill group. A group with missing denominators in any replication cannot pass. The paired upper 95th-percentile daily cost change and upper missed-break threshold must also pass. No positive screen authorises a staffing change. The simulation percentiles are conditional on the assumed data-generating process, not statistical confidence bounds for an actual contact centre.

The default rosters have identical agent counts and scheduled paid minutes; the proposal staggers the three team breaks. Users can change the team mix and shifts. The workbench is intentionally separate from the existing investment engine's constant-staffing model; the results cannot be substituted into that model without additional integration. Reports retain demand, both rosters, gates, seed, runs, aggregate and interval results, limitations and a canonical content fingerprint. The browser exports original server JSON.

The editor converts clock times into minutes relative to 08:00. The report also retains per-team workload, paid time, missed breaks and utilisation, and paired differences in service and abandonment (percentage points), served contacts and paid time. The editor collapses after a successful run so results can be examined without scrolling through the inputs.
