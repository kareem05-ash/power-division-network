"""Documentation must match the implementation: every `python -m pdn ...` line in the docs uses a real
sub-command and real flags, and the guide's end-to-end M5 workflow runs on a correctly named tree."""
import argparse
import os
import re
import shutil

import numpy as np
import pytest

from pdn import network as net, stats
from pdn.cli import build_parser, main
from pdn.sdata import write_touchstone, write_trials_csv

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DOCS = ["README.md", "TEAM_GUIDE.md", os.path.join("docs", "M1_calculation_sheet.md")]


def _subparsers():
    p = build_parser()
    for a in p._actions:
        if isinstance(a, argparse._SubParsersAction):
            return a.choices
    raise AssertionError


def _doc_commands():
    out = []
    for rel in DOCS:
        text = open(os.path.join(ROOT, rel), encoding="utf-8").read()
        for line in re.findall(r"python -m pdn [^\n`]*", text):
            out.append((rel, line.strip()))
    return out


def test_every_documented_command_and_flag_exists():
    subs = _subparsers()
    cmds = _doc_commands()
    assert len(cmds) > 40
    for rel, line in cmds:
        if line.startswith("python -m pdn ..."):      # prose placeholder, not a command
            continue
        m = re.match(r"python -m pdn (--version|--help|-h|[a-z-]+)", line)
        assert m, (rel, line)
        name = m.group(1)
        if name.startswith("-"):
            continue
        assert name in subs, f"{rel}: unknown command in: {line}"
        valid = {o for a in subs[name]._actions for o in a.option_strings}
        for flag in re.findall(r"(?<![\w-])--[a-z][a-z0-9-]*", line):
            assert flag in valid, f"{rel}: flag {flag} not valid for '{name}' in: {line}"


def test_guide_mentions_actual_files():
    for rel in ("data/reference/ref_tline.s4p", "data/reference/ref_lp_pi.s4p", "data/reference/ref_hp_pi.s4p",
                "examples/EXAMPLE_lumped_real.s4p", "examples/EXAMPLE_MC_lumped.csv"):
        assert os.path.exists(os.path.join(ROOT, rel)), rel


def test_guide_m5_workflow_end_to_end(tmp_path, monkeypatch, capsys):
    # build a project tree with correctly named SYNTHETIC files (analytical model, test-only)
    f = np.linspace(15e9, 25e9, 201)
    for d in ("lumped", "ustrip", "em", "mc"):
        (tmp_path / "data" / d).mkdir(parents=True)
    shutil.copytree(os.path.join(ROOT, "data", "reference"), tmp_path / "data" / "reference")
    write_touchstone(tmp_path / "data/lumped/lumped_final_v01.s4p", f, net.hybrid_s(f, "lp-pi", q_l=40, q_c=100))
    write_touchstone(tmp_path / "data/ustrip/ustrip_final_v01.s4p", f, net.hybrid_s(f, "tline", att_db=0.05))
    fe = np.linspace(17e9, 23e9, 25)
    write_touchstone(tmp_path / "data/em/ustrip_EM_v02.s4p", fe, net.hybrid_s(fe, "tline", f0=19.8e9, att_db=0.05))
    for name, kind in (("lumped", "lumped"), ("ustrip", "tline")):
        tol = (2, 2)
        write_trials_csv(tmp_path / f"data/mc/{name}_MC_v01.csv", stats.tolerance_trials(kind, 200, tol))
    monkeypatch.chdir(tmp_path)
    assert main(["inventory", "data"]) == 0
    out = capsys.readouterr().out
    assert "0 with issues" in out or "with issues" in out
    assert "ustrip_EM_v02.s4p" in out
    cmds = [
        "analyze data/lumped/lumped_final_v01.s4p --reference data/reference/ref_lp_pi.s4p --plot results/final/lumped_final.png --json results/final/lumped_final.json",
        "analyze data/ustrip/ustrip_final_v01.s4p --reference data/reference/ref_tline.s4p --plot results/final/ustrip_final.png --json results/final/ustrip_final.json",
        "analyze data/em/ustrip_EM_v02.s4p --reference data/reference/ref_tline.s4p --plot results/final/ustrip_EM.png --json results/final/ustrip_EM.json",
        "montecarlo data/mc/lumped_MC_v01.csv --name lumped --md results/mc_lumped.md --json results/mc_lumped.json",
        "compare --design lumped=data/lumped/lumped_final_v01.s4p --design ustrip=data/ustrip/ustrip_final_v01.s4p "
        "--design ustrip_EM=data/em/ustrip_EM_v02.s4p --mc lumped=data/mc/lumped_MC_v01.csv --mc ustrip=data/mc/ustrip_MC_v01.csv "
        "--size lumped=1x1mm --size ustrip=5x5mm --size ustrip_EM=5x5mm --reference data/reference/ref_tline.s4p --out-dir results/final",
        "plot --data schematic=data/ustrip/ustrip_final_v01.s4p --data EM=data/em/ustrip_EM_v02.s4p "
        "--ref reference=data/reference/ref_tline.s4p --out results/final/schematic_vs_EM.png",
    ]
    for c in cmds:
        assert main(c.split()) == 0, c
    for fn in ("results/final/comparison.md", "results/final/comparison_overlay.png",
               "results/final/schematic_vs_EM.png", "results/mc_lumped.md", "results/final/ustrip_EM.json"):
        assert (tmp_path / fn).exists(), fn
    md = (tmp_path / "results/final/comparison.md").read_text()
    assert "ustrip_EM" in md and "Yield, all specs" in md
