"""Reading/writing S-parameter data: Touchstone v1 (.s2p/.s3p/.s4p) and CSV.

The `Sweep` object is the common currency of all analysis code.  Frequencies are always in Hz.
"""
from __future__ import annotations

import csv
import io
import math
import os
import re
from dataclasses import dataclass, field

import numpy as np


class DataError(ValueError):
    """Raised for unreadable / inconsistent / implausible input data (message is user-facing)."""


@dataclass
class Sweep:
    freq: np.ndarray                      # Hz, ascending
    s: dict                               # (i, j) 1-based -> complex ndarray (nf,)
    z0: float = 50.0
    name: str = ""
    source: str = ""
    mag_only: set = field(default_factory=set)   # keys whose phase is unknown (magnitude only)
    notes: list = field(default_factory=list)

    def has(self, i, j):
        return (i, j) in self.s

    def has_phase(self, i, j):
        return (i, j) in self.s and (i, j) not in self.mag_only

    @property
    def nports(self):
        return max((max(k) for k in self.s), default=0)

    @classmethod
    def from_matrix(cls, freq, smat, name="", source="", z0=50.0):
        n = smat.shape[-1]
        s = {(i + 1, j + 1): np.asarray(smat[:, i, j], complex) for i in range(n) for j in range(n)}
        return cls(np.asarray(freq, float), s, z0, name, source)

    def to_matrix(self):
        n = self.nports
        out = np.full((self.freq.size, n, n), np.nan + 0j)
        for (i, j), v in self.s.items():
            out[:, i - 1, j - 1] = v
        return out

    def at(self, f0, tol_hz=1e3):
        """Single-frequency Sweep at f0.  Exact grid point if within tol_hz, otherwise linear
        interpolation of the complex values (flagged in .notes).  Raises DataError outside the data range."""
        f = self.freq
        if f0 < f[0] - tol_hz or f0 > f[-1] + tol_hz:
            raise DataError(f"{self.name or self.source}: data covers {f[0]/1e9:.4g}-{f[-1]/1e9:.4g} GHz "
                            f"and does not include {f0/1e9:.4g} GHz")
        k = int(np.argmin(np.abs(f - f0)))
        notes = list(self.notes)
        if abs(f[k] - f0) <= tol_hz:
            s = {key: v[k:k + 1] for key, v in self.s.items()}
        else:
            hi = int(np.searchsorted(f, f0))
            lo = hi - 1
            t = (f0 - f[lo]) / (f[hi] - f[lo])
            s = {}
            for key, v in self.s.items():
                if key in self.mag_only:
                    s[key] = np.array([(1 - t) * v[lo].real + t * v[hi].real]) + 0j
                else:
                    s[key] = np.array([(1 - t) * v[lo] + t * v[hi]])
            notes.append(f"value at {f0/1e9:.6g} GHz interpolated between grid points "
                         f"{f[lo]/1e9:.6g} and {f[hi]/1e9:.6g} GHz")
        return Sweep(np.array([f0]), s, self.z0, self.name, self.source, set(self.mag_only), notes)


# ============================================================================ Touchstone
_UNIT = {"HZ": 1.0, "KHZ": 1e3, "MHZ": 1e6, "GHZ": 1e9, "THZ": 1e12}


def _nports_from_name(path):
    m = re.search(r"\.s(\d+)p$", str(path), re.I)
    if not m:
        raise DataError(f"{path}: not a Touchstone file name (.sNp)")
    return int(m.group(1))


def read_touchstone(path) -> Sweep:
    """Read a Touchstone v1 file (.s2p/.s3p/.s4p; any option line: Hz/kHz/MHz/GHz, RI/MA/DB, R z0)."""
    n = _nports_from_name(path)
    unit, fmt, z0, have_opt = 1e9, "MA", 50.0, False
    tokens = []
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            line = line.split("!", 1)[0].strip()
            if not line:
                continue
            if line.startswith("["):
                raise DataError(f"{path}: Touchstone 2.0 keyword lines are not supported; export as version 1.0")
            if line.startswith("#"):
                parts = line[1:].upper().split()
                have_opt = True
                i = 0
                while i < len(parts):
                    p = parts[i]
                    if p in _UNIT:
                        unit = _UNIT[p]
                    elif p in ("RI", "MA", "DB"):
                        fmt = p
                    elif p == "R" and i + 1 < len(parts):
                        z0 = float(parts[i + 1])
                        i += 1
                    elif p not in ("S",):
                        raise DataError(f"{path}: only S-parameter Touchstone files are supported (option '{p}')")
                    i += 1
                continue
            try:
                tokens.extend(float(x) for x in line.replace(",", " ").split())
            except ValueError as e:
                raise DataError(f"{path}: non-numeric data line: {line[:60]!r}") from e
    if not have_opt:
        # Touchstone default is GHz S MA R 50 - state it explicitly rather than guess silently
        raise DataError(f"{path}: missing '# ...' option line (units/format); cannot interpret data")
    rec = 1 + 2 * n * n
    if len(tokens) == 0 or len(tokens) % rec:
        raise DataError(f"{path}: {len(tokens)} numbers is not a multiple of {rec} expected for a {n}-port file")
    arr = np.array(tokens).reshape(-1, rec)
    freq = arr[:, 0] * unit
    a, b = arr[:, 1::2], arr[:, 2::2]
    if fmt == "RI":
        v = a + 1j * b
    elif fmt == "MA":
        v = a * np.exp(1j * np.radians(b))
    else:
        v = 10 ** (a / 20) * np.exp(1j * np.radians(b))
    s = {}
    for k in range(n * n):
        if n == 2:                      # 2-port order is S11 S21 S12 S22
            i, j = [(1, 1), (2, 1), (1, 2), (2, 2)][k]
        else:                           # N>2: row-major S11 S12 S13 ...
            i, j = k // n + 1, k % n + 1
        s[(i, j)] = v[:, k]
    if np.any(np.diff(freq) <= 0):
        raise DataError(f"{path}: frequencies are not strictly increasing")
    sw = Sweep(freq, s, z0, os.path.basename(str(path)), str(path))
    _check_freq(sw)
    return sw


def write_touchstone(path, freq, smat, comments=(), z0=50.0, fmt="RI"):
    """Write (nf,n,n) S data as Touchstone v1, GHz, RI by default."""
    n = smat.shape[-1]
    if n == 2:
        order = [(0, 0), (1, 0), (0, 1), (1, 1)]
    else:
        order = [(i, j) for i in range(n) for j in range(n)]
    with open(path, "w", encoding="utf-8") as fh:
        for c in comments:
            fh.write(f"! {c}\n")
        fh.write(f"# GHz S {fmt} R {z0:g}\n")
        for k, f in enumerate(freq):
            vals = []
            for i, j in order:
                z = smat[k, i, j]
                if fmt == "RI":
                    vals += [z.real, z.imag]
                else:
                    vals += [abs(z), math.degrees(math.atan2(z.imag, z.real))]
            fields = [f"{f/1e9:.9g}"] + [f"{x:.9g}" for x in vals]
            if n == 2:
                fh.write(" ".join(fields) + "\n")
            else:
                per = 2 * n
                fh.write(" ".join(fields[:1 + per]) + "\n")
                for r in range(1, n):
                    fh.write("  " + " ".join(fields[1 + per * r:1 + per * (r + 1)]) + "\n")


# ============================================================================ CSV
_FREQ_UNITS = {"thz": 1e12, "ghz": 1e9, "mhz": 1e6, "khz": 1e3, "hz": 1.0}
_PAT_FN = re.compile(r"^(?P<kind>db|mag|abs|phase|ang|angle|real|imag|re|im)\(?s\(?(?P<i>\d)[,_]?(?P<j>\d)\)?\)?$")
_PAT_SX = re.compile(r"^s\(?(?P<i>\d)[,_]?(?P<j>\d)\)?[_\-]?(?P<kind>db|mag|abs|deg|phase|ang|angle|real|imag|re|im)$")
_KIND = {"db": "db", "mag": "mag", "abs": "mag", "phase": "ph", "ang": "ph", "angle": "ph", "deg": "ph",
         "real": "re", "re": "re", "imag": "im", "im": "im"}


def _norm(h):
    return re.sub(r"[\s\[\]\"']", "", h.strip().lower())


def _parse_header(headers):
    """Return (freq_col, freq_unit_or_None, {(i,j): {kind: col}}, other_cols)."""
    fcol, funit, cols, other = None, None, {}, {}
    for c, h in enumerate(headers):
        n = _norm(h)
        if n.startswith("freq") and fcol is None:
            fcol = c
            for u in ("thz", "ghz", "mhz", "khz", "hz"):
                if re.search(rf"(?:^|[_\(\)\-\/]|freq){u}(?:$|[_\(\)\-])", n):
                    funit = u
                    break
            continue
        m = _PAT_FN.match(n) or _PAT_SX.match(n)
        if m:
            cols.setdefault((int(m["i"]), int(m["j"])), {})[_KIND[m["kind"]]] = c
        else:
            other[n] = c
    return fcol, funit, cols, other


def _split(line, delim):
    """Split on delim outside parentheses and double quotes (so unquoted dB(S(1,1)) headers survive)."""
    out, cur, depth, inq = [], [], 0, False
    for ch in line:
        if ch == '"':
            inq = not inq
        elif not inq and ch == "(":
            depth += 1
        elif not inq and ch == ")":
            depth = max(0, depth - 1)
        if ch == delim and depth == 0 and not inq:
            out.append("".join(cur).strip().strip('"'))
            cur = []
        else:
            cur.append(ch)
    out.append("".join(cur).strip().strip('"'))
    return out


def _read_table(path):
    with open(path, "r", encoding="utf-8-sig", errors="replace") as fh:
        lines = [ln for ln in fh.read().splitlines() if ln.strip() and not ln.lstrip().startswith(("#", "!", "%"))]
    if len(lines) < 2:
        raise DataError(f"{path}: no data rows")
    best = max((",", ";", "\t"), key=lambda d: len(_split(lines[0], d)))
    if len(_split(lines[0], best)) == 1:
        best = None                                   # whitespace separated
    rows = [_split(ln, best) if best else ln.split() for ln in lines]
    return [h.strip() for h in rows[0]], rows[1:]


def _build_complex(cols, data, phase_unit, path):
    s, mag_only = {}, set()
    for key, kinds in cols.items():
        if "db" in kinds:
            mag = 10 ** (data[:, kinds["db"]] / 20)
        elif "mag" in kinds:
            mag = data[:, kinds["mag"]]
        else:
            mag = None
        if "ph" in kinds and mag is not None:
            ph = data[:, kinds["ph"]]
            s[key] = mag * np.exp(1j * (np.radians(ph) if phase_unit == "deg" else ph))
        elif "re" in kinds and "im" in kinds:
            s[key] = data[:, kinds["re"]] + 1j * data[:, kinds["im"]]
        elif mag is not None:
            s[key] = mag + 0j
            mag_only.add(key)
        else:
            raise DataError(f"{path}: column(s) for S{key[0]}{key[1]} incomplete (need dB/mag [+ phase] or real+imag)")
    return s, mag_only


def read_csv(path, freq_unit=None, phase_unit="deg", z0=50.0) -> Sweep:
    """Read a frequency-sweep CSV.  See README 'CSV format' for the accepted header names."""
    headers, rows = _read_table(path)
    fcol, hunit, cols, _ = _parse_header(headers)
    if fcol is None:
        raise DataError(f"{path}: no frequency column (header must start with 'freq', e.g. freq_GHz)")
    if not cols:
        raise DataError(f"{path}: no S-parameter columns recognised in header {headers}")
    unit = (freq_unit or hunit or "hz").lower()
    if unit not in _FREQ_UNITS:
        raise DataError(f"unknown frequency unit {unit!r}")
    try:
        data = np.array([[float(x) for x in r] for r in rows])
    except ValueError as e:
        raise DataError(f"{path}: non-numeric cell in data rows ({e})") from e
    if data.shape[1] != len(headers):
        raise DataError(f"{path}: rows have {data.shape[1]} columns but header has {len(headers)}")
    freq = data[:, fcol] * _FREQ_UNITS[unit]
    if np.any(np.diff(freq) <= 0):
        raise DataError(f"{path}: frequencies are not strictly increasing (is this a Monte-Carlo table? "
                        f"use the montecarlo command)")
    s, mag_only = _build_complex(cols, data, phase_unit, path)
    sw = Sweep(freq, s, z0, os.path.basename(str(path)), str(path), mag_only)
    if hunit is None and freq_unit is None:
        sw.notes.append("frequency unit not in header; assumed Hz")
    _check_freq(sw)
    return sw


def read_trials_csv(path, phase_unit="deg", z0=50.0):
    """Read a per-trial table (one row = one Monte-Carlo trial, values at the design frequency).
    Returns a list of single-point Sweeps (freq = nan; metrics are evaluated as-is)."""
    headers, rows = _read_table(path)
    fcol, _, cols, other = _parse_header(headers)
    if fcol is not None:
        raise DataError(f"{path}: has a frequency column. A per-trial table must contain only values at the "
                        f"design frequency; for swept data supply one Touchstone/CSV file per trial")
    if not cols:
        raise DataError(f"{path}: no S-parameter columns recognised in header {headers}")
    data = np.array([[float(x) for x in r] for r in rows])
    s, mag_only = _build_complex(cols, data, phase_unit, path)
    out = []
    for k in range(data.shape[0]):
        out.append(Sweep(np.array([np.nan]), {key: v[k:k + 1] for key, v in s.items()}, z0,
                         f"{os.path.basename(str(path))}#row{k + 1}", str(path), set(mag_only)))
    return out


def _col_names(i, j, style):
    if style == "ads":
        return f"dB(S({i},{j}))", f"phase(S({i},{j}))"
    return f"S{i}{j}_dB", f"S{i}{j}_deg"


def write_csv(path, freq, smat, comments=(), freq_unit="GHz", style="simple"):
    """Write (nf,n,n) S data as CSV: freq_<unit>, then dB/phase(deg) columns per S-parameter.
    style 'simple' -> S11_dB,S11_deg ; style 'ads' -> dB(S(1,1)),phase(S(1,1))."""
    n = smat.shape[-1]
    div = _FREQ_UNITS[freq_unit.lower()]
    heads = [f"freq_{freq_unit}"]
    for i in range(n):
        for j in range(n):
            heads += list(_col_names(i + 1, j + 1, style))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        for c in comments:
            fh.write(f"# {c}\n")
        w = csv.writer(fh)
        w.writerow(heads)
        for k, f in enumerate(freq):
            row = [f"{f / div:.9g}"]
            for i in range(n):
                for j in range(n):
                    z = smat[k, i, j]
                    row += [f"{20 * math.log10(max(abs(z), 1e-300)):.6f}",
                            f"{math.degrees(math.atan2(z.imag, z.real)):.6f}"]
            w.writerow(row)


def write_trials_csv(path, sweeps, keys=((1, 1), (2, 2), (3, 3), (3, 2), (2, 1), (3, 1)), comments=(), style="ads"):
    """Write one row per Monte-Carlo trial (single-point Sweeps) with a 'trial' index column."""
    heads = ["trial"]
    for (i, j) in keys:
        heads += list(_col_names(i, j, style))
    with open(path, "w", newline="", encoding="utf-8") as fh:
        for c in comments:
            fh.write(f"# {c}\n")
        w = csv.writer(fh)
        w.writerow(heads)
        for k, sw in enumerate(sweeps):
            row = [k + 1]
            for key in keys:
                z = sw.s[key][0]
                row += [f"{20 * math.log10(max(abs(z), 1e-300)):.6f}",
                        f"{math.degrees(math.atan2(z.imag, z.real)):.6f}"]
            w.writerow(row)


def _check_freq(sw: Sweep):
    if sw.freq[-1] < 1e6:
        raise DataError(f"{sw.source}: largest frequency is {sw.freq[-1]:g} Hz - the frequency unit is probably "
                        f"wrong (GHz data read as Hz?). Put the unit in the header (freq_GHz) or use --freq-unit")
    if sw.freq[0] > 1e13:
        raise DataError(f"{sw.source}: frequencies above 10 THz - the frequency unit is probably wrong")


def load_sweep(path, freq_unit=None, phase_unit="deg") -> Sweep:
    p = str(path).lower()
    if re.search(r"\.s\d+p$", p):
        return read_touchstone(path)
    if p.endswith((".csv", ".txt", ".tsv")):
        return read_csv(path, freq_unit=freq_unit, phase_unit=phase_unit)
    raise DataError(f"{path}: unsupported file type (use .s2p/.s3p/.s4p or .csv)")
