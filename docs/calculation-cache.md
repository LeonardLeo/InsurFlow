# Deterministic calculation reuse

The guided planning and roster search endpoints share a process-local bounded cache. It uses canonical JSON for a request key and separate namespaces for the two calculations. Each server instance owns a cache for its fixed dataset, model and seed. No raw pilot observations, authentication decisions, audit records or user credentials are cached. Changing a source requires a new server.

Identical concurrent requests join the in-progress calculation. A completed result is stored as immutable JSON bytes and decoded for each caller. Only successful results are retained. At most 16 completed results or 8 MB of response bytes are retained, with least-recently-used eviction. These are payload limits rather than process memory limits. At most two distinct calculations and 12 joining requests per calculation are admitted; other callers receive HTTP 503 with Retry-After. Other routes are not protected by this specific admission mechanism.

The server authenticates and authorises every request before reuse and checks again after expensive work. Recording still verifies the supplied fingerprint and goes through the normal audit transaction. A cached preview is not a cached recording or permission. The cache is intentionally local, ephemeral and synthetic-only. It is not distributed coordination or a production load limiter.
