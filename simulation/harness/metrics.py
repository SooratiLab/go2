"""
metrics.py -- associate confirmed pipeline tracks with ground-truth objects
and compute the verification metrics the sim exists for.

All distances planar (x, y): the pipeline's own response logic works in
planar distance, and the ground-truth objects move on the ground plane.
Units: metres and seconds.
"""
import csv
import json
from pathlib import Path

import numpy as np


def load_ground_truth(path):
    """
    ground_truth.csv (long format) -> {object_id: {'t': [...], 'x': [...],
    'y': [...], 'speed': [...], 'moving': [...]}} with numpy arrays, ready
    for interpolation.
    """
    per_object = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            entry = per_object.setdefault(
                row['object_id'],
                {'t': [], 'x': [], 'y': [], 'speed': [], 'moving': []})
            entry['t'].append(float(row['timestamp']))
            entry['x'].append(float(row['x']))
            entry['y'].append(float(row['y']))
            entry['speed'].append(
                float(np.hypot(float(row['vx']), float(row['vy']))))
            entry['moving'].append(bool(int(row['moving'])))
    for entry in per_object.values():
        for key in entry:
            entry[key] = np.asarray(entry[key])
    return per_object


def load_scenario_meta(path):
    with open(path) as f:
        return json.load(f)


def gt_state_at(gt, object_id, t):
    """Interpolated ground-truth state at time t: (x, y, speed)."""
    entry = gt[object_id]
    x = np.interp(t, entry['t'], entry['x'])
    y = np.interp(t, entry['t'], entry['y'])
    speed = np.interp(t, entry['t'], entry['speed'])
    return x, y, speed


def align_track_times(track_rows, first_frame_stamp):
    """
    Copy pipeline rows onto the session's absolute timestamp axis.

    lidar-work reports ``time_s`` relative to its first accumulated frame,
    while poses.csv and simulated ground truth start at the first raw scan.
    Adding the first frame stamp prevents a one-frame time offset in latency
    and trajectory errors.
    """
    return [
        {**row, 'time_s': row['time_s'] + first_frame_stamp}
        for row in track_rows
    ]


def associate_rows(track_rows, gt, max_match):
    """
    Match each confirmed track row to the nearest ground-truth object at
    the row's timestamp. Returns a list parallel to track_rows of
    (object_id or None, planar_distance).
    """
    matches = []
    for row in track_rows:
        t = row['time_s']
        cx, cy = row['centroid_x_m'], row['centroid_y_m']
        best_id, best_dist = None, None
        for object_id in gt:
            gx, gy, _ = gt_state_at(gt, object_id, t)
            dist = float(np.hypot(cx - gx, cy - gy))
            if best_dist is None or dist < best_dist:
                best_id, best_dist = object_id, dist
        if best_dist is not None and best_dist <= max_match:
            matches.append((best_id, best_dist))
        else:
            matches.append((None, best_dist))
    return matches


def compute_metrics(track_rows, matches, gt, motion_windows, frame_stamps):
    """
    Per-object detection metrics over each object's motion window, plus
    global false-track counts.

    frame_stamps: sorted list of every exported frame's timestamp (including
    frames with no confirmed tracks) -- coverage needs the denominator to
    count frames the pipeline reported nothing on.
    """
    track_ids = sorted({row['track_id'] for row in track_rows})
    matched_ids = {row['track_id'] for row, (oid, _) in
                   zip(track_rows, matches) if oid is not None}
    unmatched_rows = [
        row for row, (oid, _) in zip(track_rows, matches) if oid is None
    ]

    objects = {}
    for object_id, (t_start, t_end) in motion_windows.items():
        window_frames = [s for s in frame_stamps if t_start <= s <= t_end]
        window_rows = [
            (row, dist) for row, (oid, dist) in zip(track_rows, matches)
            if oid == object_id and t_start <= row['time_s'] <= t_end
        ]

        first_detection = None
        if window_rows:
            first_detection = (
                min(row['time_s'] for row, _ in window_rows) - t_start)

        covered_frames = {row['frame'] for row, _ in window_rows}
        coverage = (len(covered_frames) / len(window_frames)
                    if window_frames else None)

        fragmentation = len({row['track_id'] for row, _ in window_rows})

        position_rmse = None
        speed_mae = None
        if window_rows:
            errors = []
            speed_errors = []
            for row, _ in window_rows:
                gx, gy, gspeed = gt_state_at(gt, object_id, row['time_s'])
                errors.append((row['centroid_x_m'] - gx) ** 2 +
                              (row['centroid_y_m'] - gy) ** 2)
                speed_errors.append(abs(row['speed_m_s'] - gspeed))
            position_rmse = float(np.sqrt(np.mean(errors)))
            speed_mae = float(np.mean(speed_errors))

        objects[object_id] = {
            'motion_window_s': [t_start, t_end],
            'first_detection_latency_s': first_detection,
            'frame_coverage': coverage,
            'frames_in_window': len(window_frames),
            'frames_detected': len(covered_frames),
            'fragmentation_track_ids': fragmentation,
            'position_rmse_m': position_rmse,
            'speed_mae_m_s': speed_mae,
        }

    return {
        'confirmed_track_ids': track_ids,
        'n_confirmed_tracks': len(track_ids),
        'false_track_ids': sorted(set(track_ids) - matched_ids),
        'n_false_tracks': len(set(track_ids) - matched_ids),
        'unmatched_track_row_ids': sorted({
            row['track_id'] for row in unmatched_rows}),
        'n_unmatched_track_rows': len(unmatched_rows),
        'n_track_rows': len(track_rows),
        'objects': objects,
    }
