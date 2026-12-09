# Diverse workload and recovery

Run `python -m insurflow.diverse_workload --waves 6 --contacts 240 --output diverse-workload.json`. Each wave sends four distinct planning requests, one overview read and one sealed integration write concurrently. Admitted calculations must return distinct, valid evidence fingerprints. Controlled 503 responses must include retry guidance; rejected requests are retried after the burst and the advised delay. Each wave also records and repeats one plan, verifies duplicate prevention and checks cache bounds. The final sealed chain must contain two records per wave.

This tests a finite burst workload and recovery, not a sustained open-loop production load. Individual latency excludes backoff; total duration includes it. All requests share one local synthetic account. The application still has unbounded HTTP handler threads and some modelling routes are outside calculation admission. No SLA or enterprise scalability claim is warranted.
