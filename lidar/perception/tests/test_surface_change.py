"""Tests for local point-to-plane change rejection."""
import numpy as np
import pytest

from surface_change import point_to_plane_changed_mask


def _plane(z=0.0):
    xy = np.array([
        [x, y]
        for x in np.linspace(-0.5, 0.5, 5)
        for y in np.linspace(-0.5, 0.5, 5)
    ])
    return np.column_stack([xy, np.full(len(xy), z)])


def test_rejects_tangential_resampling_of_same_plane():
    reference = _plane()
    candidates = np.array([
        [0.12, 0.12, 0.0],
        [-0.12, -0.12, 0.0],
    ])

    result = point_to_plane_changed_mask(
        candidates, reference, threshold=0.1)

    assert result.supported_mask.tolist() == [True, True]
    assert result.changed_mask.tolist() == [False, False]
    assert result.residuals == pytest.approx([0.0, 0.0], abs=1e-12)


def test_keeps_surface_displaced_along_normal():
    result = point_to_plane_changed_mask(
        np.array([[0.12, 0.12, 0.3]]),
        _plane(),
        threshold=0.1,
    )

    assert result.supported_mask.tolist() == [True]
    assert result.changed_mask.tolist() == [True]
    assert result.residuals == pytest.approx([0.3])


def test_sparse_reference_fails_open():
    result = point_to_plane_changed_mask(
        np.array([[1.0, 0.0, 0.0]]),
        np.array([[0.0, 0.0, 0.0], [0.1, 0.0, 0.0]]),
        threshold=0.1,
    )

    assert result.supported_mask.tolist() == [False]
    assert result.changed_mask.tolist() == [True]
    assert np.isnan(result.residuals[0])


def test_line_like_reference_fails_open():
    reference = np.column_stack([
        np.linspace(-0.5, 0.5, 12),
        np.zeros(12),
        np.zeros(12),
    ])

    result = point_to_plane_changed_mask(
        np.array([[0.0, 0.2, 0.0]]),
        reference,
        threshold=0.1,
    )

    assert result.supported_mask.tolist() == [False]
    assert result.changed_mask.tolist() == [True]


@pytest.mark.parametrize(
    "kwargs, message",
    [
        ({"threshold": -0.1}, "threshold"),
        ({"threshold": 0.1, "neighbor_count": 2}, "neighbor_count"),
        ({"threshold": 0.1, "max_neighbor_distance": 0.0},
         "max_neighbor_distance"),
        ({"threshold": 0.1, "max_surface_roughness": -0.1},
         "max_surface_roughness"),
    ],
)
def test_rejects_invalid_parameters(kwargs, message):
    with pytest.raises(ValueError, match=message):
        point_to_plane_changed_mask(
            np.empty((0, 3)), np.empty((0, 3)), **kwargs)
