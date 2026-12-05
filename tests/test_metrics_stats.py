import numpy as np
import pytest

from pdn import metrics as mt, network as net, stats
from pdn.sdata import Sweep


def test_ideal_passes_everything(ideal_sweep):
    r = mt.evaluate(ideal_sweep)
    assert r["overall"] == "PASS"
    assert r["values"]["s21_db"] == pytest.approx(-3.0103, abs=1e-3)
    assert r["values"]["imbalance_db"] < 1e-6
    assert r["values"]["phase_diff_deg"] == pytest.approx(90, abs=1e-6)
    assert r["values"]["s11_db"] == pytest.approx(-100)      # dB floor of numerical zero
    assert r["values"]["excess_loss_db"] == pytest.approx(0, abs=1e-9)


def test_ideal_bandwidth_matches_closed_form(ideal_sweep):
    r = mt.evaluate(ideal_sweep)
    b = r["bandwidth"]["match"]
    # analytic -20 dB band edges of the ideal hybrid located with a fine closed-form search
    from pdn import theory as th
    f = np.linspace(17e9, 23e9, 600001)
    s11 = np.abs(th.even_odd_sparams(f)["S11"])
    ok = f[20 * np.log10(np.maximum(s11, 1e-12)) < -20]
    assert b["f_lo"] == pytest.approx(ok.min(), abs=5e6)
    assert b["f_hi"] == pytest.approx(ok.max(), abs=5e6)
    assert not b["limited_low"] and not b["limited_high"]


def test_high_pass_phase_sign_still_passes():
    f = np.linspace(15e9, 25e9, 201)
    r = mt.evaluate(Sweep.from_matrix(f, net.hybrid_s(f, "hp-pi")))
    assert r["values"]["phase_diff_deg"] == pytest.approx(-90, abs=1e-6)
    assert r["checks"]["phase"]["pass"] is True


def test_detuned_design_fails_and_zero_bandwidth():
    f = np.linspace(15e9, 25e9, 201)
    s = net.hybrid_s(f, "tline", f0=22e9)         # centred at 22 GHz, evaluated at 20 GHz
    r = mt.evaluate(Sweep.from_matrix(f, s))
    assert r["overall"] == "FAIL"
    assert r["checks"]["match"]["pass"] is False
    assert r["bandwidth"]["match"]["status"] == "fails_at_f0"
    assert "0 (spec not met" in mt.fmt_bw(r["bandwidth"]["match"])


def test_missing_data_is_incomplete_not_pass(ideal_sweep):
    sw = Sweep(ideal_sweep.freq, {k: v for k, v in ideal_sweep.s.items() if k != (3, 3)})
    r = mt.evaluate(sw)
    assert r["overall"] == "INCOMPLETE" and "match" in r["missing"]
    sw = Sweep(ideal_sweep.freq, dict(ideal_sweep.s), mag_only={(2, 1)})
    assert mt.evaluate(sw)["checks"]["phase"]["pass"] is None


def test_band_around_linear_interpolation():
    f = np.array([0.0, 1.0, 2.0, 3.0, 4.0])
    m = np.array([-1.0, 1.0, 3.0, 1.0, -3.0])
    b = mt.band_around(f, m, 2.0)
    assert b["f_lo"] == pytest.approx(0.5) and b["f_hi"] == pytest.approx(3.25)
    assert mt.band_around(f, np.array([1.0] * 5), 2.0)["limited_low"]
    assert mt.band_around(f[:1], m[:1], 2.0)["status"] == "unavailable"


def test_port_order_warning_on_swapped_ports(freq):
    s = net.hybrid_s(freq, "tline")
    perm = [0, 3, 2, 1]                           # swap ports 2 and 4
    sw = Sweep.from_matrix(freq, s[:, perm][:, :, perm])
    assert mt.evaluate(sw)["warnings"]


def test_interpolated_value_note(ideal_sweep):
    r = mt.evaluate(ideal_sweep, mt.Spec(f0=20.025e9))
    assert any("interpolated" in n for n in r["notes"])


def test_coarse_grid_note():
    f = np.linspace(15e9, 25e9, 11)
    r = mt.evaluate(Sweep.from_matrix(f, net.hybrid_s(f, "tline")))
    assert any("coarse" in n for n in r["notes"])


def test_markdown_contains_overall(ideal_sweep):
    assert "Overall at f0: **PASS**" in mt.to_markdown(mt.evaluate(ideal_sweep))


# ------------------------------------------------------------------ statistics
def test_wilson_interval():
    lo, hi = stats.wilson(100, 100)
    assert hi == pytest.approx(1.0) and lo == pytest.approx(0.963, abs=1e-3)
    assert stats.wilson(0, 0)[0] != stats.wilson(0, 0)[0]   # nan


def test_zero_tolerance_gives_full_yield():
    tr = stats.tolerance_trials("tline", 20, (0.0, 0.0))
    s = stats.summarize_trials(tr)
    assert s["yield"]["all"]["frac"] == 1.0 and s["n_trials"] == 20
    assert any("only 20 trials" in w for w in s["warnings"])


def test_large_tolerance_reduces_yield_and_is_reproducible():
    a = stats.summarize_trials(stats.tolerance_trials("lumped", 300, (10, 10), seed=3))
    b = stats.summarize_trials(stats.tolerance_trials("lumped", 300, (10, 10), seed=3))
    assert a["yield"]["all"]["frac"] == b["yield"]["all"]["frac"] < 0.5


def test_sensitivity_frequency_shift_equivalence():
    rows = stats.sensitivity("tline", 0.05)
    lengths = [r for r in rows if r["group"] == "all arm lengths"]
    assert lengths[0]["worst_match_db"] == pytest.approx(lengths[1]["worst_match_db"], abs=0.5)


def test_load_trials_from_directory_and_csv(tmp_path, freq):
    from pdn.sdata import write_touchstone, write_trials_csv
    tr = stats.tolerance_trials("lumped", 5, (2, 2))
    for k in range(3):
        write_touchstone(tmp_path / f"lumped_MC_v01_run{k+1:03d}.s4p", freq,
                         net.hybrid_s(freq, "lp-pi"))
    got, _ = stats.load_trials(str(tmp_path))
    assert len(got) == 3 and stats.summarize_trials(got)["yield"]["all"]["frac"] == 1.0
    write_trials_csv(tmp_path / "t.csv", tr)
    got, _ = stats.load_trials(str(tmp_path / "t.csv"))
    assert len(got) == 5


def test_incomplete_trials_excluded():
    tr = stats.tolerance_trials("tline", 4, (0, 0))
    del tr[0].s[(3, 3)]
    s = stats.summarize_trials(tr)
    assert s["incomplete_trials"] == 1 and s["yield"]["all"]["evaluated"] == 3
