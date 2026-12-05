# Power Division Network: M1 Analytical Package (20 GHz quadrature hybrid)

Theory, starting values, an analytical reference model and post-processing tools for the 20 GHz branch-line (90 degree) hybrid. Everything here is analytical or post-processing: **no ADS, no EM, no circuit simulation, and no fabricated simulation results.** The files in `examples/` are clearly marked synthetic outputs of the analytical model, for format demonstration only.

Start with **`TEAM_GUIDE.md`** (who does what, how, and when). The theory and every starting value are in `docs/M1_calculation_sheet.md`.

## Install

Tested on Python 3.12 (3.9 or newer is expected to work). Dependencies: `numpy`, `matplotlib` (plus `pytest` to run the tests).

```
python -m pip install -r requirements-dev.txt     # or requirements.txt if you do not need the tests
python -m pytest -q                               # expect: all tests pass
python -m pdn --help
```

On Windows use `py -m pip ...` / `py -m pdn ...` if `python` is not on your PATH. Run every command **from the project root** (the folder containing `pdn/`).

## Port convention (everything assumes this)

Port 1 = input. Port 2 = "through" output (S21 = -3 dB, -90 deg). Port 3 = "coupled" output (S31 = -3 dB, -180 deg). Port 4 = isolated, terminated in 50 ohm. Arms 1-2 and 3-4 are 35.355 ohm, arms 2-3 and 4-1 are 50 ohm. Reference impedance 50 ohm. Spec targets (change with flags): S11, S22, S33 < -20 dB; S32 < -20 dB; amplitude imbalance < 0.5 dB; |phase(S21) - phase(S31)| = 90 +/- 2 deg.

## Commands

| Command | Purpose |
|---|---|
| `python -m pdn values [--json out.json]` | Ideal impedances, lumped starting values (low-pass/high-pass pi and T) |
| `python -m pdn microstrip --er ER --h-mm H [--t-um T --tand TD --sigma S]` | Microstrip widths, lengths, eps_eff, loss for **your real substrate** |
| `python -m pdn reference --kind tline\|lp-pi\|hp-pi\|lp-t\|hp-t [--q-l Q --q-c Q --att-db A] --out-dir DIR` | Analytical reference S-parameters (`.s4p`, `.csv`, `.png`) and spec summary |
| `python -m pdn analyze FILE [--reference REF] [--plot P.png] [--json R.json]` | Metrics, pass/fail and bandwidths for one exported file |
| `python -m pdn compare --design NAME=FILE ... [--mc NAME=SRC] [--size NAME=TEXT] --out-dir DIR` | Side-by-side comparison table, overlay plot |
| `python -m pdn montecarlo SRC` | Yield and statistics from exported Monte-Carlo trials |
| `python -m pdn tolerance --kind lumped\|tline` | **Analytical** sensitivity and tolerance Monte-Carlo (not ADS) |
| `python -m pdn plot --data NAME=FILE ... --out P.png [--ref NAME=FILE]` | Overlay plot with fixed axes |
| `python -m pdn inventory FOLDER` | Check naming/content of every exported file (missing S-parameters, units, grid) |
| `python -m pdn make-examples --out examples` | Regenerate the synthetic example files |

Worked examples (all run on the shipped files):

```
python -m pdn values
python -m pdn microstrip --er 3.55 --h-mm 0.254 --t-um 17 --tand 0.0027 --sigma 5.8e7   # numbers are an EXAMPLE, use your substrate
python -m pdn reference --kind lp-pi --out-dir results/my_ref
python -m pdn analyze examples/EXAMPLE_lumped_real.s4p --reference data/reference/ref_lp_pi.s4p --plot results/lumped.png
python -m pdn analyze examples/EXAMPLE_magnitude_only_MHz.csv        # shows INCOMPLETE (no phase data)
python -m pdn montecarlo examples/EXAMPLE_MC_lumped.csv
python -m pdn compare --design lumped=examples/EXAMPLE_lumped_real.s4p --design ustrip=examples/EXAMPLE_ustrip_real.csv --mc lumped=examples/EXAMPLE_MC_lumped.csv --reference data/reference/ref_tline.s4p --out-dir results/example
python -m pdn tolerance --kind lumped --tol-l 2 --tol-c 2 --n 1000 --seed 1
python -m pdn inventory examples        # flags the examples on purpose: they do not follow the <design>_<stage>_vNN naming
```

`analyze` and `compare` print Markdown tables; the exit status is 0 even if a spec fails (read the PASS/FAIL/INCOMPLETE lines). Errors in input files exit with status 2 and an `ERROR:` message.

## Input data formats

**Touchstone v1** (preferred): `.s4p` (or `.s3p` if port 4 is a physical resistor in the schematic). Needs the `#` option line (any of Hz/kHz/MHz/GHz, RI/MA/DB, `R 50`). Touchstone 2.0 keyword files are rejected with a message. Reference impedance must be 50 ohm to be accepted without a warning in `inventory`.

**CSV sweep**: first row = header (comment lines starting with `#`, `!`, `%` are ignored). Delimiter `,` `;` or tab. Required: a frequency column whose name starts with `freq` and **carries the unit** (`freq_GHz`, `freq_MHz`, `freq (GHz)`, `freq[Hz]`); a bare `freq` is read as Hz unless you pass `--freq-unit`, and values that look like GHz read as Hz are rejected. S-parameter columns, any of:

| Pattern | Example |
|---|---|
| dB + phase in degrees | `dB(S(2,1))`, `phase(S(2,1))` or `S21_dB`, `S21_deg` |
| magnitude + phase | `mag(S(2,1))`, `phase(S(2,1))` |
| real + imaginary | `real(S(2,1))`, `imag(S(2,1))` or `S21_re`, `S21_im` |
| magnitude only | `dB(S(2,1))` alone (the phase spec then reports "not evaluable") |

Phase is degrees unless `--phase-unit rad`. Only S11, S22, S33, S32, S21, S31 are required (S41, S44 are optional extras).

**Monte-Carlo trials**: either one CSV with **one row per trial and no frequency column** (a `trial` column plus the S-parameter columns above, values at 20 GHz), or a folder / glob of one Touchstone/CSV sweep per trial (`python -m pdn montecarlo data/mc/lumped_runs/`).

## Metric definitions

* Match: max(S11, S22, S33) in dB. Isolation: S32 in dB.
* Amplitude imbalance: absolute difference of S21 and S31 in dB.
* Phase difference: phase(S21) - phase(S31), wrapped to (-180, 180]; the **magnitude** is compared with 90 +/- tolerance (a high-pass design gives -90 and is still in quadrature).
* Excess loss: `-10 log10(|S21|^2 + |S31|^2)` (0 dB for an ideal hybrid; includes dissipation and mismatch).
* Bandwidth: contiguous band around f0 over which a criterion holds; band edges are linearly interpolated; a band that reaches the end of the sweep is flagged. If f0 is not a grid point the value is interpolated and flagged. dB values are floored at -100 dB.
* Yield: fraction of trials meeting a spec at f0, with a 95 % Wilson interval; trials with missing data are excluded and counted.

## Project layout

```
README.md  TEAM_GUIDE.md  requirements*.txt  pytest.ini
pdn/        Python package (theory, network model, file I/O, metrics, statistics, plots, CLI)
tests/      automated tests (python -m pytest -q)
docs/       M1_calculation_sheet.md, original plan and specs
data/       reference/ (analytical curves, provided)  lumped/  ustrip/  em/  mc/  (teammates put exports here)
examples/   SYNTHETIC example inputs generated by the analytical model
layout/     M4 layouts and EM setup record
report/     tracker, figures, report and slides
results/    output of analyze/compare/montecarlo (generated; results/example is demo output)
```

## Limitations

* The reference model is lossless/ideal unless you pass Q or attenuation. It contains no parasitics, no junction or bend effects and no coupling; real designs are expected to differ.
* The microstrip equations are closed-form approximations; ADS LineCalc/MSUB/EM results take precedence.
* `tolerance` results are analytical estimates with assumed tolerances, not a substitute for the ADS Monte-Carlo.
* Only S-parameter Touchstone v1 and the CSV layouts above are read; other exports must be converted first.
* Spec thresholds are the plan's proposals; the scripts judge exactly what the data contain and nothing else.
