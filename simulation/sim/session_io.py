"""
session_io.py -- writers for the exported session layout.

The PCD/poses layout must stay byte-compatible with the Go2 LiDAR project's
export/export_fastlio.py output, because the whole point of this export is
that lidar-work's evaluation/offline_pipeline.run_pipeline() consumes it
unmodified:

  <session>/pcd/frame_NNNNNN.pcd   binary PCD v0.7, x y z intensity, MILLIMETRES
  <session>/poses.csv              frame,timestamp,x,y,z,qx,qy,qz,qw, metres,
                                   one row per RAW SCAN (not per frame)
  <session>/ground_truth.csv       this repo's addition: per-object state per scan
  <session>/scenario.json          this repo's addition: provenance

The two extra files sit alongside the pipeline's expected layout without
disturbing it (run_pipeline only reads pcd/ and poses.csv).
"""
import csv
import json
import os
from pathlib import Path


def write_pcd_binary(path: str, points_mm):
    """
    Write an (N, 4) float32 array as a binary PCD (x y z intensity, mm).

    Header layout mirrors export_fastlio.py's write_pcd_binary exactly --
    evaluation/pcd_io.py's reader parses FIELDS/SIZE/TYPE/POINTS from it,
    so any drift here silently breaks the consumer rather than failing
    loudly. Intensity is carried (as 0.0) because the reader expects the
    four-field layout.
    """
    n = len(points_mm)
    header = (
        "# .PCD v0.7 - Point Cloud Data file format\n"
        "VERSION 0.7\n"
        "FIELDS x y z intensity\n"
        "SIZE 4 4 4 4\n"
        "TYPE F F F F\n"
        "COUNT 1 1 1 1\n"
        f"WIDTH {n}\n"
        "HEIGHT 1\n"
        "VIEWPOINT 0 0 0 1 0 0 0\n"
        f"POINTS {n}\n"
        "DATA binary\n"
    )
    with open(path, 'wb') as f:
        f.write(header.encode('ascii'))
        f.write(points_mm.astype('float32').tobytes())


def write_poses_csv(path: str, rows):
    """
    rows: sequence of (frame_idx, timestamp, x, y, z, qx, qy, qz, qw).

    One row per raw scan; frame_idx is the accumulated window the scan
    belongs to (scan_idx // accumulate), matching the exporter's semantics
    where frame_count is read at scan-append time. offline_pipeline's
    load_frame_poses takes the LAST row within each frame group, so the
    pose recorded here should be the sensor pose at scan time.
    """
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['frame', 'timestamp', 'x', 'y', 'z', 'qx', 'qy', 'qz', 'qw'])
        w.writerows(rows)


def write_ground_truth_csv(path: str, rows):
    """
    rows: sequence of (timestamp, object_id, x, y, z, vx, vy, vz, moving).
    Long format -- one row per object per scan -- so object counts can
    change between scenarios without a schema break.
    """
    with open(path, 'w', newline='') as f:
        w = csv.writer(f)
        w.writerow(['timestamp', 'object_id', 'x', 'y', 'z',
                    'vx', 'vy', 'vz', 'moving'])
        w.writerows(rows)


def write_scenario_json(path: str, meta: dict):
    with open(path, 'w') as f:
        json.dump(meta, f, indent=2, sort_keys=True)


def ensure_session_dir(session_dir: str, overwrite: bool = False):
    """Create an export directory without silently mixing two sessions."""
    session = Path(session_dir)
    pcd_dir = session / 'pcd'
    managed_files = [
        session / 'poses.csv',
        session / 'ground_truth.csv',
        session / 'scenario.json',
    ]
    old_frames = list(pcd_dir.glob('frame_*.pcd')) if pcd_dir.exists() else []
    existing = [path for path in managed_files if path.exists()] + old_frames
    if existing and not overwrite:
        raise FileExistsError(
            f"session {session} already contains an export; pass --overwrite "
            "to replace its generated files")

    if overwrite:
        # Remove only files owned by this exporter. Other notes or artifacts
        # in the session directory may be valuable and are left untouched.
        for path in existing:
            path.unlink()

    pcd_dir.mkdir(parents=True, exist_ok=True)
    return str(pcd_dir)
