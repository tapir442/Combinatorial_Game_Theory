"""Fourier analysis of the nim-sequences of the games in Flammenkamp's tables (games.py).

For every game with data/g_<code>.npy (compute_all.sh) it takes the window W20 = [2^19, 2^20)
(all games) and, if computed that far, W24 = [2^23, 2^24); x = G(n) minus a linear fit
(the values of some games grow), and its Hann-windowed periodogram.  Frequencies below
FLOW (trend, slow drift) are reported separately (low share) and are not lines.  Measures:

  line share   fraction of the variance in spectral lines: bins more than THRESH times
               above the local median background, merged into lines within +-MERGE bins,
               with the background subtracted
  n50, n90     number of lines (strongest first) that carry 50 % / 90 % of the line power
  rank         number of incommensurate base frequencies needed for the strongest lines:
               greedily, a line is explained if f = +-sum a_i b_i + r (mod 1) with base
               frequencies b_i, |a_i| <= K, and r = 0 or a fraction with denominator <= QMAX
               (within TOL bins); otherwise it becomes a new base frequency
  period line  for the solved games: whether the lines sit at multiples of 1/p

Output: results/spectra.json (per game), results/spectra.txt (table).
"""
import itertools
import json
import sys
from fractions import Fraction
from pathlib import Path

import numpy as np

import games as gm

HERE = Path(__file__).parent
THRESH = 30.0
MERGE = 16         # bins
BLK = 4096         # background blocks
TOPLINES = 40      # lines used for the rank
MINSHARE = 2e-4    # ... with at least this share of the variance
MINLINE = 1e-5     # a line counts (lines, n50, n90) only with at least this share
K = 6
QMAX = 12
TOL = 4.0          # bins
FLOW = 1 / 4096


def detrend(x):
    t = np.arange(len(x), dtype=np.float64)
    a, b = np.polyfit(t, x, 1)
    return x - (a * t + b)


def periodogram(x):
    m = len(x)
    w = np.hanning(m)
    p = np.abs(np.fft.rfft(x * w)) ** 2
    p *= x.var() * (m // 2 + 1) / max(p[1:].sum(), 1e-300) / (m // 2 + 1)   # sum p[1:] = variance
    p[0] = 0
    return p


def background(p):
    nb = len(p) // BLK
    med = np.median(p[:nb * BLK].reshape(nb, BLK), axis=1)
    return np.maximum(np.interp(np.arange(len(p)), np.arange(nb) * BLK + BLK // 2, med), 1e-30)


def find_lines(p, bg):
    m2 = len(p)
    cand = np.flatnonzero(p > THRESH * bg)
    cand = cand[np.argsort(-p[cand])]
    taken = np.zeros(m2, bool)
    lines = []
    for k in cand:
        if taken[k]:
            continue
        lo, hi = max(1, k - MERGE), min(m2, k + MERGE + 1)
        free = ~taken[lo:hi]                       # bins of earlier lines are not counted twice
        taken[lo:hi] = True
        seg = np.where(free, np.maximum(p[lo:hi] - bg[lo:hi], 0), 0)
        pw = float(seg.sum())
        if pw <= 0:
            continue
        kc = float(np.sum(np.arange(lo, hi) * seg) / pw)   # power-weighted centre
        lines.append((kc, pw))
    lines.sort(key=lambda t: -t[1])
    return lines


def rational(f, tol):
    for q in range(1, QMAX + 1):
        a = round(f * q)
        if abs(f - a / q) <= tol:
            return Fraction(a, q)
    return None


def explain(f, base, tol):
    """(coefficients, rational) with f = +-sum a_i b_i + r mod 1, or None."""
    r = len(base)
    for coef in itertools.product(range(-K, K + 1), repeat=r):
        if r and coef[0] < 0:          # sign symmetry: f and -f are the same line
            continue
        s = sum(a * b for a, b in zip(coef, base))
        for sg in (1, -1):
            d = (sg * f - s) % 1.0
            q = rational(d, tol)
            if q is not None:
                return coef, q, sg
    return None


def rank_lines(lines, m, var):
    tol = TOL / m
    base, out = [], []
    for kc, pw in lines[:TOPLINES]:
        if pw < MINSHARE * var:
            break
        f = kc / m
        e = explain(f, base, tol) if len(base) <= 4 else None
        if e is None:
            if len(base) < 4:
                base.append(f)
                out.append(dict(f=f, share=pw / var, base=len(base) - 1))
            else:
                out.append(dict(f=f, share=pw / var, unexplained=True))
        else:
            coef, q, sg = e
            out.append(dict(f=f, share=pw / var, coef=list(coef), r=str(q), sign=sg))
    unexpl = sum(1 for o in out if o.get("unexplained"))
    return base, out, unexpl


def analyse(code, info, g, lo, hi):
    n = hi
    x = detrend(g[lo:hi].astype(np.float64))
    m = len(x)
    var = float(x.var())
    p = periodogram(x)
    bg = background(p)
    klow = int(FLOW * m)
    low = float(p[1:klow].sum() / var)
    lines = [l for l in find_lines(p, bg) if l[1] >= MINLINE * var and l[0] >= klow]
    lp = np.array([pw for _, pw in lines]) if lines else np.zeros(0)
    share = float(lp.sum() / var) if var else 0.0
    cum = np.cumsum(lp) / lp.sum() if lp.size else np.zeros(0)
    n50 = int(np.searchsorted(cum, 0.5) + 1) if lp.size else 0
    n90 = int(np.searchsorted(cum, 0.9) + 1) if lp.size else 0
    base, detail, unexpl = rank_lines(lines, m, var)
    res = dict(code=code, group=info["group"], sub=info.get("sub"), N=n, low_share=low, mean=float(g[lo:hi].mean()),
               var=var, maxg=int(g.max()), lines=len(lines), line_share=share, n50=n50, n90=n90,
               rank=len(base), base=base, unexplained=unexpl, top=detail[:12],
               top_share=float(lp[0] / var) if lp.size else 0.0)
    if info["group"] == "solved":
        per = info["period"]
        res["period"] = per
        res["preperiod"] = info["preperiod"]
        # lines on the 1/p grid (only meaningful if the window is periodic: n/2 >= preperiod)
        if lines and per <= m:
            on = [abs(kc / m * per - round(kc / m * per)) * m / per <= TOL for kc, _ in lines[:TOPLINES]]
            res["on_period_grid"] = float(np.mean(on))
    return res, p, bg


def main():
    info = gm.games()
    codes = sys.argv[1:] or list(info)
    out = []
    for c in codes:
        f = HERE / "data" / f"g_{c}.npy"
        if not f.exists():
            continue
        g = np.load(f)
        r, _, _ = analyse(c, info[c], g, 1 << 19, 1 << 20)
        if len(g) >= 1 << 24:
            r["w24"], _, _ = analyse(c, info[c], g, 1 << 23, 1 << 24)
        out.append(r)
        r24 = r.get("w24")
        if r24:
            print(f"{'':8s} W24: share={r24['line_share']:.3f} lines={r24['lines']} n90={r24['n90']} rank={r24['rank']}")
        print(f"{c:8s} {r['group']:8s} W20 low={r['low_share']:.3f} share={r['line_share']:.3f} lines={r['lines']:5d} "
              f"n90={r['n90']:4d} rank={r['rank']} unexpl={r['unexplained']} top={r['top_share']:.3f} "
              f"grid={r.get('on_period_grid', '-')}", flush=True)
    (HERE / "results").mkdir(exist_ok=True)
    (HERE / "results" / "spectra.json").write_text(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
