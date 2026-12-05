"""Nodal (admittance-matrix) S-parameter model of the branch-line hybrid.

Ports = nodes 1..4 of a 4-cycle:  1 -(Z0/sqrt2)- 2 -(Z0)- 3 -(Z0/sqrt2)- 4 -(Z0)- 1.
Each arm is a 2-port described by its ABCD matrix, converted to Y and stamped into the 4x4 nodal
matrix; then S = (I + z0 Y)^-1 (I - z0 Y).  Pure numpy, vectorised over frequency.

Loss/Q assumptions (documented in docs/M1_calculation_sheet.md):
  * inductor  : Z = jwL + wL/Q   (series loss, constant Q vs frequency)
  * capacitor : Y = jwC + wC/Q   (parallel loss, constant Q vs frequency)
  * line      : lumped attenuation per arm given in dB at f0, constant vs frequency; non-dispersive TEM.
Component values are fixed at their f0 design values and evaluated at every swept frequency.
"""
from __future__ import annotations

import math

import numpy as np

from .theory import F0_DEFAULT, Z0_DEFAULT, ideal_impedances

NP_PER_DB = 1.0 / 8.685889638065035
# (node_i, node_j, arm type); node k-1 = port k
ARMS = [((0, 1), "series"), ((2, 3), "series"), ((1, 2), "shunt"), ((3, 0), "shunt")]


# ----------------------------------------------------------------------------- 2-port helpers
def _m(shape):
    return np.zeros(shape + (2, 2), complex)


def abcd_series(z):
    z = np.asarray(z, complex)
    m = _m(z.shape)
    m[..., 0, 0] = 1
    m[..., 1, 1] = 1
    m[..., 0, 1] = z
    return m


def abcd_shunt(y):
    y = np.asarray(y, complex)
    m = _m(y.shape)
    m[..., 0, 0] = 1
    m[..., 1, 1] = 1
    m[..., 1, 0] = y
    return m


def abcd_line(z, theta_rad, att_np=0.0):
    gl = np.asarray(att_np + 1j * np.asarray(theta_rad), complex)
    c, s = np.cosh(gl), np.sinh(gl)
    m = _m(gl.shape)
    m[..., 0, 0] = c
    m[..., 1, 1] = c
    m[..., 0, 1] = z * s
    m[..., 1, 0] = s / z
    return m


def cascade(*ms):
    out = ms[0]
    for m in ms[1:]:
        out = out @ m
    return out


def abcd_to_y(m):
    a, b, c, d = m[..., 0, 0], m[..., 0, 1], m[..., 1, 0], m[..., 1, 1]
    y = np.empty(m.shape, complex)
    y[..., 0, 0] = d / b
    y[..., 0, 1] = (b * c - a * d) / b
    y[..., 1, 0] = -1.0 / b
    y[..., 1, 1] = a / b
    return y


def z_ind(f, L, q=None):
    w = 2 * np.pi * np.asarray(f, float)
    return 1j * w * L + (w * L / q if q else 0.0)


def y_cap(f, C, q=None):
    w = 2 * np.pi * np.asarray(f, float)
    return 1j * w * C + (w * C / q if q else 0.0)


# ----------------------------------------------------------------------------- arm builders (ABCD)
def arm_tline(z, f, f0, theta0_deg=90.0, att_db=0.0):
    f = np.asarray(f, float)
    return abcd_line(z, math.radians(theta0_deg) * f / f0, att_db * NP_PER_DB)


def arm_lp_pi(z, f, f0, q_l=None, q_c=None):
    w0 = 2 * math.pi * f0
    zs, yp = z_ind(f, z / w0, q_l), y_cap(f, 1 / (w0 * z), q_c)
    return cascade(abcd_shunt(yp), abcd_series(zs), abcd_shunt(yp))


def arm_hp_pi(z, f, f0, q_l=None, q_c=None):
    w0 = 2 * math.pi * f0
    zs, yp = 1 / y_cap(f, 1 / (w0 * z), q_c), 1 / z_ind(f, z / w0, q_l)
    return cascade(abcd_shunt(yp), abcd_series(zs), abcd_shunt(yp))


def arm_lp_t(z, f, f0, q_l=None, q_c=None):
    w0 = 2 * math.pi * f0
    zs, yp = z_ind(f, z / w0, q_l), y_cap(f, 1 / (w0 * z), q_c)
    return cascade(abcd_series(zs), abcd_shunt(yp), abcd_series(zs))


def arm_hp_t(z, f, f0, q_l=None, q_c=None):
    w0 = 2 * math.pi * f0
    zs, yp = 1 / y_cap(f, 1 / (w0 * z), q_c), 1 / z_ind(f, z / w0, q_l)
    return cascade(abcd_series(zs), abcd_shunt(yp), abcd_series(zs))


ARM_KINDS = {"tline": arm_tline, "lp-pi": arm_lp_pi, "hp-pi": arm_hp_pi, "lp-t": arm_lp_t, "hp-t": arm_hp_t}


# ----------------------------------------------------------------------------- assembly
def y_to_s(y, z0=Z0_DEFAULT):
    n = y.shape[-1]
    eye = np.eye(n)
    return np.linalg.solve(eye + z0 * y, eye - z0 * y)


def ring_y(arm_mats):
    """Stamp the four arm ABCD matrices (ordered as ARMS) into a (nf,4,4) nodal Y matrix."""
    nf = arm_mats[0].shape[0]
    y = np.zeros((nf, 4, 4), complex)
    for ((i, j), _), m in zip(ARMS, arm_mats):
        y2 = abcd_to_y(m)
        y[:, i, i] += y2[:, 0, 0]
        y[:, i, j] += y2[:, 0, 1]
        y[:, j, i] += y2[:, 1, 0]
        y[:, j, j] += y2[:, 1, 1]
    return y


def hybrid_s(freq, kind="tline", f0=F0_DEFAULT, z0=Z0_DEFAULT, q_l=None, q_c=None, att_db=0.0):
    """S-matrix (nf,4,4) of the hybrid built from arm type `kind` (see ARM_KINDS).

    q_l, q_c apply to lumped kinds; att_db (dB per quarter-wave arm at f0) applies to 'tline'.
    """
    if kind not in ARM_KINDS:
        raise ValueError(f"unknown kind {kind!r}; choose from {sorted(ARM_KINDS)}")
    f = np.atleast_1d(np.asarray(freq, float))
    z = ideal_impedances(z0)
    mats = []
    for _, typ in ARMS:
        if kind == "tline":
            mats.append(arm_tline(z[typ], f, f0, att_db=att_db))
        else:
            mats.append(ARM_KINDS[kind](z[typ], f, f0, q_l=q_l, q_c=q_c))
    return y_to_s(ring_y(mats), z0)


def tline_ring_s(freq, f0, z, theta0_deg, att_db=0.0, z0=Z0_DEFAULT):
    """Transmission-line ring with per-arm impedance z=(z12,z34,z23,z41) and length theta0_deg (deg at f0)."""
    f = np.atleast_1d(np.asarray(freq, float))
    mats = [arm_tline(z[k], f, f0, theta0_deg[k], att_db) for k in range(4)]
    return y_to_s(ring_y(mats), z0)


def lumped_lp_s(freq, Ls, Lp, Cn, q_l=None, q_c=None, z0=Z0_DEFAULT):
    """Element-level low-pass-pi hybrid with independent component values.

    Ls=(L12, L34) series-arm inductors, Lp=(L23, L41) shunt-arm inductors,
    Cn=(C1, C2, C3, C4) capacitors from ports/nodes 1..4 to ground (already combined per node).
    """
    f = np.atleast_1d(np.asarray(freq, float))
    y = np.zeros((f.size, 4, 4), complex)
    for (i, j), L in (((0, 1), Ls[0]), ((2, 3), Ls[1]), ((1, 2), Lp[0]), ((3, 0), Lp[1])):
        yl = 1.0 / z_ind(f, L, q_l)
        y[:, i, i] += yl
        y[:, j, j] += yl
        y[:, i, j] -= yl
        y[:, j, i] -= yl
    for k in range(4):
        y[:, k, k] += y_cap(f, Cn[k], q_c)
    return y_to_s(y, z0)


def terminate_port(s, port, gamma=0.0):
    """Terminate 1-based `port` of an (nf,n,n) S array with reflection coefficient gamma
    (0 = ideal matched load) and return the (nf,n-1,n-1) S array of the remaining ports."""
    p = port - 1
    keep = [k for k in range(s.shape[-1]) if k != p]
    g = np.asarray(gamma, complex)
    out = s[:, keep][:, :, keep].astype(complex)
    col = s[:, keep, p]
    row = s[:, p, keep]
    out = out + (g / (1 - s[:, p, p] * g))[:, None, None] * col[:, :, None] * row[:, None, :]
    return out


def nominal_lp_values(z0=Z0_DEFAULT, f0=F0_DEFAULT):
    """Nominal element values for lumped_lp_s (series L, shunt-arm L, node C)."""
    w0 = 2 * math.pi * f0
    z = ideal_impedances(z0)
    ls, lp = z["series"] / w0, z["shunt"] / w0
    cn = 1 / (w0 * z["series"]) + 1 / (w0 * z["shunt"])
    return (ls, ls), (lp, lp), (cn,) * 4
