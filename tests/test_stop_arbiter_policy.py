import math

import pytest

from stop_arbiter_policy import StopArbiter


def test_missing_sources_fail_safe_to_stop():
    decision = StopArbiter(["lidar", "camera"], source_timeout=2.0).evaluate(0.0)
    assert decision.stop_requested
    assert decision.reason == "missing_or_stale_source"
    assert decision.stale_sources == ("lidar", "camera")


def test_all_sources_must_be_fresh_and_clear():
    arbiter = StopArbiter(["lidar", "camera"], source_timeout=2.0)
    arbiter.update("lidar", False, 0.0)
    assert arbiter.evaluate(0.0).stop_requested
    arbiter.update("camera", False, 0.1)

    decision = arbiter.evaluate(0.1)
    assert not decision.stop_requested
    assert decision.reason == "all_sources_clear"


def test_any_active_source_requests_stop():
    arbiter = StopArbiter(["lidar", "camera"], source_timeout=2.0)
    arbiter.update("lidar", False, 0.0)
    arbiter.update("camera", True, 0.0)

    decision = arbiter.evaluate(0.5)
    assert decision.stop_requested
    assert decision.active_sources == ("camera",)
    assert decision.stale_sources == ()


def test_stale_clear_source_requests_stop():
    arbiter = StopArbiter(["lidar"], source_timeout=2.0)
    arbiter.update("lidar", False, 0.0)
    assert not arbiter.evaluate(2.0).stop_requested
    assert arbiter.evaluate(2.01).stop_requested


def test_clock_regression_treats_source_as_stale():
    arbiter = StopArbiter(["lidar"], source_timeout=2.0)
    arbiter.update("lidar", False, 10.0)
    assert arbiter.evaluate(1.0).stale_sources == ("lidar",)


def test_duplicate_source_names_are_deduplicated_in_order():
    arbiter = StopArbiter(["lidar", "camera", "lidar"], source_timeout=2.0)
    assert arbiter.source_names == ("lidar", "camera")


@pytest.mark.parametrize("sources", [[], [""], ["", "lidar"]])
def test_rejects_missing_source_names(sources):
    with pytest.raises(ValueError):
        StopArbiter(sources, source_timeout=2.0)


@pytest.mark.parametrize("value", [0.0, -1.0, math.inf, math.nan])
def test_rejects_invalid_timeout(value):
    with pytest.raises(ValueError):
        StopArbiter(["lidar"], source_timeout=value)


def test_rejects_unknown_source():
    arbiter = StopArbiter(["lidar"], source_timeout=2.0)
    with pytest.raises(KeyError):
        arbiter.update("camera", False, 0.0)

