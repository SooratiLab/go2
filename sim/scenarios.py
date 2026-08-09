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


class StationaryWalker:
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
        if object_id != "walker":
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
        if object_id != "walker":
            raise KeyError(f"unknown object {object_id!r}")
        return self.t_start, self.t_end

    def apply(self, data, mocap_ids: dict, t: float):
        """Set mocap body positions in the MuJoCo data for time t."""
        state = self.state("walker", t)
        data.mocap_pos[mocap_ids["walker"]] = state.position


SCENARIOS = {
    StationaryWalker.name: StationaryWalker,
}
