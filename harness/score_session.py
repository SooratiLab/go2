"""
score_session.py -- run lidar-work's actual tracking pipeline against a
sim-exported session and score the result against ground truth.

The pipeline under test is imported from a lidar-work-ramis checkout
(never copied): its evaluation/offline_pipeline.run_pipeline() replays an
exported session through perception/tracking.py's real clustering/tracking
code, which has no rclpy dependency. This script adds the ground-truth
comparison the sim makes possible -- detection latency, coverage,
fragmentation, false tracks, position/speed error -- none of which can be
computed from a recorded bag alone.

Usage:
  python3 score_session.py SESSION_DIR [--lidar-work PATH]
                           [--max-match 1.0] [--out metrics.json]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from metrics import (associate_rows, compute_metrics, load_ground_truth,
                     load_scenario_meta)


def find_lidar_work(explicit):
    if explicit:
        return Path(explicit)
    env = os.environ.get('LIDAR_WORK_PATH')
    if env:
        return Path(env)
    here = Path(__file__).resolve().parent
    for candidate in (Path('/opt/lidar-work'),
                      here.parent.parent / 'lidar-work-ramis'):
        if (candidate / 'evaluation' / 'offline_pipeline.py').exists():
            return candidate
    raise SystemExit(
        "could not locate lidar-work-ramis; pass --lidar-work or set "
        "LIDAR_WORK_PATH")


def main():
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument('session_dir', help='sim-exported session directory')
    parser.add_argument(
        '--lidar-work', default=None,
        help='path to the lidar-work-ramis checkout (default: '
             'LIDAR_WORK_PATH, /opt/lidar-work, or the sibling directory)')
    parser.add_argument(
        '--max-match', type=float, default=1.0,
        help='planar distance gate (m) for associating a track row to a '
             'ground-truth object (default 1.0)')
    parser.add_argument(
        '--out', default=None,
        help='write metrics JSON here as well as printing a summary')
    args = parser.parse_args()

    session_dir = Path(args.session_dir)
    lidar_work = find_lidar_work(args.lidar_work)
    if not (lidar_work / 'evaluation' / 'offline_pipeline.py').exists():
        raise SystemExit(f"no evaluation/offline_pipeline.py under {lidar_work}")

    sys.path.insert(0, str(lidar_work / 'evaluation'))
    from offline_pipeline import (PipelineParams, load_frame_poses,
                                  run_pipeline)

    t0 = time.perf_counter()
    track_rows, frame_summaries = run_pipeline(
        session_dir, PipelineParams())
    pipeline_seconds = time.perf_counter() - t0
    n_frames = len(frame_summaries)

    gt = load_ground_truth(session_dir / 'ground_truth.csv')
    meta = load_scenario_meta(session_dir / 'scenario.json')
    matches = associate_rows(track_rows, gt, args.max_match)

    _, frame_stamps = load_frame_poses(session_dir / 'poses.csv')
    stamps_sorted = sorted(frame_stamps.values())

    metrics = compute_metrics(
        track_rows, matches, gt,
        {oid: tuple(w) for oid, w in meta['motion_windows'].items()},
        stamps_sorted)
    metrics['pipeline_wall_time_s'] = pipeline_seconds
    metrics['pipeline_ms_per_frame'] = (
        pipeline_seconds * 1000.0 / n_frames if n_frames else None)
    metrics['n_frames'] = n_frames
    metrics['session'] = str(session_dir)
    metrics['scenario'] = meta.get('scenario')
    metrics['max_match_m'] = args.max_match

    print(f"scenario={metrics['scenario']}  frames={n_frames}  "
          f"pipeline={pipeline_seconds * 1000.0:.0f} ms total "
          f"({metrics['pipeline_ms_per_frame']:.1f} ms/frame)")
    print(f"confirmed tracks: {metrics['n_confirmed_tracks']}  "
          f"false tracks: {metrics['n_false_tracks']} "
          f"(ids {metrics['false_track_ids']})")
    for object_id, m in metrics['objects'].items():
        latency = m['first_detection_latency_s']
        rmse = m['position_rmse_m']
        speed_mae = m['speed_mae_m_s']
        print(f"  {object_id}: latency="
              f"{'none' if latency is None else format(latency, '.2f') + 's'}  "
              f"coverage={m['frames_detected']}/{m['frames_in_window']}  "
              f"fragmentation={m['fragmentation_track_ids']} id(s)  "
              f"rmse={'n/a' if rmse is None else format(rmse, '.3f') + 'm'}  "
              f"speed_mae="
              f"{'n/a' if speed_mae is None else format(speed_mae, '.3f') + 'm/s'}")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, 'w') as f:
            json.dump(metrics, f, indent=2)
        print(f"metrics written to {out_path}")


if __name__ == '__main__':
    main()
