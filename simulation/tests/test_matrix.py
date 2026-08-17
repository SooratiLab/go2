import unittest
from unittest.mock import patch
from contextlib import redirect_stderr
from io import StringIO
from pathlib import Path

from harness.run_matrix import (GUARD_SCENARIOS, build_export_command,
                                build_parser, build_score_command,
                                summarize_metrics)


class MatrixSummaryTest(unittest.TestCase):
    def test_summary_keeps_acceptance_and_accuracy_fields(self):
        metrics = {
            'scenario': 'moving_walker',
            'acceptance': {'status': 'fail'},
            'n_confirmed_tracks': 3,
            'n_false_tracks': 2,
            'n_unmatched_track_rows': 4,
            'n_coasting_track_rows': 5,
            'processed_points_per_frame': {
                'mean': 5000.0, 'min': 4500, 'max': 5500},
            'objects': {
                'walker': {
                    'first_detection_latency_s': 1.9,
                    'frame_coverage': 0.8,
                    'fragmentation_track_ids': 1,
                    'position_rmse_m': 0.4,
                    'speed_mae_m_s': 0.1,
                    'frames_in_window': 7,
                },
            },
        }

        summary = summarize_metrics(metrics)

        self.assertEqual('fail', summary['acceptance'])
        self.assertEqual(2, summary['n_false_tracks'])
        self.assertEqual(4, summary['n_unmatched_track_rows'])
        self.assertEqual(
            5000.0, summary['processed_points_per_frame']['mean'])
        self.assertNotIn(
            'frames_in_window', summary['objects']['walker'])
        self.assertAlmostEqual(
            0.4, summary['objects']['walker']['position_rmse_m'])


class MatrixDensityArgumentsTest(unittest.TestCase):
    def setUp(self):
        self.repo = Path('/tmp/go2-mid360-sim-test')

    def test_defaults_preserve_established_density(self):
        args = build_parser(self.repo).parse_args([])

        self.assertEqual(4, args.ray_stride)
        self.assertEqual(10, args.accumulate)
        self.assertAlmostEqual(0.05, args.voxel_size)
        self.assertAlmostEqual(0.15, args.change_threshold)
        self.assertAlmostEqual(0.5, args.cluster_eps)
        self.assertEqual(10, args.cluster_min_points)
        self.assertEqual(3, args.max_missed_frames)
        self.assertAlmostEqual(0.01, args.min_cluster_height)
        self.assertFalse(args.point_to_plane)
        self.assertFalse(args.multi_depth_events)
        self.assertAlmostEqual(0.5, args.surface_max_neighbor_distance)
        self.assertFalse(args.include_guards)
        self.assertEqual(self.repo.parent / 'lidar', Path(args.lidar_work))

    def test_density_overrides_are_parsed(self):
        args = build_parser(self.repo).parse_args([
            '--ray-stride', '2', '--accumulate', '5',
            '--voxel-size', '0.03', '--change-threshold', '0.1',
            '--cluster-eps', '0.4',
            '--cluster-min-points', '5',
            '--max-missed-frames', '30',
            '--multi-depth-events'])

        self.assertEqual(2, args.ray_stride)
        self.assertEqual(5, args.accumulate)
        self.assertAlmostEqual(0.03, args.voxel_size)
        self.assertAlmostEqual(0.1, args.change_threshold)
        self.assertAlmostEqual(0.4, args.cluster_eps)
        self.assertEqual(5, args.cluster_min_points)
        self.assertEqual(30, args.max_missed_frames)
        self.assertTrue(args.multi_depth_events)

    def test_guard_scenes_are_opt_in(self):
        args = build_parser(self.repo).parse_args(['--include-guards'])

        self.assertTrue(args.include_guards)
        self.assertEqual(
            ('moving_slope_empty', 'stationary_low_hazard'),
            GUARD_SCENARIOS)

    def test_nonpositive_density_is_rejected(self):
        parser = build_parser(self.repo)

        # argparse normally prints expected validation failures to stderr;
        # suppress that noise so the suite remains useful in CI logs.
        with redirect_stderr(StringIO()):
            with self.assertRaises(SystemExit):
                parser.parse_args(['--ray-stride', '0'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--voxel-size', '-0.01'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--accumulate', '0'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--cluster-eps', '0'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--change-threshold', '0'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--cluster-min-points', '0'])
            with self.assertRaises(SystemExit):
                parser.parse_args(['--surface-neighbor-count', '2'])

    def test_commands_forward_density_without_changing_other_contracts(self):
        export = build_export_command(
            self.repo, 'moving_walker', Path('/tmp/session'), 2, True)
        score = build_score_command(
            self.repo, Path('/tmp/session'), Path('/tmp/lidar-work'),
            Path('/tmp/metrics.json'), 0.03)

        self.assertEqual('2', export[export.index('--ray-stride') + 1])
        self.assertEqual('10', export[export.index('--accumulate') + 1])
        self.assertIn('--overwrite', export)
        self.assertEqual('0.03', score[score.index('--voxel-size') + 1])
        self.assertEqual(
            '0.15', score[score.index('--change-threshold') + 1])
        self.assertEqual('0.5', score[score.index('--cluster-eps') + 1])
        self.assertEqual(
            '10', score[score.index('--cluster-min-points') + 1])
        self.assertIn('--no-enforce-acceptance', score)

    def test_multi_depth_experiment_is_forwarded_explicitly(self):
        score = build_score_command(
            self.repo, Path('/tmp/session'), Path('/tmp/lidar-work'),
            Path('/tmp/metrics.json'), 0.05,
            max_missed_frames=30, multi_depth_events=True)

        self.assertEqual(
            '30', score[score.index('--max-missed-frames') + 1])
        self.assertIn('--multi-depth-events', score)

    def test_matrix_rejects_multi_depth_aggregate(self):
        from harness.run_matrix import main

        with patch('harness.run_matrix.Path.mkdir'):
            with self.assertRaisesRegex(
                    SystemExit, 'requires --accumulate 1'):
                main(['--multi-depth-events'])

    def test_short_window_experiment_is_forwarded_explicitly(self):
        args = build_parser(self.repo).parse_args([
            '--accumulate', '5', '--change-threshold', '0.1',
            '--cluster-eps', '0.4',
            '--cluster-min-points', '5'])
        export = build_export_command(
            self.repo, 'moving_walker', Path('/tmp/session'),
            args.ray_stride, False, args.accumulate)
        score = build_score_command(
            self.repo, Path('/tmp/session'), Path('/tmp/lidar-work'),
            Path('/tmp/metrics.json'), args.voxel_size,
            cluster_eps=args.cluster_eps,
            cluster_min_points=args.cluster_min_points,
            change_threshold=args.change_threshold)

        self.assertEqual('5', export[export.index('--accumulate') + 1])
        self.assertEqual(
            '0.1', score[score.index('--change-threshold') + 1])
        self.assertEqual('0.4', score[score.index('--cluster-eps') + 1])
        self.assertEqual(
            '5', score[score.index('--cluster-min-points') + 1])

    def test_surface_experiment_is_forwarded_explicitly(self):
        args = build_parser(self.repo).parse_args([
            '--point-to-plane',
            '--min-cluster-height', '0',
            '--surface-neighbor-count', '12',
            '--surface-max-neighbor-distance', '0.8',
            '--surface-max-roughness', '0.03',
        ])
        score = build_score_command(
            self.repo, Path('/tmp/session'), Path('/tmp/lidar-work'),
            Path('/tmp/metrics.json'), args.voxel_size,
            args.min_cluster_height, args.point_to_plane,
            args.surface_neighbor_count, args.surface_max_neighbor_distance,
            args.surface_max_roughness)

        self.assertIn('--point-to-plane', score)
        self.assertEqual('0.0', score[score.index('--min-cluster-height') + 1])
        self.assertEqual(
            '12', score[score.index('--surface-neighbor-count') + 1])
        self.assertEqual(
            '0.8', score[
                score.index('--surface-max-neighbor-distance') + 1])
        self.assertEqual(
            '0.03', score[score.index('--surface-max-roughness') + 1])


if __name__ == '__main__':
    unittest.main()
