# Power Division Network: Project Plan (Team of 6, ADS-Based)

> **Update (Dec 4, 2026):** the final deadline is Dec 12, 2026, so the 4-week timeline in section 4 is replaced by the 8-day schedule in `TEAM_GUIDE.md`. M1's scope is theory, analytical calculations, scripts and documentation only; the M1 "validation" duties in this plan are replaced by the self-check/cross-check procedure in `TEAM_GUIDE.md`. The rest of this plan (roles, tools, deliverables, risks) is unchanged.

**Frequency:** 20 GHz | **Topology:** 2-way quadrature (90°) branch-line hybrid | **Reference impedance:** 50 Ω | **Core tool:** Keysight ADS

## 1. Goal and Pass Targets

Design the divider twice in ADS (**lumped** and **microstrip**), then compare them with results and comments.

| Spec | Pass target (proposed) |
|---|---|
| Input/output matching (S11, S22, S33) | < -20 dB at 20 GHz |
| Isolation between outputs (S32) | < -20 dB |
| Equal power division | \|S21\| ≈ \|S31\| ≈ -3 dB, imbalance < 0.5 dB |
| Orthogonal phase | ∠S21 − ∠S31 = 90° ± 2° |

Why this topology: a Wilkinson gives 0° between outputs; the branch-line hybrid gives matching, isolation, equal split and 90° together (port 4 terminated in 50 Ω).

## 2. Tools

| Need | Tool | Used by |
|---|---|---|
| Schematic and S-parameter simulation | **ADS** (S-parameter sim, ideal and real component models) | M2, M3, M5 |
| Microstrip dimensions | **ADS LineCalc**, `MSUB`, `MLIN`, `MTEE`, bends | M3 |
| Tuning and optimization | **ADS Tuner/Optimizer** | M2, M3 |
| Tolerance and yield | **ADS Monte Carlo/Yield analysis** | M5 |
| EM verification and layout | **ADS Momentum** | M4 |
| Analytical reference and post-processing code | **Python or MATLAB** (scripts only, no ADS GUI) | M1 |

**Data hand-off between ADS users and M1:** ADS users export results as Touchstone (`.s4p`) or CSV with the agreed naming scheme (`design_stage_version`, for example `ustrip_EM_v02.s4p`). M1's scripts read these files, so M1 never needs to open ADS.

## 3. Roles (non-overlapping)

| # | Role | Owns | Does NOT do |
|---|---|---|---|
| **M1 (you)** | **Analytical and Programming Lead** | Derivations, ideal S-parameters, all component and line values, closed-form estimates, analytical validation, plus **all code**: reference model, post-processing scripts for ADS-exported data (metrics, plots, comparison data), tolerance/statistics scripts on exported data | Operating ADS, designing the circuits in ADS |
| **M2** | **Lumped Design Engineer (ADS)** | Lumped schematic: ideal, then finite-Q and parasitic models, tuning, standard-value selection | Microstrip, EM |
| **M3** | **Microstrip Design Engineer (ADS)** | Substrate choice and justification, LineCalc, microstrip schematic with T-junction and bend models, loss modelling, tuning | Lumped, EM |
| **M4** | **EM and Layout Engineer (ADS Momentum)** | Layouts, Momentum simulations, mesh and port setup, EM vs schematic comparison, parasitic study | Schematic-level design |
| **M5** | **Verification and Comparison Engineer (ADS)** | Common ADS testbench and output equations, Monte Carlo/yield runs on both designs, data exports, runs M1's scripts, comparison tables | Designing either circuit |
| **M6** | **Project Manager, Documentation and Presentation** | Schedule, shared folder and ADS workspace conventions, figure standards, report assembly, slides, rehearsal, references | Technical design |

Mandatory cross-checks: M2 and M3 results are validated by M1's reference model; M4 EM results are compared against M3's schematic by M5.

## 4. Timeline (about 4 weeks, scale to your deadline)

| Week | M1 | M2 | M3 | M4 | M5 | M6 |
|---|---|---|---|---|---|---|
| **0 (days 1-2)** | **Release preliminary value table** | ADS workspace and library setup | Shortlist substrates, ADS setup | ADS Momentum test on a plain 50 Ω line | Testbench skeleton | Repo, schedule, report template |
| **1** | Full derivations, reference model script, import/metric script v1 | Ideal lumped schematic matches M1 curves | Ideal line schematic matches M1 curves; LineCalc dimensions | Momentum mesh and port setup | Testbench and output equations finished | Outline, intro and theory drafts from M1 |
| **2** | Validate lossy/real-component results; analytical Q and tolerance estimates; tolerance scripts | Real-component model and tuning | Realistic microstrip model and tuning | Full-wave runs of microstrip layout | Monte Carlo/yield on both designs | Collect figures, draft design chapters |
| **3** | Explain EM vs schematic differences analytically; sign off numbers | Final lumped design and pad/footprint study | Retune with EM feedback | EM runs of final design; mesh convergence | Final comparison tables and plots | Draft comparison and discussion |
| **4** | Final proofreading of theory and numbers | Support fixes | Support fixes | Support fixes | Final plots | Final report, slides, rehearsal |

## 5. M1 Work Package: Analytical and Programming

**Analytical**
1. **Topology justification** and even-odd mode analysis of the symmetric 4-port; show S11 = S41 = 0, \|S21\| = \|S31\| = 1/√2, 90° phase difference.
2. **Ideal values** (Z0 = 50 Ω): series arms Z0/√2 ≈ 35.36 Ω, shunt arms 50 Ω, all 90° at 20 GHz.
3. **Lumped equivalents** via π-sections: L = Zc/ω, C = 1/(ωZc), ω = 2π·20 GHz. Preliminary values to verify:
   - 35.36 Ω arm: L ≈ 281 pH, C ≈ 225 fF
   - 50 Ω arm: L ≈ 398 pH, C ≈ 159 fF
   - Combined shunt capacitance at each corner node ≈ 384 fF
   - Compare with the alternative lumped form (high-pass/T-network) and state the trade-off.
4. **Microstrip equations:** W/h for 35.36 Ω and 50 Ω, εeff, λg/4 length for the chosen substrate (after M3 proposes it); these cross-check LineCalc.
5. **Closed-form estimates:** bandwidth for -20 dB match and isolation, sensitivity to component and dimension errors, effect of finite Q on insertion loss.
6. **Reference curves** (S-parameters vs frequency) as a data file for everyone to compare against.
7. **Validation memo:** pass or fail for each member's result against the reference, with the reason for any gap.

**Programming (no ADS GUI needed)**

8. **Reference model script:** closed-form S-parameters for the ideal, lossy-line and finite-Q cases.
9. **Post-processing script:** reads ADS-exported Touchstone/CSV and computes match, isolation, amplitude imbalance, phase difference and bandwidths; produces plots with fixed axes for both designs.
10. **Statistics scripts:** analytical tolerance sensitivity, plus processing of M5's exported Monte Carlo data (yield, spread, worst case).
11. **Overlay script:** schematic vs EM vs reference curves in one plot for the report.
12. **Optional ADS automation:** if the team has the ADS Python/AEL scripting interface, M1 writes sweep or export automation scripts that M5 runs.

Keep scripts small, documented in a one-page README, and tagged v1 by week 1.

## 6. Task Dependencies

| Task | Depends on | Unblocks |
|---|---|---|
| Preliminary values (M1) | Spec table | M2, M3 start designs |
| Reference curves (M1) | Derivations | M2, M3, M5 model checks |
| Substrate proposal (M3) | None | M1 microstrip equations, M4 geometry |
| Ideal ADS schematics (M2, M3) | M1 values | Real-component and realistic models |
| Realistic schematics (M2, M3) | Ideal models validated by M1 | M4 EM runs, M5 yield runs |
| Post-processing script v1 (M1) | Export naming agreed with M5 | Plots and metrics for everyone |
| EM runs (M4) | M3 geometry, M4 mesh setup | M3 retune, M5 comparison |
| Yield and comparison (M5) | Final schematics, EM data, M1 scripts | M6 discussion |
| Report and slides (M6) | All of the above | Delivery |

Rule: nobody waits idle. While M1 finishes derivations, M2-M5 do ADS setup and skeletons in weeks 0-1.

## 7. Deliverables

- [ ] Hand-analysis note with derivations, value tables and reference curves (M1)
- [ ] Reference model, post-processing and statistics scripts with README (M1)
- [ ] Analytical validation memo (M1)
- [ ] Lumped ADS design: schematic, values, results (M2)
- [ ] Microstrip ADS design: substrate, dimensions, schematic, results (M3)
- [ ] Momentum EM results and layout files (M4)
- [ ] ADS testbench, Monte Carlo/yield results, comparison tables (M5)
- [ ] Final report and presentation (M6, with section reviews by owners)

**Comparison table (same metrics for both designs):** S11/S22/S33, S32, \|S21\|/\|S31\|, imbalance, phase difference, extra insertion loss, match and isolation bandwidth, tolerance yield, size.

**Report section ownership:** theory (M1), lumped (M2), microstrip (M3), EM (M4), comparison data (M5), introduction, discussion, conclusion and formatting (M6).

## 8. Risks

| Risk | Mitigation |
|---|---|
| ADS model and hand analysis disagree | M1 reference curves; debug before moving on |
| Lumped parasitics detune response | Include Q and parasitics early; re-simulate standard values |
| Microstrip T-junctions shift the response | `MTEE` models, optimizer retune, confirm in Momentum |
| Long Momentum runs | Coarse mesh for trials, fine mesh for final; start EM in week 1-2 |
| ADS license or seats limited for 4 people | M6 builds a seat schedule; M5 and M4 batch runs |
| Export format mismatch with M1 scripts | Naming and format agreed in week 0; M1 tests on a sample file |
| M1 becomes a bottleneck | Preliminary values on day 2; scripts v1 by week 1; validation in rolling batches |

## 9. Meetings

15-min daily sync; 45-min weekly gate review (M6 chairs; each phase gate requires M1 validation of the relevant numbers).
