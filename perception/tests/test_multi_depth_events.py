import numpy as np

from multi_depth_events import MultiDepthEventDetector


def _detector(**overrides):
    parameters = {
        "history_images": 3,
        "minimum_history_images": 3,
        "azimuth_bins": 360,
        "elevation_bins": 90,
        "neighbor_pixels": 0,
        "depth_tolerance": 0.1,
        "crossing_min_images": 2,
        "parallel_images": 3,
        "parallel_min_step": 0.05,
        "map_history_images": 5,
        "map_consistency_distance": 0.05,
        "event_voxel_size": 0.2,
    }
    parameters.update(overrides)
    return MultiDepthEventDetector(**parameters)


def test_static_points_do_not_create_events():
    detector = _detector()
    points = np.array([[5.0, 0.0, 0.0], [5.0, 1.0, 0.0]])

    for _ in range(4):
        result = detector.update(points, np.zeros(3))

    assert len(result.moved_points) == 0
    assert result.seed_events == 0


def test_crossing_point_occluding_repeated_background_is_event():
    detector = _detector(map_consistency_distance=0.01)
    background = np.array([[5.0, 0.0, 0.0]])
    for _ in range(3):
        detector.update(background, np.zeros(3))

    result = detector.update(np.array([[3.0, 0.0, 0.0]]), np.zeros(3))

    assert result.crossing_candidates == 1
    assert result.seed_events == 1
    np.testing.assert_allclose(result.moved_points, [[3.0, 0.0, 0.0]])


def test_receding_depth_order_detects_motion_along_ray():
    detector = _detector(
        crossing_min_images=3,
        map_consistency_distance=0.01,
    )
    origin = np.zeros(3)
    for depth in (2.0, 2.4, 2.8):
        detector.update(np.array([[depth, 0.0, 0.0]]), origin)

    result = detector.update(np.array([[3.2, 0.0, 0.0]]), origin)

    assert result.receding_candidates == 1
    assert result.seed_events == 1


def test_approaching_depth_order_detects_motion_along_ray():
    detector = _detector(map_consistency_distance=0.01)
    origin = np.zeros(3)
    for depth in (4.0, 3.6, 3.2):
        detector.update(np.array([[depth, 0.0, 0.0]]), origin)

    result = detector.update(np.array([[2.8, 0.0, 0.0]]), origin)

    assert result.approaching_candidates == 1
    assert result.seed_events == 1


def test_static_map_rejects_false_occlusion_near_known_surface():
    detector = _detector(
        azimuth_bins=4,
        elevation_bins=2,
        map_consistency_distance=0.2,
    )
    # Coarse angular binning makes the nearer point look as though it
    # occludes the 5 m return, but it is still on a known static surface.
    history = np.array([[5.0, 0.2, 0.0], [4.9, 0.0, 0.0]])
    for _ in range(3):
        detector.update(history, np.zeros(3))

    result = detector.update(np.array([[4.75, 0.0, 0.0]]), np.zeros(3))

    assert result.map_rejected_candidates == 1
    assert result.seed_events == 0


def test_seed_voxel_recovers_neighbouring_object_points():
    detector = _detector(map_consistency_distance=0.01, event_voxel_size=0.5)
    for _ in range(3):
        detector.update(np.array([[5.0, 0.0, 0.0]]), np.zeros(3))
    current = np.array([
        [3.0, 0.0, 0.0],
        [3.1, 0.05, 0.02],
    ])

    result = detector.update(current, np.zeros(3))

    assert result.seed_events >= 1
    assert result.recovered_events == 2


def test_static_world_remains_clear_when_sensor_moves():
    detector = _detector()
    points = np.array([[5.0, 0.0, 0.0], [4.0, 1.0, 0.5]])
    for x in (0.0, 0.1, 0.2, 0.3):
        result = detector.update(points, np.array([x, 0.0, 0.0]))

    assert len(result.moved_points) == 0


def test_reset_forgets_depth_and_map_history():
    detector = _detector()
    background = np.array([[5.0, 0.0, 0.0]])
    for _ in range(3):
        detector.update(background, np.zeros(3))
    detector.reset()

    result = detector.update(np.array([[3.0, 0.0, 0.0]]), np.zeros(3))

    assert result.history_images == 0
    assert len(result.moved_points) == 0


def test_configuration_validation_rejects_impossible_history():
    with np.testing.assert_raises_regex(
        ValueError, "cannot exceed history_images"):
        MultiDepthEventDetector(history_images=2, parallel_images=3)
