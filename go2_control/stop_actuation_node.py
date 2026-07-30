#!/usr/bin/env python3
"""Guarded adapter from a generic stop request to Unitree StopMove.

Dry-run mode is the default and does not create a Unitree command publisher.
When explicitly enabled, the node publishes StopMove (API ID 1003) on
``/api/sport/request`` and repeats it at a bounded rate while the request
remains active. Clearing the request never resumes robot motion.
"""
import json

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool, String

from actuation_policy import StopCommandGate


STOP_MOVE_API_ID = 1003


class StopActuationNode(Node):
    def __init__(self):
        super().__init__("go2_stop_actuation")
        self.declare_parameter("enabled", False)
        self.declare_parameter("stop_topic", "/online_perception/stop_requested")
        self.declare_parameter("status_topic", "/go2_control/actuation_status")
        self.declare_parameter("repeat_interval", 1.0)
        self.declare_parameter("request_timeout", 2.5)

        self._enabled = bool(self.get_parameter("enabled").value)
        self._request_timeout = float(
            self.get_parameter("request_timeout").value)
        if self._request_timeout <= 0:
            raise ValueError("request_timeout must be positive")

        self._gate = StopCommandGate(
            float(self.get_parameter("repeat_interval").value))
        self._last_request_received = None
        self._request_type = None
        self._command_publisher = None

        if self._enabled:
            from unitree_api.msg import Request

            self._request_type = Request
            self._command_publisher = self.create_publisher(
                Request, "/api/sport/request", 10)

        stop_topic = str(self.get_parameter("stop_topic").value)
        status_topic = str(self.get_parameter("status_topic").value)
        self._status_publisher = self.create_publisher(String, status_topic, 10)
        self.create_subscription(Bool, stop_topic, self._request_cb, 10)
        self.create_timer(0.25, self._watchdog_cb)
        self.get_logger().warning(
            "adapter ready: enabled=%s, input=%s; %s"
            % (
                self._enabled,
                stop_topic,
                "StopMove commands may be published"
                if self._enabled
                else "dry run only, no robot command publisher",
            ))

    def _now_seconds(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _request_cb(self, msg):
        now = self._now_seconds()
        self._last_request_received = now
        self._handle_request(bool(msg.data), now, "response_topic")

    def _watchdog_cb(self):
        now = self._now_seconds()
        if (
            self._last_request_received is None
            or now - self._last_request_received > self._request_timeout
        ):
            # Silence at the actuation boundary must not be interpreted as
            # permission to continue moving.
            self._handle_request(True, now, "stale_response_topic")

    def _handle_request(self, stop_requested, now, source):
        decision = self._gate.update(stop_requested, now)
        if decision.should_send_stop:
            if self._enabled:
                request = self._request_type()
                request.header.identity.api_id = STOP_MOVE_API_ID
                self._command_publisher.publish(request)
                action = "sent_stop_move"
            else:
                action = "would_send_stop_move"
            self.get_logger().warning("%s (%s)" % (action, source))
        else:
            action = decision.reason

        self._status_publisher.publish(
            String(
                data=json.dumps(
                    {
                        "enabled": self._enabled,
                        "stop_requested": bool(stop_requested),
                        "action": action,
                        "source": source,
                    },
                    sort_keys=True,
                )
            )
        )


def main():
    rclpy.init()
    node = StopActuationNode()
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

