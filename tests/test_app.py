import math
import unittest

from app import advance_ride, analyze_track, normal_g_force, speed_from_height


class PhysicsValidationTests(unittest.TestCase):
    def test_speed_matches_no_friction_energy_equation(self) -> None:
        self.assertAlmostEqual(speed_from_height(20.0, 5.0), math.sqrt(2 * 32.174 * 15.0))
        self.assertEqual(speed_from_height(20.0, 20.0), 0.0)

    def test_curvature_sign_gives_valley_and_crest_forces(self) -> None:
        speed = 10.0
        curvature = 1.0 / 20.0
        expected = speed * speed / (32.174 * 20.0)
        self.assertAlmostEqual(normal_g_force(speed, curvature), 1.0 + expected)
        self.assertAlmostEqual(normal_g_force(speed, -curvature), 1.0 - expected)

    def test_track_above_starting_height_is_unreachable(self) -> None:
        points = [(0.02, 1.0), (0.4, 1.2), (0.7, 0.4), (0.98, 0.0)]
        samples, _thrill_seconds, failure = analyze_track(points, 20.0, 1000.0)
        self.assertIsNotNone(failure)
        self.assertEqual(failure[1], "energy")
        self.assertGreater(samples[failure[0]].height, 20.0)

    def test_unreachable_crest_rolls_back_to_start(self) -> None:
        points = [
            (0.02, 1.0),
            (0.12, 0.55),
            (0.24, 0.12),
            (0.42, 0.55),
            (0.62, 1.2),
            (0.82, 0.48),
            (0.98, 0.0),
        ]
        samples, _thrill_seconds, failure = analyze_track(points, 180.0, 3200.0)
        self.assertIsNotNone(failure)
        self.assertEqual(failure[1], "energy")
        failure_distance = samples[failure[0] - 1].distance

        distance = 0.0
        direction = 1
        status = None
        running = True
        for _ in range(10000):
            distance, direction, status, running = advance_ride(
                samples, distance, direction, 0.016, failure_distance, "energy"
            )
            if not running:
                break

        self.assertFalse(running)
        self.assertEqual(status, "Rollback")
        self.assertEqual(distance, 0.0)


if __name__ == "__main__":
    unittest.main()
