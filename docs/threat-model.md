# Local research workspace threat model

## Scope and assets

The workspace binds to loopback, uses fictional insurance records, and is intended for a single trusted operating-system owner. Protect credentials and the audit key, session tokens, source snapshot identity, evidence history, and the availability of bounded analytical requests. Secure mode separates analyst, reviewer and viewer accounts; demo mode has no authentication and is explicitly unsealed. Do not expose either mode to a network or feed it actual customer records.

## Trust boundaries and verification

| Boundary / threat | Implemented control | Evidence / remaining risk |
| --- | --- | --- |
| Browser to local HTTP / cross-origin or DNS rebinding | Exact loopback Host, Origin checks on writes, JSON-only POST, ambiguous framing and duplicate JSON rejection | Raw HTTP tests. Local processes may still access demo mode. |
| User to session / credential guessing or theft | PBKDF2 salts, owner-only config, short-lived hashed tokens, HttpOnly and SameSite cookies, process-wide failure limit | Session, role and login tests. No TLS, MFA, central identity or distributed rate limit. |
| Session to calculation / unauthorized reuse | Authorise before and after guided calculation; cache contains only deterministic report bytes | Cached role checks and logout during in-flight record test. A session can still change between the final check and transaction; not atomic revocation. |
| Calculation to availability | Limited completed results, bytes, active keys and joiners for guided planning and roster search | Cache admission tests and authenticated workload benchmark. Other analytical routes and HTTP threads are not covered by these limits. |
| Source to workspace / altered or incomplete source | Validate relationships, snapshot content digests, pinned revision, owner-operated activation | Synthetic source and rollback tests. No external attestation or live insurer connection. |
| Analyst to evidence / tampering or duplicate write | Keyed chain, transaction-based deduplication, parent-filtered history, retained checkpoint | Concurrency and corruption tests. An owner with the key can re-seal altered records; checkpoint must be retained independently. |
| Reviewer to decision / self-review or conflicting observations | Separate roles, author checks, tied pilot set, stale-review detection | Authenticated review tests. Local accounts do not establish independence of people or actual observations. |
| Evidence to exported brief / markup injection | Escape interpolated HTML fields and provide canonical fingerprints | HTML escaping and export tests. Fingerprint is not a digital signature for an external recipient. |

## Unresolved security requirements

A production service needs managed identities, account provisioning and revocation, secret rotation, secure transport, network and process isolation, total request and compute budgets, external audit anchors, data retention/access policy, observability, backups, vulnerability review and an independently conducted penetration test. The current architecture makes no such claim. These are explicit acceptance gaps, not features awaiting a cosmetic change.

Offline account administration now supports revision-checked addition, password reset and permanent disablement, preserving the existing audit key and reserved identities. It requires all workspaces using the file to be stopped and restarted. It does not implement live identity administration or atomic online revocation. See [account lifecycle](accounts.md).
