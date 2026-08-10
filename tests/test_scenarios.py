import unittest

import numpy as np

from sim.scenarios import (MovingEmpty, MovingWalker, StationaryEmpty,
                           StationaryWalker)


class StationaryEmptyTest(unittest.TestCase):
    def test_has_no_ground_truth_objects(self):
        scenario = StationaryEmpty()

        self.assertEqual((), scenario.object_ids)
        self.assertEqual(('lidar_mount', 'walker'), scenario.mocap_body_ids)
        self.assertAlmostEqual(0.0, scenario.sensor_position(10.0)[0])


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


class MovingEmptyTest(unittest.TestCase):
    def setUp(self):
        self.scenario = MovingEmpty()

    def test_sensor_stands_at_motion_boundaries(self):
        self.assertAlmostEqual(
            self.scenario.sensor_x_start,
            self.scenario.sensor_position(self.scenario.sensor_t_start)[0])
        self.assertAlmostEqual(
            self.scenario.sensor_x_end,
            self.scenario.sensor_position(self.scenario.sensor_t_end)[0])

    def test_sensor_advances_at_configured_speed(self):
        position = self.scenario.sensor_position(
            self.scenario.sensor_t_start + 2.0)

        self.assertAlmostEqual(-2.0, position[0])
        self.assertAlmostEqual(-3.0, position[1])

    def test_rejects_non_positive_speed(self):
        with self.assertRaises(ValueError):
            MovingEmpty(speed=0.0)

    def test_rejects_scenario_that_ends_mid_travel(self):
        with self.assertRaises(ValueError):
            MovingEmpty(duration=10.0)


class MovingWalkerTest(unittest.TestCase):
    def test_reuses_stationary_walker_trajectory(self):
        moving = MovingWalker()
        stationary = StationaryWalker()
        t = 8.0

        np.testing.assert_allclose(
            stationary.state('walker', t).position,
            moving.state('walker', t).position)
        np.testing.assert_allclose(
            stationary.state('walker', t).velocity,
            moving.state('walker', t).velocity)

    def test_reuses_moving_empty_sensor_trajectory(self):
        moving_walker = MovingWalker()
        moving_empty = MovingEmpty()

        for t in (0.0, 8.0, 20.0):
            np.testing.assert_allclose(
                moving_empty.sensor_position(t),
                moving_walker.sensor_position(t))


if __name__ == '__main__':
    unittest.main()
