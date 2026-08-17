FROM ros:humble-ros-base AS unitree-source

ARG UNITREE_ROS2_COMMIT=668d1ec5a05d1c38d3306bdca7d59f2ba3581a88

ENV DEBIAN_FRONTEND=noninteractive
SHELL ["/bin/bash", "-c"]

RUN apt-get update \
    && apt-get upgrade -y --no-install-recommends \
    && apt-get install -y --no-install-recommends \
      git \
      gettext-base \
      python3-colcon-common-extensions \
      ros-humble-builtin-interfaces \
      ros-humble-rmw-cyclonedds-cpp \
      ros-humble-rosidl-default-generators \
      ros-humble-rosidl-generator-dds-idl \
    && rm -rf /var/lib/apt/lists/*

# Fetch only the official Unitree message packages required to communicate
# with the Go2. The exact revision is pinned so firmware-facing message
# definitions cannot change silently between image builds. Unitree declares
# CMake 3.5 compatibility; Humble's ARM64 exports need CMP0125's modern
# find_library cache semantics. The runtime redistributes compiled Unitree
# message packages, so retain the upstream BSD notice after the temporary
# source checkout is removed.
WORKDIR /opt/unitree_ws/src
RUN git init /tmp/unitree_ros2 \
    && git -C /tmp/unitree_ros2 remote add origin \
         https://github.com/unitreerobotics/unitree_ros2.git \
    && git -C /tmp/unitree_ros2 fetch --depth 1 origin "${UNITREE_ROS2_COMMIT}" \
    && git -C /tmp/unitree_ros2 checkout --detach FETCH_HEAD \
    && install -D -m 0644 /tmp/unitree_ros2/LICENSE \
         /opt/go2-third-party/unitree_ros2-LICENSE \
    && cp -a /tmp/unitree_ros2/cyclonedds_ws/src/unitree/unitree_api \
         /opt/unitree_ws/src/unitree_api \
    && cp -a /tmp/unitree_ros2/cyclonedds_ws/src/unitree/unitree_go \
         /opt/unitree_ws/src/unitree_go \
    && sed -i '/^project(unitree_/a cmake_policy(SET CMP0125 NEW)' \
         /opt/unitree_ws/src/unitree_api/CMakeLists.txt \
         /opt/unitree_ws/src/unitree_go/CMakeLists.txt \
    && sed -i '/find_package(ament_cmake REQUIRED)/a find_package(builtin_interfaces REQUIRED)' \
         /opt/unitree_ws/src/unitree_api/CMakeLists.txt \
         /opt/unitree_ws/src/unitree_go/CMakeLists.txt \
    && rm -rf /tmp/unitree_ros2

FROM unitree-source AS unitree-api-build

RUN source /opt/ros/humble/setup.bash \
    && cmake -S /opt/unitree_ws/src/unitree_api -B /tmp/build-unitree_api \
         -DBUILD_TESTING=OFF \
         -DCMAKE_POLICY_DEFAULT_CMP0125=NEW \
    && cmake --build /tmp/build-unitree_api --parallel 2 \
    && cmake --install /tmp/build-unitree_api \
         --prefix /opt/unitree_install

FROM unitree-source AS unitree-go-build

RUN source /opt/ros/humble/setup.bash \
    && cmake -S /opt/unitree_ws/src/unitree_go -B /tmp/build-unitree_go \
         -DBUILD_TESTING=OFF \
         -DCMAKE_POLICY_DEFAULT_CMP0125=NEW \
    && cmake --build /tmp/build-unitree_go --parallel 2 \
    && cmake --install /tmp/build-unitree_go \
         --prefix /opt/unitree_install

FROM unitree-source AS runtime

COPY --from=unitree-api-build /opt/unitree_install /opt/unitree_ws/install
COPY --from=unitree-go-build /opt/unitree_install /opt/unitree_ws/install
COPY --from=unitree-source /opt/go2-third-party /usr/share/doc/go2-third-party
COPY LICENSE /usr/share/doc/go2/LICENSE

COPY config/cyclonedds.xml.template /opt/go2-control/config/cyclonedds.xml.template
COPY go2_control /opt/go2-control/go2_control
COPY entrypoint.sh /opt/go2-control/entrypoint.sh
RUN chmod +x /opt/go2-control/entrypoint.sh

ENV RMW_IMPLEMENTATION=rmw_cyclonedds_cpp
ENV ROS_DOMAIN_ID=0
ENV CYCLONEDDS_INTERFACE=eth0

ENTRYPOINT ["/opt/go2-control/entrypoint.sh"]
CMD ["state-monitor"]
