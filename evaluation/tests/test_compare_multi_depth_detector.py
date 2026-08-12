import unittest
from contextlib import redirect_stderr
from io import StringIO

from compare_multi_depth_detector import (
    _validate_args, build_parser, summarize)


class MultiDepthComparisonTest(unittest.TestCase):
    def test_summary_includes_event_diagnostics(self):
        tracks = [
            {"track_id": 4, "frame": 7, "status": "matched"},
            {"track_id": 4, "frame": 8, "status": "coasting"},
        ]
        frames = [{
            "moved": [1, 2],
            "multi_depth_events": {
                "crossing_candidates": 3,
                "receding_candidates": 1,
                "approaching_candidates": 2,
                "map_rejected_candidates": 1,
                "seed_events": 5,
                "recovered_events": 6,
            },
        }]

        result = summarize(tracks, frames, 0.002)

        self.assertEqual(1, result["distinct_confirmed_tracks"])
        self.assertEqual(1, result["measured_confirmed_rows"])
        self.assertEqual(3, result["multi_depth_events"][
            "crossing_candidates"]["total"])
        self.assertEqual(6, result["multi_depth_events"][
            "recovered_events"]["max_frame"])

    def test_parser_exposes_reproducibility_parameters(self):
        args = build_parser().parse_args([
            "/tmp/session",
            "--cluster-eps", "0.7",
            "--cluster-min-points", "3",
            "--max-missed-frames", "30",
            "--map-consistency-distance", "0.12",
        ])

        self.assertAlmostEqual(0.7, args.cluster_eps)
        self.assertEqual(3, args.cluster_min_points)
        self.assertEqual(30, args.max_missed_frames)
        self.assertAlmostEqual(0.12, args.map_consistency_distance)

    def test_parser_rejects_invalid_counts(self):
        parser = build_parser()
        with redirect_stderr(StringIO()):
            args = parser.parse_args(["/tmp/session", "--parallel-images", "1"])
            with self.assertRaises(SystemExit):
                _validate_args(parser, args)


if __name__ == "__main__":
    unittest.main()
