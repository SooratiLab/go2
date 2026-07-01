#!/bin/bash
set -e

source /opt/ros/humble/setup.bash
if [ -f /opt/go2_ws/install/setup.bash ]; then
  source /opt/go2_ws/install/setup.bash
fi

# gz-sim resolves URDF `package://<pkg>/...` mesh URIs (converted to
# `model://<pkg>/...` during URDF->SDF conversion) by searching
# GZ_SIM_RESOURCE_PATH for a directory named <pkg>. Point it at our
# install share dir so go2_description's meshes are found.
export GZ_SIM_RESOURCE_PATH="/opt/go2_ws/install/go2_description/share:${GZ_SIM_RESOURCE_PATH}"
export IGN_GAZEBO_RESOURCE_PATH="/opt/go2_ws/install/go2_description/share:${IGN_GAZEBO_RESOURCE_PATH}"

exec "$@"
