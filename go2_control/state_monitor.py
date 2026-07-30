#!/usr/bin/env python3
"""Read-only health monitor for the Go2 SportModeState DDS stream."""
import time

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from rclpy.qos import qos_profile_sensor_data
from unitree_go.msg import SportModeState


class StateMonitor(Node):
    def __init__(self):
        super().__init__("go2_state_monitor")
        self.declare_parameter("state_topic", "/lf/sportmodestate")
        self.declare_parameter("message_timeout", 3.0)

        self._topic = str(self.get_parameter("state_topic").value)
        self._timeout = float(self.get_parameter("message_timeout").value)
        if self._timeout <= 0:
            raise ValueError("message_timeout must be positive")

        self._started = time.monotonic()
        self._last_message = None
        self._message_count = 0
        self._reported_healthy = False
        self.create_subscription(
            SportModeState,
            self._topic,
            self._state_cb,
            qos_profile_sensor_data,
        )
        self.create_timer(1.0, self._health_cb)
        self.get_logger().info(
            "read-only monitor waiting for unitree_go/SportModeState on %s"
            % self._topic)

    def _state_cb(self, _message):
        self._last_message = time.monotonic()
        self._message_count += 1
        if not self._reported_healthy:
            self.get_logger().info(
                "Go2 state received on %s; DDS path is working" % self._topic)
            self._reported_healthy = True

    def _health_cb(self):
        now = time.monotonic()
        reference = (
            self._last_message if self._last_message is not None else self._started
        )
        age = now - reference
        if age > self._timeout:
            self.get_logger().warning(
                "no Go2 state for %.1fs on %s; check interface, topic and robot"
                % (age, self._topic)
            )
            self._reported_healthy = False
        elif self._last_message is not None:
            self.get_logger().info(
                "Go2 state healthy: %d messages, latest %.2fs ago"
                % (self._message_count, age)
            )


def main():
    rclpy.init()
    node = StateMonitor()
    try:
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        pass
    finally:
        node.destroy_node()
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == "__main__":
    main()

