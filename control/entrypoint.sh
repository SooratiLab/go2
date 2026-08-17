#!/bin/bash
set -eo pipefail

source /opt/ros/humble/setup.bash
source /opt/unitree_ws/install/share/unitree_api/local_setup.bash
source /opt/unitree_ws/install/share/unitree_go/local_setup.bash

: "${CYCLONEDDS_INTERFACE:=eth0}"
: "${ROS_DOMAIN_ID:=0}"

if [[ ! "$CYCLONEDDS_INTERFACE" =~ ^[[:alnum:]_.:-]+$ ]]; then
    echo "Invalid CYCLONEDDS_INTERFACE: $CYCLONEDDS_INTERFACE" >&2
    exit 2
fi

if [[ ! -e "/sys/class/net/$CYCLONEDDS_INTERFACE" ]]; then
    echo "Network interface '$CYCLONEDDS_INTERFACE' is not visible in the container." >&2
    echo "Set CYCLONEDDS_INTERFACE to the Go2-facing host interface." >&2
    exit 2
fi

export CYCLONEDDS_INTERFACE ROS_DOMAIN_ID
export CYCLONEDDS_URI=file:///tmp/go2-cyclonedds.xml
envsubst '${CYCLONEDDS_INTERFACE}' \
    < /opt/go2-control/config/cyclonedds.xml.template \
    > /tmp/go2-cyclonedds.xml

case "${1:-state-monitor}" in
    state-monitor)
        shift
        exec python3 /opt/go2-control/go2_control/state_monitor.py "$@"
        ;;
    stop-arbiter)
        shift
        exec python3 /opt/go2-control/go2_control/stop_arbiter_node.py "$@"
        ;;
    stop-adapter)
        shift
        exec python3 /opt/go2-control/go2_control/stop_actuation_node.py "$@"
        ;;
    shell)
        shift
        exec bash "$@"
        ;;
    *)
        exec "$@"
        ;;
esac
