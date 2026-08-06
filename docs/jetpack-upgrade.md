# JetPack upgrade and recovery

This runbook covers the lifecycle around replacing a Go2 companion Jetson's
operating system. It does not authorise a flash by itself. Recovery mode,
partition backup and flashing require physical access to one explicitly
identified dog, stable external power, an approved maintenance window and a
separate Ubuntu host.

Ordinary Ansible roles begin after the Jetson boots and is reachable. NVIDIA's
host-side `Linux_for_Tegra` tools own recovery-mode backup, restore and flash.
Keeping these executors separate prevents a normal configuration command from
rewriting QSPI firmware or the root disk.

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

Pin the exact release and NVIDIA archive hashes in repository data before
downloading a flash workspace. Do not silently replace 36.5 with a later 36.x
or 39.x release because SDK Manager offers it.

## Do not confuse the two computers in a Go2

[`legion1581/go2_firmware_tools`](https://github.com/legion1581/go2_firmware_tools)
manages Unitree robot firmware and Unitree partitions such as `pre-uboot`,
`uboot`, `boot` and `uni`. It requires modified Unitree firmware/root access.
It is not an NVIDIA Jetson BSP, NVMe, QSPI or JetPack backup tool and must not
be used as the rollback mechanism for this migration.

This runbook concerns only the NVIDIA companion Jetson. It must not update the
Go2 motor controller, Unitree main computer or robot firmware.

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

Use the NVIDIA Driver Package matching the installed source release, currently
L4T 35.3.1 on Dog 2, and NVIDIA's `Linux_for_Tegra/tools/backup_restore/`
workflow. The backup tool and board configuration must match the actual module,
carrier and root device. Follow the archived R35.3.1 guide rather than a 36.x
command copied from a forum post:

- [R35.3.1 backup and flashing documentation](https://docs.nvidia.com/jetson/archives/r35.3.1/DeveloperGuide/text/SD/FlashingSupport.html)

Do not put a concrete `l4t_backup_restore.sh` command in an operator checklist
until recovery-mode enumeration has established the exact board name and the
root device has been confirmed. A plausible but wrong board configuration can
rewrite QSPI or the wrong storage device.

Store the untouched source BSP, backup images, command transcript, tool
version, board/root parameters and hashes together. The restore command must
be written and reviewed before flashing. Ideally validate it against spare
compatible storage; at minimum verify every produced image and retain two
independent copies.

## Phase 3: prepare the target offline

On a supported x86-64 Ubuntu host:

1. Download the pinned Jetson Linux 36.5 Driver Package and sample root
   filesystem from NVIDIA.
2. Verify NVIDIA's published hashes before extraction.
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
audited interface and kernel, not hard-coded JetPack 5 paths.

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
