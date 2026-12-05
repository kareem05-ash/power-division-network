"""Command-line interface:  python -m pdn <command> ...   (run `python -m pdn -h` for the list)."""
from __future__ import annotations

import argparse
import glob
import json
import math
import os
import re
import sys

import numpy as np

from . import __version__, compare as cmpmod, metrics, microstrip as ms, network as net, plots, stats, theory
from .sdata import (DataError, Sweep, load_sweep, read_trials_csv, write_csv, write_touchstone,
                    write_trials_csv)

NAME_RE = re.compile(r"^(lumped|ustrip)_(ideal|real|final|EM|MC)_v\d{2}(_run\d{3})?\.(s\dp|csv)$", re.I)


# ----------------------------------------------------------------------------- helpers
def _spec(a) -> metrics.Spec:
    return metrics.Spec(f0=a.f0_ghz * 1e9, match_db=a.match_db, isolation_db=a.isolation_db,
                        imbalance_db=a.imbalance_db, phase_tol_deg=a.phase_tol_deg)


def _add_spec(p):
    g = p.add_argument_group("specification (defaults = project plan targets)")
    g.add_argument("--f0-ghz", type=float, default=20.0, help="design frequency in GHz (default 20)")
    g.add_argument("--match-db", type=float, default=-20.0, help="S11,S22,S33 limit in dB (default -20)")
    g.add_argument("--isolation-db", type=float, default=-20.0, help="S32 limit in dB (default -20)")
    g.add_argument("--imbalance-db", type=float, default=0.5, help="max amplitude imbalance in dB (default 0.5)")
    g.add_argument("--phase-tol-deg", type=float, default=2.0, help="phase tolerance around 90 deg (default 2)")


def _kv(items, what):
    out = {}
    for it in items or []:
        if "=" not in it:
            raise DataError(f"{what} must be NAME=VALUE, got {it!r}")
        k, v = it.split("=", 1)
        out[k.strip()] = v.strip()
    return out


def _ensure_parent(path):
    d = os.path.dirname(os.path.abspath(path))
    os.makedirs(d, exist_ok=True)


def _dump_json(obj, path):
    _ensure_parent(path)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, indent=2, default=lambda o: o.item() if hasattr(o, "item") else str(o))


def _freqs(a):
    n = int(round((a.fmax_ghz - a.fmin_ghz) / a.step_ghz)) + 1
    return np.linspace(a.fmin_ghz, a.fmax_ghz, n) * 1e9


def _eng(x, unit):
    for fac, pre in ((1e-3, "m"), (1e-6, "u"), (1e-9, "n"), (1e-12, "p"), (1e-15, "f")):
        if abs(x) >= fac:
            return f"{x / fac:.4g} {pre}{unit}"
    return f"{x:.4g} {unit}"


# ----------------------------------------------------------------------------- commands
def cmd_values(a):
    r = theory.values_report(a.z0, a.f0_ghz * 1e9)
    z = r["impedances_ohm"]
    print(f"Branch-line hybrid starting values   Z0 = {a.z0:g} ohm, f0 = {a.f0_ghz:g} GHz, "
          f"omega0 = {r['inputs']['omega0_rad_per_s']:.6e} rad/s\n")
    print(f"Arm impedances:  series arms (1-2, 3-4) = {z['series']:.4f} ohm (Z0/sqrt2);  "
          f"shunt arms (2-3, 4-1) = {z['shunt']:.4f} ohm (Z0);  all arms 90 deg at f0\n")
    print("Per-line lumped equivalents (L = Z/w0, C = 1/(w0 Z)):")
    for arm, d in r["pi_and_t_per_line"].items():
        zz = z[arm.split("_")[0]]
        v = d["lp_pi"]
        print(f"  {arm:6s} Z={zz:.3f} ohm : L = {_eng(v['L_series'], 'H')}, C = {_eng(v['C_shunt_each_end'], 'F')}")
    print()
    for kind, comp in r["hybrid_component_lists"].items():
        print(f"[{kind}]  {comp['count']}")
        for k, v in comp.items():
            if k == "count":
                continue
            unit = "F" if re.search(r"_C(_|\s)", k) else "H"
            print(f"    {k:55s} {_eng(v, unit)}")
        print()
    if a.json:
        _dump_json(r, a.json)
        print(f"wrote {a.json}")


def cmd_microstrip(a):
    r = ms.design(a.er, a.h_mm * 1e-3, a.f0_ghz * 1e9, a.z0, a.t_um * 1e-6, a.tand, a.sigma)
    i = r["inputs"]
    print(f"Microstrip starting values: er={i['er']}, h={a.h_mm} mm, t={a.t_um} um, tand={i['tand']}, "
          f"sigma={i['sigma_S_per_m']}, f0={a.f0_ghz} GHz, Z0={a.z0} ohm\n")
    for name, d in r["lines"].items():
        print(f"{name}: Z = {d['z_target_ohm']:.3f} ohm")
        print(f"   W = {d['w_m']*1e3:.4f} mm   (W/h = {d['w_over_h']:.3f};  closed-form cross-check W = "
              f"{d['w_closed_form_m']*1e3:.4f} mm, diff {100*(d['w_closed_form_m']/d['w_m']-1):+.1f} %)")
        print(f"   eps_eff static = {d['eps_eff_static']:.4f};  at f0 (Kobayashi dispersion, approximate) = "
              f"{d['eps_eff_at_f0_dispersive']:.4f}")
        print(f"   quarter wave: static {d['quarter_wave_static_m']*1e3:.4f} mm ; with dispersion "
              f"{d['quarter_wave_dispersive_m']*1e3:.4f} mm")
        if d["alpha_c_dB_per_m"] is not None:
            print(f"   conductor loss {d['alpha_c_dB_per_m']/1e3:.4f} dB/mm")
        if d["alpha_d_dB_per_m"] is not None:
            print(f"   dielectric loss {d['alpha_d_dB_per_m']/1e3:.4f} dB/mm")
        if "loss_dB_per_quarter_wave" in d:
            print(f"   loss per quarter-wave arm: {d['loss_dB_per_quarter_wave']:.4f} dB  "
                  f"(use as --att-db in the 'reference' command)")
        print()
    print(f"First surface-wave (TE1) cutoff: {r['surface_wave_TE1_cutoff_Hz']/1e9:.1f} GHz "
          f"(f0/fc = {r['f0_over_TE1_cutoff']:.3f})")
    for c in r["checks"]:
        print("WARNING:", c)
    for n in r["notes"]:
        print("NOTE:", n)
    if a.json:
        _dump_json(r, a.json)
        print(f"wrote {a.json}")


def cmd_reference(a):
    f = _freqs(a)
    s = net.hybrid_s(f, a.kind, f0=a.f0_ghz * 1e9, z0=a.z0, q_l=a.q_l, q_c=a.q_c, att_db=a.att_db)
    base = a.name or f"ref_{a.kind.replace('-', '_')}"
    os.makedirs(a.out_dir, exist_ok=True)
    desc = (f"ANALYTICAL reference (not a simulation of any design): kind={a.kind}, f0={a.f0_ghz} GHz, "
            f"Z0={a.z0}, Q_L={a.q_l}, Q_C={a.q_c}, att_dB_per_arm={a.att_db}")
    p4 = os.path.join(a.out_dir, base + ".s4p")
    pc = os.path.join(a.out_dir, base + ".csv")
    write_touchstone(p4, f, s, [desc, "Ports: 1 in, 2 through (-90 deg), 3 coupled (-180 deg), 4 isolated"])
    write_csv(pc, f, s, [desc], style="simple")
    sw = Sweep.from_matrix(f, s, name=base, source=p4)
    png = os.path.join(a.out_dir, base + ".png")
    plots.overlay([(base, sw)], png, spec=_spec(a), title=base)
    res = metrics.evaluate(sw, _spec(a))
    print(metrics.to_markdown(res))
    print("wrote", p4, pc, png, sep="\n  ")


def cmd_analyze(a):
    sw = load_sweep(a.file, freq_unit=a.freq_unit, phase_unit=a.phase_unit)
    spec = _spec(a)
    res = metrics.evaluate(sw, spec)
    ref = None
    if a.reference:
        ref = load_sweep(a.reference)
        rp, dp = ref.at(spec.f0), sw.at(spec.f0)
        rv = metrics.evaluate_point(rp, spec)["values"]
        res["vs_reference_at_f0"] = {
            k: {"design": res["values"][k], "reference": rv[k], "difference": res["values"][k] - rv[k]}
            for k in ("s11_db", "s32_db", "s21_db", "s31_db", "phase_diff_deg", "imbalance_db")
            if k in res["values"] and k in rv}
    print(metrics.to_markdown(res))
    if "vs_reference_at_f0" in res:
        print(f"Difference to reference file {a.reference} at f0 (informational; a lossless/ideal reference is "
              f"expected to differ from designs with losses or parasitics):\n")
        print("| Quantity | Design | Reference | Difference |\n|---|---|---|---|")
        for k, d in res["vs_reference_at_f0"].items():
            print(f"| {k} | {d['design']:.3f} | {d['reference']:.3f} | {d['difference']:+.3f} |")
        print()
    if a.json:
        _dump_json(res, a.json)
        print("wrote", a.json)
    if a.plot:
        _ensure_parent(a.plot)
        plots.overlay([(a.label or os.path.basename(a.file), sw)], a.plot,
                      ref=(os.path.basename(a.reference), ref) if ref else None, spec=spec,
                      title=a.label or os.path.basename(a.file))
        print("wrote", a.plot)
    return 0


def cmd_compare(a):
    designs = _kv(a.design, "--design")
    if len(designs) < 1:
        raise DataError("give at least one --design NAME=PATH")
    spec = _spec(a)
    cmp = cmpmod.build(designs, spec, _kv(a.mc, "--mc"), _kv(a.size, "--size"), a.freq_unit)
    md = cmpmod.to_markdown(cmp)
    for lab, s in cmp["mc"].items():
        md += "\n" + stats.summary_markdown(s, f"Monte-Carlo: {lab}")
    os.makedirs(a.out_dir, exist_ok=True)
    with open(os.path.join(a.out_dir, "comparison.md"), "w", encoding="utf-8") as fh:
        fh.write(md)
    _dump_json(cmp, os.path.join(a.out_dir, "comparison.json"))
    sweeps = [(lab, load_sweep(p, freq_unit=a.freq_unit)) for lab, p in designs.items()]
    ref = (os.path.basename(a.reference), load_sweep(a.reference)) if a.reference else None
    png = os.path.join(a.out_dir, "comparison_overlay.png")
    plots.overlay(sweeps, png, ref=ref, spec=spec, title="Comparison")
    print(md)
    print("wrote", os.path.join(a.out_dir, "comparison.md"), os.path.join(a.out_dir, "comparison.json"), png, sep="\n  ")


def cmd_montecarlo(a):
    spec = _spec(a)
    trials, notes = stats.load_trials(a.source, spec.f0)
    s = stats.summarize_trials(trials, spec)
    md = stats.summary_markdown(s, a.name or a.source)
    for n in notes:
        md += f"\n- NOTE: {n}"
    print(md)
    if a.json:
        _dump_json(s, a.json)
        print("wrote", a.json)
    if a.md:
        _ensure_parent(a.md)
        with open(a.md, "w", encoding="utf-8") as fh:
            fh.write(md)
        print("wrote", a.md)


def cmd_tolerance(a):
    spec = _spec(a)
    f0 = spec.f0
    print("ANALYTICAL tolerance study (ideal-model + random component errors). "
          "NOT an ADS Monte-Carlo result.\n")
    rows = stats.sensitivity(a.kind, a.sens_pct / 100, f0, spec, a.q_l, a.q_c, a.att_db)
    print(stats.sensitivity_markdown(rows, a.kind, a.sens_pct / 100))
    tol = (a.tol_l, a.tol_c) if a.kind == "lumped" else (a.tol_z, a.tol_len)
    lab = "L %, C %" if a.kind == "lumped" else "Z %, length %"
    tr = stats.tolerance_trials(a.kind, a.n, tol, a.dist, a.seed, f0, a.q_l, a.q_c, a.att_db)
    s = stats.summarize_trials(tr, spec)
    print(stats.summary_markdown(s, f"Analytical Monte-Carlo, {a.kind}, tol ({lab}) = {tol}, {a.dist}, seed {a.seed}"))
    if a.json:
        _dump_json({"sensitivity": rows, "monte_carlo": s}, a.json)
        print("wrote", a.json)
    if a.trials_csv:
        _ensure_parent(a.trials_csv)
        write_trials_csv(a.trials_csv, tr, comments=[
            f"ANALYTICAL-MODEL trials ({a.kind}, tol {tol}, {a.dist}, seed {a.seed}) - NOT ADS output"])
        print("wrote", a.trials_csv)


def cmd_plot(a):
    data = [(k, load_sweep(v, freq_unit=a.freq_unit)) for k, v in _kv(a.data, "--data").items()]
    ref = None
    if a.ref:
        k, v = next(iter(_kv([a.ref], "--ref").items()))
        ref = (k, load_sweep(v))
    axes = {"fmin_GHz": a.fmin_ghz, "fmax_GHz": a.fmax_ghz}
    _ensure_parent(a.out)
    plots.overlay(data, a.out, ref=ref, spec=metrics.Spec(f0=a.f0_ghz * 1e9), axes=axes, title=a.title)
    print("wrote", a.out)


def cmd_inventory(a):
    f0 = a.f0_ghz * 1e9
    files = sorted(set(glob.glob(os.path.join(a.folder, "**", "*.s?p"), recursive=True) +
                       glob.glob(os.path.join(a.folder, "**", "*.csv"), recursive=True)))
    if not files:
        print(f"No .sNp/.csv files found under {a.folder}")
        return 1
    bad = 0
    print("| File | Name OK | Content | Covers f0 | Issues |\n|---|---|---|---|---|")
    for fn in files:
        base = os.path.basename(fn)
        issues = []
        if not NAME_RE.match(base):
            issues.append("name does not follow <lumped|ustrip>_<ideal|real|final|EM|MC>_vNN[_runNNN].<s4p|csv>")
        content, covers = "-", "-"
        try:
            is_trials = False
            if base.lower().endswith(".csv"):
                try:
                    load_sweep(fn)
                except DataError as e0:
                    is_trials = "frequency column" in str(e0)
            if is_trials:
                tr = read_trials_csv(fn)
                content = f"{len(tr)} Monte-Carlo trials (per-trial table)"
                keys = sorted(tr[0].s)
                need = {(1, 1), (2, 2), (3, 3), (3, 2), (2, 1), (3, 1)}
                miss = need - set(keys)
                if miss:
                    issues.append("missing " + ",".join(f"S{i}{j}" for i, j in sorted(miss)))
                covers = "n/a"
            else:
                sw = load_sweep(fn)
                content = f"{sw.nports}-port, {sw.freq.size} pts, {sw.freq[0]/1e9:.3f}-{sw.freq[-1]/1e9:.3f} GHz"
                covers = "yes" if sw.freq[0] <= f0 + 1e3 and sw.freq[-1] >= f0 - 1e3 else "NO"
                if covers == "NO":
                    issues.append("sweep does not include f0")
                elif np.min(np.abs(sw.freq - f0)) > 1e3:
                    issues.append("f0 not on the frequency grid (values will be interpolated)")
                if sw.nports < 3:
                    issues.append("fewer than 3 ports")
                need = {(1, 1), (2, 2), (3, 3), (3, 2), (2, 1), (3, 1)}
                miss = [k for k in need if not sw.has(*k)]
                if miss:
                    issues.append("missing " + ",".join(f"S{i}{j}" for i, j in sorted(miss)))
                nophase = [k for k in ((2, 1), (3, 1)) if not sw.has_phase(*k)]
                if nophase:
                    issues.append("no phase for S21/S31 (phase spec cannot be evaluated)")
                if sw.freq.size > 1 and np.max(np.diff(sw.freq)) > metrics.COARSE_GRID_HZ:
                    issues.append("coarse grid (> 250 MHz step)")
                if sw.z0 != 50.0:
                    issues.append(f"reference impedance is {sw.z0:g} ohm, not 50 ohm")
        except DataError as e:
            issues.append(f"UNREADABLE: {e}")
        bad += bool(issues)
        print(f"| {base} | {'yes' if NAME_RE.match(base) else 'NO'} | {content} | {covers} | "
              f"{'; '.join(issues) if issues else 'none'} |")
    print(f"\n{len(files)} file(s) checked, {bad} with issues.")
    return 0


def cmd_make_examples(a):
    os.makedirs(a.out, exist_ok=True)
    f = np.linspace(15e9, 25e9, 201)
    tag = "SYNTHETIC EXAMPLE generated by the analytical model in pdn/network.py - NOT ADS or EM output"
    s1 = net.hybrid_s(f, "tline")
    write_touchstone(os.path.join(a.out, "EXAMPLE_ideal_tline.s4p"), f, s1, [tag, "ideal lossless line hybrid"])
    s2 = net.hybrid_s(f, "lp-pi", q_l=40, q_c=100)
    write_touchstone(os.path.join(a.out, "EXAMPLE_lumped_real.s4p"), f, s2,
                     [tag, "low-pass pi hybrid, demo values Q_L=40 Q_C=100 (arbitrary, for format demo only)"])
    s3 = net.hybrid_s(f, "tline", att_db=0.04)
    write_csv(os.path.join(a.out, "EXAMPLE_ustrip_real.csv"), f, s3, [tag, "lossy line demo 0.04 dB/arm (arbitrary)"],
              style="ads")
    fm = np.linspace(17e9, 23e9, 13)
    s4 = net.hybrid_s(fm, "tline", att_db=0.04)
    sm = Sweep.from_matrix(fm, s4)
    # magnitude-only CSV in MHz, S11,S22,S33,S32,S21,S31 only (demonstrates missing-phase handling)
    with open(os.path.join(a.out, "EXAMPLE_magnitude_only_MHz.csv"), "w", encoding="utf-8") as fh:
        fh.write(f"# {tag}; magnitude only, freq in MHz, no phase columns\n")
        keys = [(1, 1), (2, 2), (3, 3), (3, 2), (2, 1), (3, 1)]
        fh.write("freq_MHz," + ",".join(f'"dB(S({i},{j}))"' for i, j in keys) + "\n")
        for k in range(fm.size):
            fh.write(f"{fm[k]/1e6:.3f}," + ",".join(f"{20*math.log10(abs(sm.s[key][k])):.6f}" for key in keys) + "\n")
    tr = stats.tolerance_trials("lumped", 100, (2.0, 2.0), "uniform", 1, 20e9, 40, 100)
    write_trials_csv(os.path.join(a.out, "EXAMPLE_MC_lumped.csv"), tr,
                     comments=[tag, "100 trials, L and C +/-2 % uniform, Q_L=40 Q_C=100, seed 1"])
    print("wrote examples to", a.out)


# ----------------------------------------------------------------------------- parser
def build_parser():
    p = argparse.ArgumentParser(prog="python -m pdn", description=__doc__.strip().splitlines()[0])
    p.add_argument("--version", action="version", version=f"pdn {__version__}")
    sub = p.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("values", help="ideal impedances and lumped starting values")
    s.add_argument("--z0", type=float, default=50.0)
    s.add_argument("--f0-ghz", type=float, default=20.0)
    s.add_argument("--json")
    s.set_defaults(fn=cmd_values)

    s = sub.add_parser("microstrip", help="microstrip widths/lengths for the real substrate (you supply the data)")
    s.add_argument("--er", type=float, required=True, help="relative permittivity")
    s.add_argument("--h-mm", type=float, required=True, help="substrate height in mm")
    s.add_argument("--t-um", type=float, default=0.0, help="strip thickness in um (default 0 = ignored)")
    s.add_argument("--tand", type=float, default=None, help="loss tangent (optional)")
    s.add_argument("--sigma", type=float, default=None, help="conductor conductivity in S/m (optional)")
    s.add_argument("--f0-ghz", type=float, default=20.0)
    s.add_argument("--z0", type=float, default=50.0)
    s.add_argument("--json")
    s.set_defaults(fn=cmd_microstrip)

    s = sub.add_parser("reference", help="write analytical reference S-parameters (.s4p/.csv/.png)")
    s.add_argument("--kind", default="tline", choices=sorted(net.ARM_KINDS))
    s.add_argument("--fmin-ghz", type=float, default=15.0)
    s.add_argument("--fmax-ghz", type=float, default=25.0)
    s.add_argument("--step-ghz", type=float, default=0.05)
    s.add_argument("--z0", type=float, default=50.0)
    s.add_argument("--q-l", type=float, default=None, help="inductor Q (lumped kinds; default lossless)")
    s.add_argument("--q-c", type=float, default=None, help="capacitor Q (lumped kinds; default lossless)")
    s.add_argument("--att-db", type=float, default=0.0, help="attenuation per quarter-wave arm in dB (tline)")
    s.add_argument("--out-dir", default="data/reference")
    s.add_argument("--name")
    _add_spec(s)
    s.set_defaults(fn=cmd_reference)

    s = sub.add_parser("analyze", help="evaluate one exported S-parameter file against the specs")
    s.add_argument("file")
    s.add_argument("--reference", help="optional reference .s4p/.csv to compare against at f0 and overlay")
    s.add_argument("--label")
    s.add_argument("--freq-unit", choices=["Hz", "kHz", "MHz", "GHz", "THz"], help="CSV only, if not in header")
    s.add_argument("--phase-unit", choices=["deg", "rad"], default="deg")
    s.add_argument("--json")
    s.add_argument("--plot")
    _add_spec(s)
    s.set_defaults(fn=cmd_analyze)

    s = sub.add_parser("compare", help="comparison table of several designs (+ optional Monte-Carlo)")
    s.add_argument("--design", action="append", required=True, metavar="NAME=PATH")
    s.add_argument("--mc", action="append", metavar="NAME=PATH", help="per-trial CSV, directory or glob of trials")
    s.add_argument("--size", action="append", metavar="NAME=TEXT", help="size from the design owner")
    s.add_argument("--reference")
    s.add_argument("--freq-unit", choices=["Hz", "kHz", "MHz", "GHz", "THz"])
    s.add_argument("--out-dir", default="results")
    _add_spec(s)
    s.set_defaults(fn=cmd_compare)

    s = sub.add_parser("montecarlo", help="yield and statistics from exported Monte-Carlo trials")
    s.add_argument("source", help="per-trial CSV, directory, or glob of per-trial Touchstone/CSV sweeps")
    s.add_argument("--name")
    s.add_argument("--json")
    s.add_argument("--md")
    _add_spec(s)
    s.set_defaults(fn=cmd_montecarlo)

    s = sub.add_parser("tolerance", help="ANALYTICAL sensitivity and Monte-Carlo tolerance study")
    s.add_argument("--kind", choices=["lumped", "tline"], default="lumped")
    s.add_argument("--sens-pct", type=float, default=5.0)
    s.add_argument("--tol-l", type=float, default=5.0, help="lumped: inductor tolerance +/-%%")
    s.add_argument("--tol-c", type=float, default=5.0, help="lumped: capacitor tolerance +/-%%")
    s.add_argument("--tol-z", type=float, default=2.0, help="tline: arm impedance tolerance +/-%%")
    s.add_argument("--tol-len", type=float, default=2.0, help="tline: arm length tolerance +/-%%")
    s.add_argument("--n", type=int, default=1000)
    s.add_argument("--dist", choices=["uniform", "normal"], default="uniform")
    s.add_argument("--seed", type=int, default=1)
    s.add_argument("--q-l", type=float, default=None)
    s.add_argument("--q-c", type=float, default=None)
    s.add_argument("--att-db", type=float, default=0.0)
    s.add_argument("--json")
    s.add_argument("--trials-csv")
    _add_spec(s)
    s.set_defaults(fn=cmd_tolerance)

    s = sub.add_parser("plot", help="overlay plot of several datasets with fixed axes")
    s.add_argument("--data", action="append", required=True, metavar="LABEL=PATH")
    s.add_argument("--ref", metavar="LABEL=PATH")
    s.add_argument("--out", required=True)
    s.add_argument("--title")
    s.add_argument("--fmin-ghz", type=float, default=16.0)
    s.add_argument("--fmax-ghz", type=float, default=24.0)
    s.add_argument("--f0-ghz", type=float, default=20.0)
    s.add_argument("--freq-unit", choices=["Hz", "kHz", "MHz", "GHz", "THz"])
    s.set_defaults(fn=cmd_plot)

    s = sub.add_parser("inventory", help="check naming/content of every exported data file in a folder")
    s.add_argument("folder")
    s.add_argument("--f0-ghz", type=float, default=20.0)
    s.set_defaults(fn=cmd_inventory)

    s = sub.add_parser("make-examples", help="(re)generate the SYNTHETIC example files")
    s.add_argument("--out", default="examples")
    s.set_defaults(fn=cmd_make_examples)
    return p


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        rc = args.fn(args)
    except DataError as e:
        print(f"ERROR: {e}", file=sys.stderr)
        return 2
    except BrokenPipeError:                      # e.g. output piped into `head`
        sys.stdout = open(os.devnull, "w")
        return 0
    except OSError as e:
        print(f"ERROR: cannot read/write file: {e}", file=sys.stderr)
        return 2
    return rc or 0
