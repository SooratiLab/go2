# System overview

The repository covers five related jobs around the Go2 research platform. The
projects share documented interfaces, but they do not share one Python or ROS
runtime.

## Where each component runs

| Component | Normal environment | Hardware required |
|---|---|---|
| `lidar/` | ROS 2 Humble containers for live/replay/export; locked `uv` environment for offline evaluation | Only for live Mid-360 or robot trials |
| `simulation/` | Locked `uv` environment or its Docker image | No |
| `gazebo/` | ROS 2 Humble and Gazebo Fortress container | No; GPU is optional for the GUI |
| `provisioning/` | Containerised Ansible controller | A Jetson only for audit or a selected maintenance stage |
| `control/` | ROS 2 Humble container | A Go2 only for DDS or enabled-actuation checks |

Native ROS 2 is not a development-host dependency. Jetson recovery is the
exception to the otherwise distribution-independent host workflow because the
pinned custom BSP tools require a separately validated x86-64 Ubuntu recovery
environment.

## Runtime data flow

```text
Mid-360
  |  /livox/lidar, /livox/imu
  v
Livox driver -> FastLIO -> online perception -> response decision
                  |              |                     |
                  |              | confirmed tracks    | Bool stop request
                  |              v                     v
                  +------> recording/export      control boundary
                         /cloud_registered,       arbiter -> StopMove adapter
                         /Odometry                           |
                                                            v
                                                    Unitree DDS API
```

`lidar/` owns the sensor, odometry, perception, replay, export, and the current
dry-run response path. `control/` is the intended final robot-facing boundary
when several independent projects can request a stop. It combines their
requests and is the only project that needs to form Unitree commands.

The adapter is disabled by default and does not command motion to resume. A
missing, stale, or true safety input requests a stop at the final boundary.

The LiDAR-local adapter and the shared control boundary coexist at present.
The former proves the LiDAR decision path end to end; the latter is the design
for arbitrating several independent stop producers. They are not automatically
wired together in the current Compose files. See the dated
[project status](project-status.md) before changing that boundary.

## Offline and simulation paths

The offline evaluator consumes an exported session rather than ROS topics:

```text
user-supplied ROS bag -> FastLIO export -> pcd/frame_*.pcd + poses.csv
                                             |
                                             v
                                  perception and evaluation
                                             |
                                             v
                                    tracks, plots, metrics
```

`simulation/` produces the same PCD and pose contract plus exact
ground-truth files. It calls the LiDAR perception code from the neighbouring
`lidar/` directory, so it can test the maintained algorithm without copying
that source into a second package.

`gazebo/` serves a different purpose. It runs an articulated Go2 model with
ROS 2 control, CHAMP locomotion, and simulated IMU, lidar, and RGB-D topics.
This is useful when the ROS graph or controller integration matters more than
exact perception scoring. Its Mid-360 stand-in uses a regular grid, and its
sensor poses and dynamics are estimates. Gazebo results therefore do not
replace the exact ground truth from `simulation/` or evidence from a physical
sensor.

The point-cloud files use millimetres. Poses and reported object positions use
metres. Preserve those units and the documented coordinate frames when adding
a producer or consumer.

## Provisioning boundary

`provisioning/` sits outside the runtime graph. It inspects and reconciles the
Jetson that hosts the containers, but it does not start navigation, perception,
or motion.

Its normal progression is:

```text
physical identity -> read-only audit -> check-mode preview -> one bounded stage
       -> verification audit -> stage-specific rollback if needed
```

Recovery-mode backup and flashing are a separate destructive workflow. They
require physical identity, a maintenance window, independent backups, and the
carrier-specific image source named in the recovery runbook.

## Network roles

The known setup uses distinct networks for different purposes:

| Network | Typical use | Important constraint |
|---|---|---|
| `192.168.123.0/24` | Direct Go2 and Jetson maintenance, Unitree DDS | Both existing dogs use Jetson address `192.168.123.18`; the address is not identity |
| `192.168.1.0/24` | Jetson-to-Mid-360 traffic | Sensor addresses follow the physical LiDAR and must be checked after a swap |
| Site Wi-Fi or Tailscale | Remote SSH and maintenance internet | Prove this path before disconnecting direct Ethernet |

DDS containers use host networking because discovery and the Livox SDK must
bind to real interfaces. Select an interface from current `ip -br addr`
output rather than assuming that a name such as `eth0` exists.

## Evidence levels

Every result should say where its evidence came from:

| Evidence | What it establishes | What it does not establish |
|---|---|---|
| Unit test | Behaviour of isolated maintained logic | Container, DDS, sensor, or robot compatibility |
| Exact-ground-truth simulation | Repeatable geometry and scoring in the modelled scenes | Performance on physical surfaces or a moving dog |
| Gazebo integration simulation | ROS topics, approximate sensors, and simulated joint-control flow | Physical sensor fidelity or Unitree firmware behaviour |
| Exported recording | Behaviour on previously captured sensor data | Live timing or current hardware configuration |
| ROS bag replay | Container and ROS data flow through FastLIO | Physical Livox networking or field behaviour |
| Stationary hardware | Current sensor, DDS, and compute path on one dog | Moving-platform detection or two-dog operation |
| Supervised field trial | Behaviour in the recorded physical trial | General performance outside that trial |

Negative and partial results are part of the handover. The component READMEs
record which scenarios pass, which experiments were rejected, and which live
paths remain implementation-only.

## Source and generated data

The Git repository contains source, configuration templates, tests, and public
documentation. It deliberately excludes:

- credentials and filled `.env` files;
- provisioning audits and machine inventories containing local details;
- Jetson backup images and recovery artifacts;
- ROS bags, PCD exports, plots, and rendered evaluations;
- virtual environments, build trees, and container runtime state.

A handover therefore needs both this repository and an access-controlled record
of the current robots, datasets, backups, and credentials. Those records have
different owners and retention requirements and should not be copied into a
public repository.

The [external data archive](external-data-archive.md) defines the data-only
layout, and the [handover checklist](handover-checklist.md) covers the records
that belong in the lab's maintenance and credential systems.
