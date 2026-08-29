# Go2 Gazebo simulation

This repository runs a Unitree Go2 model in Gazebo Fortress with ROS 2 Humble.
It provides a CHAMP gait controller, `ros2_control`, an IMU, planar lidar, an
approximate Livox Mid-360, and an RGB-D camera. Docker contains the ROS and
Gazebo dependencies so the host only needs Docker Compose.

The simulator is useful for developing ROS nodes against stable topic names
and testing basic velocity commands. It is not a dynamics-accurate digital
twin of the Go2. Sensor positions are estimates, the 3D lidar uses a regular
grid rather than the Mid-360's non-repetitive scan pattern, and CHAMP does not
reproduce Unitree's onboard motion controller.

## Requirements

- A Linux host with Docker Engine and the Compose plugin
- About 8 GB of free disk space for the first image build
- X11 or XWayland only if the Gazebo GUI is required
- The NVIDIA Container Toolkit only for optional NVIDIA acceleration

The default configuration is headless and uses software rendering. It does not
need an NVIDIA GPU, an X11 socket, or files from the host home directory.

## Quick start

From `gazebo/`, enter the `sim` directory and start the simulation:

```bash
cd sim
docker compose build
docker compose up
```

The first build downloads the ROS 2 and Gazebo packages and can take several
minutes. In another terminal, inspect the ROS graph or drive the simulated dog:

```bash
cd sim
docker compose exec go2-gz-sim /entrypoint.sh ros2 topic list
docker compose exec go2-gz-sim \
  /entrypoint.sh ros2 run teleop_twist_keyboard teleop_twist_keyboard
```

Stop the stack with `docker compose down`. Set `ROS_DOMAIN_ID` before starting
Compose if the default domain `0` conflicts with another ROS network:

```bash
ROS_DOMAIN_ID=7 docker compose up
```

Host networking lets ROS 2 nodes on the same machine discover the container.
Nodes on another machine still need compatible DDS discovery and firewall
configuration.

## Gazebo GUI

The GUI configuration is a Compose override. Export the location of the active
X11 authority file, then start the same service with the override:

```bash
cd sim
export XAUTHORITY="${XAUTHORITY:-$HOME/.Xauthority}"
docker compose -f docker-compose.yml -f docker-compose.gui.yml up
```

For NVIDIA acceleration, install the NVIDIA Container Toolkit and add the
NVIDIA override:

```bash
docker compose \
  -f docker-compose.yml \
  -f docker-compose.gui.yml \
  -f docker-compose.nvidia.yml \
  up
```

The GUI override requires `DISPLAY` and a readable `XAUTHORITY` file. It is
intended for Linux X11/XWayland hosts; remote and native Wayland-only displays
need host-specific configuration.

## ROS interface

| Topic | Type | Purpose |
| --- | --- | --- |
| `/cmd_vel` | `geometry_msgs/msg/Twist` | CHAMP velocity command input |
| `/joint_states` | `sensor_msgs/msg/JointState` | Simulated joint state |
| `/imu` | `sensor_msgs/msg/Imu` | Body IMU |
| `/scan` | `sensor_msgs/msg/LaserScan` | Approximate planar lidar |
| `/livox/lidar` | `sensor_msgs/msg/PointCloud2` | Gridded Mid-360 stand-in |
| `/camera/color/image_raw` | `sensor_msgs/msg/Image` | RGB image |
| `/camera/depth/image_rect_raw` | `sensor_msgs/msg/Image` | Depth image |
| `/camera/color/camera_info` | `sensor_msgs/msg/CameraInfo` | Camera calibration |
| `/camera/depth/points` | `sensor_msgs/msg/PointCloud2` | RGB-D point cloud |
| `/clock` | `rosgraph_msgs/msg/Clock` | Simulation time |

The Livox and camera names follow the public conventions used by
[`Livox-SDK/livox_ros_driver2`](https://github.com/Livox-SDK/livox_ros_driver2)
and
[`IntelRealSense/realsense-ros`](https://github.com/IntelRealSense/realsense-ros).
Matching a topic name does not imply matching the physical sensor's noise,
timing, field of view, or scan pattern.

## Repository layout

```text
sim/
  Dockerfile                 ROS 2 Humble and Gazebo Fortress image
  docker-compose.yml         portable headless configuration
  docker-compose.gui.yml     X11 GUI override
  docker-compose.nvidia.yml  optional NVIDIA runtime override
  ros2_ws/src/
    go2_gz_sim/              launch, world, control, and sensor integration
    go2_description/         adapted Unitree geometry and xacro
    champ*/                  vendored CHAMP gait controller packages
```

`go2_gz_sim/launch/sim.launch.py` also accepts `headless:=true`,
`use_sim_time:=true|false`, and `world:=<installed-sdf-name>` when launched
directly in a sourced ROS workspace.

Compose `exec` commands use `/entrypoint.sh` because each new process needs to
source the ROS 2 and local workspace setup files.

## Checks

Run the inexpensive repository checks from `gazebo/` before changing the image
or ROS files:

```bash
scripts/check
```

The script validates both Compose modes, the Dockerfile, Python launch files,
XML/xacro/SDF files, shell scripts, and common repository hygiene errors. A
full validation also includes `docker compose build` followed by a bounded
headless simulation run.

## Licence and provenance

Project-owned integration code is released under the BSD 3-Clause licence.
The vendored CHAMP and Unitree files retain their original BSD terms and
copyright notices. See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for
source revisions and file boundaries.
