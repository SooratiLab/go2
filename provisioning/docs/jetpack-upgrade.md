# JetPack upgrade and recovery

This runbook covers the lifecycle around replacing a Go2 companion Jetson's
operating system. It does not authorise a flash by itself. Recovery mode,
partition backup and flashing require physical access to one explicitly
identified dog, stable external power, an approved maintenance window and a
separate Ubuntu host.

Ordinary Ansible roles begin after the Jetson boots and is reachable. The
carrier-specific [`legion1581/unitree-jetpack`](https://github.com/legion1581/unitree-jetpack)
project prepares NVIDIA's `Linux_for_Tegra` tools with Go2 carrier DTBs and
root-filesystem changes. Keeping that executor in a separate checkout prevents
a normal configuration command from rewriting QSPI firmware or the root disk.

## Selected migration target

The proposed Dog 2 pilot target is JetPack 6.2.2 with Jetson Linux 36.5:

- Ubuntu 22.04 root filesystem;
- Linux 5.15;
- production JetPack 6 release for the Orin family;
- native ROS 2 Humble host support, while application containers remain the
  preferred dependency boundary.

NVIDIA now also supports Orin in JetPack 7.2, using Ubuntu 24.04 and Jetson
Linux 39.2. That is not the target for this migration because the current
control and LiDAR work is based on Humble. NVIDIA also documents that an Orin
Nano with older factory firmware must first reach the JetPack-6 UEFI/QSPI
generation before the JetPack 7.2 installation path. A controlled JetPack 6
migration therefore remains useful preparation for a later release.

Version references:

- [JetPack 6.2.2 release](https://developer.nvidia.com/embedded/jetpack-sdk-622)
- [JetPack release archive](https://developer.nvidia.com/embedded/jetpack-archive)
- [Jetson Linux 36.5 documentation](https://docs.nvidia.com/jetson/archives/r36.5/DeveloperGuide/)
- [Orin Nano JetPack 6 firmware update path](https://docs.nvidia.com/jetson/orin-nano-devkit/user-guide/update_firmware.html)

The provisioning release manifest pins `unitree-jetpack` commit
`d6939d8509321998d6da1b4c31049f0889fea478` from its `go2-r1` branch and hashes
the 6.2.2 scripts and DTBs. NVIDIA's 36.5 release page currently exposes a
"Release sha1sum hashes" link that resolves to the older 36.4.4 list. The
correct [36.5 hash file](https://developer.download.nvidia.com/embedded/L4T/r36_Release_v5.0/release/release_sha_hashes.txt)
is available in NVIDIA's 36.5 release directory, and both required SHA-1 values
are pinned in the manifest. Do not treat an archive's `BZh` header as an
integrity check, and do not silently replace 36.5 with a later 36.x or 39.x
release because SDK Manager offers it.

Run the offline gate as a regular user from this repository:

```bash
python3 scripts/check_jetpack_readiness.py \
  --dog dog2 \
  --release 6.2.2 \
  --source /path/to/unitree-jetpack
```

The validator reads files and Git metadata directly. It does not source the
upstream shell script, contact a dog, or invoke NVIDIA tools. It verifies the
cached NVIDIA archives in the selected checkout before permitting BSP
initialization and refuses a recovery-mode USB device during this offline
phase.

Populate that ignored cache through the manifest rather than by copying
unidentified tarballs into it:

```bash
python3 scripts/cache_jetpack_archives.py \
  --release 6.2.2 \
  --source /path/to/unitree-jetpack
```

The helper resumes into `.partial` files, accepts downloads only from NVIDIA,
and atomically installs each archive after its expected size and digest match.
It does not extract the archives or run upstream code.

## Do not confuse the repositories or computers

[`legion1581/unitree-jetpack`](https://github.com/legion1581/unitree-jetpack)
is the relevant carrier-image project. Its `go2-r1` branch supports JetPack
5.1.6, 6.2.2 and 7.2 on the Go2/R1 dock. For 6.2.2 it supplies Nano and NX DTBs,
the no-carrier-EEPROM MB2 setting, a static `192.168.123.18/24` profile on
`enP8p1s0`, and recovery Type-C host support.

[`legion1581/go2_firmware_tools`](https://github.com/legion1581/go2_firmware_tools)
manages Unitree robot firmware and Unitree partitions such as `pre-uboot`,
`uboot`, `boot` and `uni`. It requires modified Unitree firmware/root access.
It is not an NVIDIA Jetson BSP, NVMe, QSPI or JetPack backup tool and must not
be used as the rollback mechanism for this migration.

This runbook concerns only the NVIDIA companion Jetson. It must not update the
Go2 motor controller, Unitree main computer or robot firmware.

Do not run the upstream `backup`, `restore` or `flash` commands directly from
an operator checklist. At the pinned revision they accept no dog identity,
offer `--yes` to bypass confirmation, use the first NVIDIA USB device reported
by `status`, and assume board configuration `jetson-orin-nano-devkit` with
NVMe device `nvme0n1`. Provisioning must wrap these assumptions with exact
identity, single-device, empty-output-directory and confirmation-token gates.
The policy prohibits `--super`; the Go2 power rail and cooling have not been
qualified for its 40 W mode.

## Fleet rollout policy

Dog 2 is the sole proposed pilot. Dog 1 is frozen until all of the following
are true:

1. Dog 2 has a verified pre-flash backup and an independently recorded restore
   procedure.
2. Dog 2 boots JetPack 6 repeatedly and passes a fresh provisioning audit.
3. Direct Ethernet, Wi-Fi, Tailscale, Docker and the non-actuating LiDAR/control
   smoke tests pass.
4. Dog 1 receives its own current audit; do not infer its module, carrier,
   storage or interface layout from Dog 2.
5. Dog 1's current operator approves a maintenance window and its data owner
   approves the backup scope.

Never connect or flash two recovery-mode devices in the same operation. The
host must show exactly one NVIDIA APX/recovery USB device before a backup,
restore or flash command is allowed.

## Phase 0: authorisation and physical preparation

Record a maintenance ticket or lab note containing:

- dog inventory name and physical label;
- current operator/owner approval;
- date and bounded maintenance window;
- Jetson module and carrier P-numbers;
- current and target Jetson Linux releases;
- current root device and boot layout;
- backup location, required free space and retention owner;
- selected rollback image and restore command;
- person controlling power and recovery-mode access.

The dog must be standing safely with motion services stopped, controller in
hand, battery fitted and external power stable. Disconnect or explicitly
account for removable peripherals. Photograph cable and switch positions
before opening the enclosure.

## Phase 1: fresh read-only audit

Run the repository audit over direct Ethernet and preserve the report. The
flash-readiness audit must eventually include at least:

- module, carrier and compatible device-tree identifiers;
- `/etc/nv_tegra_release` and installed `nvidia-l4t-*` package versions;
- root filesystem source, filesystem type, UUID and capacity;
- complete `lsblk` partition map, including NVMe model and serial;
- UEFI boot entries and current boot/rootfs slot information where available;
- `/etc/nv_boot_control.conf` and boot-control tool output;
- network interfaces, Netplan/NetworkManager backends and routes;
- USB Wi-Fi device, driver path and kernel version;
- Docker images/volumes, enabled services and failed services.

Stop if the runtime identity cannot be reconciled with the physical module and
recovery-mode USB identity. "Orin Nano Developer Kit" is not sufficiently
specific to select a destructive board configuration.

Dog 2's schema-5 audit on 6 August 2026 reports module SKU `p3767-0003`, the
`p3768-0000` carrier path, TNSPEC `3767-300-0003`, boot storage `nvme0n1` and
root filesystem `nvme0n1p1`. Both bootloader slots report normal on L4T
35.3.1. These runtime facts match the Nano DTB and standard board/storage
settings in the pinned image source. They do not replace checking the physical
label and recovery-mode identity before a backup or flash.

## Phase 2: two independent backups

### Logical configuration export

Copy researcher-owned data and configuration into an ignored, access-controlled
artifact directory on the maintenance host. At minimum preserve:

- `/home/unitree`, including application checkouts and unpushed work;
- SSH host keys and authorised-key policy;
- Netplan and NetworkManager connection profiles;
- systemd units and overrides;
- Docker daemon configuration, image/volume inventory and required application
  data;
- package selections, repository definitions and package-version inventory;
- Tailscale identity only according to the lab's credential policy;
- hardware/audit reports and LiDAR-specific configuration.

Secrets must not enter Git. Produce a manifest of paths, exclusions, byte
counts and SHA-256 hashes. A successful copy command is not verification;
open representative files and run a checksum verification from the backup
location.

### Full recovery-mode image backup

The pinned `unitree-jetpack` project wraps NVIDIA's
`Linux_for_Tegra/tools/backup_restore/` workflow and includes Go2 carrier
support. Its backup path is intended to operate on the installed release rather
than install the release used by its recovery initrd. The board configuration,
root device and restore-tool generation must still match the actual module,
carrier, installed L4T 35.3.1 system and backup schema. Compare the wrapper to
the archived R35.3.1 guide rather than trusting a command copied from a forum:

- [R35.3.1 backup and flashing documentation](https://docs.nvidia.com/jetson/archives/r35.3.1/DeveloperGuide/text/SD/FlashingSupport.html)

Do not put a concrete upstream backup command in an operator checklist until
recovery-mode enumeration has established the exact board name and the root
device has been confirmed. A plausible but wrong board configuration can
rewrite QSPI or the wrong storage device. The provisioning wrapper must also
reject a non-empty destination because the upstream backup only warns before
potentially overwriting files.

Store the untouched source BSP, backup images, command transcript, tool
version, board/root parameters and hashes together. The restore command must
be written and reviewed before flashing. Ideally validate it against spare
compatible storage; at minimum verify every produced image and retain two
independent copies.

## Phase 3: prepare the target offline

On a supported x86-64 Ubuntu host, using only a readiness-approved pinned
checkout:

1. Download the pinned Jetson Linux 36.5 Driver Package and sample root
   filesystem with `cache_jetpack_archives.py`.
2. Re-run the readiness validator and stop unless every check passes.
3. Record host OS, free space, SDK Manager or BSP tool version and USB cable.
4. Build a fresh target root filesystem without mixing files from the 35.3.1
   backup.
5. Decide whether the target needs the full `nvidia-jetpack` metapackage or a
   smaller runtime set. Application ROS dependencies should normally stay in
   containers.
6. Prepare post-boot provisioning inputs and offline Wi-Fi/Docker artifacts,
   but do not embed lab secrets in the image.

Keep the source-backup BSP and target-flash BSP in separate, release-labelled
directories. Never run a restore from the target workspace or a flash from the
source-backup workspace.

The pinned source requires `qemu-aarch64-static` while preparing the ARM64
root filesystem. Install the Ubuntu `qemu-user-static` package as an explicit,
reviewed host change before running readiness again. Do not rely on the
upstream `init` command to attempt package installation partway through a
build.

The upstream image creates the `unitree` account with a published bootstrap
password and enables console autologin. Treat those only as first-boot access.
Credential rotation and disabling autologin must be a verified post-flash
provisioning stage before the dog returns to shared use.

## Phase 4: recovery-mode gate and flash

Before the destructive command, require a second-person check of:

- physical label equals the selected inventory host;
- Dog 2, not Dog 1, is connected;
- exactly one `0955:*` NVIDIA recovery device is visible;
- module/carrier identifiers match the reviewed board configuration;
- target storage matches the reviewed NVMe/device serial and size;
- source backup and restore command exist and hashes verify;
- target release is exactly Jetson Linux 36.5;
- external power and USB connection are stable;
- no other Jetson or removable target disk is connected.

The eventual wrapper should print the fully resolved NVIDIA command and exit.
A separate invocation with the dog name, target release, backup manifest hash
and an operation-specific confirmation token should perform the flash. It must
not accept a group, wildcard, IP address or inferred board name.

## Phase 5: first boot and provisioning

Do not restore the old root filesystem over JetPack 6. Create the `unitree`
account through the supported first-boot flow, establish direct Ethernet, then
run a new audit before any provisioning role.

Apply one reviewed stage at a time:

1. identity and time;
2. additive SSH access;
3. wired Go2/LiDAR addresses with no default route;
4. kernel-matched USB Wi-Fi driver and NetworkManager profile;
5. one-use Tailscale enrolment;
6. Docker, Compose, logging and any required NVIDIA runtime;
7. pinned application checkouts and ignored per-dog configuration;
8. reboot validation;
9. non-actuating LiDAR and control-container smoke tests.

JetPack 6 may rename `eth0` to `enP8p1s0`, and the old `8821au` module cannot
be copied across kernels. Network and driver restoration must use the newly
audited interface and kernel, not hard-coded JetPack 5 paths. Before the LiDAR
smoke test, apply the
[CycloneDDS interface selection](../../lidar/docker/README.md#cyclonedds-interface-selection)
procedure if the wired interface is no longer `eth0`.

## Phase 6: acceptance and rollback decision

Acceptance requires:

- three clean cold boots;
- correct module, L4T, kernel and root-device identity;
- direct maintenance Ethernet and LiDAR subnet with no wired default route;
- stable Wi-Fi and Tailscale recovery access;
- Docker and Compose operation after reboot;
- no unexpected failed services;
- LiDAR/IMU and FastLIO rates within the established baseline;
- control integration in observation/dry-run mode only;
- a final audit stored beside the pre-flash audit and backup manifest.

If boot, network recovery or required hardware support cannot be restored
within the maintenance window, stop debugging and use the reviewed
release-matched NVIDIA restore workflow. Do not experiment on Dog 1 as a way
to diagnose Dog 2.

## Package maintenance before migration

Do not use a blanket `apt upgrade` as preparation for this migration. A Dog 2
simulation on 6 August 2026 proposed 734 packages for a conservative upgrade
and 764 for a full upgrade. The set spans libc, systemd, NetworkManager,
OpenSSH, Tailscale, 237 or more ROS Noetic packages and Gazebo, but proposes no
`nvidia-l4t-*` update. It therefore changes most of the working host without
updating the Jetson BSP or reducing the need for a recovery-mode reimage.

Ubuntu 20.04 has also left standard security maintenance, and Dog 2 is not
enrolled in Ubuntu Pro/ESM. If the JetPack migration is deferred, review
security and remote-access packages in small groups during a physical
maintenance window with direct Ethernet recovery. Do not update Tailscale,
OpenSSH or NetworkManager when Tailscale is the only available connection.

## Designing for later JetPack releases

Future release support should be data-driven rather than implemented as a new
one-off script. A release manifest should pin:

- marketing version, L4T version, Ubuntu version and kernel family;
- supported module/carrier combinations;
- official download URLs and hashes;
- host requirements and flash-tool generation;
- expected interface and package changes;
- source versions from which direct migration is supported;
- post-flash provisioning/test profile.

Readiness and backup stages can be shared across releases. Flash commands,
board configuration and acceptance criteria remain release- and
hardware-specific. A new release is unsupported until its manifest and tests
are reviewed; "latest" must never be an accepted version value.
