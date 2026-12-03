"""Swim vs fly tab: the page's constants match wingstudy.flight_scaling, and the root mass moment is exact."""
import re
import unittest
from pathlib import Path

import _paths  # noqa: F401
from wingstudy import flight_scaling as fs

PAGE = Path(__file__).resolve().parents[1] / "wingstudy" / "elastic_atlas.html"


class FlightScaling(unittest.TestCase):
    def test_page_constants(self):
        s = PAGE.read_text(encoding="utf-8")
        num = lambda name: float(re.search(name + r"=([0-9.]+)", s).group(1))
        self.assertEqual(num("FLY_RHO_W"), fs.RHO_WATER)
        self.assertEqual(num("FLY_RHO_A"), fs.RHO_AIR)
        try:
            acc = fs.stroke_peak_acceleration_per_hz2("custom")
        except ImportError:
            self.skipTest("scipy not installed")
        self.assertAlmostEqual(num("FLY_ACC"), acc, places=3)

    def test_custom_stroke_is_near_a_30_degree_sine(self):
        try:
            acc = fs.stroke_peak_acceleration_per_hz2("custom")
        except ImportError:
            self.skipTest("scipy not installed")
        self.assertAlmostEqual(acc / fs.stroke_peak_acceleration_per_hz2("sine"), 1.0, delta=0.01)

    def test_root_second_moment(self):
        # Rectangle, chord c, span R: c R^3 / 3. Linear taper to zero: c R^3 / 12.
        self.assertAlmostEqual(fs.root_second_moment([[0, 100], [300, 100]]), 0.1 * 0.3 ** 3 / 3, places=12)
        self.assertAlmostEqual(fs.root_second_moment([[0, 100], [150, 50], [300, 0]]), 0.1 * 0.3 ** 3 / 12, places=12)


if __name__ == "__main__":
    unittest.main()
