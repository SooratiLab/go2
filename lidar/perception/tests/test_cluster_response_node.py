"""Exercise response callbacks without a ROS graph or command publisher."""
import importlib.util
import sys
import types
from pathlib import Path

import numpy as np
import pytest

from response_policy import NearClusterStopPolicy


@pytest.fixture
def node(monkeypatch):
    # Import substitutes are scoped to this fixture so exporter tests and
    # other modules still see their normal ROS-free import behaviour.
    for name, attrs in {
        "rclpy": {},
        "rclpy.node": {"Node": object},
        "rclpy.executors": {"ExternalShutdownException": Exception},
        "geometry_msgs.msg": {"PoseArray": object},
        "nav_msgs.msg": {"Odometry": object},
        "std_msgs.msg": {"Bool": object, "String": object},
    }.items():
        module = types.ModuleType(name)
        module.__dict__.update(attrs)
        monkeypatch.setitem(sys.modules, name, module)
    path = Path(__file__).resolve().parents[1] / "cluster_response_node.py"
    spec = importlib.util.spec_from_file_location("response_callbacks", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    result = module.ClusterResponseNode.__new__(module.ClusterResponseNode)
    result._policy = NearClusterStopPolicy()
    result._sensor_position = np.zeros(3)
    result._last_tracks_received = result._last_odom_received = 0.0
    result._input_timeout = result._odometry_timeout = 2.5
    result._fail_safe_stop = True
    result.now = 0.0
    result._now_seconds = lambda: result.now
    result.decisions = []
    result._publish_state = lambda stop, state, distance, now: result.decisions.append((stop, state))
    result.get_logger = lambda: types.SimpleNamespace(warning=lambda *args: None)
    return result


def tracks(x=None):
    poses = [] if x is None else [types.SimpleNamespace(
        position=types.SimpleNamespace(x=x, y=0.0, z=0.0))]
    return types.SimpleNamespace(poses=poses)


def odometry():
    return types.SimpleNamespace(pose=types.SimpleNamespace(
        pose=types.SimpleNamespace(position=types.SimpleNamespace(x=0., y=0., z=0.))))


def test_track_callback_cannot_clear_stale_odometry(node):
    node.now = 10.0
    node._freshness_cb()
    node._tracks_cb(tracks())
    node._freshness_cb()
    assert node.decisions == [(True, "stale_odometry")] * 3


def test_recovery_requires_new_continuous_clear_evidence(node):
    node.now = 10.0
    node._freshness_cb()
    node._odom_cb(odometry())
    node._tracks_cb(tracks())
    assert node.decisions[-1][0] is True
    node.now = 11.0
    node._tracks_cb(tracks())
    assert node.decisions[-1] == (False, "clear")


def test_gap_between_callbacks_cannot_complete_old_clear_dwell(node):
    node._policy.stop_requested = True
    node._tracks_cb(tracks())
    # Both streams recover before the timer gets a turn. Their new messages
    # must not turn the unobserved interval into a satisfied clear dwell.
    node.now = 10.0
    node._odom_cb(odometry())
    node._tracks_cb(tracks())
    assert node.decisions[-1][0] is True


def test_fresh_tracks_still_trigger_and_clear_normally(node):
    node._tracks_cb(tracks(1.0))
    assert node.decisions[-1] == (False, "pending_stop")
    node.now = 1.0
    node._tracks_cb(tracks(1.0))
    assert node.decisions[-1] == (True, "stop")
    node.now = 1.5
    node._tracks_cb(tracks())
    node.now = 2.5
    node._tracks_cb(tracks())
    assert node.decisions[-1] == (False, "clear")


def test_clock_regression_is_stale(node):
    node.now = -1.0
    node._tracks_cb(tracks())
    assert node.decisions[-1] == (True, "stale_odometry")
