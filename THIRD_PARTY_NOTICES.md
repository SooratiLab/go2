# Third-party software

This repository builds on external software but does not relicense it. Each
dependency remains subject to its upstream licence, copyright notices, and
source-distribution requirements. The upstream licence file at the exact
revision used for a release is authoritative.

## Source-built components

| Component | Used by | Upstream licence |
|---|---|---|
| [Unitree `unitree_ros2`](https://github.com/unitreerobotics/unitree_ros2) | `control/` and the LiDAR stop adapter | BSD-3-Clause |
| [Livox-SDK2](https://github.com/Livox-SDK/Livox-SDK2) | `lidar/` image | MIT for Livox code, with additional bundled notices in its `LICENSE.txt` |
| [Livox ROS Driver 2](https://github.com/Livox-SDK/livox_ros_driver2) | `lidar/` image | MIT for Livox code, with ROS-related notices in its `LICENSE.txt` |
| [FAST_LIO_ROS2](https://github.com/Ericsii/FAST_LIO_ROS2) | `lidar/` image | GPL-2.0 |

The control and LiDAR images copy these upstream licence files to
`/usr/share/doc/go2-third-party/`. The LiDAR image also retains the source tree
used to build FAST_LIO_ROS2 under `/opt/ros2_ws/src/FAST_LIO_ROS2`. A published
LiDAR image is a distribution of GPL-2.0 software even if this repository's
own independent files use a permissive licence. Do not remove the source or
licence material from a redistributed image, and record the exact image digest
and source revisions for a release.

The current LiDAR Dockerfile follows the `master` or `ros2` branch tip for
three of these projects. Pin their reviewed commits before publishing a stable
image so its corresponding source can be identified later.

## Vendored Gazebo components

`gazebo/` contains BSD-licensed CHAMP packages and an adapted Unitree Go2
description because they are built as part of its ROS workspace. Their file
boundaries, copyright holders, embedded licence copies, and verified source
revisions are recorded in
[`gazebo/THIRD_PARTY_NOTICES.md`](gazebo/THIRD_PARTY_NOTICES.md). Do not apply
the repository copyright notice in place of those upstream notices.

## Installed and optional dependencies

The lock files and container definitions install many normal Python, ROS, and
Ubuntu packages. Their package metadata and licence files remain authoritative.
Two prominent simulation dependencies are
[MuJoCo](https://github.com/google-deepmind/mujoco), under Apache-2.0, and
[MuJoCo-LiDAR](https://github.com/discoverse-dev/MuJoCo-LiDAR), under MIT. The
Gazebo image installs ROS 2 Humble, Gazebo Fortress, ros2_control, and their
Ubuntu dependencies, each under its package's own terms.

The provisioning documentation can optionally use the external
[`8821au-20210708`](https://github.com/morrownr/8821au-20210708) Wi-Fi driver,
which is GPL-2.0. It is not copied into this repository. Any built module or
installer bundle must retain that project's licence and matching source.

The carrier-specific
[`legion1581/unitree-jetpack`](https://github.com/legion1581/unitree-jetpack)
project is also a separate, user-supplied checkout. No licence file was present
in that repository when this inventory was prepared on 17 August 2026. A
public GitHub repository without a licence remains subject to
[default copyright rules](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/licensing-a-repository).
Keep it external and obtain permission before redistributing its scripts,
patches, device trees, modules, or derived image bundle.

## Earlier lab work

The LiDAR project documents two kinds of direct continuation from Kei Kheng
Tan's earlier lab work:

- `lidar/export/export_fastlio.py` is a port of the earlier exporter;
- the original perception and tracking path began as a port of the earlier
  `track_motion.py` pipeline and has since been extended substantially.

Those earlier projects were produced for the Soorati Lab and are incorporated
with permission under this repository's BSD-3-Clause licence. Their contribution
is recorded in [Project provenance](CONTRIBUTORS.md), with research context in
[`lidar/CITATIONS.md`](lidar/CITATIONS.md).
