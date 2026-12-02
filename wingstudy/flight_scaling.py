"""Constants behind the atlas's Swim vs fly tab: rigid wings solved in water, rescaled to air.

Every simulation in this repository is in water (`model.DEFAULT` settings: rho = 998.2 kg/m^3). The
Swim vs fly tab carries the rigid rows to air without new solves:

* Ptera's UVLM is inviscid. Pressure loads are rho times a solution that depends only on geometry
  and kinematics; viscosity enters only through the wake vortex-core growth model. At a fixed
  advance ratio U/(f R) a rigid wing's mean force and root torque therefore scale as rho * f^2:
  F_air = F_water * (rho_air / rho_water) * (f_air / f_water)^2, with U_air = U_water * f_air / f_water.
  This does NOT hold for the elastic models: their passive pitch is set by the ratio of fluid to
  structural loads, which changes by ~830x between water and air.
* The fluid root torque excludes the wing's own inertia. In water at 1 Hz that is a fraction of a
  percent; in air at flight frequencies it dominates. The tab adds it for a 0.5 mm carbon sheet:
  M_inertia = I_root * peak flap angular acceleration, I_root = areal density * integral c(y) y^2 dy.

`stroke_peak_acceleration_per_hz2` gives that peak acceleration per f^2 for the prescribed strokes, and
`tests/test_flight_scaling.py` checks that the page carries the same numbers.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

RHO_WATER = 998.2          # kg/m^3, model.DEFAULT settings (20 C fresh water)
RHO_AIR = 1.204            # kg/m^3, dry air at 20 C, sea level
SHEET_AREAL_DENSITY = 1550 * 0.0005   # kg/m^2: 0.5 mm plain-weave carbon (system guide, assumptions)
TEMPLATE = Path(__file__).with_name("data") / "template_cases" / "case_7657.json"


def stroke_peak_acceleration_per_hz2(waveform: str = "custom", samples: int = 400_000) -> float:
    """Peak |d^2 phi / dt^2| / f^2 (rad/s^2 per Hz^2) of the prescribed flap stroke.

    custom: the -26 to +34 degree three-station waveform every elastic study uses (template case 7657),
    joined by the same periodic cubic spline as `model.FlapWave`. sine: the +/-30 degree sine of one
    rigid-catalog conditions group.
    """
    if waveform == "sine":
        return math.radians(30) * (2 * math.pi) ** 2
    import numpy as np
    from scipy.interpolate import CubicSpline
    d = json.loads(TEMPLATE.read_text(encoding="utf-8"))["payload"]["settings"]
    p = np.array(d["waveform"]["points"], dtype=float)
    s = CubicSpline(p[:, 0], p[:, 1], bc_type="periodic")
    x = np.linspace(0, 1, samples + 1)
    v = s(x)
    scale = (v.max() - v.min()) / 2          # FlapWave normalizes by the spline half-range
    return float(np.abs(s(x, 2)).max() / scale * math.radians(d["amplitude_deg"]))


def root_second_moment(outline_mm) -> float:
    """Integral of c(y) y^2 dy (m^4) for an outline [[y_mm, chord_mm], ...], chords linear between stations."""
    total = 0.0
    for (y1, c1), (y2, c2) in zip(outline_mm, outline_mm[1:]):
        y1, y2, c1, c2 = y1 / 1000, y2 / 1000, c1 / 1000, c2 / 1000
        h = y2 - y1
        if h <= 0:
            continue
        k = (c2 - c1) / h                   # c(y) = c1 + k (y - y1)
        a = c1 - k * y1
        total += a * (y2 ** 3 - y1 ** 3) / 3 + k * (y2 ** 4 - y1 ** 4) / 4
    return total


if __name__ == "__main__":
    print(f"custom stroke: {stroke_peak_acceleration_per_hz2('custom'):.4f} rad/s^2 per Hz^2")
    print(f"sine stroke:   {stroke_peak_acceleration_per_hz2('sine'):.4f} rad/s^2 per Hz^2")
    print(f"density ratio water/air: {RHO_WATER / RHO_AIR:.1f}")
