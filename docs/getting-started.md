# Getting started with a Go2

This is the shortest route from a fresh clone to useful work on one Unitree
Go2. It starts with inspection and offline checks. Configuration changes,
physical actuation, and Jetson flashing each have a separate safety boundary
in the component documentation.

For a map of all guides and audience-specific reading paths, see the
[documentation home](README.md). Check the dated
[project status](project-status.md) before planning a hardware experiment.

## Prepare a development host

The shared host requirements are Linux, Git, Docker Engine with the Compose
plugin, Python 3, and uv. Native ROS 2 is not part of the development-host
setup. ROS 2 Humble, `rclpy`, colcon workspaces, and ROS apt packages stay in
the project containers.

```bash
git clone https://github.com/SooratiLab/go2.git
cd go2
scripts/check_host
```

This baseline is distribution-independent within Linux and supports Ubuntu
22.04 or 24.04. Hardware networking still uses Linux host networking and the
component-specific tools named below. Jetson flashing is a separate recovery
operation with narrower host compatibility; preserve a validated Ubuntu 22.04
recovery route before upgrading the main workstation.

## Choose the job first

| Goal | Project | First document |
|---|---|---|
| Find out what is installed on a dog | `provisioning/` | [Initial connection and audit](../provisioning/README.md#initial-connection) |
| Configure identity, SSH access, or Wi-Fi | `provisioning/` | [First provisioning stages](../provisioning/README.md#first-provisioning-stages) |
| Recover or reimage a Jetson | `provisioning/` | [JetPack upgrade and recovery](../provisioning/docs/jetpack-upgrade.md) |
| Work on perception without a robot | `lidar/` | [Offline evaluation](../lidar/README.md#offline-evaluating-the-tracking-pipeline-against-recorded-data) |
| Run repeatable perception scenarios | `simulation/` | [Local workflow](../simulation/README.md#local-workflow) |
| Develop against simulated Go2 ROS topics | `gazebo/` | [Gazebo quick start](../gazebo/README.md#quick-start) |
| Use a physical Mid-360 | `lidar/` | [First live run](../lidar/docker/README.md#first-live-run-on-a-go2-jetson) |
| Observe Go2 DDS state | `control/` | [Read-only first run](../control/README.md#read-only-first-run) |
| Connect a stop request to the robot boundary | `control/` | [Stop arbitration and adapter](../control/README.md#stop-arbitration-and-adapter) |

The projects have separate dependencies. Run commands from the selected
project directory unless a document says otherwise.

## Before connecting hardware

Identify the physical dog, its current operator, and the work that is allowed
during the session. Both existing Jetsons use `192.168.123.18` on separate
wired networks, so an IP address does not identify a robot. Confirm the label
and SSH host key, and connect only one direct dog network at a time.

For any live session:

- keep the handheld controller with an operator;
- use a clear test area or support the robot securely;
- leave every actuation setting disabled;
- know which wired interface reaches the robot and which reaches the LiDAR;
- preserve a working access route before moving cables or changing Wi-Fi;
- keep credentials, audit reports, bags, and point-cloud exports outside Git.

Do not begin with a flash or a broad provisioning run. A fresh read-only audit
is the baseline for deciding what the machine actually needs.

## Establish a baseline

Clone the repository on the operator laptop and run the documentation and
component checks that do not require a robot:

```bash
git clone https://github.com/SooratiLab/go2.git
cd go2
scripts/check_host
python3 scripts/check_docs.py
(cd control && scripts/check)
(cd provisioning && scripts/build-control)  # required once on a fresh clone
(cd provisioning && scripts/check)
(cd lidar && uv run --locked pytest)
(cd simulation && uv run python -m unittest discover -s tests)
(cd gazebo && scripts/check)
python3 -m unittest discover -s scripts/tests
```

Docker builds and live integration checks take longer and are documented in
the relevant project. A passing unit suite shows that the checked-out logic is
internally consistent; it does not prove that DDS, network interfaces, sensor
addresses, or firmware match a particular dog.

If this baseline fails, use the shared [troubleshooting guide](troubleshooting.md)
to identify the owning component before changing configuration.

With one dog directly connected, build the provisioning controller and
capture a read-only report:

```bash
cd provisioning
scripts/build-control
scripts/audit-dog dog2 192.168.123.18
```

Use the inventory name printed on the physical dog, not `dog2` by convention.
The report is written under the ignored `provisioning/artifacts/` directory.
Store it with the maintenance record rather than committing it.

## Prove the software path without motion

Prefer the lowest evidence level that can answer the current question:

1. Run unit tests for a code change.
2. Use MuJoCo simulation when exact object position and repeatability matter.
3. Use Gazebo when ROS topic, controller, or approximate sensor integration
   matters.
4. Use an exported session for perception tuning on real sensor data.
5. Replay a user-supplied ROS bag through FastLIO to test the ROS pipeline.
6. Use a stationary dog for network, DDS, and physical-sensor checks.
7. Plan moving-dog or enabled-actuation trials as separate supervised tests.

Recorded bags and generated point clouds are not part of the repository. The
[LiDAR export workflow](../lidar/export/README.md) converts a supplied ROS bag
to the PCD and pose format used by offline evaluation. The
[simulation matrix](../simulation/README.md#local-workflow) supplies exact
ground truth, but its results must not be presented as physical-robot evidence.
The [Gazebo simulation](../gazebo/README.md) supplies a broader ROS graph and
quadruped model, but its sensor placement, dynamics, and control remain
approximations.

## First physical checks

Use the read-only control state monitor to prove that the robot-facing DDS
path works. Use the LiDAR first-live-run checklist to prove the sensor path
from `/livox/lidar` and `/livox/imu` through `/cloud_registered`, `/Odometry`,
and the perception output.

Keep `ACTUATION_ENABLED=false`. A dry-run response should log what it would do
without creating a Unitree command publisher. Enabling `StopMove` is a later,
bounded acceptance test with an operator and controller present. Clearing a
stop request never commands the robot to resume.

## When something does not match

Treat the audit and observed topic rates as evidence. Do not copy Dog 1
addresses, interface names, storage assumptions, or LiDAR settings onto Dog 2,
or vice versa. Start in the component that owns the failing boundary:

- boot, accounts, Wi-Fi, Docker, or recovery: `provisioning/`;
- Livox packets, FastLIO, perception, replay, or recording: `lidar/`;
- scenario generation or ground-truth scoring: `simulation/`;
- simulated ROS topics, Gazebo sensors, or CHAMP locomotion: `gazebo/`;
- Unitree DDS state or the final stop boundary: `control/`.

The [system overview](system-overview.md) shows the boundaries and expected
data flow. The [handover checklist](handover-checklist.md) lists the records a
new maintainer should receive for each dog.
