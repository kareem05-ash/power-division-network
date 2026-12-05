import numpy as np
import pytest

from pdn import network as net, sdata as sd


@pytest.fixture
def smat(freq):
    return net.hybrid_s(freq, "lp-pi", q_l=40, q_c=100)


@pytest.mark.parametrize("fmt", ["RI", "MA"])
def test_touchstone_round_trip(tmp_path, freq, smat, fmt):
    p = tmp_path / "a.s4p"
    sd.write_touchstone(p, freq, smat, ["c"], fmt=fmt)
    r = sd.read_touchstone(p)
    assert np.allclose(r.freq, freq)
    assert np.abs(r.to_matrix() - smat).max() < 1e-7


def test_two_port_order(tmp_path, freq, smat):
    p = tmp_path / "a.s2p"
    sd.write_touchstone(p, freq, smat[:, :2, :2])
    assert np.abs(sd.read_touchstone(p).to_matrix() - smat[:, :2, :2]).max() < 1e-7


def test_touchstone_units_and_db_format(tmp_path):
    p = tmp_path / "t.s2p"
    p.write_text("! x\n# MHz S DB R 50\n20000 -20 0  -3 -90  -3 -90  -20 0\n20010 -20 0  -3 -90  -3 -90  -20 0\n")
    r = sd.read_touchstone(p)
    assert r.freq[0] == 20e9
    assert abs(r.s[(2, 1)][0]) == pytest.approx(10 ** (-3 / 20))
    assert np.degrees(np.angle(r.s[(2, 1)][0])) == pytest.approx(-90)


def test_touchstone_errors(tmp_path):
    p = tmp_path / "bad.s4p"
    p.write_text("20 1 2 3\n")
    with pytest.raises(sd.DataError, match="option line"):
        sd.read_touchstone(p)
    p.write_text("# GHz S RI R 50\n20 1 2 3\n")
    with pytest.raises(sd.DataError, match="multiple"):
        sd.read_touchstone(p)
    with pytest.raises(sd.DataError):
        sd.read_touchstone(tmp_path / "x.txt")


@pytest.mark.parametrize("style", ["simple", "ads"])
def test_csv_round_trip(tmp_path, freq, smat, style):
    p = tmp_path / "a.csv"
    sd.write_csv(p, freq, smat, style=style)
    r = sd.read_csv(p)
    assert np.abs(r.to_matrix() - smat).max() < 1e-5


def test_csv_freq_unit_handling(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("freq_MHz,S11_dB,S11_deg\n19990,-30,10\n20000,-31,11\n")
    assert sd.read_csv(p).freq[0] == pytest.approx(19.99e9)
    p.write_text("freq,S11_dB,S11_deg\n19.99,-30,10\n20.0,-31,11\n")
    with pytest.raises(sd.DataError, match="unit"):
        sd.read_csv(p)
    assert sd.read_csv(p, freq_unit="GHz").freq[1] == pytest.approx(20e9)
    p.write_text("freq,S11_dB,S11_deg\n19.99e9,-30,10\n20.0e9,-31,11\n")
    r = sd.read_csv(p)
    assert r.notes and r.freq[1] == pytest.approx(20e9)


def test_csv_semicolon_and_mag_only_and_ri(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("freq_GHz;mag(S(2,1));real(S(1,1));imag(S(1,1))\n19;0.7;0.1;0.2\n20;0.71;0.0;0.1\n")
    r = sd.read_csv(p)
    assert r.s[(1, 1)][0] == pytest.approx(0.1 + 0.2j)
    assert not r.has_phase(2, 1) and r.has_phase(1, 1)


def test_csv_errors(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("freq_GHz,foo\n1,2\n2,3\n")
    with pytest.raises(sd.DataError, match="no S-parameter"):
        sd.read_csv(p)
    p.write_text("freq_GHz,S11_dB,S11_deg\n20,1,2\n19,1,2\n")
    with pytest.raises(sd.DataError, match="increasing"):
        sd.read_csv(p)


def test_at_exact_and_interpolated(ideal_sweep):
    a = ideal_sweep.at(20e9)
    assert not a.notes
    b = ideal_sweep.at(20.025e9)
    assert any("interpolated" in n for n in b.notes)
    with pytest.raises(sd.DataError, match="does not include"):
        ideal_sweep.at(30e9)


def test_csv_unquoted_ads_header_with_commas(tmp_path):
    p = tmp_path / "a.csv"
    p.write_text("freq, dB(S(1,1)), phase(S(1,1))\n19e9,-30,10\n20e9,-31,11\n")
    r = sd.read_csv(p)
    assert r.s[(1, 1)].size == 2 and r.freq[1] == pytest.approx(20e9)
