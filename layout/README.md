# layout/

M4 puts layout files and the EM setup record here (file formats are whatever ADS produces; also export a PNG of the layout).
Copy the table below into `layout/EM_setup_vNN.md` for every EM run and fill it in from the real run; leave a field "not recorded" rather than guess.

| Field | Value |
|---|---|
| EM file (`data/em/...`) and date | |
| Geometry source (M3 file/version) | |
| Substrate stack (er, h, t, tand, sigma as used in Momentum) | |
| Port type, reference planes, de-embedding | |
| Frequency plan (start, stop, step / adaptive) | |
| Mesh settings (cells/wavelength, edge mesh, etc.) | |
| Run time and result of the finer-mesh check (if done) | |
| Known differences from the schematic model | |
