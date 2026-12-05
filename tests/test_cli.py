import json
import pytest

from pdn.cli import main

EX = "examples"


def run(args, capsys):
    rc = main(args)
    out = capsys.readouterr()
    return rc, out.out, out.err


def test_values(capsys, tmp_path):
    rc, out, _ = run(["values", "--json", str(tmp_path / "v.json")], capsys)
    assert rc == 0 and "281.3 pH" in out and "384.2 fF" in out
    assert json.load(open(tmp_path / "v.json"))["impedances_ohm"]["shunt"] == 50


def test_microstrip_requires_substrate(capsys):
    with pytest.raises(SystemExit):
        main(["microstrip"])
    rc, out, _ = run(["microstrip", "--er", "3.55", "--h-mm", "0.254"], capsys)
    assert rc == 0 and "tand not supplied" in out


def test_reference_writes_files(capsys, tmp_path):
    rc, out, _ = run(["reference", "--kind", "lp-pi", "--out-dir", str(tmp_path)], capsys)
    assert rc == 0 and (tmp_path / "ref_lp_pi.s4p").exists() and (tmp_path / "ref_lp_pi.png").exists()


def test_analyze_example(capsys, tmp_path):
    rc, out, _ = run(["analyze", f"{EX}/EXAMPLE_lumped_real.s4p", "--reference", "data/reference/ref_lp_pi.s4p",
                      "--plot", str(tmp_path / "p.png"), "--json", str(tmp_path / "r.json")], capsys)
    assert rc == 0 and "Overall at f0: **PASS**" in out and (tmp_path / "p.png").exists()
    assert json.load(open(tmp_path / "r.json"))["overall"] == "PASS"


def test_analyze_missing_phase_reports_incomplete(capsys):
    rc, out, _ = run(["analyze", f"{EX}/EXAMPLE_magnitude_only_MHz.csv"], capsys)
    assert "INCOMPLETE" in out and "MISSING DATA" in out


def test_analyze_missing_file_is_clean_error(capsys):
    rc, out, err = run(["analyze", "nope.s4p"], capsys)
    assert rc == 2 and "ERROR" in err


def test_montecarlo_and_compare(capsys, tmp_path):
    rc, out, _ = run(["montecarlo", f"{EX}/EXAMPLE_MC_lumped.csv"], capsys)
    assert rc == 0 and "100 trials" in out
    rc, out, _ = run(["compare", "--design", f"lumped={EX}/EXAMPLE_lumped_real.s4p",
                      "--design", f"ustrip={EX}/EXAMPLE_ustrip_real.csv",
                      "--mc", f"lumped={EX}/EXAMPLE_MC_lumped.csv", "--out-dir", str(tmp_path)], capsys)
    assert rc == 0 and "not provided" in out and (tmp_path / "comparison.md").exists()


def test_tolerance(capsys):
    rc, out, _ = run(["tolerance", "--kind", "tline", "--n", "50"], capsys)
    assert rc == 0 and "NOT an ADS" in out


def test_inventory(capsys):
    rc, out, _ = run(["inventory", EX], capsys)
    assert rc == 0 and "Monte-Carlo trials" in out and "no phase" in out
