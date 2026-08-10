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
                           [--max-match 1.0] [--voxel-size 0.05]
                           [--out metrics.json]
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from acceptance import (DEFAULT_ACCEPTANCE_PATH, evaluate_acceptance,
                        load_acceptance)
from metrics import (align_track_times, associate_rows, compute_metrics,
                     load_ground_truth, load_scenario_meta)


def positive_float(value):
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError('must be greater than zero')
    return parsed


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
        '--voxel-size', type=positive_float, default=0.05,
        help='perception voxel size in metres (default 0.05)')
    parser.add_argument(
        '--out', default=None,
        help='write metrics JSON here as well as printing a summary')
    parser.add_argument(
        '--acceptance', default=str(DEFAULT_ACCEPTANCE_PATH),
        help='scenario acceptance JSON (default: harness/acceptance.json)')
    parser.add_argument(
        '--no-enforce-acceptance', action='store_true',
        help='report failed acceptance checks without returning a failure')
    args = parser.parse_args()

    session_dir = Path(args.session_dir)
    lidar_work = find_lidar_work(args.lidar_work)
    if not (lidar_work / 'evaluation' / 'offline_pipeline.py').exists():
        raise SystemExit(f"no evaluation/offline_pipeline.py under {lidar_work}")

    sys.path.insert(0, str(lidar_work / 'evaluation'))
    from offline_pipeline import (PipelineParams, load_frame_poses,
                                  run_pipeline)

    t0 = time.perf_counter()
    pipeline_params = PipelineParams(voxel_size=args.voxel_size)
    track_rows, frame_summaries = run_pipeline(session_dir, pipeline_params)
    pipeline_seconds = time.perf_counter() - t0
    n_frames = len(frame_summaries)

    _, frame_stamps = load_frame_poses(session_dir / 'poses.csv')
    stamps_sorted = sorted(frame_stamps.values())
    first_frame_stamp = stamps_sorted[0] if stamps_sorted else 0.0
    aligned_rows = align_track_times(track_rows, first_frame_stamp)
    # The live response path excludes coasting predictions because no object
    # was observed in that frame. Score accuracy on the same evidence while
    # retaining the coast count as a tracker diagnostic.
    scoring_rows = [
        row for row in aligned_rows if row.get('status') != 'coasting'
    ]

    gt = load_ground_truth(session_dir / 'ground_truth.csv')
    meta = load_scenario_meta(session_dir / 'scenario.json')
    matches = associate_rows(scoring_rows, gt, args.max_match)

    metrics = compute_metrics(
        scoring_rows, matches, gt,
        {oid: tuple(w) for oid, w in meta['motion_windows'].items()},
        stamps_sorted)
    metrics['pipeline_wall_time_s'] = pipeline_seconds
    metrics['pipeline_ms_per_frame'] = (
        pipeline_seconds * 1000.0 / n_frames if n_frames else None)
    metrics['n_frames'] = n_frames
    metrics['session'] = str(session_dir)
    metrics['scenario'] = meta.get('scenario')
    metrics['max_match_m'] = args.max_match
    metrics['pipeline_parameters'] = {
        'voxel_size_m': pipeline_params.voxel_size,
    }
    metrics['track_time_origin_s'] = first_frame_stamp
    metrics['n_coasting_track_rows'] = len(aligned_rows) - len(scoring_rows)
    metrics['acceptance'] = evaluate_acceptance(
        metrics, load_acceptance(args.acceptance))

    print(f"scenario={metrics['scenario']}  frames={n_frames}  "
          f"pipeline={pipeline_seconds * 1000.0:.0f} ms total "
          f"({metrics['pipeline_ms_per_frame']:.1f} ms/frame)")
    print(f"confirmed tracks: {metrics['n_confirmed_tracks']}  "
          f"false tracks: {metrics['n_false_tracks']} "
          f"(ids {metrics['false_track_ids']})")
    print(f"observed rows: {metrics['n_track_rows']}  "
          f"unmatched observed rows: {metrics['n_unmatched_track_rows']}  "
          f"coasting rows excluded: {metrics['n_coasting_track_rows']}")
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

    acceptance = metrics['acceptance']
    print(f"acceptance: {acceptance['status']}")
    for check in acceptance['checks']:
        if not check['passed']:
            bounds = []
            if 'min' in check:
                bounds.append(f">={check['min']}")
            if 'max' in check:
                bounds.append(f"<={check['max']}")
            print(f"  FAIL {check['metric']}: {check['value']} "
                  f"(expected {' and '.join(bounds)})")

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        with open(out_path, 'w') as f:
            json.dump(metrics, f, indent=2)
        print(f"metrics written to {out_path}")

    if acceptance['passed'] is False and not args.no_enforce_acceptance:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
