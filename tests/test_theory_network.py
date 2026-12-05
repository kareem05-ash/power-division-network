import math
import numpy as np
import pytest

from pdn import network as net, theory as th


def test_ideal_impedances():
    z = th.ideal_impedances(50)
    assert z["series"] == pytest.approx(35.3553, abs=1e-4)
    assert z["shunt"] == 50


def test_plan_preliminary_values():
    r = th.hybrid_lumped_table()["lp_pi"]
    assert r["series_arm_L (x2: arms 1-2, 3-4)"] == pytest.approx(281.3e-12, rel=2e-3)
    assert r["shunt_arm_L (x2: arms 2-3, 4-1)"] == pytest.approx(397.9e-12, rel=2e-3)
    assert r["node_C_to_ground (x4: ports 1..4)"] == pytest.approx(384.2e-15, rel=2e-3)
    v = th.lumped_pi_values(35.3553, 20e9)["lp_pi"]
    assert v["C_shunt_each_end"] == pytest.approx(225.1e-15, rel=2e-3)


def test_ideal_sparams_at_f0():
    s = net.hybrid_s([20e9], "tline")[0]
    assert abs(s[0, 0]) < 1e-12 and abs(s[3, 0]) < 1e-12 and abs(s[2, 1]) < 1e-12
    assert abs(s[1, 0]) == pytest.approx(1 / math.sqrt(2))
    assert abs(s[2, 0]) == pytest.approx(1 / math.sqrt(2))
    assert np.degrees(np.angle(s[1, 0])) == pytest.approx(-90, abs=1e-6)
    d = np.degrees(np.angle(s[1, 0] / s[2, 0]))
    assert d == pytest.approx(90, abs=1e-6)


def test_even_odd_matches_nodal_over_band(freq):
    s = net.hybrid_s(freq, "tline")
    eo = th.even_odd_sparams(freq)
    for key, (i, j) in {"S11": (0, 0), "S21": (1, 0), "S31": (2, 0), "S41": (3, 0)}.items():
        assert np.abs(s[:, i, j] - eo[key]).max() < 1e-10


@pytest.mark.parametrize("kind", sorted(net.ARM_KINDS))
def test_every_kind_is_ideal_at_f0(kind):
    s = net.hybrid_s([20e9], kind)[0]
    assert abs(s[0, 0]) < 1e-9 and abs(s[2, 1]) < 1e-9
    assert abs(s[1, 0]) == pytest.approx(1 / math.sqrt(2), abs=1e-9)


def test_high_pass_has_opposite_phase_sign():
    s = net.hybrid_s([20e9], "hp-pi")[0]
    d = np.degrees(np.angle(s[1, 0] / s[2, 0]))
    assert d == pytest.approx(-90, abs=1e-6)


@pytest.mark.parametrize("kind", ["tline", "lp-pi", "hp-t"])
def test_lossless_reciprocal_passive(kind, freq):
    s = net.hybrid_s(freq, kind)
    assert np.abs(s - s.transpose(0, 2, 1)).max() < 1e-10
    for k in range(0, 201, 20):
        assert np.abs(s[k].conj().T @ s[k] - np.eye(4)).max() < 1e-9


def test_lossy_is_passive(freq):
    s = net.hybrid_s(freq, "lp-pi", q_l=30, q_c=80)
    sv = np.linalg.svd(s, compute_uv=False)
    assert sv.max() <= 1 + 1e-9
    assert (np.abs(s[:, 1, 0]) ** 2 + np.abs(s[:, 2, 0]) ** 2).max() < 1


def test_element_level_equals_arm_level(freq):
    a = net.lumped_lp_s(freq, *net.nominal_lp_values())
    b = net.hybrid_s(freq, "lp-pi")
    assert np.abs(a - b).max() < 1e-10


def test_terminate_port_matched_is_deletion(freq):
    s = net.hybrid_s(freq, "tline")
    assert np.abs(net.terminate_port(s, 4) - s[:, :3, :3]).max() < 1e-14


def test_terminate_port_open_changes_response():
    s = net.hybrid_s([20e9], "tline")
    t = net.terminate_port(s, 4, gamma=1.0)       # open on isolated port
    assert abs(t[0, 1, 1]) > 0.1                   # S22 now sees the open via S24*S42


def test_unknown_kind():
    with pytest.raises(ValueError):
        net.hybrid_s([20e9], "nope")
