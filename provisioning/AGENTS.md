# Provisioning project guidance

## Scope

- Keep read-only audit, bounded provisioning, and destructive recovery as
  separate workflows.
- Put per-robot values in inventory and shared policy in roles.
- Playbooks must be idempotent. A repeated run should make no change or explain
  precisely why it cannot proceed safely.

## Hardware and secrets

- Target exactly one physically identified robot. The shared direct address
  `192.168.123.18` is not proof of identity.
- Network changes need a verified recovery connection and a rollback path.
- Do not flash, reboot, rotate credentials, or remove working access unless the
  operation is explicitly authorised.
- Never commit Wi-Fi credentials, enrolment keys, private keys, decrypted vault
  data, audits, backups, or machine-specific inventories.

## Verification

- Run `scripts/check` for maintained lint, syntax, policy, and unit checks.
- Every mutating stage needs stated preconditions, expected state, positive
  verification, and rollback instructions.
- Keep carrier BSP executors in their external project. Provisioning may verify
  a pinned checkout but must not hide a destructive upstream command inside a
  routine configuration path.
