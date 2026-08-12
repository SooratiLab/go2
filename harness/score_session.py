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
                           [--change-threshold 0.15]
                           [--cluster-eps 0.5] [--cluster-min-points 10]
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
        '--change-threshold', type=positive_float, default=0.15,
        help='nearest-neighbour change threshold in metres (default 0.15)')
    parser.add_argument(
        '--cluster-eps', type=positive_float, default=0.5,
        help='DBSCAN neighbourhood radius in metres (default 0.5)')
    parser.add_argument(
        '--cluster-min-points', type=int, default=10,
        help='DBSCAN minimum cluster size (default 10)')
    parser.add_argument(
        '--max-missed-frames', type=int, default=3,
        help='tracker updates retained without a measurement (default 3)')
    parser.add_argument(
        '--min-cluster-height', type=float, default=0.01,
        help='minimum gravity-axis cluster extent in metres (default 0.01; '
             'use 0 for an unfiltered surface experiment)')
    parser.add_argument(
        '--point-to-plane', action='store_true',
        help='enable the experimental local-surface rejection gate')
    parser.add_argument(
        '--multi-depth-events', action='store_true',
        help='replace nearest-neighbour change detection with the '
             'experimental scan-level multi-depth event detector')
    parser.add_argument(
        '--surface-neighbor-count', type=int, default=8,
        help='previous-frame neighbours used for each local plane (default 8)')
    parser.add_argument(
        '--surface-max-neighbor-distance', type=positive_float, default=0.5,
        help='maximum local-plane support radius in metres (default 0.5)')
    parser.add_argument(
        '--surface-max-roughness', type=float, default=0.05,
        help='maximum RMS plane roughness in metres (default 0.05)')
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
    if args.min_cluster_height < 0:
        parser.error('--min-cluster-height must be non-negative')
    if args.cluster_min_points <= 0:
        parser.error('--cluster-min-points must be greater than zero')
    if args.max_missed_frames < 0:
        parser.error('--max-missed-frames must be non-negative')
    if args.surface_neighbor_count < 3:
        parser.error('--surface-neighbor-count must be at least 3')
    if args.surface_max_roughness < 0:
        parser.error('--surface-max-roughness must be non-negative')

    pipeline_params = PipelineParams(
        voxel_size=args.voxel_size,
        change_threshold=args.change_threshold,
        cluster_eps=args.cluster_eps,
        cluster_min_points=args.cluster_min_points,
        max_missed_frames=args.max_missed_frames,
        min_cluster_height=args.min_cluster_height,
        use_point_to_plane=args.point_to_plane,
        use_multi_depth_events=args.multi_depth_events,
        surface_neighbor_count=args.surface_neighbor_count,
        surface_max_neighbor_distance=args.surface_max_neighbor_distance,
        surface_max_roughness=args.surface_max_roughness,
    )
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
    processed_point_counts = [
        len(frame['points']) for frame in frame_summaries]
    metrics['processed_points_per_frame'] = {
        'mean': (sum(processed_point_counts) / n_frames
                 if n_frames else None),
        'min': min(processed_point_counts) if n_frames else None,
        'max': max(processed_point_counts) if n_frames else None,
    }
    metrics['n_frames'] = n_frames
    metrics['session'] = str(session_dir)
    metrics['scenario'] = meta.get('scenario')
    metrics['max_match_m'] = args.max_match
    metrics['pipeline_parameters'] = {
        'voxel_size_m': pipeline_params.voxel_size,
        'change_threshold_m': pipeline_params.change_threshold,
        'cluster_eps_m': pipeline_params.cluster_eps,
        'cluster_min_points': pipeline_params.cluster_min_points,
        'max_missed_frames': pipeline_params.max_missed_frames,
        'min_cluster_height_m': pipeline_params.min_cluster_height,
        'point_to_plane': pipeline_params.use_point_to_plane,
        'surface_neighbor_count': pipeline_params.surface_neighbor_count,
        'surface_max_neighbor_distance_m': (
            pipeline_params.surface_max_neighbor_distance),
        'surface_max_roughness_m': pipeline_params.surface_max_roughness,
        'multi_depth_events': pipeline_params.use_multi_depth_events,
        'multi_depth_history_images': (
            pipeline_params.multi_depth_history_images),
        'multi_depth_minimum_history_images': (
            pipeline_params.multi_depth_minimum_history_images),
        'multi_depth_azimuth_bins': (
            pipeline_params.multi_depth_azimuth_bins),
        'multi_depth_elevation_bins': (
            pipeline_params.multi_depth_elevation_bins),
        'multi_depth_neighbor_pixels': (
            pipeline_params.multi_depth_neighbor_pixels),
        'multi_depth_tolerance_m': pipeline_params.multi_depth_tolerance,
        'multi_depth_crossing_min_images': (
            pipeline_params.multi_depth_crossing_min_images),
        'multi_depth_parallel_images': (
            pipeline_params.multi_depth_parallel_images),
        'multi_depth_parallel_min_step_m': (
            pipeline_params.multi_depth_parallel_min_step),
        'multi_depth_map_history_images': (
            pipeline_params.multi_depth_map_history_images),
        'multi_depth_map_consistency_distance_m': (
            pipeline_params.multi_depth_map_consistency_distance),
        'multi_depth_event_voxel_size_m': (
            pipeline_params.multi_depth_event_voxel_size),
    }
    metrics['track_time_origin_s'] = first_frame_stamp
    metrics['n_coasting_track_rows'] = len(aligned_rows) - len(scoring_rows)
    surface_frames = [
        frame['point_to_plane'] for frame in frame_summaries
        if 'point_to_plane' in frame
    ]
    if surface_frames:
        metrics['point_to_plane'] = {
            'input_candidates': sum(
                frame['input_candidates'] for frame in surface_frames),
            'supported_candidates': sum(
                frame['supported_candidates'] for frame in surface_frames),
            'rejected_candidates': sum(
                frame['rejected_candidates'] for frame in surface_frames),
        }
    multi_depth_frames = [
        frame['multi_depth_events'] for frame in frame_summaries
        if 'multi_depth_events' in frame
    ]
    if multi_depth_frames:
        metrics['multi_depth_events'] = {
            key: {
                'total': sum(frame[key] for frame in multi_depth_frames),
                'max_frame': max(frame[key] for frame in multi_depth_frames),
            }
            for key in (
                'crossing_candidates',
                'receding_candidates',
                'approaching_candidates',
                'map_rejected_candidates',
                'seed_events',
                'recovered_events',
            )
        }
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
