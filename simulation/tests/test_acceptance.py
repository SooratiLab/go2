import unittest

from harness.acceptance import (DEFAULT_ACCEPTANCE_PATH, evaluate_acceptance,
                                load_acceptance)


class AcceptanceTest(unittest.TestCase):
    def setUp(self):
        self.limits = {
            'example': {
                'metrics': {'n_false_tracks': {'max': 0}},
                'objects': {
                    'walker': {'frame_coverage': {'min': 0.9}},
                },
            },
        }

    def test_passes_when_all_limits_are_met(self):
        metrics = {
            'scenario': 'example',
            'n_false_tracks': 0,
            'objects': {'walker': {'frame_coverage': 1.0}},
        }

        result = evaluate_acceptance(metrics, self.limits)

        self.assertEqual('pass', result['status'])
        self.assertTrue(result['passed'])

    def test_missing_metric_fails_instead_of_being_skipped(self):
        metrics = {
            'scenario': 'example',
            'n_false_tracks': 0,
            'objects': {'walker': {}},
        }

        result = evaluate_acceptance(metrics, self.limits)

        self.assertEqual('fail', result['status'])
        self.assertFalse(result['passed'])
        self.assertFalse(result['checks'][1]['passed'])

    def test_unknown_scenario_is_not_enforced(self):
        result = evaluate_acceptance(
            {'scenario': 'unreviewed'}, self.limits)

        self.assertEqual('not_configured', result['status'])
        self.assertIsNone(result['passed'])

    def test_surface_guards_have_reviewed_limits(self):
        limits = load_acceptance(DEFAULT_ACCEPTANCE_PATH)

        self.assertEqual(
            0,
            limits['moving_slope_empty']['metrics'][
                'n_confirmed_tracks']['max'])
        low_hazard = limits['stationary_low_hazard']['objects']['low_hazard']
        self.assertEqual(3.0, low_hazard['first_detection_latency_s']['max'])
        self.assertEqual(0.5, low_hazard['frame_coverage']['min'])


if __name__ == '__main__':
    unittest.main()
