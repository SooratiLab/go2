"""
mid360_sim.py -- MuJoCo + MuJoCo-LiDAR Mid-360 simulation with exact
ground truth, exporting sessions in lidar-work's evaluation layout.

This is the FastLIO-bypass path: each raw rosette scan is registered into
the world frame with the GROUND-TRUTH sensor pose (perfect registration by
construction) and accumulated into frames exactly like export_fastlio.py
does with FastLIO output. The result is a session directory that
lidar-work's evaluation/offline_pipeline.run_pipeline() consumes
unmodified, plus ground_truth.csv / scenario.json alongside for scoring.

What this deliberately does NOT model: FastLIO registration jitter (sim
registration is perfect), sensor noise, and reflectivity-dependent returns.
See the repository README for how far to trust the numbers this produces.

Units: metres/seconds internally; PCD frames are written in millimetres to
match the export contract.
"""
import argparse
import datetime
import os
import sys
import time

import numpy as np
import mujoco
from mujoco_lidar import MjLidarWrapper
# scan_gen, not scan_gen_livox_ti: the latter imports taichi at module
# level; this pure-numpy generator loads the same precomputed Mid-360
# non-repetitive angle table without any GPU dependency.
from mujoco_lidar.scan_gen import LivoxGenerator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from scenarios import SCENARIOS
from session_io import (ensure_session_dir, write_ground_truth_csv,
                        write_pcd_binary, write_poses_csv, write_scenario_json)

SCAN_PERIOD = 0.1  # 10 Hz, matching the live Mid-360 frame rate


def run_export(args):
    if args.duration <= 0:
        raise ValueError("duration must be greater than zero")
    if args.ray_stride <= 0:
        raise ValueError("ray stride must be greater than zero")
    if args.accumulate <= 0:
        raise ValueError("accumulate must be greater than zero")

    model = mujoco.MjModel.from_xml_path(args.scene)
    data = mujoco.MjData(model)

    scenario_cls = SCENARIOS[args.scenario]
    scenario = scenario_cls(duration=args.duration)

    # Resolve mocap body ids once -- data.mocap_pos is indexed by mocap id,
    # not body id. The lidar mount is included so stationary and moving
    # scenarios use the same exact pose-writing path.
    mocap_ids = {}
    for body_id in scenario.mocap_body_ids:
        mocapid = model.body(body_id).mocapid[0]
        if mocapid < 0:
            raise RuntimeError(
                f"scene has no mocap body named {body_id!r} for scenario "
                f"{args.scenario!r}")
        mocap_ids[body_id] = mocapid

    lidar = MjLidarWrapper(model, args.site, backend=args.backend,
                           cutoff_dist=args.cutoff)
    livox = LivoxGenerator("mid360")

    n_scans = int(round(args.duration / SCAN_PERIOD))
    n_substeps = int(round(SCAN_PERIOD / model.opt.timestep))

    scans = []
    pose_rows = []
    gt_rows = []
    t0 = time.perf_counter()

    for scan_idx in range(n_scans):
        t = scan_idx * SCAN_PERIOD
        scenario.apply(data, mocap_ids, t)
        for _ in range(n_substeps):
            mujoco.mj_step(model, data)

        theta, phi = livox.sample_ray_angles(downsample=args.ray_stride)
        ranges = lidar.trace_rays(data, theta, phi)
        # No-hit rays return -1 and their "hit points" are the sensor
        # origin; mask before transforming anything.
        valid = ranges >= 0.0
        pts_local = lidar.get_hit_points()[valid]
        pts_world = pts_local @ lidar.sensor_rotation.T + lidar.sensor_position
        scans.append(pts_world)

        # Pose row per raw scan, frame index = the accumulated window this
        # scan will belong to (matches export_fastlio.py's semantics).
        frame_idx = scan_idx // args.accumulate
        # mju_mat2Quat returns [w, x, y, z]; the poses.csv contract is
        # ROS-order qx, qy, qz, qw.
        quat = np.zeros(4)
        mujoco.mju_mat2Quat(quat, np.asarray(
            data.site(args.site).xmat, dtype=np.float64))
        pos = np.asarray(data.site(args.site).xpos)
        pose_rows.append((frame_idx, t, pos[0], pos[1], pos[2],
                          quat[1], quat[2], quat[3], quat[0]))

        for object_id in scenario.object_ids:
            state = scenario.state(object_id, t)
            p, v = state.position, state.velocity
            gt_rows.append((t, object_id, p[0], p[1], p[2],
                            v[0], v[1], v[2], int(state.moving)))

    # Accumulate scans into frames and write the session.
    pcd_dir = ensure_session_dir(args.session_dir, overwrite=args.overwrite)
    n_frames = 0
    for start in range(0, n_scans, args.accumulate):
        window = scans[start:start + args.accumulate]
        merged = np.concatenate(window, axis=0)
        points_mm = np.zeros((len(merged), 4), dtype=np.float32)
        points_mm[:, :3] = merged * 1000.0  # metres -> millimetres (xyz only)
        write_pcd_binary(
            os.path.join(pcd_dir, f'frame_{n_frames:06d}.pcd'), points_mm)
        n_frames += 1

    write_poses_csv(os.path.join(args.session_dir, 'poses.csv'), pose_rows)
    write_ground_truth_csv(
        os.path.join(args.session_dir, 'ground_truth.csv'), gt_rows)

    try:
        import mujoco_lidar as _ml
        ml_version = getattr(_ml, '__version__', 'unknown')
    except Exception:
        ml_version = 'unknown'
    write_scenario_json(os.path.join(args.session_dir, 'scenario.json'), {
        'scenario': args.scenario,
        'scenario_params': vars(scenario) if hasattr(scenario, '__dict__') else {},
        'scene': os.path.basename(args.scene),
        'duration_s': args.duration,
        'n_scans': n_scans,
        'n_frames': n_frames,
        'ray_stride': args.ray_stride,
        'rays_per_scan': len(theta),
        'accumulate': args.accumulate,
        'cutoff_m': args.cutoff,
        'backend': args.backend,
        'mujoco_version': mujoco.__version__,
        'mujoco_lidar_version': ml_version,
        'created_utc': datetime.datetime.now(
            datetime.timezone.utc).isoformat(timespec='seconds'),
        'motion_windows': {
            oid: list(scenario.motion_window(oid))
            for oid in scenario.object_ids
        },
        'sensor_motion_window': (
            list(scenario.sensor_motion_window())
            if hasattr(scenario, 'sensor_motion_window') else None),
    })

    elapsed = time.perf_counter() - t0
    pts_per_scan = np.mean([len(s) for s in scans])
    print(f"Exported {n_frames} frames from {n_scans} scans "
          f"({pts_per_scan:.0f} pts/scan mean, stride {args.ray_stride}) "
          f"to {args.session_dir}")
    print(f"Wall time {elapsed:.2f}s "
          f"({n_scans * len(theta) / elapsed:.0f} rays/s)")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    sub = parser.add_subparsers(dest='command', required=True)

    p_export = sub.add_parser(
        'export', help='run the sim and export an evaluation-layout session')
    p_export.add_argument(
        '--scene', default=os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            '..', 'scenes', 'test_room.xml'),
        help='MJCF scene file (default: scenes/test_room.xml)')
    p_export.add_argument(
        '--scenario', default='stationary_walker',
        choices=sorted(SCENARIOS),
        help='scripted scenario to run')
    p_export.add_argument(
        '--session-dir', required=True,
        help='output directory (pcd/ + poses.csv + ground truth)')
    p_export.add_argument(
        '--duration', type=float, default=20.0,
        help='scenario duration in seconds (default 20)')
    p_export.add_argument(
        '--ray-stride', type=int, default=4,
        help='Livox angle-table stride: 24000/stride rays per scan. '
             'Default 4 (~6000 rays) matches live FastLIO registered-cloud '
             'density; use 1 for full raw density.')
    p_export.add_argument(
        '--accumulate', type=int, default=10,
        help='scans per exported frame (default 10 = ~1 s frames)')
    p_export.add_argument(
        '--cutoff', type=float, default=40.0,
        help='ray cutoff in metres (default 40, the Mid-360 rated range at '
             '~10%% reflectivity used throughout the live stack)')
    p_export.add_argument(
        '--backend', default='cpu', choices=['cpu', 'taichi', 'warp', 'jax'],
        help='MuJoCo-LiDAR ray-tracing backend (default cpu)')
    p_export.add_argument(
        '--site', default='lidar_site',
        help='name of the lidar site in the scene')
    p_export.add_argument(
        '--overwrite', action='store_true',
        help='replace files from an earlier export in the session directory')

    args = parser.parse_args()
    if args.command == 'export':
        run_export(args)


if __name__ == '__main__':
    main()
