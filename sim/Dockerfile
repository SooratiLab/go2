# syntax=docker/dockerfile:1
#
# Go2 Gazebo Sim (gz-sim / Fortress) simulation container - ROS 2 Humble.
#
# Fresh integration written for this project: Unitree's BSD-3 go2_description
# geometry + a from-scratch ros2_control/sensor/launch integration
# (go2_gz_sim package) - see docs.md for design rationale and licensing notes.

FROM ros:humble-ros-base AS base

ENV DEBIAN_FRONTEND=noninteractive \
    RMW_IMPLEMENTATION=rmw_cyclonedds_cpp \
    ROS_DOMAIN_ID=0 \
    NVIDIA_DRIVER_CAPABILITIES=all \
    LANG=C.UTF-8

# --- System + ROS packages -------------------------------------------------
RUN apt-get update && apt-get install -y --no-install-recommends \
        # Gazebo Sim (Fortress, the officially paired Gazebo generation for Humble) \
        ros-humble-ros-gz \
        # ros2_control + Gazebo Sim hardware-interface plugin \
        ros-humble-ros2-control \
        ros-humble-ros2-controllers \
        ros-humble-joint-state-broadcaster \
        ros-humble-joint-trajectory-controller \
        ros-humble-ign-ros2-control \
        ros-humble-controller-manager \
        # Robot description / URDF tooling \
        ros-humble-xacro \
        ros-humble-robot-state-publisher \
        # DDS: CycloneDDS to match the real Go2 Edu's documented unitree_ros2 setup \
        ros-humble-rmw-cyclonedds-cpp \
        # Optional GUI tools for debugging (RViz2) - GPU passthrough enables this \
        ros-humble-rviz2 \
        # Manual cmd_vel teleop for interactive testing \
        ros-humble-teleop-twist-keyboard \
        # Build tooling for the workspace \
        python3-colcon-common-extensions \
        python3-rosdep \
        build-essential \
        git \
        # OpenGL/EGL libs needed for gz-sim (ogre2) rendering, incl. under NVIDIA runtime \
        libgl1 \
        libglx-mesa0 \
        libegl1 \
        mesa-utils
        # NOTE: apt lists intentionally kept (not removed) here - the rosdep
        # install step below needs a valid apt index too. Cleaned up once,
        # at the very end, after colcon build.

# --- Workspace ---------------------------------------------------------------
ENV GO2_WS=/opt/go2_ws
WORKDIR ${GO2_WS}

COPY ros2_ws/src ${GO2_WS}/src

RUN . /opt/ros/humble/setup.sh \
    && rosdep init 2>/dev/null || true \
    && rosdep update --rosdistro humble \
    && apt-get update \
    && rosdep install --from-paths src --ignore-src -r -y --rosdistro humble \
    && colcon build --symlink-install \
    && rm -rf /var/lib/apt/lists/*

COPY entrypoint.sh /entrypoint.sh
RUN chmod +x /entrypoint.sh

ENTRYPOINT ["/entrypoint.sh"]
CMD ["ros2", "launch", "go2_gz_sim", "sim.launch.py"]
