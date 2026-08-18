# Third-party software

The repository-level BSD 3-Clause licence covers the simulation integration
written for the Soorati Lab. The following directories contain adapted or
vendored third-party work and retain their original terms.

## CHAMP

`sim/ros2_ws/src/champ`, `champ_base`, and `champ_msgs` are a snapshot of the
CHAMP packages in
[`anujjain-dev/unitree-go2-ros2`](https://github.com/anujjain-dev/unitree-go2-ros2/tree/fdac259518930c8f03e79189c4d0fdd00fc47483/champ).
The snapshot matches commit `fdac259518930c8f03e79189c4d0fdd00fc47483`.
That project adapts [`chvmp/champ`](https://github.com/chvmp/champ) for the
Go2. The embedded core headers match
[`chvmp/libchamp`](https://github.com/chvmp/libchamp/tree/8c50f649b3fd28a123beaf6f9618ddfaa1589559).

CHAMP is distributed under the BSD 3-Clause licence, copyright Juan Miguel
Jimeno. A copy of its licence is kept in each vendored package.

## Unitree Go2 description

`sim/ros2_ws/src/go2_description` is adapted from the Go2 description in
[`unitreerobotics/unitree_ros`](https://github.com/unitreerobotics/unitree_ros/tree/master/robots/go2_description).
The geometry was checked against commit
`daadf41ee9afce8f90fdc09a98506012691fa122`. The package layout and xacro
files were adapted for ROS 2 and Gazebo Sim. The additional `trunk.dae` mesh
matches the corresponding ROS 2 description in
[`anujjain-dev/unitree-go2-ros2`](https://github.com/anujjain-dev/unitree-go2-ros2/tree/fdac259518930c8f03e79189c4d0fdd00fc47483/robots/descriptions/go2_description).

The description is distributed under the BSD 3-Clause licence, copyright
HangZhou YuShu TECHNOLOGY CO., LTD. The upstream licence is preserved as
`sim/ros2_ws/src/go2_description/LICENSE.unitree_ros` and installed with the
ROS package.

## Container dependencies

The container installs ROS 2 Humble, Gazebo Fortress, ros2_control, and their
dependencies from Ubuntu and ROS package repositories. Those packages keep
their own licences and are not redistributed as source in this repository.
