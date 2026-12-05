import pytest

from pdn import microstrip as ms


@pytest.mark.parametrize("er,wh", [(2.2, 3.1), (4.4, 1.92), (9.8, 0.97)])
def test_textbook_50_ohm_widths(er, wh):
    w = ms.synthesize_width(50, 1e-3, er)
    assert w / 1e-3 == pytest.approx(wh, rel=0.03)


@pytest.mark.parametrize("z", [30, 35.355, 50, 70])
def test_round_trip_exact(z):
    w = ms.synthesize_width(z, 0.254e-3, 3.55, t=17e-6)
    assert ms.z0_static(w, 0.254e-3, 3.55, t=17e-6) == pytest.approx(z, abs=1e-6)


@pytest.mark.parametrize("z", [35.355, 50])
def test_closed_form_cross_check(z):
    w = ms.synthesize_width(z, 0.5e-3, 4.0)
    assert ms.width_closed_form(z, 0.5e-3, 4.0) == pytest.approx(w, rel=0.03)


def test_wider_line_lower_impedance():
    assert ms.synthesize_width(35.355, 1e-3, 3.0) > ms.synthesize_width(50, 1e-3, 3.0)


def test_thickness_lowers_impedance():
    assert ms.z0_static(0.5e-3, 0.254e-3, 3.55, 17e-6) < ms.z0_static(0.5e-3, 0.254e-3, 3.55, 0)


def test_eps_eff_bounds_and_dispersion():
    w, h, er = 0.6e-3, 0.254e-3, 3.55
    e0 = ms.eps_eff_static(w, h, er)
    assert 1 < e0 < er
    assert ms.eps_eff_dispersive(1e6, w, h, er) == pytest.approx(e0, rel=1e-3)
    vals = [ms.eps_eff_dispersive(f, w, h, er) for f in (5e9, 20e9, 60e9)]
    assert vals[0] < vals[1] < vals[2] < er


def test_design_quarter_wave_and_optional_loss():
    d = ms.design(3.55, 0.254e-3)
    s = d["lines"]["series_arm"]
    assert s["z_check_ohm"] == pytest.approx(35.3553, abs=1e-3)
    assert s["quarter_wave_static_m"] == pytest.approx(ms.C0 / (4 * 20e9 * s["eps_eff_static"] ** 0.5))
    assert s["alpha_c_dB_per_m"] is None and "loss_dB_per_quarter_wave" not in s   # nothing invented
    d2 = ms.design(3.55, 0.254e-3, tand=0.002, sigma=5.8e7)
    assert d2["lines"]["shunt_arm"]["loss_dB_per_quarter_wave"] > 0


def test_unreachable_impedance():
    with pytest.raises(ValueError):
        ms.synthesize_width(0.5, 1e-3, 3.0)
