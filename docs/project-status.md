# Project status

This page records the demonstrated state of the monorepo on 9 September 2026.
Update the date and evidence when a later experiment changes a claim. A
passing software test is not evidence that a physical robot, network, or
sensor has the same configuration.

## At a glance

| Component | Demonstrated | Important limit |
|---|---|---|
| LiDAR | ROS 2 Humble image builds on x86-64 and ARM64; recorded replay, export, offline tracking, stationary Mid-360 operation, and the dry-run response path have run end to end | Moving-dog perception and enabled physical `StopMove` have not been validated |
| MuJoCo simulation | Repeatable Mid-360 scenes export the same PCD/pose contract as recorded data; three of the four baseline scenarios and both optional guards pass | `moving_walker` still fails the reviewed latency and coverage limits |
| Gazebo simulation | Container build, controller startup, expected sensor topics, headless operation, and an NVIDIA GUI path have passed | Sensor geometry and dynamics are approximate, not a physical Go2 validation |
| Provisioning | Read-only audits, bounded Ansible stages, validation, and recovery planning are implemented and tested | The proposed JetPack 6.2.2 pilot has not completed backup, flash, restore, and acceptance |
| Control | Read-only DDS monitoring, fail-safe arbitration, dry-run actuation policy, and multi-architecture image publication are tested | Enabled actuation remains a supervised hardware acceptance task |

The current workstation baseline runs 265 maintained checks: control 22,
provisioning 27, LiDAR 176, MuJoCo simulation 34, and repository helper tooling
6. Gazebo also passes its static checks; a bounded headless integration run has
passed previously. Re-run the suites relevant to a new commit; these figures
describe a dated baseline, not a permanent guarantee.

The 9 September corrections prevent stale odometry from clearing a stop
request, gate impossible assignments before matching, retain measured positions
for re-identification, explicitly disable zero-window revival, and reject reused
export directories. Regression tests cover these cases. The six-scene MuJoCo
matrix was rerun: five scenes pass, while `moving_walker` still reports 3.9 s
latency and 3/7 moving-frame coverage and fails its unchanged limits. These are
offline checks; the corrections have not been deployed or validated on a robot.

CI now runs component and documentation checks across the repository. Physical
trials and the complete scenario acceptance matrix remain separate checks.

## How the pieces currently connect

- `simulation/` imports the maintained algorithm from `lidar/` at run time and
  writes the same PCD, pose, and tracking formats. It is the repeatable path
  for exact-ground-truth perception work.
- `gazebo/` is independent. It provides a broader ROS graph, approximate
  sensors, and simulated locomotion for integration work.
- The LiDAR Compose stack contains a response node and a disabled-by-default
  Unitree adapter so its full decision path can be exercised in replay and
  stationary tests.
- `control/` is the intended long-lived boundary when LiDAR, navigation, or
  other projects need to request a stop concurrently. The monorepo does not
  yet replace the LiDAR-local adapter automatically; integrating that boundary
  is a deliberate future change.
- `provisioning/` changes Jetson state only when an operator selects a bounded
  stage. It does not start perception, navigation, or motion.

## Recorded and external evidence

ROS bags, exported point clouds, reference tracks, plots, audit reports, and
Jetson backups are intentionally absent from Git. The public source is useful
without them for unit tests and simulation, while reproducing a physical-data
result also requires the separately controlled archive described in
[External data archive](external-data-archive.md).

The current data handover contains 15 ROS 2 SQLite bags and inherited raw,
exported, and derived LiDAR material. Its inventory and checksum manifest are
the authority for what was transferred. Dataset access does not imply
permission to redistribute recordings of people or building geometry.

## Work that remains

The following items are useful next steps, not claims about completed work:

1. Integrate other maintained lab projects through the process in
   [CONTRIBUTING.md](../CONTRIBUTING.md), preserving authorship, licence terms,
   history where practical, and independent test environments.
2. Replace the LiDAR-local Unitree adapter with the shared `control/` boundary
   once the topic contract and deployment procedure have been accepted.
3. Run a supervised moving-platform LiDAR trial before treating recorded or
   stationary results as evidence for a walking robot.
4. Validate the authenticated two-dog track exchange and transform assumptions
   on two simultaneously available robots.
5. Improve the `moving_walker` simulation result without weakening its reviewed
   acceptance thresholds or breaking the empty-scene guards.
6. Pin the remaining LiDAR image dependencies that currently follow upstream
   branch tips before describing the image as release-reproducible.
7. Complete and verify the external dataset transfer, ownership, and retention
   record.

## Evidence language

When updating this page, name the date, code revision, data or scenario, robot,
and evidence level. Record negative findings as clearly as successful ones.
The [system overview](system-overview.md#evidence-levels) defines the shared
evidence vocabulary.
