"""pdn - analytical reference model and post-processing tools for the
20 GHz quadrature (90 deg) branch-line hybrid power-division network.

Port convention used everywhere in this package (Pozar branch-line coupler):
  port 1 = input, port 2 = "through" output (S21 = -j/sqrt2, -90 deg),
  port 3 = "coupled" output (S31 = -1/sqrt2, -180 deg), port 4 = isolated port
  (terminated in 50 ohm).  Arms: 1-2 and 3-4 are Z0/sqrt2, 2-3 and 4-1 are Z0.
"""
__version__ = "1.0"
