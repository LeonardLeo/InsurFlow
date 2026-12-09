# Synthetic source interchange v1

A portable JSON envelope has five fields: schema (insurflow-interchange-v1), classification (synthetic-only), manifest, book, package_id. The manifest uses the existing versioned snapshot contract and includes all eight ordered table digests and counts. package_id is the SHA-256 canonical JSON fingerprint of the envelope excluding itself. The importer checks the envelope, content, strict row fields, identifier shape, types, dates, categorical values and supported relationships before exposing the existing pinned pagination contract. Unknown fields are rejected; no names, addresses, account numbers or free-text fields are permitted. This cannot establish that a producer truly generated synthetic data; source owners remain responsible for classification.

The canonical encoding uses Python json.dumps with sorted keys, compact separators, ASCII escaping and non-finite numbers forbidden. Array order is significant. The source contract is intentionally narrower than an insurer's administration system: one policy per purchased quote, one renewal offer per policy, no repeated retries, no real contractual event history. See insurflow/interchange.py for the field and category inventory. The hand-authored reference fixture in tests/test_interchange.py does not use the original generator.

```sh
python -m insurflow.interchange generate synthetic-book.json --customers 1000
python -m insurflow.interchange verify synthetic-book.json
python -m insurflow.revisions local-registry.db stage --source-file synthetic-book.json
python -m insurflow.workspace --demo --source-file synthetic-book.json
```

For registry activation, inspect the staged revision and use the existing expected-revision switch. Files are limited to 50 MB and are never written over by the generator. Digests are not signatures, identity proof or evidence of real source completeness. No live Guidewire or other insurer connectivity is implied. Do not import real records.

The installed-wheel acceptance exercise uses a separately constructed 120-customer book with independently calculated canonical digests, without calling the source generator or envelope builder. It checks direct file import, registry activation and the actual HTTP workspace. The integration API and source integrity panel identify the adapter and, for direct portable files, the package fingerprint. A registry retains snapshot identity rather than the original portable envelope identity. Servicing events remain locally generated and are not supplied by this contract.

The portable source explicitly supports one original initial instalment per policy, at policy inception, with the existing optional linked retry. Multiple unrelated initial or later payments would be misrepresented by the current first-instalment projection and are rejected. Scheduled terms shorter than 12 days are also rejected before staging.
