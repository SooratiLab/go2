# Go2 Jetson provisioning

Reproducible inspection, configuration and recovery planning for the Jetson
installed in each Unitree Go2. The project keeps common configuration in
Ansible, while values tied to a particular dog or sensor live in inventory.

This repository is the operator entry point for debugging setup differences,
applying reviewed configuration and recovering a dog when a Jetson image must
be replaced. The immediate hardware goal is a safe JetPack 6.2.2 pilot on Dog
2. Dog 1 is not consistently available and remains outside that experiment.

Ansible provisioning starts from a bootable Jetson with the `unitree` account
reachable over SSH. Recovery-mode backup and JetPack flashing are documented
as part of the same maintenance lifecycle, but use a separate destructive
boundary so an ordinary provisioning command cannot rewrite QSPI firmware or
storage.

Choose the required workflow before connecting a dog:

| Goal | Start here |
|---|---|
| Inspect one dog without changing it | `scripts/audit-dog` below |
| Preview or apply one managed setting | "First provisioning stages" below |
| Understand configuration reset and recovery levels | [Maintenance lifecycle](docs/maintenance-lifecycle.md) |
| Back up, reimage or upgrade JetPack | [JetPack upgrade and recovery](docs/jetpack-upgrade.md) |

The JetPack document proposes Dog 2 as the sole JetPack 6.2.2 pilot. Dog 1 is
often in active research use and must not be audited, rebooted, provisioned or
flashed without a separately approved maintenance window.

The current tools validate policy, cache pinned NVIDIA inputs and prepare the
build host. They do not claim that Dog 2 has been backed up or flashed. The
backup, recovery-mode identification, flash and post-flash acceptance gates in
the runbook must all be recorded before the pilot is considered complete.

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
  provision.yml            guarded single-stage provisioning entry point
roles/
  preflight/               target and inventory safety checks
  identity/                hostname, timezone and NTP
  access/                  additive SSH public-key installation
  wifi/                    guarded NetworkManager profile configuration
scripts/
  audit-dog                guarded wrapper for auditing one dog
  cache_jetpack_archives.py resumable, verified NVIDIA archive cache
  check_jetpack_readiness.py offline source and build-host validator
  provision-dog            check/apply wrapper for one provisioning stage
playbooks/templates/
  audit-report.md.j2       local Markdown report produced by the audit
docs/
  maintenance-lifecycle.md check, configure, reset and recovery boundaries
  jetpack-upgrade.md       destructive upgrade/backup/restore runbook
jetpack/releases/
  6.2.2.json               pinned carrier-image source and safety policy
```

The carrier-specific image source is maintained separately in
[`legion1581/unitree-jetpack`](https://github.com/legion1581/unitree-jetpack).
Keep it in a separate checkout rather than copying its destructive executor
into this repository. Pass its path explicitly so a provisioning command
cannot select an unrelated directory by convention. Verify the selected
source, host, and dog policy without running any upstream code:

```bash
python3 scripts/cache_jetpack_archives.py \
  --release 6.2.2 \
  --source /path/to/unitree-jetpack
python3 scripts/check_jetpack_readiness.py \
  --dog dog2 \
  --release 6.2.2 \
  --source /path/to/unitree-jetpack
```

Both commands must run as a regular user. The cache helper validates the
checkout, downloads only from NVIDIA into resumable `.partial` files, and
renames an archive only after its size and digest match the manifest. It never
extracts or executes downloaded content. A passing readiness result permits
only local BSP preparation. It does not put a Jetson in recovery mode or
authorise backup, restore or flash.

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

Build the pinned controller image once:

```bash
scripts/build-control
```

The image contains Python 3.13, `ansible-core` 2.19.11 and the repository
linters. This Ansible release still supports the Python 3.8 interpreter on
the current JetPack 5 dogs. Nothing is installed into the laptop's system
Python. The build records the invoking user's numeric UID and GID in the
controller so SSH and generated artifacts work without running the container
as root. Rebuild the image when using the checkout from a different local
account. The Python base image is pinned by digest and the complete dependency
set is recorded in `requirements-controller.lock`. The image copies a
digest-pinned `uv` binary solely for installing that lock; `uv` does not
manage the laptop's Python or become part of the controller requirements.

Run an audit by naming exactly one inventory dog and its reachable address:

```bash
scripts/audit-dog dog1 192.168.123.18
```

If the initial image accepts only a password, let the wrapper prompt on the
laptop and create a short-lived authenticated SSH socket:

```bash
scripts/audit-dog dog1 192.168.123.18 --ask-pass
```

The password is not passed into the controller or written to disk. The socket
is closed when the audit finishes.

The wrapper refuses unknown dog names and the playbook refuses to run against
more than one host. It reads system state and writes
`artifacts/dog1-audit.md` on the laptop; it does not alter the Jetson.
Credential-like values in Netplan files are redacted before they enter the
report. A Netplan file that cannot be parsed safely is omitted rather than
copied verbatim. Failed diagnostic commands include their standard error and
exit status so missing software can be distinguished from insufficient access.
Audit schema 5 also records device-tree compatibility/source identifiers,
NVIDIA boot-control state, UEFI entries, persistent filesystem identifiers and
installed Jetson packages. These are evidence for upgrade planning, not enough
on their own to select a recovery-mode flash configuration.

The same command can later use a verified Tailscale MagicDNS name:

```bash
scripts/audit-dog dog1 go2-dog1
```

Before a live audit, load the intended SSH key into the laptop's agent:

```bash
ssh-add ~/.ssh/id_ed25519
ssh -o HostKeyAlias=go2-dog1-direct unitree@192.168.123.18
```

The controller forwards `SSH_AUTH_SOCK` and mounts only the laptop's
`known_hosts` file read-only. Private keys are not copied into the image.

## Wi-Fi throughput checks

Run comparable Wi-Fi tests only when the Jetson has no package download,
Docker build or other background transfer. The benchmark records the active
route and access point, driver power parameters, ping results, download rate
and TCP retransmission counters in the ignored `artifacts/wifi/` directory. It
also records the saved profile policy, nearby BSSIDs, regulatory domain,
resolver, USB topology and USB runtime-power state:

```bash
scripts/wifi-benchmark dog2 192.168.123.18
```

The defaults are `wlan0` and three trials. An interface and trial count can be
provided explicitly:

```bash
scripts/wifi-benchmark dog2 192.168.123.18 wlan0 3
```

Keep a verified direct Ethernet SSH connection open before testing another
SSID, BSSID, driver option or kernel module. The benchmark is read-only, but
changing the network under test is a separate mutating operation and needs a
recovery path.

Dog 2's installed `8821au` driver is unreliable on the local 5 GHz DFS radio
despite strong signal. The same profile has been validated at more than
5 MB/s over a sustained 50 MB transfer when constrained to 2.4 GHz. Keep BSSID
selection automatic so the machine can still roam between access points:

```bash
sudo nmcli connection modify SOTON-IoT \
  802-11-wireless.bssid "" \
  802-11-wireless.band bg
sudo nmcli connection up SOTON-IoT ifname wlan0
```

Verify both the saved profile and active frequency:

```bash
nmcli -f 802-11-wireless.bssid,802-11-wireless.band \
  connection show SOTON-IoT
iw dev wlan0 link
```

Remove the workaround with `sudo nmcli connection modify SOTON-IoT
802-11-wireless.band ""`. Do not stage a replacement kernel module unless the
2.4 GHz path also fails or a future requirement specifically needs 5 GHz.

## Temporary maintenance internet gateway

The laptop can temporarily route one Jetson's downloads through its own Wi-Fi
connection over direct Ethernet. This is intended for provisioning and image
builds when the Jetson's USB Wi-Fi is unreliable. Check the site's network
policy before sharing an authenticated campus connection.

Preview the exact scope and Dog-side commands first. These interface names are
the ones observed on the current laptop and must be checked again before use:

```bash
scripts/maintenance-gateway plan wlp59s0 enx0c379682287f
```

Start laptop forwarding only after confirming that the dog-facing interface
has `192.168.123.10/24` and direct SSH to `192.168.123.18` works:

```bash
sudo scripts/maintenance-gateway start wlp59s0 enx0c379682287f
```

The helper permits and masquerades only source `192.168.123.18/32` between the
named interfaces. It saves the previous IPv4 forwarding state under `/run`
and creates dedicated firewall chains so cleanup does not rewrite unrelated
Docker or host firewall rules. If startup fails partway through, it removes
its partial changes before returning. It also reads the active IPv4 DNS
servers from the laptop's internet interface. Public resolvers may be blocked
on managed networks, so the Jetson must use the same resolvers as the laptop.

Run the commands printed by `start` on the Jetson. They schedule 20-minute
route and DNS rollbacks before adding a temporary metric-25 default route
through `192.168.123.10` and a route-scoped DNS override. The existing Wi-Fi
default and the more-specific Go2 and LiDAR Ethernet routes remain present.
Verify `ip route get 1.1.1.1`, DNS and a bounded download before starting a
package operation.

At the end of maintenance, remove the temporary route on the Jetson first,
then restore the laptop:

```bash
sudo scripts/maintenance-gateway stop
```

`sudo scripts/maintenance-gateway status` displays the saved state and active
chains. A laptop reboot also clears the runtime firewall and forwarding state,
but it is not a substitute for removing the Jetson's temporary route; the
timed rollback exists for that failure case.

### No-root proxy fallback

Proxy-aware tools can use the laptop connection without laptop sudo or any
route, resolver or firewall changes. Open a loopback-only reverse SOCKS tunnel
from the laptop and leave the command running:

```bash
ssh -N -R 127.0.0.1:1080 \
  -o ExitOnForwardFailure=yes \
  -o HostKeyAlias=dog2-direct \
  unitree@192.168.123.18
```

Verify the path on the Jetson before using it for packages:

```bash
ss -ltn | grep 127.0.0.1:1080
curl --proxy socks5h://127.0.0.1:1080 \
  -o /dev/null -w 'speed=%{speed_download}B/s\n' \
  'https://speed.cloudflare.com/__down?bytes=10000000'
```

Pass the proxy only to the current apt invocation. Using `socks5h` also sends
DNS lookups through the laptop, avoiding managed-network DNS restrictions:

```bash
sudo apt-get \
  -o Acquire::http::Proxy=socks5h://127.0.0.1:1080 \
  -o Acquire::https::Proxy=socks5h://127.0.0.1:1080 \
  -o Acquire::Retries=3 update
```

Stop the laptop SSH command with Ctrl-C when the operation finishes. The proxy
is not saved on the Jetson. This method works well for apt, curl and other
proxy-aware clients; use the NAT gateway for Docker daemon pulls or workflows
that need transparent routing. Dog 2 sustained 11.2-11.6 MB/s through this
tunnel in three 10 MB tests, while an apt batch fetched 13.4 MB in six seconds.

## Offline Wi-Fi driver candidate

Prepare the pinned `8821au` candidate while the laptop has a reliable internet
connection:

```bash
scripts/prepare-wifi-driver
```

The helper checks out commit
`3a7cdb591b64d99d2670e455bde67c8ab338525b` from the adapter's upstream
driver repository and creates
`artifacts/offline/8821au-3a7cdb5.bundle`. The ignored bundle contains complete
Git history through that commit and can be transferred over direct Ethernet:

```bash
scp artifacts/offline/8821au-3a7cdb5.bundle \
  unitree@192.168.123.18:~/
```

Do not install the candidate merely because the bundle is available. First
test alternate BSSIDs and an independent hotspot, then test the existing
module with its internal power management disabled. A driver test must retain
the original module and use the staged `updates/` path so rollback does not
depend on another download.

Run all offline checks with:

```bash
scripts/check
```

## First provisioning stages

Copy the public-key example into the ignored local inventory and replace its
placeholder before running the access stage:

```bash
cp inventory/group_vars/local.example inventory/group_vars/local.yml
```

Every provisioning stage defaults to Ansible check mode and requires a
previous audit report:

```bash
scripts/provision-dog dog1 192.168.123.18 identity
scripts/provision-dog dog1 192.168.123.18 access
```

Review the diff, then repeat one stage with `--apply`:

```bash
scripts/provision-dog dog1 192.168.123.18 identity --apply
```

The initial stages intentionally have a narrow scope:

- `identity` sets the inventory hostname, `Europe/London` timezone and NTP.
- `access` adds public keys without removing existing keys or disabling
  password authentication.
- `wifi` verifies the USB adapter, loaded driver and interface before creating
  or updating the managed NetworkManager profile. It requires direct Ethernet,
  clones an existing profile, and schedules a ten-minute rollback before
  changing wireless identity or radio policy.

Applying a privileged provisioning stage prompts for the target account's
sudo password. The Wi-Fi check path is read-only and does not use sudo. Run it
over direct Ethernet first:

```bash
scripts/provision-dog dog2 192.168.123.18 wifi
```

If the profile already exists, apply the reviewed policy without loading Wi-Fi
credentials:

```bash
scripts/provision-dog dog2 192.168.123.18 wifi --apply
```

On a freshly flashed Jetson, create and encrypt `inventory/secrets.yml`, then
allow the stage to read it only for the profile-creation run:

```bash
scripts/provision-dog dog2 192.168.123.18 wifi \
    --apply --ask-vault-pass
```

Add `--ask-pass` to any of these commands when the Jetson still uses
password-only SSH. The wrapper opens a host-side SSH control socket so the
rootless controller never handles or stores the SSH password.

The Wi-Fi stage does not install a kernel module or reboot the Jetson. If the
USB adapter is present but `wlan0` is absent, stop and use the pinned offline
driver candidate after verifying matching kernel headers.

Wired networking, Tailscale, Docker and application roles remain separate
stages with their own recovery and validation requirements.

## Encrypted secrets

Create the ignored Ansible Vault only when a stage first needs credentials:

```bash
scripts/create-vault
```

The command copies the tracked placeholder structure, immediately encrypts
it, and removes the working copy if encryption fails. Edit it later with:

```bash
scripts/edit-vault
```

Use a one-use, short-lived, tagged Tailscale auth key. The vault password,
Wi-Fi passwords and auth key must not appear in shell scripts, inventory,
commit history or Docker images. The repository's `.dockerignore` excludes
all recognised secret and local-inventory paths from the controller build
context.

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
