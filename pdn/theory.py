"""Closed-form theory for the 20 GHz branch-line hybrid (all SI units: Hz, ohm, H, F).

Everything here is analytical; no simulator is involved.
"""
from __future__ import annotations

import math

import numpy as np

Z0_DEFAULT = 50.0          # ohm, reference / port impedance
F0_DEFAULT = 20e9          # Hz, design frequency
IDEAL_SPLIT_DB = -10 * math.log10(2)   # -3.0103 dB


def ideal_impedances(z0: float = Z0_DEFAULT) -> dict:
    """Arm impedances of the 3 dB branch-line hybrid: series arms Z0/sqrt2, shunt arms Z0."""
    return {"series": z0 / math.sqrt(2.0), "shunt": z0}


def lumped_pi_values(z: float, f0: float = F0_DEFAULT) -> dict:
    """Lumped equivalents of ONE quarter-wave line of impedance z at f0.

    Low-pass pi  (shunt C - series L - shunt C): phase lag  -90 deg
    High-pass pi (shunt L - series C - shunt L): phase lead +90 deg
    Low-pass T   (series L - shunt C - series L)
    High-pass T  (series C - shunt L - series C)
    Derived by matching the ABCD matrix of a 90 deg line: X_series = z (pi), X_leg = z (T), |B| = 1/z.
    """
    w0 = 2 * math.pi * f0
    return {
        "lp_pi": {"L_series": z / w0, "C_shunt_each_end": 1.0 / (w0 * z)},
        "hp_pi": {"C_series": 1.0 / (w0 * z), "L_shunt_each_end": z / w0},
        "lp_t": {"L_leg_each": z / w0, "C_shunt_mid": 1.0 / (w0 * z)},
        "hp_t": {"C_leg_each": 1.0 / (w0 * z), "L_shunt_mid": z / w0},
    }


def hybrid_lumped_table(z0: float = Z0_DEFAULT, f0: float = F0_DEFAULT) -> dict:
    """Complete component lists for the four lumped forms of the full hybrid (4 arms)."""
    z = ideal_impedances(z0)
    vs = lumped_pi_values(z["series"], f0)
    vp = lumped_pi_values(z["shunt"], f0)
    c_node = vs["lp_pi"]["C_shunt_each_end"] + vp["lp_pi"]["C_shunt_each_end"]
    l_node = 1.0 / (1.0 / vs["hp_pi"]["L_shunt_each_end"] + 1.0 / vp["hp_pi"]["L_shunt_each_end"])
    return {
        "lp_pi": {
            "series_arm_L (x2: arms 1-2, 3-4)": vs["lp_pi"]["L_series"],
            "shunt_arm_L (x2: arms 2-3, 4-1)": vp["lp_pi"]["L_series"],
            "node_C_to_ground (x4: ports 1..4)": c_node,
            "count": "4 L + 4 C = 8 parts",
        },
        "hp_pi": {
            "series_arm_C (x2: arms 1-2, 3-4)": vs["hp_pi"]["C_series"],
            "shunt_arm_C (x2: arms 2-3, 4-1)": vp["hp_pi"]["C_series"],
            "node_L_to_ground (x4: ports 1..4)": l_node,
            "count": "4 C + 4 L = 8 parts",
        },
        "lp_t": {
            "series_arm_L_per_leg (x4 legs: 2 per arm 1-2, 3-4)": vs["lp_t"]["L_leg_each"],
            "series_arm_C_mid (x2)": vs["lp_t"]["C_shunt_mid"],
            "shunt_arm_L_per_leg (x4 legs: 2 per arm 2-3, 4-1)": vp["lp_t"]["L_leg_each"],
            "shunt_arm_C_mid (x2)": vp["lp_t"]["C_shunt_mid"],
            "count": "8 L + 4 C = 12 parts (4 extra internal nodes)",
        },
        "hp_t": {
            "series_arm_C_per_leg (x4 legs)": vs["hp_t"]["C_leg_each"],
            "series_arm_L_mid (x2)": vs["hp_t"]["L_shunt_mid"],
            "shunt_arm_C_per_leg (x4 legs)": vp["hp_t"]["C_leg_each"],
            "shunt_arm_L_mid (x2)": vp["hp_t"]["L_shunt_mid"],
            "count": "8 C + 4 L = 12 parts (4 extra internal nodes)",
        },
    }


def values_report(z0: float = Z0_DEFAULT, f0: float = F0_DEFAULT) -> dict:
    """All starting values as a JSON-friendly dict (used by `python -m pdn values`)."""
    z = ideal_impedances(z0)
    w0 = 2 * math.pi * f0
    return {
        "inputs": {"z0_ohm": z0, "f0_Hz": f0, "omega0_rad_per_s": w0},
        "impedances_ohm": z,
        "electrical_length_deg_at_f0": {"series_arm": 90.0, "shunt_arm": 90.0},
        "pi_and_t_per_line": {
            "series_arm": lumped_pi_values(z["series"], f0),
            "shunt_arm": lumped_pi_values(z["shunt"], f0),
        },
        "hybrid_component_lists": hybrid_lumped_table(z0, f0),
    }


def _abcd_norm_line(z_norm: float, theta: np.ndarray) -> np.ndarray:
    m = np.empty(theta.shape + (2, 2), complex)
    m[..., 0, 0] = np.cos(theta)
    m[..., 0, 1] = 1j * z_norm * np.sin(theta)
    m[..., 1, 0] = 1j * np.sin(theta) / z_norm
    m[..., 1, 1] = np.cos(theta)
    return m


def even_odd_sparams(freq, f0: float = F0_DEFAULT) -> dict:
    """Closed-form S-parameters of the ideal lossless TEM branch-line hybrid (even/odd-mode analysis).

    The mirror plane cuts the two Z0 arms (4-1 and 2-3) in the middle.  Each half circuit is a
    Z0/sqrt2 line (length theta) between ports 1 and 2 with a Z0 stub of length theta/2 at each end
    (open for the even mode, short for the odd mode):
        S11 = (Ge+Go)/2, S41 = (Ge-Go)/2, S21 = (Te+To)/2, S31 = (Te-To)/2.
    Normalised to Z0.  Independent of the nodal solver in network.py, so it serves as a cross-check.
    """
    f = np.atleast_1d(np.asarray(freq, float))
    theta = (np.pi / 2) * f / f0
    line = _abcd_norm_line(1 / math.sqrt(2), theta)
    res = {}
    for mode, y_stub in (("e", 1j * np.tan(theta / 2)), ("o", -1j / np.tan(theta / 2))):
        stub = np.zeros(theta.shape + (2, 2), complex)
        stub[..., 0, 0] = 1
        stub[..., 1, 1] = 1
        stub[..., 1, 0] = y_stub
        m = stub @ line @ stub
        a, b, c, d = m[..., 0, 0], m[..., 0, 1], m[..., 1, 0], m[..., 1, 1]
        den = a + b + c + d
        res["G" + mode] = (a + b - c - d) / den
        res["T" + mode] = 2.0 / den
    return {
        "S11": (res["Ge"] + res["Go"]) / 2,
        "S41": (res["Ge"] - res["Go"]) / 2,
        "S21": (res["Te"] + res["To"]) / 2,
        "S31": (res["Te"] - res["To"]) / 2,
    }
