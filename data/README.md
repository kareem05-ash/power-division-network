# data/

| Folder | Content | Who writes | Naming |
|---|---|---|---|
| `reference/` | Analytical reference curves (provided by M1: `ref_tline`, `ref_lp_pi`, `ref_hp_pi`, `.s4p/.csv/.png`) | M1 (do not edit) | fixed |
| `lumped/` | Lumped-design exports from ADS | M2 | `lumped_<stage>_vNN.s4p` |
| `ustrip/` | Microstrip schematic exports from ADS | M3 | `ustrip_<stage>_vNN.s4p` |
| `em/` | Momentum EM exports | M4 | `ustrip_EM_vNN.s4p` |
| `mc/` | Monte-Carlo exports | M5 | `lumped_MC_vNN.csv`, `ustrip_MC_vNN.csv` (or `..._runNNN.s4p` per trial) |

`<stage>` is one of `ideal`, `real`, `final`; `NN` is a two-digit version (`v01`, `v02`, ...). Never overwrite an exported file: write a new version. Check with `python -m pdn inventory data`. Do NOT put example or invented data here.
