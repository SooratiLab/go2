# Go2 Jetson provisioning

Reproducible post-flash setup for the Jetson installed in each Unitree Go2.
The project keeps common configuration in Ansible, while values tied to a
particular dog or sensor live in inventory.

Flashing JetPack is deliberately out of scope. A flash rewrites the Jetson's
firmware and storage and must follow the separate, hardware-specific recovery
runbook. This repository starts from a bootable Jetson with the `unitree`
account reachable over SSH.

## Safety model

Provision one dog at a time over a verified maintenance connection.

- Both existing dogs use `192.168.123.18` on their isolated internal Ethernet
  network. Never target both inventory entries at that address in one run.
- No playbook should start navigation, teleoperation or actuation by default.
- Secrets do not belong in Git. Wi-Fi credentials and Tailscale enrolment keys
  must be supplied at run time or through an encrypted secret store.
- Run the read-only audit before applying configuration. Preserve its report
  with the maintenance record for that dog.
- Confirm key-based SSH works before changing passwords or SSH policy.

## Repository layout

```text
inventory/
  group_vars/all.yml       settings shared by every dog
  host_vars/dog1.yml       identity and attached-sensor facts for Dog 1
  host_vars/dog2.yml       identity and attached-sensor facts for Dog 2
  hosts.yml                Ansible host groups
playbooks/
  audit.yml                read-only collection of the current machine state
scripts/
  audit-dog                guarded wrapper for auditing one dog
templates/
  audit-report.md.j2       local Markdown report produced by the audit
```

Generated reports are written to `artifacts/`, which is ignored because the
reports contain machine and network details.

## Initial connection

Connect a laptop directly to one dog and assign the laptop an address such as
`192.168.123.10/24`. Verify the SSH host key interactively before using
Ansible:

```bash
ssh unitree@192.168.123.18
```

Every dog has a different SSH host key despite sharing the maintenance
address. The audit wrapper gives each dog a distinct OpenSSH `HostKeyAlias`,
so their keys can coexist in `known_hosts`.

Install `ansible-core` in an isolated environment on the control laptop. The
exact supported version will be pinned before mutating playbooks are added;
the controller and Jetson Python support matrix must both be checked when it
is selected.

Run an audit by naming exactly one inventory dog and its reachable address:

```bash
scripts/audit-dog dog1 192.168.123.18
```

The wrapper refuses unknown dog names and the playbook refuses to run against
more than one host. It reads system state and writes
`artifacts/dog1-audit.md` on the laptop; it does not alter the Jetson.

The same command can later use a verified Tailscale MagicDNS name:

```bash
scripts/audit-dog dog1 go2-dog1
```

## Addressing model

The common wired addresses are safe only because each dog's Ethernet network
is physically isolated:

| Purpose | Jetson address |
|---|---|
| Go2 internal network and direct maintenance | `192.168.123.18/24` |
| Livox MID-360 host interface | `192.168.1.50/24` |

Neither wired subnet should install a default route or DNS server. Internet
traffic must continue to use Wi-Fi.

Wireless identity and the LiDAR device address are per-dog inventory values.
The LiDAR address follows the physical sensor, not the robot; update inventory
if sensors are swapped.

## Development order

Provisioning roles will be added in small, independently verifiable stages:

1. Read-only inventory and validation.
2. Host identity, time synchronisation and SSH keys.
3. Wired routing with a tested rollback path.
4. Wi-Fi driver and NetworkManager profiles.
5. Tailscale enrolment.
6. Docker and NVIDIA container support.
7. Pinned application repositories and per-dog configuration.
8. Reboot validation and a non-actuating ROS/LiDAR smoke test.

Each stage must document its expected state, failure symptoms, verification
command and rollback path before it is allowed to change a dog.
