#!/usr/bin/env python3
"""Combine independent stop sources into one fail-safe control request."""
import json

import rclpy
from rclpy.executors import ExternalShutdownException
from rclpy.node import Node
from std_msgs.msg import Bool, String

from stop_arbiter_policy import StopArbiter


class StopArbiterNode(Node):
    def __init__(self):
        super().__init__("go2_stop_arbiter")
        self.declare_parameter(
            "source_topics_csv", "/go2_control/stop/perception")
        self.declare_parameter("source_timeout", 2.5)
        self.declare_parameter(
            "output_topic", "/go2_control/stop_requested")
        self.declare_parameter("status_topic", "/go2_control/stop_status")

        source_topics = self._parse_source_topics(
            str(self.get_parameter("source_topics_csv").value))
        self._arbiter = StopArbiter(
            source_topics,
            float(self.get_parameter("source_timeout").value),
        )
        self._output_publisher = self.create_publisher(
            Bool, str(self.get_parameter("output_topic").value), 10)
        self._status_publisher = self.create_publisher(
            String, str(self.get_parameter("status_topic").value), 10)

        self._subscriptions = [
            self.create_subscription(
                Bool,
                topic,
                lambda message, source=topic: self._source_cb(source, message),
                10,
            )
            for topic in source_topics
        ]
        self.create_timer(0.25, self._publish_decision)
        self.get_logger().warning(
            "stop arbiter waiting for fresh input from: %s"
            % ", ".join(source_topics))

    @staticmethod
    def _parse_source_topics(value):
        topics = tuple(
            dict.fromkeys(part.strip() for part in value.split(",") if part.strip())
        )
        if not topics:
            raise ValueError("source_topics_csv must contain at least one topic")
        if any(not topic.startswith("/") for topic in topics):
            raise ValueError("stop source topics must be absolute ROS topic names")
        return topics

    def _now_seconds(self):
        return self.get_clock().now().nanoseconds * 1e-9

    def _source_cb(self, source, message):
        self._arbiter.update(source, bool(message.data), self._now_seconds())
        self._publish_decision()

    def _publish_decision(self):
        decision = self._arbiter.evaluate(self._now_seconds())
        self._output_publisher.publish(
            Bool(data=decision.stop_requested))
        self._status_publisher.publish(
            String(
                data=json.dumps(
                    {
                        "stop_requested": decision.stop_requested,
                        "reason": decision.reason,
                        "active_sources": decision.active_sources,
                        "stale_sources": decision.stale_sources,
                    },
                    sort_keys=True,
                )
            )
        )


def main():
    rclpy.init()
    node = StopArbiterNode()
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

