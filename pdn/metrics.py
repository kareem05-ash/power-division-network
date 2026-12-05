"""Specification metrics for the quadrature hybrid, computed from a `Sweep`.

Port convention: 1 input, 2 and 3 outputs, 4 isolated (terminated in 50 ohm).
Nothing here simulates anything; it only post-processes data that is supplied.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, asdict

import numpy as np

from .sdata import Sweep, DataError
from .theory import IDEAL_SPLIT_DB, F0_DEFAULT

# Interpolation warning threshold: grid spacing larger than this (Hz) makes at-f0 values less trustworthy
COARSE_GRID_HZ = 250e6


@dataclass
class Spec:
    f0: float = F0_DEFAULT
    match_db: float = -20.0       # S11, S22, S33 must be below this
    isolation_db: float = -20.0   # S32 must be below this
    imbalance_db: float = 0.5     # | |S21|dB - |S31|dB | must be below this
    phase_nominal_deg: float = 90.0
    phase_tol_deg: float = 2.0    # | |phase(S21)-phase(S31)| - 90 | must be within this


DB_FLOOR = 1e-5   # |S| below this is reported as -100 dB (numerical zero of ideal lossless models)


def _db(x):
    return 20 * np.log10(np.maximum(np.abs(x), DB_FLOOR))


def _wrap(a):
    return (np.asarray(a) + 180.0) % 360.0 - 180.0


def curves(sw: Sweep) -> dict:
    """Per-frequency metric arrays.  Entries that cannot be computed from the data are omitted."""
    c = {"freq": sw.freq}
    for k, name in ((1, "s11_db"), (2, "s22_db"), (3, "s33_db")):
        if sw.has(k, k):
            c[name] = _db(sw.s[(k, k)])
    for key, name in (((3, 2), "s32_db"), ((2, 1), "s21_db"), ((3, 1), "s31_db"),
                      ((4, 1), "s41_db"), ((4, 4), "s44_db")):
        if sw.has(*key):
            c[name] = _db(sw.s[key])
    if "s21_db" in c and "s31_db" in c:
        c["imbalance_db"] = np.abs(c["s21_db"] - c["s31_db"])
        p = 10 ** (c["s21_db"] / 10) + 10 ** (c["s31_db"] / 10)
        c["excess_loss_db"] = -10 * np.log10(p)       # 0 dB for an ideal lossless, matched hybrid
    if sw.has_phase(2, 1) and sw.has_phase(3, 1):
        d = _wrap(np.degrees(np.angle(sw.s[(2, 1)])) - np.degrees(np.angle(sw.s[(3, 1)])))
        c["phase_diff_deg"] = d                       # signed, wrapped to (-180, 180]
        c["phase_error_deg"] = np.abs(np.abs(d) - 90.0)
    return c


def margins(c: dict, spec: Spec) -> dict:
    """Positive margin = spec met.  Only criteria whose data are present are returned."""
    m = {}
    if all(k in c for k in ("s11_db", "s22_db", "s33_db")):
        m["match"] = spec.match_db - np.maximum.reduce([c["s11_db"], c["s22_db"], c["s33_db"]])
    if "s32_db" in c:
        m["isolation"] = spec.isolation_db - c["s32_db"]
    if "imbalance_db" in c:
        m["imbalance"] = spec.imbalance_db - c["imbalance_db"]
    if "phase_error_deg" in c:
        m["phase"] = spec.phase_tol_deg - c["phase_error_deg"]
    return m


def band_around(freq, margin, f0):
    """Contiguous band containing f0 where margin > 0.  Edges by linear interpolation of the margin.

    Returns dict(status, f_lo, f_hi, bw_hz, frac, limited_low, limited_high); status is
    'ok', 'fails_at_f0' or 'unavailable' (fewer than 2 points)."""
    f = np.asarray(freq, float)
    if f.size < 2:
        return {"status": "unavailable"}
    k = int(np.argmin(np.abs(f - f0)))
    if margin[k] <= 0:
        return {"status": "fails_at_f0"}
    lo = k
    while lo > 0 and margin[lo - 1] > 0:
        lo -= 1
    hi = k
    while hi < f.size - 1 and margin[hi + 1] > 0:
        hi += 1
    def cross(a, b):
        return f[a] + (f[b] - f[a]) * margin[a] / (margin[a] - margin[b])
    lim_lo, lim_hi = lo == 0, hi == f.size - 1
    f_lo = f[0] if lim_lo else cross(lo, lo - 1)
    f_hi = f[-1] if lim_hi else cross(hi, hi + 1)
    return {"status": "ok", "f_lo": float(f_lo), "f_hi": float(f_hi), "bw_hz": float(f_hi - f_lo),
            "frac": float((f_hi - f_lo) / f0), "limited_low": lim_lo, "limited_high": lim_hi}


def evaluate_point(sw: Sweep, spec: Spec) -> dict:
    """Metrics and pass/fail for ONE frequency point (sw must have a single point or be at f0)."""
    c = curves(sw)
    out = {"values": {}, "checks": {}, "missing": [], "notes": list(sw.notes)}
    v = out["values"]
    for k in ("s11_db", "s22_db", "s33_db", "s32_db", "s21_db", "s31_db", "s41_db", "s44_db",
              "imbalance_db", "excess_loss_db", "phase_diff_deg", "phase_error_deg"):
        if k in c:
            v[k] = float(c[k][0])
    if "s21_db" in v:
        v["s21_dev_from_ideal_db"] = v["s21_db"] - IDEAL_SPLIT_DB
    if "s31_db" in v:
        v["s31_dev_from_ideal_db"] = v["s31_db"] - IDEAL_SPLIT_DB
    m = margins(c, spec)

    def chk(name, limit_txt, key, have):
        if have and key in m:
            out["checks"][name] = {"limit": limit_txt, "pass": bool(m[key][0] > 0), "margin": float(m[key][0])}
        else:
            out["checks"][name] = {"limit": limit_txt, "pass": None, "margin": None}
            out["missing"].append(name)
    chk("match", f"S11,S22,S33 < {spec.match_db:g} dB", "match", True)
    chk("isolation", f"S32 < {spec.isolation_db:g} dB", "isolation", True)
    chk("imbalance", f"amplitude imbalance < {spec.imbalance_db:g} dB", "imbalance", True)
    chk("phase", f"phase difference S21-S31 = {spec.phase_nominal_deg:g} +/- {spec.phase_tol_deg:g} deg (magnitude)", "phase", True)
    res = [x["pass"] for x in out["checks"].values()]
    out["overall"] = "INCOMPLETE" if None in res else ("PASS" if all(res) else "FAIL")
    out["warnings"] = port_order_warnings(c, 0)
    return out


def port_order_warnings(c: dict, k: int) -> list:
    """Heuristic detection of port numbering that does not match the convention (at index k)."""
    w = []
    if "s21_db" in c and "s31_db" in c:
        if c["s21_db"][k] < -10 or c["s31_db"][k] < -10:
            w.append("S21 or S31 is below -10 dB at this point: most input power does not reach ports 2 and 3. "
                     "Either the design is far from specification here or the ports are numbered differently "
                     "from the convention (1 in, 2 through, 3 coupled, 4 isolated).")
        if "s32_db" in c and c["s32_db"][k] > min(c["s21_db"][k], c["s31_db"][k]):
            w.append("S32 is larger than S21 or S31: check the port numbering (outputs must be ports 2 and 3).")
        if "s41_db" in c and c["s41_db"][k] > min(c["s21_db"][k], c["s31_db"][k]):
            w.append("S41 is larger than S21 or S31: port 4 should be the isolated port (check numbering).")
    return w


def evaluate(sw: Sweep, spec: Spec = Spec()) -> dict:
    """Full evaluation: values/pass-fail at f0 plus bandwidths over the supplied sweep."""
    p = sw.at(spec.f0)
    res = evaluate_point(p, spec)
    res["file"] = sw.source or sw.name
    res["f0_GHz"] = spec.f0 / 1e9
    res["spec"] = asdict(spec)
    res["n_points"] = int(sw.freq.size)
    res["freq_range_GHz"] = [float(sw.freq[0] / 1e9), float(sw.freq[-1] / 1e9)]
    if sw.freq.size > 1:
        step = float(np.max(np.diff(sw.freq)))
        res["max_grid_step_MHz"] = step / 1e6
        if step > COARSE_GRID_HZ:
            res["notes"].append(f"coarse frequency grid (max step {step/1e6:.0f} MHz): values at f0 and "
                                f"bandwidth edges are interpolated and less reliable")
    else:
        res["notes"].append("single frequency point: bandwidths cannot be computed")
    c = curves(sw)
    m = margins(c, spec)
    res["bandwidth"] = {}
    for name, mar in m.items():
        res["bandwidth"][name] = band_around(sw.freq, mar, spec.f0)
    if len(m) == 4:
        res["bandwidth"]["all"] = band_around(sw.freq, np.minimum.reduce(list(m.values())), spec.f0)
    else:
        res["bandwidth"]["all"] = {"status": "unavailable"}
    return res


def fmt_bw(b: dict) -> str:
    """Human-readable bandwidth entry."""
    if b["status"] == "unavailable":
        return "n/a (needs a sweep with the required S-parameters)"
    if b["status"] == "fails_at_f0":
        return "0 (spec not met at f0)"
    lim = ""
    if b["limited_low"] or b["limited_high"]:
        lim = " (>= : band reaches the edge of the swept range)"
    return f"{b['bw_hz']/1e9:.3f} GHz ({100*b['frac']:.1f} %), {b['f_lo']/1e9:.3f}-{b['f_hi']/1e9:.3f} GHz{lim}"


def to_markdown(res: dict) -> str:
    v = res["values"]
    def g(k, f="{:.2f}"):
        return f.format(v[k]) if k in v else "n/a"
    lines = [f"### {res['file']}  (f0 = {res['f0_GHz']:g} GHz, {res['n_points']} points, "
             f"{res['freq_range_GHz'][0]:g}-{res['freq_range_GHz'][1]:g} GHz)", "",
             "| Metric | Value | Spec | Result |", "|---|---|---|---|"]
    def row(label, val, key):
        ch = res["checks"][key]
        r = {True: "PASS", False: "FAIL", None: "n/a"}[ch["pass"]]
        lines.append(f"| {label} | {val} | {ch['limit']} | {r} |")
    row("S11 / S22 / S33 (dB)", f"{g('s11_db')} / {g('s22_db')} / {g('s33_db')}", "match")
    row("S32 isolation (dB)", g("s32_db"), "isolation")
    row("S21 / S31 (dB)", f"{g('s21_db')} / {g('s31_db')}", "imbalance")
    row("Amplitude imbalance (dB)", g("imbalance_db", "{:.3f}"), "imbalance")
    row("Phase S21-S31 (deg, signed)", g("phase_diff_deg"), "phase")
    lines += ["", f"Overall at f0: **{res['overall']}**.  Excess loss (dissipation + mismatch): "
              f"{g('excess_loss_db', '{:.2f}')} dB.", "", "Bandwidths (contiguous around f0):"]
    for k, lab in (("match", "S11,S22,S33 < limit"), ("isolation", "S32 < limit"),
                   ("imbalance", "imbalance < limit"), ("phase", "phase within tolerance"),
                   ("all", "ALL specs together")):
        if k in res["bandwidth"]:
            lines.append(f"- {lab}: {fmt_bw(res['bandwidth'][k])}")
    for n in res["notes"] + res["warnings"]:
        lines.append(f"- NOTE: {n}")
    if res["missing"]:
        lines.append(f"- MISSING DATA: cannot evaluate {', '.join(res['missing'])} - the file lacks the needed S-parameters/phase.")
    return "\n".join(lines) + "\n"
