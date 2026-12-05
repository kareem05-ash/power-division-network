# TEAM GUIDE: 20 GHz Quadrature Power-Division Network (M2-M6)

**Deadline: Saturday, December 12, 2026.** Written on Friday, December 4, 2026. This guide is self-contained: follow it and you do not need M1 to explain anything. It keeps the roles, tools and deliverables of `docs/Power_Division_Network_Project_Plan.md` and replaces only its 4-week timeline (section 9 below) and the M1 "validation" duties (section 10).

Contents: 1 Rules | 2 Quick start | 3 Conventions | 4 Folder structure | 5 What M1 delivered | 6 Role guides (M2, M3, M4, M5, M6) | 7 Export specification | 8 Missing data, failed specs, discrepancies | 9 Schedule | 10 Changes to the plan | 11 Cheat sheet and troubleshooting

---

## 1. Rules that protect the whole project

1. **Numbers in the report come from files.** Every value, table and figure in the report must be traceable to a file in `data/` or `results/` and the command that made it (see `report/tracker.md`, provenance table). Nothing is typed from memory or from an ADS screenshot.
2. **Never invent, estimate or "fill in" results.** If a simulation was not run, the report says "not completed" and why. Never copy values from `examples/` (synthetic) or from the analytical reference into a design's results.
3. **A failed spec is a result, not a bug to hide.** Report PASS/FAIL exactly as `analyze` prints it, with the margin, and explain the likely cause only as a hypothesis unless it was tested.
4. **Do not change the spec thresholds** (section 3) to make a design pass. If the course specification differs from them, the team agrees once, on Dec 5, and everyone uses the same flags.
5. **Never overwrite an exported file.** New export = new version number (`v01`, `v02`, ...).
6. **Own your design.** M2, M3 and M4 own their circuits and the interpretation of their results; M5 owns the final comparison; M6 owns integration. M1's work package is the analytical resources, the scripts and the documentation, delivered on Dec 5. M1 does not run ADS, design circuits or sign off anyone's results. Genuine defects in M1's scripts or documents (wrong output, crash on valid data, documentation that disagrees with a command) can be reported to M1 through M6 with the exact command and the file.

---

## 2. Quick start (everyone, Saturday Dec 5, 15 minutes)

```
python -m pip install -r requirements-dev.txt
python -m pytest -q
python -m pdn --help
python -m pdn values
python -m pdn analyze examples/EXAMPLE_lumped_real.s4p --reference data/reference/ref_lp_pi.s4p
```

Expected: the tests report all passed (72 at the time of delivery); `values` prints 281.3 pH / 397.9 pH / 384.2 fF; `analyze` prints a table ending in `Overall at f0: **PASS**`. On Windows use `py` instead of `python` if needed. Run every command from the project root (the folder containing `pdn/`). Tell M6 on Dec 5 if anything fails, with the full error text.

Use ADS for your design work. Use these Python tools to check and analyse the files that ADS exports.

---

## 3. Conventions everyone must follow

| Item | Convention |
|---|---|
| Topology | 3 dB branch-line hybrid, 4 arms, each 90 deg at 20 GHz |
| Port 1 | Input |
| Port 2 | "Through" output (reached through the 35.355 ohm arm 1-2). Ideal S21 = -3.01 dB, -90 deg |
| Port 3 | "Coupled" output (diagonal from port 1). Ideal S31 = -3.01 dB, -180 deg |
| Port 4 | Isolated port, terminated in 50 ohm (ideal S41 = 0) |
| Arms | 1-2 and 3-4: 35.355 ohm. 2-3 and 4-1: 50 ohm |
| Reference impedance | 50 ohm on all ports |
| Design frequency | 20 GHz |
| Frequency units in files | The unit must be in the file (Touchstone option line or CSV header such as `freq_GHz`) |

```
  (1) ---- 35.355 ohm ---- (2)
   |                        |
 50 ohm                   50 ohm
   |                        |
  (4) ---- 35.355 ohm ---- (3)        every arm = 90 deg at 20 GHz
```

Pass targets (from the plan; the scripts use these defaults):

| Spec | Target at 20 GHz | Script definition |
|---|---|---|
| Input/output matching | S11, S22, S33 < -20 dB | max of the three, in dB |
| Isolation between outputs | S32 < -20 dB | |
| Equal power division | S21, S31 about -3 dB; imbalance < 0.5 dB | absolute difference of S21 and S31 in dB |
| Orthogonal phase | 90 deg +/- 2 deg | magnitude of (phase S21 - phase S31) |

Why "magnitude" of the phase difference: a low-pass design gives +90 deg, a high-pass design gives -90 deg; both are in quadrature. The signed value is also printed.

File naming (mandatory, checked by `inventory`):

```
<design>_<stage>_v<NN>.<s4p|csv>        design: lumped | ustrip       stage: ideal | real | final | EM | MC
Examples: lumped_ideal_v01.s4p   lumped_real_v02.s4p   ustrip_final_v01.s4p   ustrip_EM_v01.s4p   lumped_MC_v01.csv
```

`ideal` = ideal components/lines; `real` = Q, parasitics, MLIN/MTEE/bend models, tuning in progress; `final` = the design frozen for the report; `EM` = Momentum result; `MC` = Monte-Carlo export.

---

## 4. Folder structure

```
TEAM_GUIDE.md              this file
README.md                  commands and data formats of the scripts (reference)
requirements*.txt          dependencies          pytest.ini   test configuration
pdn/                       M1's Python package (do not edit; report problems instead)
    theory.py              ideal values, lumped equivalents, even/odd-mode S-parameters
    microstrip.py          microstrip equations (uses YOUR substrate parameters)
    network.py             analytical S-parameter model of the hybrid
    sdata.py               reads/writes Touchstone and CSV
    metrics.py             specs, pass/fail, bandwidths
    stats.py               Monte-Carlo statistics, analytical tolerance study
    compare.py, plots.py   comparison table, fixed-axis plots
    cli.py                 the `python -m pdn ...` commands
tests/                     automated tests
docs/
    M1_calculation_sheet.md   derivations, values, equations, assumptions (theory chapter source)
    Power_Division_Network_Project_Plan.md, Project_Specs.txt
data/
    reference/             analytical curves: ref_tline, ref_lp_pi, ref_hp_pi (.s4p .csv .png)
    lumped/  ustrip/  em/  mc/       exports from ADS (M2, M3, M4, M5)
examples/                  SYNTHETIC demo files made by the analytical model. Never use as results
layout/                    M4: layouts and EM setup records (template in layout/README.md)
report/                    tracker.md (M6), figures/, report and slides
results/                   output of analyze/compare/montecarlo. results/example = demo output, delete before submission
```

---

## 5. What M1 delivered and when to use it

| Resource | Use |
|---|---|
| `docs/M1_calculation_sheet.md` | Derivation, ideal impedances, lumped starting values, microstrip equations, bandwidth/Q/tolerance estimates, assumptions |
| `python -m pdn values` | Starting component values (low-pass pi, high-pass pi, T forms) |
| `python -m pdn microstrip ...` | Microstrip W, eps_eff, quarter-wave length, loss for your substrate |
| `data/reference/ref_*.s4p` | Analytical (lossless, ideal) curves to compare your first ideal schematic against |
| `python -m pdn reference ...` | Reference curves with your own Q or line loss |
| `python -m pdn analyze / compare / montecarlo / plot / inventory` | Evaluate exports against the specs, build the final tables and plots |
| `python -m pdn tolerance ...` | Analytical sensitivity: which parameter matters most (a guide for choosing Monte-Carlo tolerances; not a result) |

Reference expectations from the analytical model (ideal parts): the line hybrid has -20 dB match over about 10.5 % bandwidth (2.1 GHz), the lumped pi forms about 8.1 % (1.6 GHz), so a lumped design has less margin. These are model values, not targets for your real design.

---

## 6. Role guides

### 6.1 M2: Lumped Design Engineer (ADS)

**Inputs:** `python -m pdn values`, `docs/M1_calculation_sheet.md` sections 4 and 7, `data/reference/ref_lp_pi.s4p`.
**Does not do:** microstrip, EM.

Steps:

1. **Start values (Dec 5).** Run `python -m pdn values`. Use the **low-pass pi** form unless you have a reason not to (state it): series L 281.3 pH (arms 1-2, 3-4), shunt-arm L 397.9 pH (arms 2-3, 4-1), 384.2 fF from each of the four port nodes to ground. Port 4 terminated in 50 ohm.
2. **Ideal schematic (Dec 6).** Ideal L and C, four 50 ohm ports (port numbering per section 3), S-parameter simulation 15-25 GHz, step 0.05 GHz. Export `data/lumped/lumped_ideal_v01.s4p` (section 7). Check it yourself:
   ```
   python -m pdn inventory data/lumped
   python -m pdn analyze data/lumped/lumped_ideal_v01.s4p --reference data/reference/ref_lp_pi.s4p --plot results/lumped_ideal_v01.png
   ```
   An ideal schematic with the starting values should be at the reference to within numerical noise (differences at f0 of a few thousandths of a dB). If it is not, find the schematic error (wrong port numbering, a value typed with the wrong prefix, a missing ground) before continuing. `analyze` warns if ports look misnumbered.
3. **Real components (Dec 7).** Add finite Q and parasitics using the vendor/library models you actually use; **write down the source and values** (Q at 20 GHz, pad capacitance, etc.) in a table in your report section. If you have no data, say so and state your assumption as an assumption. Export `lumped_real_v01.s4p`.
   - To see what finite Q alone should do, run e.g. `python -m pdn reference --kind lp-pi --q-l 40 --q-c 100 --out-dir results/q_check` (replace by your values). Expect extra loss and a small bandwidth reduction; the reference with your Q is a sanity check, not a target.
4. **Tune (Dec 7-8).** Tune with the ADS Tuner/Optimizer against the spec table. Export each significant iteration as a new version (`lumped_real_v02.s4p`, ...).
5. **Standard values and freeze (Dec 9 EOD).** Select the standard component values you would actually use, re-simulate, export `data/lumped/lumped_final_v01.s4p`, and record the final component table (value, tolerance, source). This is the design M5 runs the Monte-Carlo on and M6 puts in the report.
6. **Self-check before handing over:** `python -m pdn analyze data/lumped/lumped_final_v01.s4p --reference data/reference/ref_lp_pi.s4p --plot results/lumped_final.png --json results/lumped_final.json` and read PASS/FAIL/INCOMPLETE. Your report section states the result exactly as printed.
7. **Optional (only if time remains; otherwise record it as not done):** pad/footprint study. Fallback: state which parasitics were included and which were not.

**Tolerance guidance:** `python -m pdn tolerance --kind lumped --tol-l 2 --tol-c 2` shows (analytically, ideal parts) that independent +/-5 % errors on L and C leave only about 27 % of units meeting all four specs, while +/-1 % leaves 100 %. Tell M5 the real tolerances of your parts for the Monte-Carlo (section 6.4).

**Deliverables (M2):** `lumped_ideal_v01`, `lumped_real_vNN`, `lumped_final_v01` (all `.s4p` in `data/lumped/`), final component table with sources, ADS workspace/schematic screenshot in `report/figures/`, your report section.

### 6.2 M3: Microstrip Design Engineer (ADS)

**Inputs:** `python -m pdn microstrip`, calculation sheet section 6, `data/reference/ref_tline.s4p`.
**Does not do:** lumped, EM.

Steps:

1. **Substrate (decide and announce by Dec 5).** Choose the substrate and record its **real** parameters: er, h, t, tan(delta), conductivity, and where each came from (datasheet or lab/library). Justify the choice briefly (thin enough for 20 GHz, availability). Tell M4 and M5 the parameters the same day.
2. **Starting dimensions.**
   ```
   python -m pdn microstrip --er <er> --h-mm <h> --t-um <t> --tand <tand> --sigma <sigma> --json results/microstrip_calc.json
   ```
   (Omit `--tand`/`--sigma` if you do not know them; the loss is then reported "not computed", it is not guessed.) The output gives, for the 35.355 ohm and 50 ohm lines: W, eps_eff (static and with approximate dispersion), quarter-wave length, loss per quarter-wave arm, and warnings. Compare W and length with ADS LineCalc. If they differ by more than a few percent, find out why (substrate parameters, thickness, dispersion model) and write down which you trust (LineCalc/ADS takes precedence). Note that the two lines have different lengths.
3. **Ideal schematic (Dec 6).** Ideal transmission lines (impedances 35.355 ohm / 50 ohm, 90 deg at 20 GHz) between four 50 ohm ports. Export `data/ustrip/ustrip_ideal_v01.s4p` and check:
   ```
   python -m pdn analyze data/ustrip/ustrip_ideal_v01.s4p --reference data/reference/ref_tline.s4p --plot results/ustrip_ideal_v01.png
   ```
   It must match the reference to within numerical noise.
4. **Realistic model (Dec 7).** MSUB with your real substrate, MLIN lines with the dimensions from step 2, MTEE junctions, bends, losses. Export `ustrip_real_v01.s4p`. To see the loss contribution alone: `python -m pdn reference --kind tline --att-db <loss per quarter-wave from step 2> --out-dir results/loss_check`.
5. **Geometry hand-off to M4 (Dec 7 EOD, update Dec 8 EOD).** A table of every segment (name, W, L, position/orientation, bend type), the substrate parameters and the schematic file name, in `layout/geometry_vNN.md`. Bump the version when anything changes.
6. **Tune (Dec 7-8) and one retune with EM feedback (Dec 9).** Junctions and bends shift the response; tune lengths/widths with the Optimizer. Only one EM-feedback iteration is planned (section 9).
7. **Freeze (Dec 9 EOD).** Export `data/ustrip/ustrip_final_v01.s4p` and the final dimension table. Self-check:
   ```
   python -m pdn analyze data/ustrip/ustrip_final_v01.s4p --reference data/reference/ref_tline.s4p --plot results/ustrip_final.png --json results/ustrip_final.json
   ```
8. Tolerance guidance for M5: dimension and substrate tolerances (width/etching, h, er). Analytical sensitivity: `python -m pdn tolerance --kind tline --tol-z 2 --tol-len 2`.

**Deliverables (M3):** `ustrip_ideal_v01`, `ustrip_real_vNN`, `ustrip_final_v01` in `data/ustrip/`; `results/microstrip_calc.json`; substrate table with sources; dimension table; `layout/geometry_vNN.md`; schematic screenshot; your report section.

### 6.3 M4: EM and Layout Engineer (ADS Momentum)

**Inputs:** M3's `layout/geometry_vNN.md` and substrate parameters, `data/reference/ref_tline.s4p` (for the plain-line test).
**Does not do:** schematic-level design.

Steps:

1. **Dec 5-6: set-up test.** Run Momentum on a plain 50 ohm microstrip line with M3's substrate (two ports, known length). Confirm port set-up and the substrate stack. Record it as the first entry in `layout/EM_setup_v00.md` (template in `layout/README.md`). This is the same test the plan's week 0 asked for.
2. **Dec 7: layout** of the hybrid from M3's geometry v1: four ports on the ring corners/edges, reference planes at the port ends, all junctions and bends as laid out.
3. **Dec 8: coarse run** on geometry v1 (coarse mesh, 17-23 GHz, step up to 0.25 GHz with 20.000 GHz on the grid). Export `data/em/ustrip_EM_v01.s4p`. Send the result to M3 the same day (EM feedback for the Dec 9 retune).
4. **Dec 9-10 noon: final run** on geometry v2 (the frozen geometry from M3). Fine mesh. Same port numbering as section 3. Export `data/em/ustrip_EM_v02.s4p`, and for the report also the layout PNG. Fill `layout/EM_setup_vNN.md` completely from what was really used.
5. **Mesh check:** if time allows, repeat the final geometry on a second mesh density and note the change in S21, S11 and the centre frequency. If not possible, write "mesh convergence not tested" in the record and the report.
6. **Parasitic study:** only if time remains; otherwise record "not done".

**Provide to others:**

- To M5: the `.s4p` files in `data/em/` plus `layout/EM_setup_vNN.md`.
- To M6: layout PNGs in `report/figures/`, the EM section text, run times and the final mesh settings.

**Self-check:** `python -m pdn inventory data/em` (names, ports, frequency coverage), then `python -m pdn analyze data/em/ustrip_EM_v02.s4p --reference data/reference/ref_tline.s4p --plot results/ustrip_EM_v02.png`. EM results are expected to differ from the ideal reference and from the schematic. You report the differences; M5 quantifies them.

**Deliverables (M4):** `ustrip_EM_vNN.s4p` in `data/em/`, `layout/EM_setup_vNN.md`, layout files and PNGs, your report section.

### 6.4 M5: Verification and Comparison Engineer (ADS)

**Inputs:** every export; `python -m pdn analyze / compare / montecarlo / plot / inventory`.
**Does not do:** design either circuit.

Responsibilities: the common ADS testbench, Monte-Carlo runs, data exports, running the scripts, final comparison tables, and the independent cross-check of M4's EM result against M3's schematic.

1. **Dec 5: testbench and pipeline test.** Build the common 4-port S-parameter testbench (four 50 ohm ports numbered per section 3, sweep 15-25 GHz, step 0.05 GHz) and make an export of any trivial circuit with it. Put it in a scratch folder (not in `data/`), run `python -m pdn inventory <folder>` and `python -m pdn analyze <file>`. Fix the export settings until `inventory` reports no issues other than the file name. Send the working export recipe (menu steps, settings) to M2, M3 and M4 by **Dec 6 noon**. The format specification is in section 7.
2. **Dec 6-8: first checks.** As ideal files arrive, run `inventory` and `analyze` against the references and post the table to the team. Mismatched ideal files go back to their owner.
3. **Monte-Carlo set-up (agree by Dec 8).** Get the real tolerance of every component/dimension from M2 and M3 (datasheet values; if unknown, state an explicit assumption and write it in the report). Parameters: for the lumped design, tolerance on each L and C; for microstrip, line widths/lengths and substrate parameters. Use independent variation per component. Use **at least 200 trials per design** if the schematic runs fast; the fallback is 100 trials, and below 100 the report must show the 95 % interval and say the estimate is coarse. EM is not Monte-Carlo'd (consistent with the plan).
4. **Monte-Carlo export (Dec 9-10 noon).** For each trial, the values at exactly 20 GHz of S11, S22, S33, S32, S21, S31 (dB and phase in degrees), one row per trial, no frequency column, saved as `data/mc/lumped_MC_v01.csv` and `data/mc/ustrip_MC_v01.csv` (column names in section 7). Alternative: one `.s4p` per trial in a folder. Check:
   ```
   python -m pdn inventory data/mc
   python -m pdn montecarlo data/mc/lumped_MC_v01.csv --name "lumped" --md results/mc_lumped.md --json results/mc_lumped.json
   python -m pdn montecarlo data/mc/ustrip_MC_v01.csv --name "ustrip" --md results/mc_ustrip.md --json results/mc_ustrip.json
   ```
   The output gives yield per spec and overall (with a 95 % Wilson interval), mean/std/min/max and worst case of each metric. Yield is the fraction of trials meeting the spec **at 20 GHz**. A trial lacking any needed value is excluded and counted (the output says so).
5. **Final analysis (data freeze Dec 10 18:00 to Dec 10 night).** Run, with the real final files:
   ```
   python -m pdn inventory data
   python -m pdn analyze data/lumped/lumped_final_v01.s4p --reference data/reference/ref_lp_pi.s4p --plot results/final/lumped_final.png --json results/final/lumped_final.json
   python -m pdn analyze data/ustrip/ustrip_final_v01.s4p --reference data/reference/ref_tline.s4p --plot results/final/ustrip_final.png --json results/final/ustrip_final.json
   python -m pdn analyze data/em/ustrip_EM_v02.s4p --reference data/reference/ref_tline.s4p --plot results/final/ustrip_EM.png --json results/final/ustrip_EM.json
   python -m pdn compare --design lumped=data/lumped/lumped_final_v01.s4p --design ustrip=data/ustrip/ustrip_final_v01.s4p --design ustrip_EM=data/em/ustrip_EM_v02.s4p --mc lumped=data/mc/lumped_MC_v01.csv --mc ustrip=data/mc/ustrip_MC_v01.csv --size lumped="<from M2>" --size ustrip="<from M3>" --size ustrip_EM="<from M4>" --reference data/reference/ref_tline.s4p --out-dir results/final
   ```
   Use the final version numbers actually frozen (the EM file is the fine-mesh run; if only the coarse run exists, use `ustrip_EM_v01.s4p` and label it as coarse in the report). `compare` writes `comparison.md`, `comparison.json` and `comparison_overlay.png`. Size: ask each owner for the layout/footprint area (a number with unit) and enter it with `--size`; the table says "not provided" otherwise.
6. **EM vs schematic cross-check (mandatory in the plan).** Overlay M3's final schematic against M4's EM result:
   ```
   python -m pdn plot --data schematic=data/ustrip/ustrip_final_v01.s4p --data EM=data/em/ustrip_EM_v02.s4p --ref reference=data/reference/ref_tline.s4p --out results/final/schematic_vs_EM.png
   ```
   Report the differences in centre frequency (where S11 and S32 are lowest), S21/S31, imbalance, phase difference and bandwidth, from the two `analyze` outputs. Follow section 8 for discrepancies.
7. **Number check (Dec 11).** Check every number in the report draft against `results/final/` (the provenance table in `report/tracker.md`). Fix the report text, never the data.

**Deliverables (M5):** testbench (ADS) and export recipe, `data/mc/*`, `results/final/*`, `results/mc_*.md`, the EM-vs-schematic comparison, the number-check record.

### 6.5 M6: Project Manager, Documentation and Presentation

**Does not do:** technical design.

1. **Dec 4-5:** create the shared folder from this structure (it already exists in the package), confirm every member has installed the tools and run the quick start (section 2), copy the report template, open `report/tracker.md`, and fix the agreed spec thresholds (rule 4). Ask each member for days they are unavailable and put them in the tracker.
2. **Daily 15-minute sync** (fixed time; first one Dec 5): status of each tracker ID, blockers, files exported since yesterday. Update `report/tracker.md` right after.
3. **Gate checks** (replace the plan's M1 sign-off). At each gate you check these facts and nothing technical beyond them:

| Gate | Date | Condition |
|---|---|---|
| G1 Ideal models | Dec 6 EOD | `lumped_ideal_v01` and `ustrip_ideal_v01` exist, `inventory` clean, M5's `analyze` run |
| G2 Realistic models | Dec 8 EOD | `*_real_v02`, geometry v2 handed to M4, Monte-Carlo plan agreed |
| G3 Design freeze | Dec 9 EOD | `*_final_v01` exist, owners' component/dimension tables filed |
| G4 Data freeze | Dec 10 18:00 | all expected files in `data/`, `python -m pdn inventory data` has no issues for the final files (or each issue is in the issue log with a decision) |
| G5 Report numbers | Dec 11 EOD | M5's number check done |
| G6 Submission | Dec 12 | submission checklist below complete |

4. **Report assembly** (section owners in the plan): theory from `docs/M1_calculation_sheet.md` (M1), lumped (M2), microstrip (M3), EM (M4), comparison data (M5); introduction, discussion, conclusion, formatting (M6). Take figures from `results/final/*.png` (they use fixed axes so designs are comparable) and `report/figures/`. Each table/figure caption names its source file.
5. **Comparison table** for the report: `results/final/comparison.md` (S11/S22/S33, S32, S21/S31, imbalance, phase difference, excess loss, bandwidths, yield, size). Discussion points to cover: which design meets which spec; bandwidth and tolerance (lumped narrower in the ideal model; check whether the team's results agree and say so only if the data show it); loss; size; EM vs schematic; limitations (section 8).
6. **Presentation:** about one slide per message: spec and topology, theory and starting values, lumped design and result, microstrip design and result, EM verification, comparison table, tolerance/yield, conclusion and limitations. Rehearse on Dec 11 (full run-through) and Dec 12 (short, after final fixes).
7. **Submission checklist (Dec 12):** final report and slides open and PDF-exported, all figures present, no `results/example` or `examples/` content in the submission, every number has a provenance entry, issue log reflected in the limitations section, file names and the submission format per the course instructions.

---

## 7. Export specification (M2, M3, M4, M5)

Use the ADS export mechanism available in your version (writing the simulation dataset to a Touchstone file, or listing it to a CSV). M5 documents the exact steps on Dec 5. The files must satisfy this table; `python -m pdn inventory <folder>` checks it.

| Item | Requirement |
|---|---|
| Ports | 4 ports numbered as in section 3, all 50 ohm; port 4 terminated in 50 ohm by the simulator. If you must put a physical resistor on port 4, export a 3-port file (ports 1-3) and say so |
| Simulation | S-parameter, small signal, no extra ports, results referenced to 50 ohm |
| Sweep (schematics) | 15 to 25 GHz, step 0.05 GHz (201 points), includes 20.000 GHz exactly |
| Sweep (EM) | at least 17 to 23 GHz, step 0.25 GHz or finer, 20.000 GHz on the grid |
| File type | **Touchstone version 1**, `.s4p` (preferred). Real/imaginary, magnitude/angle or dB/angle all work. Frequency unit anything (Hz, MHz, GHz), but the `#` option line must exist and say `R 50` |
| Required content | S11, S22, S33, S32, S21, S31 including phase (the whole 4x4 matrix in a normal `.s4p`) |
| Frequency in CSV | column named `freq_GHz` (or `freq_MHz`, `freq_Hz`) |
| CSV columns | `freq_GHz` and for each parameter `dB(S(i,j))`+`phase(S(i,j))` (degrees), or `Sij_dB`+`Sij_deg`, or real/imag; see `README.md` |
| Monte-Carlo CSV | one row per trial, **no frequency column**, a `trial` column, then `dB(S(i,j))`,`phase(S(i,j))` for (1,1),(2,2),(3,3),(3,2),(2,1),(3,1), values at 20 GHz |
| Name | `<design>_<stage>_vNN.<ext>` with design = lumped or ustrip, stage = ideal, real, final, EM or MC, ext = s4p or csv, in `data/lumped`, `data/ustrip`, `data/em` or `data/mc` |
| Never | Touchstone 2.0 keyword files (convert to v1), screenshots, values copied by hand, files with edited numbers |

If the file is rejected, the script prints an `ERROR:` line saying what to fix (see section 11).

---

## 8. Missing data, failed specs, discrepancies

### 8.1 Missing or incomplete data

| Situation | What the scripts do | What you do |
|---|---|---|
| A required S-parameter or the phase is absent | The check shows `n/a`, the overall result is `INCOMPLETE`, the output lists "MISSING DATA" | Re-export with the missing data. If impossible by the deadline, the report says which spec could not be evaluated and why. Do not assume it passes |
| Sweep does not include 20 GHz | Error | Re-export |
| 20 GHz is not on the grid | Value is interpolated, noted in the output | Acceptable for a draft; re-export with 20.000 GHz on the grid for the final |
| Coarse grid (step over 250 MHz) | Note printed; band edges less reliable | State it in the report or re-export finer |
| Sweep ends before a band edge | Bandwidth marked with ">=" ("reaches the edge of the swept range") | Quote it as a lower bound or re-export wider |
| A deliverable was not completed (for example no EM run) | Not applicable | The report says "not completed", the tracker says DESCOPED with the reason; nothing is substituted. See the fallbacks in section 9.3 |
| Monte-Carlo with few trials | Warning, interval widened | Report the interval and call the estimate coarse |

### 8.2 A spec fails

1. Confirm the file and version are the intended ones (`inventory`) and that port numbering is right (`analyze` prints warnings about suspicious numbering).
2. Report it as FAIL with the printed value and margin, and the bandwidth line ("0 (spec not met at f0)" if applicable).
3. The owner may retune before the design freeze (Dec 9) using ADS. After the freeze, a failing spec is reported as is, with a short, honestly labelled explanation (a measured cause only if the owner tested it; otherwise "likely cause, not verified").
4. Do not loosen the threshold, and do not drop the failing design from the comparison.

### 8.3 Differences between results (ideal vs reference, schematic vs EM, lumped vs microstrip)

Procedure, in this order, by the owner of the result with M5's help:

1. **Mechanical causes first:** wrong file version, wrong port numbering, units, missing 20 GHz grid point (`inventory`, `analyze` warnings).
2. **Compare with the reference:** `python -m pdn analyze <file> --reference <ref>` prints the difference at 20 GHz for S11, S32, S21, S31, phase difference, imbalance. The reference is ideal and lossless: losses make S21/S31 lower than -3.01 dB and, together with parasitics, move the match; that is expected, not an error. An **ideal** schematic should agree with the reference to numerical noise; if not, it contains a schematic error.
3. **Identify what the model contains that the reference does not** (Q, loss, MTEE/bend effects, substrate dispersion, pads, EM coupling). State differences you did not test as hypotheses.
4. **Document** the difference quantitatively (values from the `analyze` outputs; for schematic vs EM include the shift of the match minimum frequency) in the issue log and the report discussion.
5. Suggested investigation triggers (a team convention, not a spec): between a schematic and its EM result, investigate and discuss any shift of the match/isolation minimum of more than 1 % of the frequency (0.2 GHz), a change of S21 or S31 of more than 0.5 dB, or a change of the imbalance or phase result from PASS to FAIL.

### 8.4 How to word results

Use: "Simulated in ADS (file `ustrip_final_v01.s4p`, version date): S11 = -23.4 dB at 20 GHz (spec: below -20 dB), PASS." Do not write "measured". Do not write "verified" for something that was not independently checked. For the analytical reference say "analytical model". If a number is an assumption, label it "assumed".

---

## 9. Schedule: Friday Dec 4 to Saturday Dec 12, 2026

Calendar days (weekends included). If a member is unavailable on a day, tell M6 on Dec 5 so that tasks are moved at the first sync. "EOD" = end of the team's working day, to be fixed by M6. Dec 11 and 12 are reserved for final integration, critical fixes, rehearsal and submission; **no new design work starts after Dec 10.**

### 9.1 Day-by-day

| Date | M1 | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|
| **Fri Dec 4** | Finish package, tests passing | Read this guide when received | Read guide; list candidate substrates | Read guide | Read guide | Set up folders and tracker |
| **Sat Dec 5** | **HANDOFF of package v1 (D0)**; no further design involvement | Install (section 2); ADS set-up; start values from `values` | **D2 substrate chosen and announced**; `microstrip` run | Install; ADS Momentum set-up | Install; **testbench and export pipeline test (D3)** | **D1** structure/template; first sync; fix spec thresholds |
| **Sun Dec 6** | - | **D4 `lumped_ideal_v01`** | **D5 `ustrip_ideal_v01`** | **D9 plain-line EM test** | Export recipe to all by noon; **D6 first `analyze`** of ideal files | G1 gate; tracker |
| **Mon Dec 7** | - | **D7 `lumped_real_v01`** | **D8 `ustrip_real_v01`**, geometry v1 to M4 | Layout from geometry v1 | Collect tolerances from M2/M3 | Report skeleton, intro and theory text from the calculation sheet |
| **Tue Dec 8** | - | **D11** tuned `lumped_real_v02` | **D11** tuned `ustrip_real_v02`, geometry v2 | **D10** coarse EM run, result to M3 | **D12** Monte-Carlo set-up | G2 gate; design chapters started |
| **Wed Dec 9** | - | **D13** `lumped_final_v01`, final table (EOD) | Retune with EM feedback; **D13** `ustrip_final_v01`, final tables (EOD) | Fine EM run on geometry v2 starts | Monte-Carlo run on both designs begins | G3 gate (design freeze) |
| **Thu Dec 10** | - | Section draft (numbers from files only) | Section draft | **D14** `ustrip_EM_v02` (fine) by noon; section draft | **D15** MC exports by noon; **D17** final `analyze`/`compare` after data freeze | **D16 data freeze 18:00** (G4); report draft v1 started from `results/final` |
| **Fri Dec 11** | Theory-section proofread only (optional, text of the calculation sheet) | Review own section in the assembled report; critical fixes only | same | same | **D20** number check against `results/final`; EM-vs-schematic text | **D18** report draft v1 by noon; **D19** slides, rehearsal 1; G5 gate |
| **Sat Dec 12** | - | Final proofread of own section | same | same | Final plots/tables check | **D21** final report and slides, rehearsal 2, submission (G6) |

### 9.2 Milestones with dependencies

| ID | Milestone | Owner | Depends on |
|---|---|---|---|
| D0 | Package released and installed | M1, M6 | none |
| D1 | Folders and report template | M6 | none |
| D2 | Substrate with real parameters | M3 | none |
| D3 | Export pipeline verified | M5 | D0 |
| D4 | `lumped_ideal_v01` | M2 | D0, D3 recipe |
| D5 | `ustrip_ideal_v01` | M3 | D0, D2, D3 recipe |
| D6 | First `analyze` of ideal files | M5 | D4, D5 |
| D7 | `lumped_real_v01` | M2 | D4, D6 |
| D8 | `ustrip_real_v01` and geometry v1 | M3 | D5, D6 |
| D9 | Momentum plain-line test | M4 | D2 |
| D10 | Coarse EM run | M4 | D8, D9 |
| D11 | Tuned versions, geometry v2 | M2, M3 | D7, D8 |
| D12 | Monte-Carlo set-up and tolerance assumptions | M5 with M2, M3 | D7, D8 |
| D13 | Final schematics frozen | M2, M3 | D10 (EM feedback for M3), D11 |
| D14 | Fine EM `ustrip_EM_v02` (coarse run was `v01`) | M4 | D13 (geometry v2) |
| D15 | Monte-Carlo exports | M5 | D12, D13 |
| D16 | Data freeze | all | D13-D15 |
| D17 | `results/final` | M5 | D16 |
| D18 | Report draft v1 | M6 with owners | D17 |
| D19 | Slides and rehearsal 1 | M6 | D17 |
| D20 | Report number check | M5 | D18 |
| D21 | Final report, slides, rehearsal 2, submission | M6 | D20 |

The tracker in `report/tracker.md` repeats this table with status columns.

### 9.3 Risks and fallbacks (nothing is dropped silently)

| Risk | Likelihood and effect | Fallback (must be written in the report) |
|---|---|---|
| Eight days is too short for the plan's four weeks | Certain | Reduced scope below; every reduction is listed in the report's limitations |
| EM run too long | Likely | Coarse-mesh run for iteration; the single fine run only on frozen geometry; frequency range 17-23 GHz; if the fine run cannot finish by Dec 10 noon, report the coarse-mesh result labelled "coarse mesh, not converged" and say so |
| No EM result at all | Possible | Report "EM verification not completed"; the comparison is schematic-only; no values are substituted |
| ADS license/seat shortage | Possible | M6 publishes a seat schedule on Dec 5; batch runs overnight (EM Dec 9 night) |
| Lumped design fails a spec after parasitics | Possible | Report FAIL honestly with margins; show what was tried |
| Microstrip junction shifts the response | Likely | One EM-feedback retune (Dec 9); then freeze |
| Monte-Carlo too slow | Possible | Reduce to 100 trials (not below) and show the 95 % interval; state the trial count |
| Export format mismatch | Likely on Dec 5-6 | The Dec 5 pipeline test (D3); `inventory` finds the problem; CSV fallback in section 7 |
| Tool bug suspected | Unlikely | Reproduce with the shortest command and a small file, record it in the issue log, report to M1 via M6; meanwhile follow the manual route of recording the ADS-side numbers explicitly labelled "ADS readout, not script-verified" |
| Member unavailable | Possible | M6 reassigns within the same role boundaries (for example M5 takes over a deferred export) and logs it |

Plan items that are compressed:

| Plan item | Status in this schedule |
|---|---|
| Ideal, real-component, tuned, final lumped design (M2) | Kept |
| Pad/footprint study (M2) | Optional; recorded "not done" if skipped |
| Substrate choice, LineCalc, MTEE/bend models, loss, tuning (M3) | Kept; EM-feedback retune limited to one iteration |
| Momentum layout and runs (M4) | Kept; mesh convergence reduced to a second mesh density on the final geometry if time allows |
| Parasitic study (M4) | Optional; recorded "not done" if skipped |
| Monte-Carlo/yield on both designs (M5) | Kept; at least 200 trials, fallback 100 |
| Comparison tables and plots (M5) | Kept |
| Optional ADS automation scripting | Dropped (not needed) |
| M1 validation memo and gate sign-offs | Replaced by sections 8 and 10 |

---

## 10. Changes to the plan (so nothing is hidden)

* **Timeline:** the plan's four weeks are compressed into the 8-day schedule of section 9.
* **M1 scope:** M1 delivers theory, analytical calculations, scripts and documentation (done on Dec 5). The plan's "M1 validates M2 and M3 results", "M1 explains EM vs schematic differences" and "M1 signs off numbers" items are **not** done by M1. They are replaced by: (a) each of M2/M3 comparing their ideal schematic with the analytical reference using `analyze --reference` (section 6.1, 6.2); (b) M5 running the common scripts on every final file and the EM-vs-schematic cross-check (already in the plan); (c) the difference procedure in section 8.3; (d) M6's gate checks of facts (section 6.5). The owners of each design remain responsible for their results.
* **Theory section:** M1's calculation sheet (`docs/M1_calculation_sheet.md`) is the source of the report's theory chapter.
* **Everything else** (roles of M2-M6, tools, deliverables, comparison metrics, report section ownership) is as in the original plan.

---

## 11. Cheat sheet and troubleshooting

### Commands (run from the project root)

```
python -m pdn values
python -m pdn microstrip --er <er> --h-mm <h> [--t-um <t>] [--tand <tand>] [--sigma <S/m>] [--json file]
python -m pdn reference --kind tline|lp-pi|hp-pi|lp-t|hp-t [--q-l Q] [--q-c Q] [--att-db A] --out-dir <dir>
python -m pdn inventory <folder>
python -m pdn analyze <file> [--reference <ref>] [--plot out.png] [--json out.json] [--freq-unit GHz]
python -m pdn montecarlo <csv | folder | glob> [--name N] [--md out.md] [--json out.json]
python -m pdn compare --design NAME=FILE ... [--mc NAME=SRC ...] [--size NAME=TEXT ...] [--reference REF] --out-dir <dir>
python -m pdn plot --data NAME=FILE ... [--ref NAME=FILE] --out out.png [--fmin-ghz 16 --fmax-ghz 24]
python -m pdn tolerance --kind lumped|tline [--tol-l 2 --tol-c 2 | --tol-z 2 --tol-len 2] [--n 1000 --seed 1]
```

All commands accept `--f0-ghz`, `--match-db`, `--isolation-db`, `--imbalance-db`, `--phase-tol-deg` where they evaluate specs. Do not change them unless the team agreed (rule 4).

### Error messages

| Message | Cause | Fix |
|---|---|---|
| `missing '# ...' option line` | Touchstone file without option line | Re-export, or add a line like `# GHz S RI R 50` that matches the data |
| `Touchstone 2.0 keyword lines are not supported` | File is version 2.0 | Export version 1.0 |
| `... is not a multiple of ... expected for a 4-port file` | File extension (.s4p) does not match the content | Check the port count and the extension |
| `frequency unit is probably wrong` | CSV `freq` values like 20 read as Hz | Name the column `freq_GHz` or pass `--freq-unit GHz` |
| `no frequency column` | Per-trial table given to `analyze` | Use `montecarlo` for per-trial tables |
| `has a frequency column. A per-trial table must contain only values at the design frequency` | Sweep given as Monte-Carlo source | Export per-trial values at 20 GHz, or one file per trial in a folder |
| `data covers ... and does not include 20 GHz` | Sweep misses f0 | Re-export |
| `no S-parameter columns recognised` | Headers not understood | Rename to `dB(S(2,1))`/`phase(S(2,1))` or `S21_dB`/`S21_deg` |
| `INCOMPLETE` in the result | Missing S-parameter or phase | See section 8.1 |
| Warnings about port numbering | S21 or S31 very low, or S32/S41 larger than the outputs | Check the port numbers in the schematic or layout against section 3 |
| `ModuleNotFoundError: pdn` | Not in the project root | `cd` to the folder containing `pdn/` |
