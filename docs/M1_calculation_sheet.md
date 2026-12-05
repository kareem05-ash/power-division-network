# M1 Calculation Sheet: 20 GHz Branch-Line Quadrature Hybrid

Analytical derivations, starting values and design equations. Written so M2 and M3 can start from it and M6 can reuse it as the theory section of the report. **Every number below was produced by the code in `pdn/`; the command that reproduces it is given in section 9.** Nothing here comes from ADS or EM simulation.

Units: Hz, ohm, H, F, m unless stated. `f0 = 20 GHz`, `Z0 = 50 ohm`, `w0 = 2*pi*f0 = 1.2566e11 rad/s`.

## 1. Specification and chosen topology

The project asks for a two-load divider at 20 GHz with input/output matching, isolation between the outputs, equal power split and 90 degrees between the output signals. A Wilkinson divider gives 0 degrees between outputs, so the **3 dB branch-line (quadrature) hybrid** is used. It meets all four requirements with the fourth port terminated in 50 ohm.

### Port and arm convention (used by every script and by the team guide)

```
        series arm  Zs = Z0/sqrt2 = 35.355 ohm, 90 deg
   (1) ------------------------------ (2)
    |                                  |
    | shunt arm Zp = Z0 = 50 ohm,      | shunt arm Zp = 50 ohm,
    | 90 deg                           | 90 deg
    |                                  |
   (4) ------------------------------ (3)
        series arm  Zs = 35.355 ohm, 90 deg
```

| Port | Role | Termination in the design |
|---|---|---|
| 1 | Input | 50 ohm source |
| 2 | "Through" output (reached through the 1-2 series arm) | 50 ohm load |
| 3 | "Coupled" output (diagonal from port 1) | 50 ohm load |
| 4 | Isolated port | 50 ohm resistor/termination |

Arms 1-2 and 3-4 are the series arms (35.355 ohm); arms 2-3 and 4-1 are the shunt arms (50 ohm). Ports 2 and 3 are joined by a 50 ohm arm and are mutually isolated; ports 1 and 4 are mutually isolated.

### Pass targets (from the project plan, adjustable in the scripts)

| Spec | Target at 20 GHz |
|---|---|
| S11, S22, S33 | < -20 dB |
| S32 (isolation between outputs) | < -20 dB |
| Equal split | S21 and S31 about -3.01 dB, imbalance < 0.5 dB |
| Orthogonal phase | magnitude of (phase S21 - phase S31) = 90 deg +/- 2 deg |

## 2. Ideal S-matrix by even/odd-mode analysis

A mirror plane through the midpoints of the two shunt arms (4-1 and 2-3) maps port 1 to port 4 and port 2 to port 3. Each half circuit is a 2-port: a Zs line of electrical length theta between ports 1 and 2, with a stub of impedance Z0 and length theta/2 at each end. The stub is open-circuited for the even mode and short-circuited for the odd mode. Normalising to Z0 gives `zs = 1/sqrt2` and stub admittance `y = +j tan(theta/2)` (even) or `-j cot(theta/2)` (odd).

At `theta = 90 deg`, cascading stub, line, stub:

| Mode | A | B | C | D |
|---|---|---|---|---|
| Even | -1/sqrt2 | j/sqrt2 | j/sqrt2 | -1/sqrt2 |
| Odd | +1/sqrt2 | j/sqrt2 | j/sqrt2 | +1/sqrt2 |

Reflection and transmission of each mode (equal real terminations):

```
Gamma = (A + B - C - D) / (A + B + C + D)      T = 2 / (A + B + C + D)
Even: Gamma_e = 0,  T_e = 1 /_ -135 deg
Odd : Gamma_o = 0,  T_o = 1 /_  -45 deg
```

Superposition of the two modes:

```
S11 = (Gamma_e + Gamma_o)/2 = 0            (input matched)
S41 = (Gamma_e - Gamma_o)/2 = 0            (port 4 isolated)
S21 = (T_e + T_o)/2 = -j/sqrt2             (|S21| = 0.7071 = -3.01 dB, phase -90 deg)
S31 = (T_e - T_o)/2 = -1/sqrt2             (|S31| = 0.7071 = -3.01 dB, phase -180 deg)
```

By symmetry S22 = S33 = S44 = 0 and S32 = S41 = 0. Hence:

* matching: S11 = S22 = S33 = 0;
* isolation: S32 = 0 (and S41 = 0);
* equal split: |S21| = |S31| = 1/sqrt2;
* quadrature: phase(S21) - phase(S31) = -90 - (-180) = +90 deg.

The frequency-dependent version of the same formulas is `theory.even_odd_sparams`. It agrees with the independent nodal solver in `network.py` to better than 1e-10 over 15-25 GHz (automated test).

## 3. Ideal impedances and electrical lengths

| Quantity | Formula | Value |
|---|---|---|
| Series arms (1-2, 3-4) | Zs = Z0/sqrt2 | 35.355 ohm |
| Shunt arms (2-3, 4-1) | Zp = Z0 | 50.000 ohm |
| Electrical length of every arm | theta = 90 deg at f0 | lambda_g/4 |
| Physical length | l = c / (4 f0 sqrt(eps_eff)) | depends on the substrate (section 6) |

## 4. Lumped-element equivalents

### 4.1 Derivation

A lossless quarter-wave line of impedance Z has ABCD matrix `[[0, jZ],[j/Z, 0]]`. A low-pass pi network (shunt jB, series jX, shunt jB) has

```
A = D = 1 - X*B,    B_abcd = jX,    C_abcd = j(2B - X*B^2)
```

Matching gives `X*B = 1`, `X = Z`, `B = 1/Z`, and then `C_abcd = j/Z` as required. Therefore

```
L = Z / w0           C = 1 / (w0 * Z)        (each end of the pi)
```

The equivalent is exact at f0 only; away from f0 its phase and impedance deviate from a transmission line, so it is narrower and has a different out-of-band behaviour. The same matching for the other forms gives (all values equal Z/w0 or 1/(w0 Z)):

| Form | Elements per line (impedance Z) | Phase of the line |
|---|---|---|
| Low-pass pi | shunt C = 1/(w0 Z) at both ends, series L = Z/w0 | -90 deg |
| High-pass pi | shunt L = Z/w0 at both ends, series C = 1/(w0 Z) | +90 deg |
| Low-pass T | series L = Z/w0 in both legs, shunt C = 1/(w0 Z) in the middle | -90 deg |
| High-pass T | series C = 1/(w0 Z) in both legs, shunt L = Z/w0 in the middle | +90 deg |

### 4.2 Values at 20 GHz

Per line:

| Line | Z (ohm) | L = Z/w0 | C = 1/(w0 Z) |
|---|---|---|---|
| Series arm | 35.355 | 281.3 pH | 225.1 fF |
| Shunt arm | 50.000 | 397.9 pH | 159.2 fF |

Complete hybrid, low-pass pi (recommended starting point, 8 parts). Each port node is attached to one series arm and one shunt arm, so the two end capacitances add at the node:

| Component | Where | Qty | Value |
|---|---|---|---|
| L_series | arms 1-2 and 3-4 | 2 | 281.3 pH |
| L_shunt | arms 2-3 and 4-1 | 2 | 397.9 pH |
| C_node | from each port node 1, 2, 3, 4 to ground | 4 | 225.1 + 159.2 = **384.2 fF** |

Alternatives (full lists with `python -m pdn values`):

| Form | Parts | Values |
|---|---|---|
| High-pass pi | 4 C + 4 L | series C 225.1 fF (arms 1-2, 3-4), 159.2 fF (arms 2-3, 4-1); node L to ground 164.8 pH (the 281.3 pH and 397.9 pH end inductors in parallel) |
| Low-pass T | 8 L + 4 C | L legs 281.3 pH / 397.9 pH, mid C 225.1 fF / 159.2 fF |
| High-pass T | 8 C + 4 L | C legs 225.1 fF / 159.2 fF, mid L 281.3 pH / 397.9 pH |

### 4.3 Trade-off between the forms (numbers from the reference model, lossless)

| Property | Ideal line | Low-pass pi | High-pass pi | Low-pass T / High-pass T |
|---|---|---|---|---|
| Parts | - | 8 | 8 | 12 (4 extra internal nodes) |
| -20 dB match bandwidth | 2.10 GHz (10.5 %) | 1.62 GHz (8.1 %) | 1.62 GHz (8.1 %) | 1.62 GHz / 1.63 GHz (8.1 %) |
| Phase within 90 +/- 2 deg | 4.75 GHz (23.7 %) | 3.98 GHz (19.9 %) | 4.30 GHz (21.5 %) | 3.99 GHz / 3.83 GHz |
| Signed phase S21 - S31 | +90 deg | +90 deg | **-90 deg** (same magnitude) | +90 / -90 deg |
| Response near 3*f0 | repeats (perfect match at 60 GHz) | does not repeat; S21 = -33 dB at 60 GHz | no rejection: S21 = -8.0 dB at 60 GHz | - |
| Low-frequency behaviour | passes | passes down to DC | blocks: S21 = -66 dB at 2 GHz | - |
| S21 at 40 GHz (model) | -13.0 dB | -19.3 dB | -9.3 dB | - |

Consequences:

* Match/isolation bandwidth is about the same for all lumped forms and **about 23 % narrower than the ideal line version** in this ideal model, so the lumped design has less margin against component error.
* Low-pass pi gives the same phase sign as the line and suppresses harmonics, which a transmission-line hybrid does not. The high-pass form blocks DC, useful if DC isolation between ports is wanted, but gives -90 deg in S21 - S31; check the **magnitude** of the phase difference (the scripts do).
* The pi forms need fewer parts and put the capacitors at the ports, where pad and footprint capacitance simply adds to them: a bonus for the pi form and a sensitivity to track. T forms need 12 parts and have internal nodes.
* At 20 GHz the required values (about 160-400 fF, 280-400 pH) are very small, so pad parasitics, inductor self-resonance and component tolerance matter. Section 7 quantifies tolerance.

## 5. Combined node capacitance

In the nodal model all four ports are nodes, so shunt capacitance from the two arms meeting at a node is simply summed. M2 may implement the node as one 384.2 fF capacitor or as two parallel capacitors (225.1 fF + 159.2 fF), but the number of physical components differs.

## 6. Microstrip design equations

The utility `python -m pdn microstrip` takes the **real substrate parameters**: relative permittivity `er`, height `h`, and optionally strip thickness `t`, loss tangent `tand` and conductivity `sigma`. Nothing is assumed: if `tand` or `sigma` is omitted, the corresponding loss is reported as not computed.

Quasi-static Hammerstad-Jensen model with `u = W_eff/h`:

```
eps_eff = (er+1)/2 + (er-1)/2 * (1 + 12/u)^(-1/2)  [ + (er-1)/2 * 0.04 (1-u)^2   if u < 1 ]

Z0 = 60/sqrt(eps_eff) * ln(8/u + u/4)                                   u <= 1
Z0 = 120*pi / ( sqrt(eps_eff) * [u + 1.393 + 0.667 ln(u + 1.444)] )      u >  1
```

Strip thickness `t` (optional): `W_eff = W + 0.5 (1 + 1/cosh(sqrt(er-1))) * dW1`, with `dW1 = (t/pi) ln(1 + 4e / ((t/h) coth^2 sqrt(6.517 u)))`.

Synthesis (finding W for a target Z): the code inverts the analysis equations by bisection, so it is consistent with them exactly; Pozar's closed-form W/h is computed as an independent cross-check and agrees to within about 1-3 % (tested).

Electrical length: `lambda_g = c / (f0 sqrt(eps_eff))`, quarter-wave `l = lambda_g / 4`. The 35.355 ohm and 50 ohm lines have **different** eps_eff and therefore different physical lengths.

Dispersion (approximate, Kobayashi form) is provided as a cross-check at f0 and typically shortens a quarter-wave by about 1 % at 20 GHz on thin substrates. Use ADS LineCalc/MSUB as the authority.

Loss (only when the inputs are given):

```
alpha_c = Rs / (Z0 W),  Rs = sqrt(pi f mu0 / sigma)           (smooth surface)
alpha_d = k0 er (eps_eff - 1) tand / ( 2 sqrt(eps_eff) (er - 1) )
```

Also reported: the first surface-wave (TE1) cutoff `fc = c / (4 h sqrt(er - 1))` and the ratio `f0/fc`; a warning is printed above 0.5, which is a rule-of-thumb flag, not a hard limit.

Not covered by the closed-form tool: T-junction and bend discontinuities, open ends, coupling between close lines, surface roughness, radiation. M3 tunes these in ADS and M4 checks them in EM; expect arm lengths to need small adjustments.

## 7. Closed-form and model-based estimates

All figures from the analytical model (ideal parts, lossless unless stated).

### 7.1 Bandwidth

Ideal transmission-line hybrid: -20 dB match from 18.95 to 21.05 GHz (2.10 GHz, 10.5 %); -20 dB isolation 2.14 GHz (10.7 %); amplitude imbalance below 0.5 dB over 3.70 GHz (18.5 %). The match band is the limiting one. Lumped forms: about 1.62 GHz (8.1 %) (section 4.3).

### 7.2 Effect of finite Q (low-pass pi, constant-Q model, series loss in L, parallel loss in C)

| Q_L | Q_C | Excess loss at f0 (dB) | S11 at f0 (dB) | Imbalance (dB) | All-spec bandwidth |
|---|---|---|---|---|---|
| infinite | infinite | 0.00 | below -100 | 0.000 | 1.62 GHz |
| 80 | infinite | 0.26 | -35.9 | 0.003 | 1.62 GHz |
| 40 | infinite | 0.52 | -30.0 | 0.013 | 1.56 GHz |
| 20 | infinite | 1.01 | -24.2 | 0.049 | 1.32 GHz |
| infinite | 100 | 0.21 | -38.5 | 0.002 | 1.62 GHz |
| 40 | 100 | 0.72 | -27.5 | 0.026 | 1.54 GHz |
| 20 | 50 | 1.40 | -21.9 | 0.098 | 1.06 GHz |

"Excess loss" is `-10 log10(|S21|^2 + |S31|^2)`, i.e. dissipation plus mismatch; each output is 3.01 dB plus half of this. Inductor Q has the larger effect. In this model low Q mainly costs insertion loss and bandwidth, and the specs still pass; the match degrades toward -20 dB at the lowest Q listed.

### 7.3 Effect of line loss (transmission-line hybrid)

| Attenuation per quarter-wave arm | Excess loss at f0 | S11 at f0 |
|---|---|---|
| 0.02 dB | 0.05 dB | -51.1 dB |
| 0.05 dB | 0.12 dB | -43.2 dB |
| 0.10 dB | 0.24 dB | -37.3 dB |
| 0.20 dB | 0.48 dB | -31.4 dB |

For a microstrip line, get the per-arm attenuation from `python -m pdn microstrip ... --tand ... --sigma ...` (field "loss per quarter-wave arm") and feed it as `--att-db` to `python -m pdn reference`.

### 7.4 Sensitivity to component and dimension errors

`python -m pdn tolerance` prints one-group-at-a-time sensitivity and an analytical Monte-Carlo. Main findings from the model (lossless, errors independent and uniform in +/- tolerance, 2000 trials, seed 1):

| Design | Tolerance | Yield (all four specs) | Limiting spec |
|---|---|---|---|
| Lumped (low-pass pi) | L, C +/-0.5 % and +/-1 % | 100 % | none |
| Lumped (low-pass pi) | L, C +/-2 % | 86.2 % | phase (87.2 %) |
| Lumped (low-pass pi) | L, C +/-5 % | 27.0 % | phase (45.0 %), imbalance (66.7 %) |
| Microstrip (ideal line) | Z and length +/-1 % | 100 % | none |
| Microstrip (ideal line) | Z and length +/-2 % | 94.4 % | phase (95.5 %) |
| Microstrip (ideal line) | Z and length +/-5 % | 34.2 % | phase (51.3 %), imbalance (66.8 %) |

Common-mode shifts of all L and C together by 5 % move the response like a frequency shift and give a worst-case match of -18.2 dB (fails the -20 dB spec); independent errors in the two inductor groups mostly affect amplitude imbalance. The specified imbalance (0.5 dB) and phase (+/-2 deg) windows are tighter than match and isolation for realistic tolerances, so they tend to limit yield.

These yields are analytical estimates for an ideal model with simple tolerance assumptions that the team has to replace with its own (datasheet) tolerances; they are not a substitute for the ADS Monte-Carlo (M5).

## 8. Assumptions and limitations

1. Lossless, TEM, non-dispersive transmission lines in the reference model; no junction or bend effects.
2. Lumped elements: constant Q at all frequencies; inductor loss in series, capacitor loss in parallel; no self-resonance, no pad/via parasitics, no coupling.
3. All ports have real reference impedance Z0 = 50 ohm; port 4 is an ideal 50 ohm termination (so a 4-port S-parameter set already represents it).
4. Component values are fixed at their f0 design values and evaluated across frequency.
5. Microstrip formulas are engineering approximations (about 1-2 % in the usual W/h range); ADS and EM results take precedence over them.
6. Spec thresholds are the plan's proposals; change them with the command-line flags if the course specification differs.

## 9. How to reproduce every table

```
python -m pdn values                                           # sections 3-4
python -m pdn microstrip --er <er> --h-mm <h> --t-um <t> --tand <tand> --sigma <sigma>   # section 6
python -m pdn reference --kind tline  --out-dir data/reference # reference curves + bandwidth (4.3, 7.1)
python -m pdn reference --kind lp-pi  --out-dir data/reference
python -m pdn reference --kind hp-pi  --out-dir data/reference
python -m pdn reference --kind lp-pi --q-l 40 --q-c 100 --out-dir results/q_example   # 7.2 (change Q)
python -m pdn reference --kind tline --att-db 0.1 --out-dir results/loss_example      # 7.3
python -m pdn tolerance --kind lumped --tol-l 2 --tol-c 2 --n 2000 --seed 1           # 7.4
python -m pdn tolerance --kind tline  --tol-z 2 --tol-len 2 --n 2000 --seed 1
```

Section 4.3 bandwidths and the 3*f0, 40 GHz and 2 GHz entries use a 15-25 GHz sweep with a finer step (0.005 GHz) than the default; the default 0.05 GHz step reproduces them to the quoted digits within 0.01 GHz. The out-of-band points were evaluated with the Python API (`pdn.network.hybrid_s`).
