# Go2 Jetson maintenance lifecycle

This repository separates routine inspection and configuration from recovery
operations that can make a Jetson unbootable. Start by choosing the least
destructive workflow that can solve the problem.

| Need | Workflow | Changes the dog? | Current support |
|---|---|---:|---|
| Record what is installed and running | Audit | No | Implemented |
| Preview a desired configuration | Provision in check mode | No | Identity, access and Wi-Fi implemented |
| Reconcile a known setting | Provision one stage with `--apply` | Yes, bounded | Identity, access and Wi-Fi implemented |
| Undo one managed setting | Stage-specific rollback | Yes, bounded | Wi-Fi rollback implemented; other stages remain open |
| Recover a bootable but damaged installation | Restore configuration or re-run stages | Yes | Partially implemented |
| Replace the operating system or JetPack generation | Recovery-mode backup and reimage | Erases firmware/storage | Runbook only; no flash executor yet |

"Reset" must name one of these operations. It should never be a synonym for
an unrestricted cleanup script. Re-running an idempotent provisioning stage is
the normal reset for managed configuration. Reimaging is the last resort or a
planned operating-system migration.

## Common operator sequence

1. Identify the physical dog and confirm that it is available for maintenance.
2. Connect to exactly one dog and verify its SSH host key.
3. Run a fresh audit and preserve the report.
4. Compare observed state with inventory. Correct inventory mistakes before
   changing the dog.
5. Run only the required provisioning stage in check mode.
6. Review the diff, preconditions, rollback and verification steps.
7. Apply that one stage and audit again.

The current commands are:

```bash
scripts/audit-dog dog2 192.168.123.18
scripts/provision-dog dog2 192.168.123.18 wifi
scripts/provision-dog dog2 192.168.123.18 wifi --apply
scripts/audit-dog dog2 192.168.123.18
```

Both existing dogs use `192.168.123.18` on physically separate internal
networks. An address is not proof of identity. Never connect both direct
networks while using that address.

## Adding a new dog

Do not copy a current host file and immediately apply it. First allocate a new
inventory name, hostname, Wi-Fi MAC and field address, then record the actual
Jetson module/carrier identifiers and attached LiDAR serial/address. Run the
audit before enabling any mutating stage. Values that follow removable
hardware, especially the MID-360 address, must be rechecked after a swap.

New stages should follow the same contract:

- explicit preconditions;
- check mode that is genuinely non-mutating;
- backup before replacement;
- narrow apply scope;
- positive verification;
- a tested rollback that does not require internet access;
- no motion or actuation side effects.

## Fleet safety

Dog 1 is often used by other researchers. Treat it as unavailable unless its
current operator agrees to a maintenance window. A Dog 2 result can inform the
design but cannot authorise applying Dog 2's network, storage or flashing
assumptions to Dog 1.

The first operating-system migration should therefore use Dog 2 only. Dog 1
remains on its current image until Dog 2 has completed backup, restore
readiness, reimage, provisioning, reboot and non-actuating application tests,
and until Dog 1 has a separate fresh audit.

See [JetPack upgrade and recovery](jetpack-upgrade.md) for the destructive
workflow and its additional gates.
