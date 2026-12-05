"""Side-by-side comparison table of several designs (same metrics for every design)."""
from __future__ import annotations

from .metrics import evaluate, fmt_bw, Spec
from .sdata import load_sweep
from .stats import summarize_trials, load_trials


def build(designs: dict, spec: Spec = Spec(), mc: dict | None = None, sizes: dict | None = None,
          freq_unit=None) -> dict:
    """designs: label -> path.  mc: label -> per-trial source.  sizes: label -> free text (from the owners)."""
    out = {"labels": list(designs), "results": {}, "mc": {}, "sizes": sizes or {}}
    for lab, path in designs.items():
        out["results"][lab] = evaluate(load_sweep(path, freq_unit=freq_unit), spec)
    for lab, src in (mc or {}).items():
        trials, _ = load_trials(src, f0=spec.f0)
        out["mc"][lab] = summarize_trials(trials, spec)
    return out


def _v(r, k, f="{:.2f}"):
    return f.format(r["values"][k]) if k in r["values"] else "n/a"


def to_markdown(cmp: dict) -> str:
    labs = cmp["labels"]
    res = cmp["results"]
    head = "| Metric (at f0) | " + " | ".join(labs) + " |"
    sep = "|---|" + "---|" * len(labs)
    rows = []
    def add(name, fn):
        rows.append(f"| {name} | " + " | ".join(fn(res[l], l) for l in labs) + " |")
    add("S11 (dB)", lambda r, l: _v(r, "s11_db"))
    add("S22 (dB)", lambda r, l: _v(r, "s22_db"))
    add("S33 (dB)", lambda r, l: _v(r, "s33_db"))
    add("S32 isolation (dB)", lambda r, l: _v(r, "s32_db"))
    add("S21 (dB)", lambda r, l: _v(r, "s21_db"))
    add("S31 (dB)", lambda r, l: _v(r, "s31_db"))
    add("Amplitude imbalance (dB)", lambda r, l: _v(r, "imbalance_db", "{:.3f}"))
    add("Phase S21-S31 (deg)", lambda r, l: _v(r, "phase_diff_deg"))
    add("Excess loss (dB)", lambda r, l: _v(r, "excess_loss_db"))
    for key, lab in (("match", "Match bandwidth"), ("isolation", "Isolation bandwidth"), ("all", "All-spec bandwidth")):
        add(lab, lambda r, l, key=key: fmt_bw(r["bandwidth"][key]).split(", ")[0])
    for key, lab in (("match", "Match spec"), ("isolation", "Isolation spec"),
                     ("imbalance", "Imbalance spec"), ("phase", "Phase spec")):
        add(lab, lambda r, l, key=key: {True: "PASS", False: "FAIL", None: "n/a"}[r["checks"][key]["pass"]])
    add("Overall at f0", lambda r, l: r["overall"])
    if cmp["mc"]:
        add("Yield, all specs (Monte-Carlo)", lambda r, l: (
            f"{100 * cmp['mc'][l]['yield']['all']['frac']:.1f} % (n={cmp['mc'][l]['n_trials']})"
            if l in cmp["mc"] and cmp["mc"][l]["yield"]["all"]["frac"] is not None else "not provided"))
    add("Size", lambda r, l: cmp["sizes"].get(l, "not provided"))
    txt = "\n".join([head, sep] + rows) + "\n"
    notes = []
    for l in labs:
        for n in res[l]["notes"] + res[l]["warnings"]:
            notes.append(f"- {l}: {n}")
        if res[l]["missing"]:
            notes.append(f"- {l}: MISSING DATA for {', '.join(res[l]['missing'])}")
    if notes:
        txt += "\nNotes:\n" + "\n".join(notes) + "\n"
    return txt
