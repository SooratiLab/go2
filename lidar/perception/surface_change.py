"""Local-surface rejection for sparse point-cloud change candidates.

Point-to-point differencing treats a newly sampled location on an unchanged
surface as motion.  This module fits a small plane to the previous frame around
each candidate and measures displacement normal to that plane.  Tangential
resampling of a floor or wall can then be rejected without assuming a fixed
floor height.

The check is deliberately monotonic: callers pass points that already exceeded
the established point-to-point threshold, and this module may only reject
them.  Sparse or rough reference neighbourhoods fail open so an unreliable
plane fit cannot silently remove a real object.

Units are metres throughout.
"""
from dataclasses import dataclass

import numpy as np
from scipy.spatial import cKDTree


@dataclass(frozen=True)
class PointToPlaneResult:
    """Masks and residuals for one batch of existing change candidates."""

    changed_mask: np.ndarray
    supported_mask: np.ndarray
    residuals: np.ndarray


def point_to_plane_changed_mask(
        candidates: np.ndarray,
        reference_points: np.ndarray,
        threshold: float,
        neighbor_count: int = 8,
        max_neighbor_distance: float = 0.5,
        max_surface_roughness: float = 0.05,
        reference_tree=None,
) -> PointToPlaneResult:
    """Return which existing candidates remain changed relative to a surface.

    A candidate has usable surface support when all requested neighbours lie
    within ``max_neighbor_distance`` and their RMS orthogonal roughness is at
    most ``max_surface_roughness``.  The smallest-eigenvalue covariance vector
    is the local plane normal.  Unsupported candidates remain changed, which
    preserves the established detector wherever the previous scan is too
    sparse or non-planar for a trustworthy fit.
    """
    if threshold < 0:
        raise ValueError("threshold must be non-negative")
    if neighbor_count < 3:
        raise ValueError("neighbor_count must be at least 3")
    if max_neighbor_distance <= 0:
        raise ValueError("max_neighbor_distance must be greater than zero")
    if max_surface_roughness < 0:
        raise ValueError("max_surface_roughness must be non-negative")

    n_candidates = len(candidates)
    if n_candidates == 0:
        empty_bool = np.zeros(0, dtype=bool)
        return PointToPlaneResult(
            changed_mask=empty_bool,
            supported_mask=empty_bool.copy(),
            residuals=np.empty(0, dtype=float),
        )

    # Fewer than three reference points cannot define a plane.  Requiring the
    # full configured neighbourhood also keeps behaviour predictable instead
    # of silently changing the fit size from frame to frame.
    if len(reference_points) < neighbor_count:
        return PointToPlaneResult(
            changed_mask=np.ones(n_candidates, dtype=bool),
            supported_mask=np.zeros(n_candidates, dtype=bool),
            residuals=np.full(n_candidates, np.nan),
        )

    # The established detector already builds this tree. Accepting it here
    # avoids rebuilding a large previous-frame index for an optional rejection
    # stage, while direct callers retain a self-contained API.
    tree = (reference_tree if reference_tree is not None
            else cKDTree(reference_points))
    distances, indices = tree.query(candidates, k=neighbor_count)
    neighbours = reference_points[indices]
    centres = neighbours.mean(axis=1)
    centred = neighbours - centres[:, None, :]
    covariance = np.einsum(
        "nki,nkj->nij", centred, centred) / neighbor_count
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)

    normals = eigenvectors[:, :, 0]
    residuals = np.abs(np.einsum(
        "ni,ni->n", candidates - centres, normals))
    roughness = np.sqrt(np.maximum(eigenvalues[:, 0], 0.0))

    # A line-like neighbourhood has no unique plane normal even if its
    # smallest eigenvalue is zero.  Fail open rather than allowing numerical
    # eigenvector choice to reject a candidate.
    has_two_dimensional_support = eigenvalues[:, 1] > 1e-8
    supported = (
        (distances[:, -1] <= max_neighbor_distance)
        & (roughness <= max_surface_roughness)
        & has_two_dimensional_support
    )
    changed = (~supported) | (residuals > threshold)
    return PointToPlaneResult(
        changed_mask=changed,
        supported_mask=supported,
        residuals=residuals,
    )
