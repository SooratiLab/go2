"""Scan-level moving-event evidence from several recent depth images.

This is a bounded adaptation of the three occlusion principles in Wu et al.,
"Moving Event Detection from LiDAR Point Streams" (Nature Communications,
2024). It is not a reproduction of M-detector. The stored Mid-360 sessions
contain one timestamp per registered scan, not a timestamp for every point,
so this module evaluates a complete scan at once and cannot reproduce the
paper's point-arrival latency.

Inputs are ego-motion-compensated world-frame points and the matching sensor
position. Each historical scan retains its own origin and depth image. A
current point is an event seed when it repeatedly occludes older surfaces,
or when a consistent sequence of historical returns shows the point moving
towards or away from the sensor along a ray. Seeds near recently observed
non-event map points are rejected. Finally, points in the same small voxels as
surviving seeds are recovered so sparse event labels do not unnecessarily
split a physical object before downstream clustering.
"""
from collections import deque
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree

from range_image import _bin_indices, points_to_spherical


@dataclass
class MultiDepthEventResult:
    """One detector update and its screening diagnostics."""

    moved_points: np.ndarray
    history_images: int
    crossing_candidates: int
    receding_candidates: int
    approaching_candidates: int
    map_rejected_candidates: int
    seed_events: int
    recovered_events: int


@dataclass
class _DepthImage:
    origin: np.ndarray
    min_ranges: np.ndarray
    max_ranges: np.ndarray
    min_points: np.ndarray
    max_points: np.ndarray


def _validate_points(points, origin):
    points = np.asarray(points, dtype=float)
    origin = np.asarray(origin, dtype=float).reshape(3)
    if points.ndim != 2 or points.shape[1:] != (3,):
        raise ValueError("points must have shape (N, 3)")
    if not np.all(np.isfinite(points)) or not np.all(np.isfinite(origin)):
        raise ValueError("points and sensor position must be finite")
    return points, origin


def _build_depth_image(points, origin, azimuth_bins, elevation_bins):
    shape = (elevation_bins, azimuth_bins)
    min_ranges = np.full(shape, np.inf)
    max_ranges = np.full(shape, -np.inf)
    min_points = np.full((*shape, 3), np.nan)
    max_points = np.full((*shape, 3), np.nan)
    if len(points) == 0:
        return _DepthImage(
            origin.copy(), min_ranges, max_ranges, min_points, max_points)

    ranges, azimuth, elevation = points_to_spherical(points, origin)
    azimuth_indices, elevation_indices = _bin_indices(
        azimuth, elevation, azimuth_bins, elevation_bins)
    flat_indices = elevation_indices * azimuth_bins + azimuth_indices

    near_order = np.argsort(ranges)
    near_pixels = flat_indices[near_order]
    _, near_first = np.unique(near_pixels, return_index=True)
    near_indices = near_order[near_first]
    near_azimuth = azimuth_indices[near_indices]
    near_elevation = elevation_indices[near_indices]
    min_ranges[near_elevation, near_azimuth] = ranges[near_indices]
    min_points[near_elevation, near_azimuth] = points[near_indices]

    far_order = np.argsort(-ranges)
    far_pixels = flat_indices[far_order]
    _, far_first = np.unique(far_pixels, return_index=True)
    far_indices = far_order[far_first]
    far_azimuth = azimuth_indices[far_indices]
    far_elevation = elevation_indices[far_indices]
    max_ranges[far_elevation, far_azimuth] = ranges[far_indices]
    max_points[far_elevation, far_azimuth] = points[far_indices]
    return _DepthImage(
        origin.copy(), min_ranges, max_ranges, min_points, max_points)


def _query_depth_image(image, points, azimuth_bins, elevation_bins,
                       neighbor_pixels):
    """Query extrema and their world points in a bounded pixel neighbourhood."""
    ranges, azimuth, elevation = points_to_spherical(points, image.origin)
    azimuth_indices, elevation_indices = _bin_indices(
        azimuth, elevation, azimuth_bins, elevation_bins)
    queried_min = np.full(len(points), np.inf)
    queried_max = np.full(len(points), -np.inf)
    queried_min_points = np.full((len(points), 3), np.nan)
    queried_max_points = np.full((len(points), 3), np.nan)

    for elevation_offset in range(-neighbor_pixels, neighbor_pixels + 1):
        shifted_elevation = elevation_indices + elevation_offset
        valid_elevation = (
            (shifted_elevation >= 0)
            & (shifted_elevation < elevation_bins)
        )
        clipped_elevation = np.clip(
            shifted_elevation, 0, elevation_bins - 1)
        for azimuth_offset in range(-neighbor_pixels, neighbor_pixels + 1):
            shifted_azimuth = (
                azimuth_indices + azimuth_offset) % azimuth_bins
            candidate_min = image.min_ranges[
                clipped_elevation, shifted_azimuth]
            candidate_max = image.max_ranges[
                clipped_elevation, shifted_azimuth]

            better_min = (
                valid_elevation & (candidate_min < queried_min))
            queried_min[better_min] = candidate_min[better_min]
            queried_min_points[better_min] = image.min_points[
                clipped_elevation[better_min],
                shifted_azimuth[better_min],
            ]

            better_max = (
                valid_elevation & (candidate_max > queried_max))
            queried_max[better_max] = candidate_max[better_max]
            queried_max_points[better_max] = image.max_points[
                clipped_elevation[better_max],
                shifted_azimuth[better_max],
            ]

    return (
        ranges,
        queried_min,
        queried_max,
        queried_min_points,
        queried_max_points,
    )


def _points_in_seed_voxels(points, seed_points, voxel_size):
    if len(seed_points) == 0:
        return np.zeros(len(points), dtype=bool)
    point_voxels = np.floor(points / voxel_size).astype(np.int64)
    seed_voxels = np.floor(seed_points / voxel_size).astype(np.int64)
    seed_keys = {tuple(voxel) for voxel in seed_voxels}
    return np.fromiter(
        (tuple(voxel) in seed_keys for voxel in point_voxels),
        dtype=bool,
        count=len(points),
    )


class MultiDepthEventDetector:
    """Detect scan-level moving events against a short depth-image library."""

    def __init__(
        self,
        history_images=5,
        minimum_history_images=3,
        azimuth_bins=180,
        elevation_bins=60,
        neighbor_pixels=1,
        depth_tolerance=0.15,
        crossing_min_images=2,
        parallel_images=3,
        parallel_min_step=0.05,
        map_history_images=10,
        map_consistency_distance=0.10,
        event_voxel_size=0.20,
    ):
        integer_minima = {
            "history_images": (history_images, 1),
            "minimum_history_images": (minimum_history_images, 1),
            "azimuth_bins": (azimuth_bins, 1),
            "elevation_bins": (elevation_bins, 1),
            "neighbor_pixels": (neighbor_pixels, 0),
            "crossing_min_images": (crossing_min_images, 1),
            "parallel_images": (parallel_images, 2),
            "map_history_images": (map_history_images, 1),
        }
        for name, (value, minimum) in integer_minima.items():
            if int(value) != value or value < minimum:
                raise ValueError(f"{name} must be an integer >= {minimum}")
        if minimum_history_images > history_images:
            raise ValueError(
                "minimum_history_images cannot exceed history_images")
        if crossing_min_images > history_images:
            raise ValueError(
                "crossing_min_images cannot exceed history_images")
        if parallel_images > history_images:
            raise ValueError("parallel_images cannot exceed history_images")
        nonnegative = {
            "depth_tolerance": depth_tolerance,
            "parallel_min_step": parallel_min_step,
            "map_consistency_distance": map_consistency_distance,
        }
        if any(value < 0 for value in nonnegative.values()):
            raise ValueError("distance thresholds must be non-negative")
        if event_voxel_size <= 0:
            raise ValueError("event_voxel_size must be positive")

        self.history_images = int(history_images)
        self.minimum_history_images = int(minimum_history_images)
        self.azimuth_bins = int(azimuth_bins)
        self.elevation_bins = int(elevation_bins)
        self.neighbor_pixels = int(neighbor_pixels)
        self.depth_tolerance = depth_tolerance
        self.crossing_min_images = int(crossing_min_images)
        self.parallel_images = int(parallel_images)
        self.parallel_min_step = parallel_min_step
        self.map_consistency_distance = map_consistency_distance
        self.event_voxel_size = event_voxel_size
        self._images = deque(maxlen=self.history_images)
        self._static_points = deque(maxlen=int(map_history_images))

    def reset(self):
        """Forget depth and static-map history after a timestamp reset."""
        self._images.clear()
        self._static_points.clear()

    def _append_history(self, points, origin, non_event_mask):
        self._images.append(_build_depth_image(
            points,
            origin,
            self.azimuth_bins,
            self.elevation_bins,
        ))
        self._static_points.append(points[non_event_mask].copy())

    def update(self, points, sensor_position):
        points, sensor_position = _validate_points(points, sensor_position)
        history_count = len(self._images)
        empty_result = MultiDepthEventResult(
            moved_points=np.empty((0, 3)),
            history_images=history_count,
            crossing_candidates=0,
            receding_candidates=0,
            approaching_candidates=0,
            map_rejected_candidates=0,
            seed_events=0,
            recovered_events=0,
        )
        if history_count < self.minimum_history_images or len(points) == 0:
            self._append_history(
                points, sensor_position, np.ones(len(points), dtype=bool))
            return empty_result

        queried = [
            _query_depth_image(
                image,
                points,
                self.azimuth_bins,
                self.elevation_bins,
                self.neighbor_pixels,
            )
            for image in self._images
        ]
        current_ranges = np.stack([item[0] for item in queried])
        historical_min = np.stack([item[1] for item in queried])
        historical_max = np.stack([item[2] for item in queried])
        nearer = (
            np.isfinite(historical_min)
            & (current_ranges < historical_min - self.depth_tolerance)
        )
        farther = (
            np.isfinite(historical_max)
            & (current_ranges > historical_max + self.depth_tolerance)
        )

        crossing = nearer.sum(axis=0) >= self.crossing_min_images
        receding = np.zeros(len(points), dtype=bool)
        approaching = np.zeros(len(points), dtype=bool)
        if history_count >= self.parallel_images:
            recent = queried[-self.parallel_images:]
            recent_farther = farther[-self.parallel_images:]
            recent_nearer = nearer[-self.parallel_images:]
            min_support = np.stack([item[3] for item in recent])
            max_support = np.stack([item[4] for item in recent])

            # Compare every historical support point from the current origin.
            # This removes the direct range offset caused by a translating
            # sensor before testing the repeated self-occlusion order.
            min_depths = np.linalg.norm(
                min_support - sensor_position[None, None, :], axis=2)
            max_depths = np.linalg.norm(
                max_support - sensor_position[None, None, :], axis=2)
            current_depth = np.linalg.norm(
                points - sensor_position[None, :], axis=1)
            approaching_sequence = np.vstack([min_depths, current_depth])
            receding_sequence = np.vstack([max_depths, current_depth])
            approaching = (
                recent_nearer.all(axis=0)
                & np.isfinite(approaching_sequence).all(axis=0)
                & (np.diff(approaching_sequence, axis=0)
                   < -self.parallel_min_step).all(axis=0)
            )
            receding = (
                recent_farther.all(axis=0)
                & np.isfinite(receding_sequence).all(axis=0)
                & (np.diff(receding_sequence, axis=0)
                   > self.parallel_min_step).all(axis=0)
            )

        candidate_mask = crossing | receding | approaching
        map_rejected = np.zeros(len(points), dtype=bool)
        map_clouds = [cloud for cloud in self._static_points if len(cloud)]
        if np.any(candidate_mask) and map_clouds:
            static_tree = cKDTree(np.concatenate(map_clouds))
            distances, _ = static_tree.query(points[candidate_mask], k=1)
            candidate_indices = np.flatnonzero(candidate_mask)
            map_rejected[candidate_indices] = (
                distances <= self.map_consistency_distance)

        seed_mask = candidate_mask & ~map_rejected
        recovered_mask = _points_in_seed_voxels(
            points, points[seed_mask], self.event_voxel_size)
        non_event_mask = ~recovered_mask
        self._append_history(points, sensor_position, non_event_mask)
        return MultiDepthEventResult(
            moved_points=points[recovered_mask],
            history_images=history_count,
            crossing_candidates=int(crossing.sum()),
            receding_candidates=int(receding.sum()),
            approaching_candidates=int(approaching.sum()),
            map_rejected_candidates=int(map_rejected.sum()),
            seed_events=int(seed_mask.sum()),
            recovered_events=int(recovered_mask.sum()),
        )
