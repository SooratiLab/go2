import unittest

from harness.run_matrix import summarize_metrics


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


if __name__ == '__main__':
    unittest.main()
