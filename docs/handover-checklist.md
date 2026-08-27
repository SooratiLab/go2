# Go2 handover checklist

Use this checklist when transferring the platform to a new maintainer or
bringing another dog into the repository inventory. It records what must be
known without putting credentials, machine reports, or research data in Git.

## Repository

- [ ] The maintainer can clone `SooratiLab/go2` and find the five projects from
  the root README.
- [ ] The maintained checks pass on a clean checkout, or known failures have a
  dated issue with enough output to reproduce them.
- [ ] The remote default branch, release tags, container package visibility,
  and responsible maintainers are recorded.
- [ ] Published container images identify their source commit and retain the
  notices and source obligations of included third-party software.
- [ ] Public docs contain no local sibling paths, credentials, private dataset
  links, or references that assume access to an inherited repository.
- [ ] `python3 scripts/check_docs.py` passes, including tracked-target and
  section-anchor validation.
- [ ] The maintainer understands when to use exact-ground-truth MuJoCo
  simulation and when to use the ROS-facing Gazebo simulation.
- [ ] The dated [project status](project-status.md) matches the latest accepted
  hardware, replay, and simulation evidence.

## One record per dog

Keep this record in the lab's access-controlled maintenance system:

- [ ] Physical label, inventory name, owner, and usual operator.
- [ ] Jetson module, carrier, storage device, JetPack/Jetson Linux release, and
  last audit date.
- [ ] SSH host-key fingerprint and approved access route. Store private keys
  and passwords in the lab's credential system, not in the record or Git.
- [ ] Wired interface names, MAC addresses, routes, and current Wi-Fi policy.
- [ ] Attached Mid-360 serial number and address. Record the sensor separately
  so a swap does not silently transfer the old configuration.
- [ ] Docker version, required images, enabled services, and local disk-space
  policy for bags and images.
- [ ] Current operators' data locations and a named owner for retention or
  deletion.
- [ ] Last known-good audit and acceptance result.

The current provisioning audit gathers much of the machine state. Preserve its
generated report outside Git and compare it with the physical labels.

## Recovery readiness

- [ ] The current logical configuration and researcher-owned data have a
  verified backup with a manifest and retention owner.
- [ ] A full recovery image exists where required, with hashes, the exact board
  and storage parameters, and a reviewed restore command.
- [ ] Backups exist in two independently recoverable locations.
- [ ] The host, cable, power, recovery-mode identification, and free-space
  requirements are known before a maintenance window begins.
- [ ] The rollback image and acceptance checks are selected before flashing.

Follow the [JetPack upgrade and recovery runbook](../provisioning/docs/jetpack-upgrade.md).
Do not reduce it to a copied flash command; hardware identity and storage
selection are part of the safety boundary.

## Acceptance ladder

Record the date, source commit or image digest, dog, operator, and result for
each completed level:

- [ ] Read-only provisioning audit.
- [ ] Reboot and access checks over direct Ethernet and the intended remote
  path.
- [ ] Docker and disk-space check with no robot-facing containers running.
- [ ] Read-only Unitree DDS state monitor.
- [ ] Mid-360 packet and IMU rates with the dog stationary.
- [ ] FastLIO registered cloud and odometry rates.
- [ ] Perception output in an empty static scene.
- [ ] Dry-run threshold crossing that logs `would_send_stop_move` and never
  `sent_stop_move`.
- [ ] Raw recording, graceful recorder shutdown, and replay on another machine.
- [ ] Supervised moving-platform or enabled-actuation trial, if the project
  actually requires it.

The [first live LiDAR run](../lidar/docker/README.md#first-live-run-on-a-go2-jetson)
contains the detailed rate and field checks. Enabled actuation is not a normal
setup step and should have its own test record.

## Dataset record

Use the [external data archive](external-data-archive.md) layout and verify its
manifest after transfer.

For every bag or exported session needed to reproduce a result, record:

- [ ] Stable session name, capture date, dog and sensor identity.
- [ ] Source commit or image digest and relevant configuration values.
- [ ] Scene, route, participants, expected events, and evidence level.
- [ ] Topic list, duration, byte size, and SHA-256 manifest.
- [ ] Coordinate frames, units, time source, and any known timestamp repair.
- [ ] Storage location, access owner, retention decision, and whether people or
  sensitive locations appear in the data.
- [ ] Export command and the link from raw bag to derived PCD, tracks, plots,
  and metrics.

Do not treat a generated plot as a self-contained result. It needs the source
session, configuration, code revision, and evidence description.

## Final walk-through

The outgoing and incoming maintainers should complete one read-only audit, one
offline test, and one stationary live smoke test together. End the session by
stopping containers, preserving the reports, restoring disabled actuation, and
recording anything that differed from the written procedure.

For future project imports, also walk through the provenance, environment,
interface, safety, and documentation requirements in
[CONTRIBUTING.md](../CONTRIBUTING.md).
