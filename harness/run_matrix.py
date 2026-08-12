"""Export and score the controlled four-scene verification matrix."""
import argparse
import json
import subprocess
import sys
from pathlib import Path


MATRIX_SCENARIOS = (
    'stationary_empty',
    'stationary_walker',
    'moving_empty',
    'moving_walker',
)

GUARD_SCENARIOS = (
    'moving_slope_empty',
    'stationary_low_hazard',
)


def positive_int(value):
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError('must be greater than zero')
    return parsed


def minimum_three_int(value):
    parsed = int(value)
    if parsed < 3:
        raise argparse.ArgumentTypeError('must be at least 3')
    return parsed


def positive_float(value):
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError('must be greater than zero')
    return parsed


def nonnegative_float(value):
    parsed = float(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError('must be non-negative')
    return parsed


def summarize_metrics(metrics):
    """Keep the matrix summary compact while preserving each scored file."""
    objects = {}
    for object_id, values in metrics.get('objects', {}).items():
        objects[object_id] = {
            'first_detection_latency_s': values['first_detection_latency_s'],
            'frame_coverage': values['frame_coverage'],
            'fragmentation_track_ids': values['fragmentation_track_ids'],
            'position_rmse_m': values['position_rmse_m'],
            'speed_mae_m_s': values['speed_mae_m_s'],
        }
    return {
        'scenario': metrics['scenario'],
        'acceptance': metrics['acceptance']['status'],
        'n_confirmed_tracks': metrics['n_confirmed_tracks'],
        'n_false_tracks': metrics['n_false_tracks'],
        'n_unmatched_track_rows': metrics['n_unmatched_track_rows'],
        'n_coasting_track_rows': metrics['n_coasting_track_rows'],
        'processed_points_per_frame': metrics['processed_points_per_frame'],
        'objects': objects,
    }


def build_parser(repo):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        '--session-root', default=str(repo / 'data' / 'matrix'),
        help='directory for exported scenario sessions')
    parser.add_argument(
        '--output-root', default=str(repo / 'output' / 'matrix'),
        help='directory for per-scenario metrics and matrix_summary.json')
    parser.add_argument(
        '--lidar-work', default=str(repo.parent / 'lidar-work-ramis'),
        help='path to the lidar-work-ramis checkout')
    parser.add_argument(
        '--overwrite', action='store_true',
        help='replace existing generated scenario sessions')
    parser.add_argument(
        '--ray-stride', type=positive_int, default=4,
        help='Livox angle-table stride passed to every export (default 4)')
    parser.add_argument(
        '--accumulate', type=positive_int, default=10,
        help='raw scans per exported frame (default 10)')
    parser.add_argument(
        '--voxel-size', type=positive_float, default=0.05,
        help='perception voxel size in metres passed to every score '
             '(default 0.05)')
    parser.add_argument(
        '--change-threshold', type=positive_float, default=0.15,
        help='nearest-neighbour change threshold in metres passed to every '
             'score (default 0.15)')
    parser.add_argument(
        '--cluster-eps', type=positive_float, default=0.5,
        help='DBSCAN neighbourhood radius in metres passed to every score '
             '(default 0.5)')
    parser.add_argument(
        '--cluster-min-points', type=positive_int, default=10,
        help='DBSCAN minimum cluster size passed to every score (default 10)')
    parser.add_argument(
        '--max-missed-frames', type=int, default=3,
        help='tracker updates retained without a measurement (default 3)')
    parser.add_argument(
        '--min-cluster-height', type=nonnegative_float, default=0.01,
        help='minimum cluster height passed to every score (default 0.01)')
    parser.add_argument(
        '--point-to-plane', action='store_true',
        help='enable experimental local-surface candidate rejection')
    parser.add_argument(
        '--multi-depth-events', action='store_true',
        help='enable experimental scan-level multi-depth event detection')
    parser.add_argument(
        '--surface-neighbor-count', type=minimum_three_int, default=8,
        help='previous-frame neighbours used for a local plane (default 8)')
    parser.add_argument(
        '--surface-max-neighbor-distance', type=positive_float, default=0.5,
        help='maximum plane-support radius in metres (default 0.5)')
    parser.add_argument(
        '--surface-max-roughness', type=nonnegative_float, default=0.05,
        help='maximum RMS plane roughness in metres (default 0.05)')
    parser.add_argument(
        '--include-guards', action='store_true',
        help='also run the sloped-surface and low-hazard regression scenes')
    parser.add_argument(
        '--no-enforce-acceptance', action='store_true',
        help='write the complete summary without returning a matrix failure')
    return parser


def build_export_command(repo, scenario, session_dir, ray_stride, overwrite,
                         accumulate=10):
    command = [
        sys.executable, str(repo / 'sim' / 'mid360_sim.py'), 'export',
        '--scenario', scenario,
        '--session-dir', str(session_dir),
        '--ray-stride', str(ray_stride),
        '--accumulate', str(accumulate),
    ]
    if overwrite:
        command.append('--overwrite')
    return command


def build_score_command(repo, session_dir, lidar_work, metrics_path,
                        voxel_size, min_cluster_height=0.01,
                        point_to_plane=False, surface_neighbor_count=8,
                        surface_max_neighbor_distance=0.5,
                        surface_max_roughness=0.05, cluster_eps=0.5,
                        cluster_min_points=10, change_threshold=0.15,
                        max_missed_frames=3, multi_depth_events=False):
    command = [
        sys.executable, str(repo / 'harness' / 'score_session.py'),
        str(session_dir),
        '--lidar-work', str(lidar_work),
        '--out', str(metrics_path),
        '--voxel-size', str(voxel_size),
        '--change-threshold', str(change_threshold),
        '--cluster-eps', str(cluster_eps),
        '--cluster-min-points', str(cluster_min_points),
        '--max-missed-frames', str(max_missed_frames),
        '--min-cluster-height', str(min_cluster_height),
        '--surface-neighbor-count', str(surface_neighbor_count),
        '--surface-max-neighbor-distance', str(surface_max_neighbor_distance),
        '--surface-max-roughness', str(surface_max_roughness),
        '--no-enforce-acceptance',
    ]
    if point_to_plane:
        command.append('--point-to-plane')
    if multi_depth_events:
        command.append('--multi-depth-events')
    return command


def main(argv=None):
    repo = Path(__file__).resolve().parent.parent
    args = build_parser(repo).parse_args(argv)
    if args.max_missed_frames < 0:
        raise SystemExit('--max-missed-frames must be non-negative')
    if args.multi_depth_events and args.accumulate != 1:
        raise SystemExit('--multi-depth-events requires --accumulate 1')

    session_root = Path(args.session_root).resolve()
    output_root = Path(args.output_root).resolve()
    lidar_work = Path(args.lidar_work).resolve()
    output_root.mkdir(parents=True, exist_ok=True)

    scenarios = MATRIX_SCENARIOS
    if args.include_guards:
        scenarios += GUARD_SCENARIOS
    scenario_summaries = []
    for scenario in scenarios:
        session_dir = session_root / scenario
        metrics_path = output_root / scenario / 'metrics.json'

        subprocess.run(build_export_command(
            repo, scenario, session_dir, args.ray_stride, args.overwrite,
            args.accumulate),
            check=True)

        # Report-only scoring lets the matrix finish all cases. The runner
        # restores strictness after collecting every scenario result.
        subprocess.run(build_score_command(
            repo, session_dir, lidar_work, metrics_path, args.voxel_size,
            args.min_cluster_height, args.point_to_plane,
            args.surface_neighbor_count, args.surface_max_neighbor_distance,
            args.surface_max_roughness, args.cluster_eps,
            args.cluster_min_points, args.change_threshold,
            args.max_missed_frames, args.multi_depth_events),
            check=True)
        with open(metrics_path) as f:
            scenario_summaries.append(summarize_metrics(json.load(f)))

    passed = all(
        result['acceptance'] == 'pass' for result in scenario_summaries)
    summary = {
        'passed': passed,
        'configuration': {
            'ray_stride': args.ray_stride,
            'accumulate': args.accumulate,
            'voxel_size_m': args.voxel_size,
            'change_threshold_m': args.change_threshold,
            'cluster_eps_m': args.cluster_eps,
            'cluster_min_points': args.cluster_min_points,
            'max_missed_frames': args.max_missed_frames,
            'min_cluster_height_m': args.min_cluster_height,
            'point_to_plane': args.point_to_plane,
            'multi_depth_events': args.multi_depth_events,
            'surface_neighbor_count': args.surface_neighbor_count,
            'surface_max_neighbor_distance_m': (
                args.surface_max_neighbor_distance),
            'surface_max_roughness_m': args.surface_max_roughness,
            'include_guards': args.include_guards,
        },
        'scenarios': scenario_summaries,
    }
    summary_path = output_root / 'matrix_summary.json'
    with open(summary_path, 'w') as f:
        json.dump(summary, f, indent=2)

    print(f"\n{len(scenarios)}-scene matrix (ray stride {args.ray_stride}, "
          f"voxel {args.voxel_size:g} m)")
    for result in scenario_summaries:
        print(f"  {result['scenario']}: {result['acceptance']} "
              f"({result['n_confirmed_tracks']} confirmed, "
              f"{result['n_false_tracks']} false, "
              f"{result['n_unmatched_track_rows']} unmatched rows)")
    print(f"summary written to {summary_path}")
    if not passed and not args.no_enforce_acceptance:
        raise SystemExit(1)


if __name__ == '__main__':
    main()
