# Local connection admission and transport deadlines

The loopback workspace admits at most 24 simultaneous connections by default (range 2–64). Excess connections receive HTTP 503 with Retry-After: 2 before a handler thread starts. The listen backlog is 32. An inactivity timeout (default 5 seconds, range 0.1–30) bounds stalled socket reads and writes.

A separate transport lifetime timer (default 120 seconds, range 0.1–600) begins when an admitted handler thread starts. It shuts down both directions of the socket even if a client keeps trickling bytes. The deadline_expired counter counts expired transports, not cancelled jobs. The handler keeps its admission slot until it actually exits; its timer is cancelled and joined before slot release. Server shutdown continues to wait for admitted handlers before closing the audit store.

Run with `--connection-limit 24 --idle-timeout 5 --connection-deadline 120`. The independent calculation cache keeps its existing limits. Both demo and authenticated modes use the same transport policy.

A transport timeout is not a CPU deadline, process isolation, rollback or cancellation mechanism. An already-started calculation or sealed write can finish after the client loses its connection. Before retrying a write, reconcile the record using its evidence identity; a timeout does not establish that a write failed. No reserved read lane, production load balancer, network deployment or SLA is implied.

Regression tests cover capacity rejection and recovery, inactivity, continuous trickle despite the inactivity window, successful requests after expiry, invalid settings, and a running handler retaining its slot after transport expiry.
