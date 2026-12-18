# Offline backup and recovery

Export a trusted audit checkpoint in the Integration centre and retain it separately from the database. Stop every writer before capture/copy (ensure the exported checkpoint represents the final stopped state). Keep the credential configuration and its audit key in a separately protected location. Copy a sealed history to a new path:

```sh
python -m insurflow.recovery audit.db backup.db --access-config credentials.json --checkpoint checkpoint.json --offline
python -m insurflow.recovery backup.db restored.db --access-config credentials.json --checkpoint checkpoint.json --offline
```

The command opens the source read-only, uses SQLite's backup API, checks database integrity and verifies the keyed chain against the exact retained checkpoint. A valid shorter prefix is rejected. Existing destinations are never overwritten; failed copies are removed. Recovery does not switch or start a workspace. After independently checking the restored copy, the owner can explicitly start a workspace using that path and the original source revision, customer count and seed. Preserve the original database and checkpoints.

This is an offline local operation, not automated backup, encryption, external key storage or a disaster recovery SLA. The operator assertion that writers are stopped is not enforced; a moving source can produce a different head and be rejected. A killed copy may leave a partial destination, which must not be used until independently verified. Windows file ACLs are the operator's responsibility.
