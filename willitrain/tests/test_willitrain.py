"""Tests for pure decision logic and rendering helpers."""

import unittest
from unittest.mock import patch
import json

from willitrain.decision import decide
from willitrain.render import histogram, visible_width


class DecisionTests(unittest.TestCase):
    def test_threshold_boundaries(self):
        self.assertEqual(decide([39], [0], 40).verdict, "NO")
        self.assertEqual(decide([40], [0], 40).verdict, "YES")
        self.assertEqual(decide([41], [0], 40).verdict, "YES")

    def test_peak_tie_uses_earliest(self):
        self.assertEqual(decide([20, 70, 70], [0, 0, 0], 40).peak_hour, 1)

    def test_windows_and_patterns(self):
        self.assertEqual(decide([40, 50, 0], [0, 0, 0], 40).pattern, "brief shower")
        result = decide([40, 40, 0, 40, 40], [0] * 5, 40)
        self.assertEqual([(w.start_hour, w.end_hour) for w in result.rain_windows], [(0, 1), (3, 4)])
        self.assertEqual(result.pattern, "intermittent")
        self.assertEqual(decide([0, 40, 40, 40, 40], [0] * 5, 40).pattern, "prolonged")
        self.assertEqual(decide([0, 0], [0, 0], 40).pattern, "dry")

    def test_intensity_and_volume(self):
        self.assertEqual(decide([0], [0.09], 40).intensity, "None")
        self.assertEqual(decide([0], [0.1], 40).intensity, "Light")
        self.assertEqual(decide([0], [2.5], 40).intensity, "Light")
        self.assertEqual(decide([0], [2.51], 40).intensity, "Moderate")
        self.assertEqual(decide([0], [7.61], 40).intensity, "Heavy")
        self.assertAlmostEqual(decide([0, 0], [1.1, 2.2], 40).total_volume_mm, 3.3)


class RenderingTests(unittest.TestCase):
    def test_visible_width_ansi_and_wide(self):
        self.assertEqual(visible_width("\033[31mA界e\u0301\033[0m"), 4)

    def test_histogram_extremes(self):
        zero = "\n".join(histogram([0], ["2026-01-01T00:00"], 40, 44, False))
        one = "\n".join(histogram([1], ["2026-01-01T00:00"], 40, 44, False))
        middle = "\n".join(histogram([50], ["2026-01-01T00:00"], 40, 44, False))
        full = "\n".join(histogram([100], ["2026-01-01T00:00"], 40, 44, False))
        self.assertIn("0%", zero)
        self.assertIn("▁", one)
        self.assertIn("█", middle)
        self.assertGreater(full.count("█"), middle.count("█"))


class ApiTests(unittest.TestCase):
    def test_geocode_and_fetch_with_fixture_json(self):
        from willitrain.weather import geocode, fetch

        payloads = [
            {"results": [{"latitude": 48.8, "longitude": 2.3, "name": "Paris", "admin1": "Île-de-France",
                          "country": "France", "country_code": "FR", "timezone": "Europe/Paris"}]},
            {"hourly": {"time": ["2026-09-29T10:00", "2026-09-29T11:00"],
                        "precipitation_probability": [None, 40], "precipitation": [0.0, 1.2]}},
        ]

        class Response:
            def __init__(self, payload):
                self.payload = payload
            def __enter__(self):
                return self
            def __exit__(self, *args):
                return None
            def read(self):
                return json.dumps(self.payload).encode("utf-8")

        with patch("willitrain.weather.urlopen", side_effect=[Response(payloads[0]), Response(payloads[1])]):
            location = geocode("Paris, FR")
            probs, volumes, times, gaps, shortfall = fetch(location, 2)
        self.assertEqual(location.country, "France")
        self.assertEqual(probs, [0, 40])
        self.assertEqual(volumes, [0, 1.2])
        self.assertEqual(len(times), 2)
        self.assertEqual(gaps, 1)
        self.assertEqual(shortfall, 0)


if __name__ == "__main__":
    unittest.main()
