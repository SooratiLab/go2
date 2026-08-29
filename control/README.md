# Go2 control on ROS 2 Humble

A minimal, containerised ROS 2 environment for observing and controlling a
Unitree Go2 EDU through Unitree's official CycloneDDS interfaces.

The image contains only ROS 2 Humble, CycloneDDS, the official `unitree_go`
and `unitree_api` message packages, and small boundary nodes maintained in
this repository. It deliberately excludes LiDAR processing, SLAM,
navigation, GUI tools, computer vision and generic PyPI machine-learning
dependencies.

The repository BSD licence is included at `/usr/share/doc/go2/LICENSE`. The
upstream Unitree BSD licence is included at
`/usr/share/doc/go2-third-party/unitree_ros2-LICENSE`. See the root
[`THIRD_PARTY_NOTICES.md`](../THIRD_PARTY_NOTICES.md) before redistributing an
image.

## When this project is useful

This is an optional robot-facing boundary, not a prerequisite for offline
evaluation, MuJoCo/Gazebo simulation or read-only perception. It becomes useful
when LiDAR, navigation and other independent components can all request a stop:
each producer publishes its own Boolean decision, this project arbitrates those
decisions, and only one adapter knows how to form Unitree commands. That keeps
hardware command details out of the algorithm projects and prevents one
producer from accidentally clearing another producer's request.

The boundary and dry-run behaviour are tested. Enabled physical `StopMove`
actuation remains an operator-controlled validation task and is not required
for the current simulation-first perception work.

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
- [`uv`](https://docs.astral.sh/uv/) for the ROS-free policy tests.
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
docker compose --profile tools stop tools
```

## Stop arbitration and adapter

The control profile first combines one or more `std_msgs/Bool` safety inputs,
then translates the result into a bounded stream of Unitree `StopMove`
requests. With the shipped configuration it is a dry run:

```bash
docker compose --profile control up stop-arbiter stop-adapter
```

Start the tools container on the same DDS domain, then publish a test request
without installing ROS 2 on the host:

```bash
docker compose --profile tools up -d tools
docker compose exec tools ros2 topic pub --once /go2_control/stop/perception \
  std_msgs/msg/Bool '{data: true}'
```

The arbiter output appears on `/go2_control/stop_requested`. The adapter
should report `would_send_stop_move`, with JSON status on
`/go2_control/actuation_status`. Dry-run mode does not create a publisher for
`/api/sport/request`.

Stop the tools container when inspection is complete:

```bash
docker compose --profile tools stop tools
```

Every configured input must be fresh and false before the arbiter clears its
output. Any true, missing or stale input requests a stop. This is deliberate:
silence at the final safety boundary must not mean permission to continue
moving.

Assign each project its own input topic with the comma-separated
`STOP_SOURCE_TOPICS` setting. For example:

```dotenv
STOP_SOURCE_TOPICS=/go2_control/stop/lidar,/go2_control/stop/camera
```

Producers publish only their own decision. They do not publish Unitree
messages and must not share one Boolean topic, because one producer could
otherwise overwrite another producer's stop request.

Enabling real actuation is a separate controlled test:

```bash
sed -i 's/^ACTUATION_ENABLED=false$/ACTUATION_ENABLED=true/' .env
docker compose --profile control up stop-adapter
```

Restore `ACTUATION_ENABLED=false` immediately after the test. Clearing the
Boolean request only re-arms the adapter; it does not resume the robot.

## Using this with other ROS 2 projects

The `control/` directory remains independently usable within the monorepo.
Other projects should integrate with it through ROS topics, not import its
source tree or build from its Docker image.

For two containers to communicate, configure both with:

- `network_mode: host`;
- `RMW_IMPLEMENTATION=rmw_cyclonedds_cpp`;
- the same `ROS_DOMAIN_ID`;
- compatible QoS;
- a CycloneDDS interface selection appropriate to the host.

The stable application-facing boundary currently consists of:

| Topic | Type | Direction |
|---|---|---|
| each topic in `STOP_SOURCE_TOPICS` | `std_msgs/Bool` | project input |
| `/go2_control/stop_requested` | `std_msgs/Bool` | arbitrated output |
| `/go2_control/stop_status` | `std_msgs/String` containing JSON | arbiter status |
| `/go2_control/actuation_status` | `std_msgs/String` containing JSON | output |
| `/api/sport/request` | `unitree_api/msg/Request` | robot-facing output, enabled mode only |

Keeping the boundary at ROS topics allows perception, navigation, and
teleoperation projects to evolve independently without a source-level
dependency.

Run this Compose project alongside the LiDAR, camera or navigation Compose
project. A consumer does not need to copy this Dockerfile or use this image
as its base. Updating the control boundary is then one deliberate image
version change, independent of all producer projects.

## Published images

GitHub Actions tests every pull request that changes the control project or
its workflow, and builds the image for both `linux/amd64` and `linux/arm64`.
A push to `main` publishes `main` and
`sha-<commit>` tags when control files change. A control-scoped version tag such
as `control-v0.2.0` additionally publishes `0.2.0`, `0.2`, and `latest`:

```bash
git tag -a control-v0.2.0 -m "Control v0.2.0"
git push origin control-v0.2.0
docker pull ghcr.io/sooratilab/go2-control-humble:0.2.0
```

The workflow uses the repository's automatically provided `GITHUB_TOKEN`;
no registry password or custom secret is needed. The organisation must allow
GitHub Actions to write packages. After the first publication, make the
container package public in its GitHub package settings if it inherited
private visibility.

For a deployment, set `GO2_CONTROL_IMAGE` in `.env`:

```dotenv
GO2_CONTROL_IMAGE=ghcr.io/sooratilab/go2-control-humble:0.2.0
```

Then run `docker compose pull` followed by `docker compose up`. For robot
deployments, prefer an immutable digest after reviewing a release:

```dotenv
GO2_CONTROL_IMAGE=ghcr.io/sooratilab/go2-control-humble@sha256:<digest>
```

Do not auto-update a live robot control boundary. Projects receive fixes by
bumping this shared image version or digest, testing it, and redeploying the
one control Compose project.

## Offline checks

```bash
scripts/check
```

This validates the shell scripts, compiles the Python sources, runs the pure
policy tests in the locked uv environment and renders the Compose
configuration. It does not import ROS from the host. Building the image is a
separate check because it requires network access to Ubuntu, ROS and GitHub
package sources.

## Upstream

The firmware-facing ROS messages come from Unitree's official
[`unitree_ros2`](https://github.com/unitreerobotics/unitree_ros2) project,
licensed under BSD-3-Clause. The initial pin is
`668d1ec5a05d1c38d3306bdca7d59f2ba3581a88`; verify that revision through
Git before changing the firmware-facing message definitions.
