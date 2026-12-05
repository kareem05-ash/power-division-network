"""Monte-Carlo / yield statistics and analytical tolerance studies.

`summarize_trials` works on ANY list of single-frequency Sweeps (exported ADS Monte-Carlo trials or
analytical-model trials).  `tolerance_*` functions use ONLY the analytical model in network.py and are
labelled as such - they are not a substitute for the ADS Monte-Carlo run done by M5.
"""
from __future__ import annotations

import glob
import math

import numpy as np

from .metrics import Spec, evaluate_point
from .sdata import Sweep, DataError, load_sweep, read_trials_csv
from . import network as net
from .theory import F0_DEFAULT, Z0_DEFAULT, ideal_impedances

METRIC_KEYS = ["s11_db", "s22_db", "s33_db", "s32_db", "s21_db", "s31_db",
               "imbalance_db", "phase_diff_deg", "phase_error_deg", "excess_loss_db"]
# "worst" direction: +1 -> largest value is worst, -1 -> smallest value is worst
WORST = {"s11_db": 1, "s22_db": 1, "s33_db": 1, "s32_db": 1, "s21_db": -1, "s31_db": -1,
         "imbalance_db": 1, "phase_diff_deg": None, "phase_error_deg": 1, "excess_loss_db": 1}


def wilson(k: int, n: int, z: float = 1.96):
    """95 % Wilson score interval for a binomial proportion k/n."""
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return (max(0.0, centre - half), min(1.0, centre + half))


def load_trials(src: str, f0: float = F0_DEFAULT, phase_unit="deg"):
    """src = per-trial CSV, or a glob pattern / directory of per-trial Touchstone/CSV sweeps.
    Returns (list of single-point Sweeps, list of notes)."""
    import os
    notes = []
    if os.path.isdir(src):
        files = sorted(glob.glob(os.path.join(src, "*.s?p")) + glob.glob(os.path.join(src, "*.csv")))
    elif any(ch in src for ch in "*?["):
        files = sorted(glob.glob(src))
    else:
        files = [src]
    if not files:
        raise DataError(f"no files match {src!r}")
    if len(files) == 1 and files[0].lower().endswith((".csv", ".txt")):
        try:
            return read_trials_csv(files[0], phase_unit=phase_unit), notes
        except DataError as e:
            if "frequency column" not in str(e):
                raise
    trials = []
    for fn in files:
        sw = load_sweep(fn, phase_unit=phase_unit)
        p = sw.at(f0)
        if p.notes:
            notes.extend(p.notes)
        trials.append(p)
    return trials, sorted(set(notes))


def summarize_trials(trials, spec: Spec = Spec()) -> dict:
    """Yield per spec and overall, and descriptive statistics of each metric."""
    evals = [evaluate_point(t, spec) for t in trials]
    n = len(evals)
    out = {"n_trials": n, "yield": {}, "metrics": {}, "incomplete_trials": 0, "warnings": []}
    for name in ("match", "isolation", "imbalance", "phase"):
        flags = [e["checks"][name]["pass"] for e in evals]
        known = [f for f in flags if f is not None]
        k = sum(1 for f in known if f)
        out["yield"][name] = {"passed": k, "evaluated": len(known), "frac": k / len(known) if known else None,
                              "ci95": wilson(k, len(known)) if known else None}
    overall = [e["overall"] for e in evals]
    out["incomplete_trials"] = overall.count("INCOMPLETE")
    ev = n - out["incomplete_trials"]
    k = overall.count("PASS")
    out["yield"]["all"] = {"passed": k, "evaluated": ev, "frac": k / ev if ev else None,
                           "ci95": wilson(k, ev) if ev else None}
    for key in METRIC_KEYS:
        vals = np.array([e["values"][key] for e in evals if key in e["values"]])
        if vals.size == 0:
            continue
        d = {"mean": float(vals.mean()), "std": float(vals.std(ddof=1)) if vals.size > 1 else float("nan"),
             "min": float(vals.min()), "max": float(vals.max()), "n": int(vals.size)}
        w = WORST[key]
        d["worst_case"] = float(vals.max() if w == 1 else vals.min()) if w else None
        out["metrics"][key] = d
    if n < 100:
        out["warnings"].append(f"only {n} trials: yield estimates are coarse; see the 95 % interval")
    if out["incomplete_trials"]:
        out["warnings"].append(f"{out['incomplete_trials']} trial(s) lack data for some specs and are excluded "
                               f"from the overall yield")
    return out


def summary_markdown(s: dict, title="Monte-Carlo summary") -> str:
    L = [f"### {title} ({s['n_trials']} trials)", "", "| Spec | Passed / evaluated | Yield | 95 % interval |", "|---|---|---|---|"]
    for k, y in s["yield"].items():
        if y["frac"] is None:
            L.append(f"| {k} | 0 / 0 | n/a | n/a |")
        else:
            L.append(f"| {k} | {y['passed']} / {y['evaluated']} | {100*y['frac']:.1f} % | "
                     f"{100*y['ci95'][0]:.1f} - {100*y['ci95'][1]:.1f} % |")
    L += ["", "| Metric | mean | std | min | max | worst case |", "|---|---|---|---|---|---|"]
    for k, d in s["metrics"].items():
        wc = "-" if d["worst_case"] is None else f"{d['worst_case']:.3f}"
        L.append(f"| {k} | {d['mean']:.3f} | {d['std']:.3f} | {d['min']:.3f} | {d['max']:.3f} | {wc} |")
    for w in s["warnings"]:
        L.append(f"\n- NOTE: {w}")
    return "\n".join(L) + "\n"


# ============================================================================ analytical tolerance
def _point(smat, f0, name):
    return Sweep.from_matrix(np.array([f0]), smat, name=name)


def sensitivity(kind="lumped", rel=0.05, f0=F0_DEFAULT, spec: Spec = Spec(), q_l=None, q_c=None, att_db=0.0):
    """One-group-at-a-time sensitivity at f0 for +rel and -rel changes (analytical model).

    lumped (low-pass pi): groups = series-arm L, shunt-arm L, node C, all L, all C.
    tline: groups = series-arm Z, shunt-arm Z, all lengths (equivalent to a frequency shift)."""
    z = ideal_impedances()
    rows = []
    if kind == "lumped":
        ls, lp, cn = net.nominal_lp_values(f0=f0)
        groups = {"series-arm L": (1, 0, 0), "shunt-arm L": (0, 1, 0), "all node C": (0, 0, 1),
                  "all L": (1, 1, 0), "all L and C": (1, 1, 1)}
        def build(a, b, c):
            return net.lumped_lp_s(np.array([f0]), [x * (1 + a) for x in ls], [x * (1 + b) for x in lp],
                                   [x * (1 + c) for x in cn], q_l, q_c)
    elif kind == "tline":
        zz = (z["series"], z["series"], z["shunt"], z["shunt"])
        groups = {"series-arm Z": (1, 0, 0), "shunt-arm Z": (0, 1, 0), "all arm lengths": (0, 0, 1)}
        def build(a, b, c):
            return net.tline_ring_s(np.array([f0]), f0, (zz[0] * (1 + a), zz[1] * (1 + a), zz[2] * (1 + b), zz[3] * (1 + b)),
                                    (90 * (1 + c),) * 4, att_db)
    else:
        raise ValueError("kind must be 'lumped' or 'tline'")
    for name, (a, b, c) in groups.items():
        for sgn in (+1, -1):
            r = evaluate_point(_point(build(sgn * rel * a, sgn * rel * b, sgn * rel * c), f0, name), spec)["values"]
            rows.append({"group": name, "change_pct": sgn * rel * 100,
                         "worst_match_db": max(r["s11_db"], r["s22_db"], r["s33_db"]), "s32_db": r["s32_db"],
                         "imbalance_db": r["imbalance_db"], "phase_error_deg": r["phase_error_deg"]})
    return rows


def sensitivity_markdown(rows, kind, rel):
    L = [f"### Analytical sensitivity ({kind}, +/-{rel*100:g} % on one group at a time, at f0)", "",
         "| Group changed | Change | Worst match (dB) | S32 (dB) | Imbalance (dB) | Phase error (deg) |", "|---|---|---|---|---|---|"]
    for r in rows:
        L.append(f"| {r['group']} | {r['change_pct']:+.1f} % | {r['worst_match_db']:.1f} | {r['s32_db']:.1f} | "
                 f"{r['imbalance_db']:.3f} | {r['phase_error_deg']:.2f} |")
    return "\n".join(L) + "\n"


def tolerance_trials(kind="lumped", n=1000, tol=(5.0, 5.0), dist="uniform", seed=1, f0=F0_DEFAULT,
                     q_l=None, q_c=None, att_db=0.0):
    """Analytical Monte-Carlo.  Independent random error on every component.

    lumped: tol=(L %, C %) on the 4 L and 4 node C.   tline: tol=(Z %, length %) on 4 arms.
    dist 'uniform' -> uniform within +/-tol ; 'normal' -> Gaussian with sigma = tol/3 (tol is a 3-sigma limit).
    Returns a list of single-point Sweeps (feed to summarize_trials)."""
    rng = np.random.default_rng(seed)
    def draw(size, pct):
        if dist == "uniform":
            return 1 + rng.uniform(-pct, pct, size) / 100
        if dist == "normal":
            return 1 + rng.normal(0, pct / 3, size) / 100
        raise ValueError("dist must be 'uniform' or 'normal'")
    fr = np.array([f0])
    out = []
    if kind == "lumped":
        ls, lp, cn = net.nominal_lp_values(f0=f0)
        for k in range(n):
            lf, cf = draw(4, tol[0]), draw(4, tol[1])
            s = net.lumped_lp_s(fr, (ls[0] * lf[0], ls[1] * lf[1]), (lp[0] * lf[2], lp[1] * lf[3]),
                                [cn[i] * cf[i] for i in range(4)], q_l, q_c)
            out.append(_point(s, f0, f"trial{k + 1}"))
    elif kind == "tline":
        z = ideal_impedances()
        z0s = np.array([z["series"], z["series"], z["shunt"], z["shunt"]])
        for k in range(n):
            zf, lf = draw(4, tol[0]), draw(4, tol[1])
            s = net.tline_ring_s(fr, f0, z0s * zf, 90 * lf, att_db)
            out.append(_point(s, f0, f"trial{k + 1}"))
    else:
        raise ValueError("kind must be 'lumped' or 'tline'")
    return out
