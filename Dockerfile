FROM ros:humble-ros-base

ARG UNITREE_ROS2_COMMIT=668d1ec5a05d1c38d3306bdca7d59f2ba3581a88

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]

RUN apt-get update \
    && apt-get install -y --no-install-recommends \
      git \
      gettext-base \
      python3-colcon-common-extensions \
      ros-humble-rmw-cyclonedds-cpp \
      ros-humble-rosidl-generator-dds-idl \
    && rm -rf /var/lib/apt/lists/*

# Fetch only the official Unitree message packages required to communicate
# with the Go2. The exact revision is pinned so firmware-facing message
# definitions cannot change silently between image builds.
WORKDIR /opt/unitree_ws/src
RUN git init /tmp/unitree_ros2 \
    && git -C /tmp/unitree_ros2 remote add origin \
         https://github.com/unitreerobotics/unitree_ros2.git \
    && git -C /tmp/unitree_ros2 fetch --depth 1 origin "${UNITREE_ROS2_COMMIT}" \
    && git -C /tmp/unitree_ros2 checkout --detach FETCH_HEAD \
    && cp -a /tmp/unitree_ros2/cyclonedds_ws/src/unitree/unitree_api \
         /opt/unitree_ws/src/unitree_api \
    && cp -a /tmp/unitree_ros2/cyclonedds_ws/src/unitree/unitree_go \
         /opt/unitree_ws/src/unitree_go \
    && rm -rf /tmp/unitree_ros2

WORKDIR /opt/unitree_ws
RUN source /opt/ros/humble/setup.bash \
    && colcon build --merge-install --packages-select unitree_api unitree_go

COPY config/cyclonedds.xml.template /opt/go2-control/config/cyclonedds.xml.template
COPY go2_control /opt/go2-control/go2_control
COPY entrypoint.sh /opt/go2-control/entrypoint.sh
RUN chmod +x /opt/go2-control/entrypoint.sh

ENV RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ENV ROS_DOMAIN_ID=0
ENV CYCLONEDDS_INTERFACE=eth0

ENTRYPOINT ["/opt/go2-control/entrypoint.sh"]
CMD ["state-monitor"]

