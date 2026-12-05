"""Overlay plots with FIXED axes so figures from different designs are directly comparable."""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

from .metrics import curves, Spec
from .sdata import Sweep

DEFAULT_AXES = {"fmin_GHz": 16.0, "fmax_GHz": 24.0, "db_min": -50.0, "db_max": 0.0,
                "t_min": -8.0, "t_max": 0.0, "ph_min": 60.0, "ph_max": 120.0}
COLORS = ["#d62728", "#1f77b4", "#2ca02c", "#9467bd", "#ff7f0e", "#8c564b"]


def overlay(datasets, out_png, ref=None, spec: Spec = Spec(), axes=None, title=None):
    """datasets: list of (label, Sweep).  ref: optional (label, Sweep) drawn as dashed black."""
    ax_cfg = dict(DEFAULT_AXES)
    ax_cfg.update(axes or {})
    fig, ax = plt.subplots(2, 2, figsize=(11, 8), constrained_layout=True)
    items = ([(ref[0], ref[1], "k", "--")] if ref else []) + \
            [(lab, sw, COLORS[i % len(COLORS)], "-") for i, (lab, sw) in enumerate(datasets)]
    for lab, sw, col, ls in items:
        c = curves(sw)
        f = c["freq"] / 1e9
        for key, a, style in (("s11_db", ax[0, 0], ls), ("s22_db", ax[0, 0], ":"), ("s33_db", ax[0, 0], "-."),):
            if key in c:
                a.plot(f, c[key], color=col, ls=style, lw=1.3,
                       label=f"{lab} {key[:3].upper()}" if ls == "-" or key == "s11_db" else None)
        if "s32_db" in c:
            ax[0, 1].plot(f, c["s32_db"], color=col, ls=ls, label=f"{lab} S32")
        for key, style in (("s21_db", ls), ("s31_db", ":" if ls == "-" else "-.")):
            if key in c:
                ax[1, 0].plot(f, c[key], color=col, ls=style, label=f"{lab} {key[:3].upper()}")
        if "phase_diff_deg" in c:
            ax[1, 1].plot(f, np.abs(c["phase_diff_deg"]), color=col, ls=ls, label=lab)
    f0 = spec.f0 / 1e9
    for a in ax.ravel():
        a.axvline(f0, color="gray", lw=0.8)
        a.set_xlim(ax_cfg["fmin_GHz"], ax_cfg["fmax_GHz"])
        a.set_xlabel("Frequency (GHz)")
        a.grid(True, alpha=0.3)
        a.legend(fontsize=7, loc="best")
    ax[0, 0].axhline(spec.match_db, color="r", lw=0.8, ls=":")
    ax[0, 0].set_ylim(ax_cfg["db_min"], ax_cfg["db_max"])
    ax[0, 0].set_title("Input/output match: S11 (solid), S22 (dotted), S33 (dash-dot)")
    ax[0, 0].set_ylabel("dB")
    ax[0, 1].axhline(spec.isolation_db, color="r", lw=0.8, ls=":")
    ax[0, 1].set_ylim(ax_cfg["db_min"], ax_cfg["db_max"])
    ax[0, 1].set_title("Isolation S32")
    ax[0, 1].set_ylabel("dB")
    ax[1, 0].set_ylim(ax_cfg["t_min"], ax_cfg["t_max"])
    ax[1, 0].axhline(-10 * np.log10(2), color="gray", lw=0.8, ls=":")
    ax[1, 0].set_title("Transmission: S21 (solid), S31 (dotted)")
    ax[1, 0].set_ylabel("dB")
    ax[1, 1].axhspan(spec.phase_nominal_deg - spec.phase_tol_deg, spec.phase_nominal_deg + spec.phase_tol_deg,
                     color="g", alpha=0.15)
    ax[1, 1].set_ylim(ax_cfg["ph_min"], ax_cfg["ph_max"])
    ax[1, 1].set_title("|Phase(S21) - Phase(S31)| (shaded = tolerance band)")
    ax[1, 1].set_ylabel("deg")
    if title:
        fig.suptitle(title)
    fig.savefig(out_png, dpi=140)
    plt.close(fig)
    return out_png
