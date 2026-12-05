"""Microstrip design equations (quasi-static Hammerstad-Jensen, optional Kobayashi dispersion).

All inputs are the REAL substrate parameters supplied by the user - nothing is assumed:
  er (relative permittivity), h (substrate height, m), t (strip thickness, m, default 0 = ignored),
  tand (loss tangent, optional), sigma (conductor conductivity S/m, optional).
Loss terms are only computed when tand / sigma are supplied.

These are closed-form engineering approximations (typically within ~1-2 % of full-wave / LineCalc for
0.1 < W/h < 10).  ADS LineCalc and the MSUB/MLIN models are authoritative for the final design.
Junction (MTEE), bend and open-end effects are NOT modelled here.
"""
from __future__ import annotations

import math

C0 = 299_792_458.0
MU0 = 4e-7 * math.pi
ETA0 = 376.730313668


def effective_width(w, h, er, t=0.0):
    """Hammerstad-Jensen strip-thickness correction: equivalent zero-thickness width (m)."""
    if t <= 0:
        return w
    u = w / h
    # Delta_u1 = (t/(pi h)) ln(1 + 4e / ((t/h) coth^2 sqrt(6.517 u)))   [normalised to h]
    coth = 1 / math.tanh(math.sqrt(6.517 * u))
    du1 = (t / (math.pi * h)) * math.log(1 + 4 * math.e / ((t / h) * coth ** 2))
    dur = 0.5 * (1 + 1 / math.cosh(math.sqrt(er - 1))) * du1
    return w + dur * h


def eps_eff_static(w, h, er, t=0.0):
    """Static effective permittivity (Hammerstad-Jensen)."""
    u = effective_width(w, h, er, t) / h
    e = (er + 1) / 2 + (er - 1) / 2 * (1 + 12 / u) ** -0.5
    if u < 1:
        e += (er - 1) / 2 * 0.04 * (1 - u) ** 2
    return e


def z0_static(w, h, er, t=0.0):
    """Static characteristic impedance in ohm (Hammerstad-Jensen)."""
    u = effective_width(w, h, er, t) / h
    e = eps_eff_static(w, h, er, t)
    if u <= 1:
        return 60 / math.sqrt(e) * math.log(8 / u + u / 4)
    return ETA0 / (math.sqrt(e) * (u + 1.393 + 0.667 * math.log(u + 1.444)))


def synthesize_width(z_target, h, er, t=0.0, lo=0.005, hi=60.0):
    """Strip width W (m) giving z_target ohm, by bisection on z0_static (consistent with analysis)."""
    f = lambda u: z0_static(u * h, h, er, t) - z_target
    a, b = lo, hi
    if f(a) < 0 or f(b) > 0:
        raise ValueError(f"cannot reach {z_target} ohm within W/h = {lo}..{hi} for er={er}")
    for _ in range(200):
        mid = 0.5 * (a + b)
        if f(mid) > 0:
            a = mid
        else:
            b = mid
    return 0.5 * (a + b) * h


def width_closed_form(z_target, h, er):
    """Pozar eq. 3.197 closed-form W (m), thickness ignored; used only as an independent cross-check."""
    a = z_target / 60 * math.sqrt((er + 1) / 2) + (er - 1) / (er + 1) * (0.23 + 0.11 / er)
    b = ETA0 * math.pi / (2 * z_target * math.sqrt(er))
    u = 8 * math.exp(a) / (math.exp(2 * a) - 2)
    if u >= 2:
        u = 2 / math.pi * (b - 1 - math.log(2 * b - 1) + (er - 1) / (2 * er) * (math.log(b - 1) + 0.39 - 0.61 / er))
    return u * h


def eps_eff_dispersive(f, w, h, er, t=0.0):
    """Frequency-dependent effective permittivity (Kobayashi 1988 form). APPROXIMATE."""
    e0 = eps_eff_static(w, h, er, t)
    u = w / h
    ftm = C0 * math.atan(er * math.sqrt((e0 - 1) / (er - e0))) / (2 * math.pi * h * math.sqrt(er - e0))
    f50 = ftm / (0.75 + (0.75 - 0.332 * er ** -1.73) * u)
    m0 = 1 + 1 / (1 + math.sqrt(u)) + 0.32 * (1 / (1 + math.sqrt(u))) ** 3
    mc = 1 + 1.4 / (1 + u) * (0.15 - 0.235 * math.exp(-0.45 * f / f50)) if u <= 0.7 else 1.0
    return er - (er - e0) / (1 + (f / f50) ** (m0 * mc))


def loss_np_per_m(f, w, h, er, z0, tand=None, sigma=None, t=0.0):
    """(alpha_conductor, alpha_dielectric) in Np/m; None for a term whose parameter was not supplied.
    alpha_c ~ Rs/(Z0 W) (smooth-surface, first-order); alpha_d = k0 er (ee-1) tand / (2 sqrt(ee) (er-1))."""
    e = eps_eff_static(w, h, er, t)
    ac = ad = None
    if sigma:
        rs = math.sqrt(math.pi * f * MU0 / sigma)
        ac = rs / (z0 * w)
    if tand is not None:
        k0 = 2 * math.pi * f / C0
        ad = k0 * er * (e - 1) * tand / (2 * math.sqrt(e) * (er - 1))
    return ac, ad


NP_TO_DB = 8.685889638065035


def design(er, h, f0=20e9, z0=50.0, t=0.0, tand=None, sigma=None):
    """Full microstrip starting-point calculation for the hybrid's two line impedances."""
    out = {"inputs": {"er": er, "h_m": h, "t_m": t, "tand": tand, "sigma_S_per_m": sigma, "f0_Hz": f0, "z0_ohm": z0},
           "lines": {}, "checks": [], "notes": []}
    for name, z in (("series_arm", z0 / math.sqrt(2)), ("shunt_arm", z0)):
        w = synthesize_width(z, h, er, t)
        e0 = eps_eff_static(w, h, er, t)
        ed = eps_eff_dispersive(f0, w, h, er, t)
        z_back = z0_static(w, h, er, t)
        ac, ad = loss_np_per_m(f0, w, h, er, z, tand, sigma, t)
        lam_s = C0 / (f0 * math.sqrt(e0))
        lam_d = C0 / (f0 * math.sqrt(ed))
        d = {"z_target_ohm": z, "w_m": w, "w_over_h": w / h, "w_closed_form_m": width_closed_form(z, h, er),
             "z_check_ohm": z_back, "eps_eff_static": e0, "eps_eff_at_f0_dispersive": ed,
             "lambda_g_static_m": lam_s, "quarter_wave_static_m": lam_s / 4,
             "lambda_g_dispersive_m": lam_d, "quarter_wave_dispersive_m": lam_d / 4,
             "alpha_c_dB_per_m": None if ac is None else ac * NP_TO_DB,
             "alpha_d_dB_per_m": None if ad is None else ad * NP_TO_DB}
        if ac is not None and ad is not None:
            d["loss_dB_per_quarter_wave"] = (ac + ad) * NP_TO_DB * lam_s / 4
        out["lines"][name] = d
    f_te1 = C0 / (4 * h * math.sqrt(er - 1))
    out["surface_wave_TE1_cutoff_Hz"] = f_te1
    out["f0_over_TE1_cutoff"] = f0 / f_te1
    if f0 / f_te1 > 0.5:
        out["checks"].append("f0 is above half the first surface-wave (TE1) cutoff: expect extra radiation/coupling; "
                             "consider a thinner substrate")
    if t > 0 and t / h > 0.1:
        out["checks"].append("strip thickness is more than 10 % of h: thickness correction is approximate")
    if tand is None:
        out["notes"].append("tand not supplied: dielectric loss not computed")
    if sigma is None:
        out["notes"].append("sigma not supplied: conductor loss not computed")
    if t <= 0:
        out["notes"].append("t = 0: strip thickness ignored (supply --t-um to include it)")
    out["notes"].append("Conductor loss is smooth-surface; surface roughness would increase it. Junction/bend "
                        "effects not included: M3 must tune lengths in ADS (MTEE/MCURVE) and M4 in EM.")
    return out
