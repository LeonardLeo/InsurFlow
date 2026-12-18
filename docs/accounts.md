# Local account lifecycle

Credential administration is an offline operating-system owner task, not an HTTP administrator endpoint. Stop every process using the credential file before making changes. Inspect the revision with the status command. The add, reset and disable commands require the expected file revision and explicit offline confirmation. They prompt for passwords and do not print hashes, salts or the audit key.

```sh
python -m insurflow.accounts credentials.json status
python -m insurflow.accounts credentials.json add newanalyst --role analyst --expected REVISION --offline
python -m insurflow.accounts credentials.json reset newanalyst --expected REVISION --offline
python -m insurflow.accounts credentials.json disable newanalyst --expected REVISION --offline
```

Use the newly reported revision after each operation. A cooperating administrator lock prevents concurrent CLI edits, and the file is replaced atomically in the same directory after validation. The original audit key is retained. Disabled identities remain reserved, cannot authenticate and cannot be reset or reused. Existing roles are immutable to preserve historical identity semantics. The final enabled account cannot be disabled.

Running workspaces do not reload credentials. Restarting invalidates their process-local sessions; an offline confirmation is an operator assertion, not an enforced process check. A stale admin-lock after a crash requires owner investigation before removal. POSIX owner permissions are checked, but Windows ACL enforcement and malicious OS-owner access are outside scope. No MFA, remote provisioning, key rotation, live session revocation or enterprise identity integration is provided.
