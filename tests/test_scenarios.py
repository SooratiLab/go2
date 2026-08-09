import unittest

from sim.scenarios import StationaryWalker


class StationaryWalkerTest(unittest.TestCase):
    def setUp(self):
        self.scenario = StationaryWalker()

    def test_motion_boundaries_are_stationary(self):
        start = self.scenario.state('walker', self.scenario.t_start)
        end = self.scenario.state('walker', self.scenario.t_end)

        self.assertFalse(start.moving)
        self.assertFalse(end.moving)
        self.assertEqual(0.0, start.velocity[0])
        self.assertEqual(0.0, end.velocity[0])

    def test_position_advances_at_configured_speed(self):
        state = self.scenario.state('walker', self.scenario.t_start + 2.0)

        self.assertTrue(state.moving)
        self.assertAlmostEqual(-2.1, state.position[0])
        self.assertAlmostEqual(1.2, state.velocity[0])

    def test_rejects_scenario_that_ends_mid_walk(self):
        with self.assertRaises(ValueError):
            StationaryWalker(duration=10.0)


if __name__ == '__main__':
    unittest.main()
