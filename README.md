# Go2 control on ROS 2 Humble

A minimal, containerised ROS 2 environment for observing and controlling a
Unitree Go2 EDU through Unitree's official CycloneDDS interfaces.

The image contains only ROS 2 Humble, CycloneDDS, the official `unitree_go`
and `unitree_api` message packages, and small boundary nodes maintained in
this repository. It deliberately excludes LiDAR processing, SLAM,
navigation, GUI tools, computer vision and generic PyPI machine-learning
dependencies.

## Safety model

The default service is read-only. It subscribes to the robot's
`SportModeState` topic and never creates a command publisher.

The optional stop adapter is also a dry run unless
`ACTUATION_ENABLED=true` is set explicitly. When enabled, it can publish
Unitree `StopMove` requests. It never publishes a resume command.

Do not enable actuation until:

- the robot is supported securely off the ground or in a clear test area;
- the handheld controller is connected and an operator is ready;
- the read-only DDS check succeeds;
- the adapter has been exercised in dry-run mode;
- the command topic and Unitree message revision have been confirmed against
  the robot's firmware.

Low-level motor control is intentionally not included.

## Requirements

- An ARM64 or x86-64 Linux host with Docker Engine and Docker Compose.
- A Unitree Go2 with the DDS secondary-development interface enabled.
- Host networking; Docker bridge networking is not suitable for DDS
  discovery on the robot-facing interface.
- The name of the wired host interface connected to the Go2.

The default is `eth0`. JetPack versions can use names such as `enP8p1s0`, so
verify the actual interface rather than assuming:

```bash
ip -br addr
```

## Configure and build

```bash
cp .env.example .env
# Set CYCLONEDDS_INTERFACE to the Go2-facing interface.
docker compose config
docker compose build
```

The build fetches a pinned revision of Unitree's
[`unitree_ros2`](https://github.com/unitreerobotics/unitree_ros2) repository
and builds only `unitree_go` and `unitree_api`. The pin is visible in
`.env.example` and the Docker build arguments. Update it only as a reviewed
compatibility change.

## Read-only first run

Start the default state monitor:

```bash
docker compose up state-monitor
```

Success looks like:

```text
Go2 state received on /lf/sportmodestate; DDS path is working
```

If no messages arrive:

1. Confirm the selected interface exists inside the host-networked container.
2. Confirm the interface has the expected `192.168.123.x` address.
3. Try `GO2_STATE_TOPIC=/sportmodestate` in `.env`.
4. Confirm `ROS_DOMAIN_ID=0` and `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`.
5. Confirm secondary development is enabled on the robot.

For direct inspection, start the tools container:

```bash
docker compose --profile tools up -d tools
docker compose exec tools ros2 topic list
docker compose exec tools ros2 topic echo --once \
  /lf/sportmodestate unitree_go/msg/SportModeState
docker compose --profile tools down
```

## Stop adapter

The control profile translates a configurable `std_msgs/Bool` topic into a
bounded stream of Unitree `StopMove` requests. With the shipped configuration
it is a dry run:

```bash
docker compose --profile control up stop-adapter
```

In a second ROS 2 environment on the same DDS domain, publish a test request:

```bash
ros2 topic pub --once /online_perception/stop_requested \
  std_msgs/msg/Bool '{data: true}'
```

The adapter should report `would_send_stop_move`, and its JSON status is
published on `/go2_control/actuation_status`. Dry-run mode does not create a
publisher for `/api/sport/request`.

The adapter treats a missing or stale input topic as a stop request. This is
deliberate: silence at the final safety boundary must not mean permission to
continue moving.

Enabling real actuation is a separate controlled test:

```bash
sed -i 's/^ACTUATION_ENABLED=false$/ACTUATION_ENABLED=true/' .env
docker compose --profile control up stop-adapter
```

Restore `ACTUATION_ENABLED=false` immediately after the test. Clearing the
Boolean request only re-arms the adapter; it does not resume the robot.

## Using this with other ROS 2 projects

This repository is intended to remain independently cloneable. Other projects
should integrate with it through ROS topics, not import its source tree or
build from its Docker image.

For two containers to communicate, configure both with:

- `network_mode: host`;
- `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`;
- the same `ROS_DOMAIN_ID`;
- compatible QoS;
- a CycloneDDS interface selection appropriate to the host.

The stable application-facing boundary currently consists of:

| Topic | Type | Direction |
|---|---|---|
| `/online_perception/stop_requested` | `std_msgs/Bool` | input |
| `/go2_control/actuation_status` | `std_msgs/String` containing JSON | output |
| `/api/sport/request` | `unitree_api/msg/Request` | robot-facing output, enabled mode only |

Keeping the repository boundary at ROS topics means a perception, navigation
or teleoperation project can be hosted in a separate Git repository and
referenced by its normal GitHub URL without creating a Git submodule or
source-level dependency.

## Offline checks

```bash
scripts/check
```

This validates the shell scripts, compiles the Python sources, runs the pure
policy tests and renders the Compose configuration. Building the image is a
separate check because it requires network access to Ubuntu, ROS and GitHub
package sources.

## Upstream

The firmware-facing ROS messages come from Unitree's official
[`unitree_ros2`](https://github.com/unitreerobotics/unitree_ros2) project,
licensed under BSD-3-Clause. The initial pin is
[`668d1ec5a05d1c38d3306bdca7d59f2ba3581a88`](https://github.com/unitreerobotics/unitree_ros2/commit/668d1ec5a05d1c38d3306bdca7d59f2ba3581a88).
