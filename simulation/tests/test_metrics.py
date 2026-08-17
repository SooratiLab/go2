import unittest

import numpy as np

from harness.metrics import align_track_times, associate_rows, compute_metrics


class MetricsTest(unittest.TestCase):
    def setUp(self):
        self.gt = {
            'walker': {
                't': np.array([0.0, 1.0, 2.0]),
                'x': np.array([0.0, 1.0, 2.0]),
                'y': np.zeros(3),
                'speed': np.ones(3),
                'moving': np.ones(3, dtype=bool),
            }
        }

    def test_association_respects_distance_gate(self):
        rows = [
            {'time_s': 1.0, 'centroid_x_m': 1.2, 'centroid_y_m': 0.0},
            {'time_s': 1.0, 'centroid_x_m': 3.0, 'centroid_y_m': 0.0},
        ]

        matches = associate_rows(rows, self.gt, max_match=0.5)

        self.assertEqual('walker', matches[0][0])
        self.assertIsNone(matches[1][0])

    def test_track_times_are_aligned_to_absolute_session_time(self):
        rows = [{'time_s': 2.0, 'track_id': 4}]

        aligned = align_track_times(rows, first_frame_stamp=0.9)

        self.assertAlmostEqual(2.9, aligned[0]['time_s'])
        self.assertAlmostEqual(2.0, rows[0]['time_s'])

    def test_metrics_count_empty_frames_and_false_tracks(self):
        rows = [
            {
                'track_id': 4, 'frame': 1, 'time_s': 1.0,
                'centroid_x_m': 1.0, 'centroid_y_m': 0.0,
                'speed_m_s': 1.0,
            },
            {
                'track_id': 9, 'frame': 1, 'time_s': 1.0,
                'centroid_x_m': 4.0, 'centroid_y_m': 0.0,
                'speed_m_s': 0.0,
            },
        ]
        matches = associate_rows(rows, self.gt, max_match=0.5)

        result = compute_metrics(
            rows, matches, self.gt, {'walker': (0.0, 2.0)},
            frame_stamps=[0.0, 1.0, 2.0])

        self.assertEqual([9], result['false_track_ids'])
        self.assertEqual(1, result['n_unmatched_track_rows'])
        self.assertEqual([9], result['unmatched_track_row_ids'])
        self.assertEqual(1, result['objects']['walker']['frames_detected'])
        self.assertEqual(3, result['objects']['walker']['frames_in_window'])
        self.assertAlmostEqual(
            1.0 / 3.0, result['objects']['walker']['frame_coverage'])


if __name__ == '__main__':
    unittest.main()
