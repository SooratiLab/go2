import unittest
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
        self.assertAlmostEqual(0.05, args.voxel_size)
        self.assertFalse(args.include_guards)

    def test_density_overrides_are_parsed(self):
        args = build_parser(self.repo).parse_args([
            '--ray-stride', '2', '--voxel-size', '0.03'])

        self.assertEqual(2, args.ray_stride)
        self.assertAlmostEqual(0.03, args.voxel_size)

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

    def test_commands_forward_density_without_changing_other_contracts(self):
        export = build_export_command(
            self.repo, 'moving_walker', Path('/tmp/session'), 2, True)
        score = build_score_command(
            self.repo, Path('/tmp/session'), Path('/tmp/lidar-work'),
            Path('/tmp/metrics.json'), 0.03)

        self.assertEqual('2', export[export.index('--ray-stride') + 1])
        self.assertIn('--overwrite', export)
        self.assertEqual('0.03', score[score.index('--voxel-size') + 1])
        self.assertIn('--no-enforce-acceptance', score)


if __name__ == '__main__':
    unittest.main()
