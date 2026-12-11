"""List the spectral lines of G(n) for .6 and express them as integer combinations of base frequencies.

Lines: local maxima of the full periodogram that stand at least THRESH times above the
local median, merged within +-MERGE bins.  Each line f is then matched, modulo 1 and up
to sign, against a*f0 + b*f1 + c*D with |a|, |b|, |c| <= K, where f0, f1, D are
the main line, the second strongest line and the spacing of the sidebands f0 + m*D.

Output: results/lines.txt
"""
import itertools
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
THRESH = 30.0     # power / local median
MERGE = 400       # bins (the lines are broadened by a slowly wandering phase)
LOCAL = 2000      # half-width of the background window
K = 8
TOL_BINS = 30     # tolerance of a match, in bins (lines are a few bins wide)


def main():
    files = sorted((HERE / "data").glob("officers_*.npy"))
    g = np.load(sys.argv[1] if len(sys.argv) > 1 else files[-1])
    n = len(g)
    p = np.abs(np.fft.rfft(g.astype(np.float64) - g.mean())) ** 2 / n
    p[0] = 0
    # background: median over coarse blocks, interpolated
    blk = 2 * LOCAL
    nb = len(p) // blk
    med = np.median(p[:nb * blk].reshape(nb, blk), axis=1)
    bg = np.interp(np.arange(len(p)), np.arange(nb) * blk + blk // 2, med)
    r = p / bg
    cand = np.flatnonzero(r > THRESH)
    lines = []
    for k in cand[np.argsort(-p[cand])]:
        if any(abs(k - l["k"]) <= MERGE for l in lines):
            continue
        lo, hi = max(1, k - MERGE), min(len(p), k + MERGE + 1)
        lines.append(dict(k=int(k), f=k / n, P=float(p[k]), rel=float(r[k]),
                          Pline=float((p[lo:hi] - bg[lo:hi]).clip(0).sum())))
    lines.sort(key=lambda l: -l["Pline"])
    tol = TOL_BINS / n

    def match(f, base):
        best = None
        for coef in itertools.product(range(-K, K + 1), repeat=len(base)):
            if not any(coef):
                continue
            v = sum(c * b for c, b in zip(coef, base)) % 1.0
            for s in (v, 1 - v):
                d = abs(s - f)
                if d < tol and (best is None or sum(map(abs, coef)) < sum(map(abs, best[0]))):
                    best = (coef, d)
        return best

    # base: the main line f0, the second line f1 and the sideband spacing D (f0 + m*D, |m| <= 2, are lines)
    k0 = lines[0]["k"]
    f0 = lines[0]["f"]
    f1 = next(l["f"] for l in lines[1:] if abs(l["k"] - k0) > 20000)
    side = sorted(l["k"] for l in lines if 4000 < abs(l["k"] - k0) < 20000)
    d = min(abs(k - k0) for k in side) / n
    base = [f0, f1, d]
    out = [f"N = {n:,}; {len(lines)} lines with power > {THRESH} x local median",
           "base: " + ", ".join(f"{nm} = {b:.8f} (period {1 / b:.4f})" for nm, b in zip(['f0', 'f1', 'D'], base)),
           f"{'f':>11} {'period':>12} {'P/bg':>10} {'line power':>12} {'share %':>8}  a*f0 + b*f1 + c*D (mod 1, up to sign)"]
    total = float(p.sum())
    explained = 0.0
    for l in lines:
        m = match(l["f"], base)
        comb = "—" if m is None else " ".join(f"{c:+d}" for c in m[0]) + f"  (off {m[1] * n:.1f} bins)"
        if m is not None:
            explained += l["Pline"]
        out.append(f"{l['f']:>11.8f} {1 / l['f']:>12.4f} {l['rel']:>10.0f} {l['Pline']:>12.4g} "
                   f"{100 * l['Pline'] / total:>8.3f}  {comb}")
    out.append(f"power in all lines: {100 * sum(l['Pline'] for l in lines) / total:.2f}% of the variance; "
               f"in lines explained by the base: {100 * explained / total:.2f}%")
    (HERE / "results" / "lines.txt").write_text("\n".join(out) + "\n")
    print("\n".join(out))


if __name__ == "__main__":
    main()
