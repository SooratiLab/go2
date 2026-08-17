"""
scenarios.py -- scripted object trajectories with exact ground-truth state.

A scenario owns two things: where every scripted object is at any time t
(the ground truth the harness scores against), and how that maps onto the
MuJoCo scene's mocap bodies. Keeping both in one place means the ground
truth can never drift from what the sensor actually sees.

Units: metres and seconds throughout.
"""
from dataclasses import dataclass

import numpy as np


@dataclass
class ObjectState:
    """Ground-truth state of one scripted object at a point in time."""
    position: np.ndarray   # (3,) m, world frame
    velocity: np.ndarray   # (3,) m/s, world frame
    moving: bool


class ScriptedScenario:
    """Common sensor trajectory boundary for every scripted scene."""

    object_ids = ()
    environment_body_ids = ()
    inactive_body_ids = ()
    sensor_body_id = "lidar_mount"
    sensor_z = 0.5

    @property
    def mocap_body_ids(self):
        return ((self.sensor_body_id,) + tuple(self.object_ids) +
                tuple(self.environment_body_ids) +
                tuple(self.inactive_body_ids))

    def sensor_position(self, t: float) -> np.ndarray:
        """Exact lidar position in metres in the MuJoCo world frame."""
        return np.array([0.0, 0.0, self.sensor_z])

    def apply_sensor(self, data, mocap_ids: dict, t: float):
        data.mocap_pos[mocap_ids[self.sensor_body_id]] = self.sensor_position(t)

    def park_inactive_objects(self, data, mocap_ids: dict):
        # Scenarios share one MJCF. Parking unused mocap geoms below the floor
        # keeps them out of ray traces without maintaining nearly identical
        # scene files for each combination of objects and surfaces.
        for body_id in self.inactive_body_ids:
            data.mocap_pos[mocap_ids[body_id]] = np.array([0.0, 0.0, -10.0])


class LinearSensorMotion:
    """Reusable straight sensor path for controlled moving-scene A/B tests."""

    def configure_sensor_motion(self, duration, x_start=-3.0, x_end=3.0,
                                travel_y=-3.0, speed=0.5, t_start=4.0):
        self.sensor_x_start = x_start
        self.sensor_x_end = x_end
        self.sensor_travel_y = travel_y
        self.sensor_speed = speed
        self.sensor_t_start = t_start
        if speed <= 0:
            raise ValueError("sensor speed must be greater than zero")
        self.sensor_travel_distance = abs(x_end - x_start)
        self.sensor_t_end = t_start + self.sensor_travel_distance / speed
        self.sensor_direction = np.sign(x_end - x_start)
        if self.sensor_t_end > duration:
            raise ValueError(
                f"sensor travel finishes at t={self.sensor_t_end:.1f}s, "
                f"after the {duration}s scenario ends")

    def sensor_position(self, t: float) -> np.ndarray:
        if t <= self.sensor_t_start:
            x = self.sensor_x_start
        elif t >= self.sensor_t_end:
            x = self.sensor_x_end
        else:
            x = (self.sensor_x_start + self.sensor_direction *
                 self.sensor_speed * (t - self.sensor_t_start))
        return np.array([x, self.sensor_travel_y, self.sensor_z])

    def sensor_motion_window(self):
        return self.sensor_t_start, self.sensor_t_end


class StationaryEmpty(ScriptedScenario):
    """Stationary sensor in an empty room for the false-positive floor."""

    name = "stationary_empty"
    inactive_body_ids = ("walker", "low_hazard", "ramp")

    def __init__(self, duration=20.0):
        self.duration = duration

    def apply(self, data, mocap_ids: dict, t: float):
        self.apply_sensor(data, mocap_ids, t)
        self.park_inactive_objects(data, mocap_ids)


class StationaryWalker(ScriptedScenario):
    """
    Stationary sensor, one person who stands, walks a straight line, then
    stands again -- the sim analogue of the soton_indoor reference session
    (stationary dog, person walking past).

    Timeline: the walker stands at (x_start, walk_y) until t_start, walks
    at constant speed toward (x_end, walk_y), then stands at the end
    position for the rest of the scenario. Detection latency is measured
    from t_start, because a stationary person produces no "moved" points
    for background subtraction until they actually move.
    """

    name = "stationary_walker"
    object_ids = ("walker",)
    tracked_object_id = "walker"
    inactive_body_ids = ("low_hazard", "ramp")

    def __init__(self, duration=20.0, walk_y=2.5, x_start=-4.5, x_end=4.5,
                 speed=1.2, t_start=6.0, z_center=0.85):
        self.duration = duration
        self.walk_y = walk_y
        self.x_start = x_start
        self.x_end = x_end
        self.speed = speed
        self.t_start = t_start
        self.z_center = z_center
        self.walk_distance = abs(x_end - x_start)
        self.t_end = t_start + self.walk_distance / speed
        self.direction = np.sign(x_end - x_start)
        if self.t_end > duration:
            raise ValueError(
                f"walk finishes at t={self.t_end:.1f}s, after the "
                f"{duration}s scenario ends")

    def state(self, object_id: str, t: float) -> ObjectState:
        if object_id != self.tracked_object_id:
            raise KeyError(f"unknown object {object_id!r}")
        if t <= self.t_start:
            x = self.x_start
            moving = False
        elif t >= self.t_end:
            x = self.x_end
            moving = False
        else:
            x = self.x_start + self.direction * self.speed * (t - self.t_start)
            moving = True
        velocity = np.array(
            [self.direction * self.speed if moving else 0.0, 0.0, 0.0])
        position = np.array([x, self.walk_y, self.z_center])
        return ObjectState(position=position, velocity=velocity, moving=moving)

    def motion_window(self, object_id: str):
        """(t_start, t_end) of actual motion for the given object."""
        if object_id != self.tracked_object_id:
            raise KeyError(f"unknown object {object_id!r}")
        return self.t_start, self.t_end

    def apply(self, data, mocap_ids: dict, t: float):
        """Set mocap body positions in the MuJoCo data for time t."""
        self.apply_sensor(data, mocap_ids, t)
        state = self.state(self.tracked_object_id, t)
        data.mocap_pos[mocap_ids[self.tracked_object_id]] = state.position
        self.park_inactive_objects(data, mocap_ids)


class MovingEmpty(LinearSensorMotion, ScriptedScenario):
    """
    Translating sensor in an empty room for moving-viewpoint false positives.

    The lidar stands briefly, travels parallel to the south wall, then stands
    again. Boxes remain in the room so translation reveals and hides static
    surfaces, exercising the visibility gate without registration error.
    """

    name = "moving_empty"
    inactive_body_ids = ("walker", "low_hazard", "ramp")

    def __init__(self, duration=20.0, x_start=-3.0, x_end=3.0,
                 travel_y=-3.0, speed=0.5, t_start=4.0):
        self.duration = duration
        self.configure_sensor_motion(
            duration, x_start, x_end, travel_y, speed, t_start)

    def apply(self, data, mocap_ids: dict, t: float):
        self.apply_sensor(data, mocap_ids, t)
        self.park_inactive_objects(data, mocap_ids)


class MovingWalker(LinearSensorMotion, StationaryWalker):
    """Existing walker path observed from the existing moving sensor path."""

    name = "moving_walker"

    def __init__(self, duration=20.0):
        # Reusing both baselines unchanged makes differences attributable to
        # viewpoint motion rather than a second walker or sensor trajectory.
        StationaryWalker.__init__(self, duration=duration)
        self.configure_sensor_motion(duration)


class MovingSlopeEmpty(MovingEmpty):
    """Moving sensor viewing a static incline with no dynamic objects."""

    name = "moving_slope_empty"
    environment_body_ids = ("ramp",)
    inactive_body_ids = ("walker", "low_hazard")
    ramp_position = np.array([0.0, 0.0, 0.40])

    def apply(self, data, mocap_ids: dict, t: float):
        self.apply_sensor(data, mocap_ids, t)
        # The ramp geom carries its fixed 10-degree rotation in MJCF. Only its
        # position is scripted so the same body can be parked in other scenes.
        data.mocap_pos[mocap_ids["ramp"]] = self.ramp_position
        self.park_inactive_objects(data, mocap_ids)


class StationaryLowHazard(StationaryWalker):
    """Stationary sensor observing a moving object only 0.30 m tall."""

    name = "stationary_low_hazard"
    object_ids = ("low_hazard",)
    tracked_object_id = "low_hazard"
    inactive_body_ids = ("walker", "ramp")

    def __init__(self, duration=20.0):
        # A slower 1 m/s path keeps the low object in motion for nine seconds,
        # long enough to distinguish genuine preservation from one lucky hit.
        super().__init__(duration=duration, speed=1.0, z_center=0.15)


SCENARIOS = {
    StationaryEmpty.name: StationaryEmpty,
    StationaryWalker.name: StationaryWalker,
    MovingEmpty.name: MovingEmpty,
    MovingWalker.name: MovingWalker,
    MovingSlopeEmpty.name: MovingSlopeEmpty,
    StationaryLowHazard.name: StationaryLowHazard,
}
