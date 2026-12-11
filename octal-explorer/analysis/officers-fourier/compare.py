"""Compare the spectral structure of .6 (Officers) for N = 1e8, 2e8, 3e8, 4e8, 8e8, 1e9, 2e9.

All N are prefixes of data/officers_1000000000.npy (read with mmap), so each expensive
pass runs once over 10^9 values and snapshots are taken at every N:

1. Welch spectrum, Hann window, segments of 2^24 (resolution 6e-8), 50 % overlap,
   accumulated segment by segment; snapshot when the next segment would pass N.
   -> line list per N (power / local median > THRESH), the share of the variance in lines,
      and the matching of every line to a*f0 + b*f1 + c*D.
2. Complex demodulation at the main lines, block B = 2^14, over all 10^9 values; the
   first N/B blocks give the result for N.
   -> per N and line: fitted frequency, amplitude (first and last 10 %), phase residual
      after a linear fit (sd and max).
3. Zoom spectrum: FFT of the demodulated series, i.e. the spectrum within +-1/(2B) of the
   line at resolution 1/N.  -> line width per N (power within +-1, 10, 100 bins of 1/N).

The values are G(n) - mean(G over 10^9) for every N; the DC term is ignored throughout.

Output: results/compare/*.txt, *.json, *.png
"""
import itertools
import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
OUT = HERE / "results" / "compare"
NS = [100_000_000, 200_000_000, 300_000_000, 400_000_000, 800_000_000, 1_000_000_000, 2_000_000_000]
SEG = 1 << 24
STEP = SEG // 2
B = 1 << 14
CH = 1 << 22
MASK = 0x1EE
THRESH = 30.0
MERGE = 80         # Welch bins (6e-8 each): a line with its wings is up to +-4e-6 wide -> merge +-5e-6
LOCAL = 2000       # Welch bins for the background median
K = 6
TOL = 1e-6         # match tolerance in frequency (the wings make line centres uncertain by ~1e-6)

# lines followed by demodulation (frequencies from the 1e8 analysis; refined per N by the fit)
F0, F1, D = 0.3035916393, 0.3098544960, 0.0000823540
DEMOD = {"f0": F0, "f1": F1, "D": D, "f0+D": F0 + D, "f0-D": F0 - D, "f0+2D": F0 + 2 * D,
         "1-2f0": 1 - 2 * F0, "f1-f0": F1 - F0, "1-2f0-D": 1 - 2 * F0 - D}


SRC = HERE / "data" / "officers_2000000000.npy"


def load():
    g = np.load(SRC, mmap_mode="r")
    assert len(g) >= NS[-1], len(g)
    return g


def stats(g):
    out = {}
    run_max, first_max = 0, 0
    s = s2 = 0.0
    rare = 0
    prev = 0
    for N in NS:
        x = np.asarray(g[prev:N])
        m = int(x.max())
        if m > run_max:
            run_max, first_max = m, prev + int(np.argmax(x))
        xf = x.astype(np.float64)
        s += xf.sum()
        s2 += (xf * xf).sum()
        v = x & MASK
        par = np.zeros(len(x), dtype=np.uint8)
        for j in range(9):
            par ^= ((v >> j) & 1).astype(np.uint8)
        rare += int((par == 0).sum())
        prev = N
        out[N] = dict(max=run_max, first_max_at=first_max, mean=s / N, var=s2 / N - (s / N) ** 2, rare=rare)
    return out


def welch_snapshots(g, mean):
    w = np.hanning(SEG)
    wn = (w ** 2).sum()
    acc = np.zeros(SEG // 2 + 1)
    snaps, cnt, start = {}, 0, 0
    todo = list(NS)
    while todo:
        if start + SEG > todo[0]:
            snaps[todo.pop(0)] = (acc / cnt).copy()
            continue
        x = np.asarray(g[start:start + SEG], dtype=np.float64) - mean
        x -= x.mean()
        acc += np.abs(np.fft.rfft(x * w)) ** 2 / wn
        cnt += 1
        start += STEP
    return np.fft.rfftfreq(SEG), snaps


def find_lines(f, p):
    blk = 2 * LOCAL
    nb = len(p) // blk
    med = np.median(p[:nb * blk].reshape(nb, blk), axis=1)
    bg = np.interp(np.arange(len(p)), np.arange(nb) * blk + blk // 2, med)
    r = p / bg
    r[:3] = 0
    cand = np.flatnonzero(r > THRESH)
    lines = []
    for k in cand[np.argsort(-p[cand])]:
        if any(abs(k - l["k"]) <= MERGE for l in lines):
            continue
        lo, hi = max(1, k - MERGE), min(len(p), k + MERGE + 1)
        lines.append(dict(k=int(k), f=float(f[k]), rel=float(r[k]),
                          P=float((p[lo:hi] - bg[lo:hi]).clip(0).sum())))
    total = float(p[1:].sum())
    for l in lines:
        l["share"] = l["P"] / total
    lines.sort(key=lambda l: -l["P"])
    return lines, total


def match(fr, base=(F0, F1, D)):
    best = None
    for coef in itertools.product(range(-K, K + 1), repeat=3):
        if not any(coef):
            continue
        v = sum(c * b for c, b in zip(coef, base)) % 1.0
        for s in (v, 1 - v):
            d = abs(s - fr)
            if d < TOL and (best is None or sum(map(abs, coef)) < sum(map(abs, best[0]))):
                best = (coef, d)
    return best


def demod_all(g, mean):
    nblk = NS[-1] // B
    out = {k: np.empty(nblk, dtype=np.complex128) for k in DEMOD}
    for s in range(0, nblk * B, CH):
        e = min(nblk * B, s + CH)
        x = np.asarray(g[s:e], dtype=np.float64) - mean
        idx = np.arange(s, e, dtype=np.float64)
        for k, f in DEMOD.items():
            z = x * np.exp(-2j * np.pi * np.mod(f * idx, 1.0))
            out[k][s // B:e // B] = z.reshape(-1, B).mean(axis=1)
    return out


def demod_report(a, f, N):
    a = a[:N // B]
    m = np.arange(len(a))
    ph = np.unwrap(np.angle(a))
    c = np.polyfit(m, ph, 1)
    resid = ph - np.polyval(c, m)
    amp = np.abs(a)
    t = len(a) // 10
    # zoom spectrum around the line: resolution 1/N, range +-1/(2B)
    z = np.fft.fftshift(np.abs(np.fft.fft(a)) ** 2)
    zf = np.fft.fftshift(np.fft.fftfreq(len(a), d=B))   # offset from f
    kpk = int(np.argmax(z))
    tot = z.sum()
    conc = {w: float(z[max(0, kpk - w):kpk + w + 1].sum() / tot) for w in (1, 10, 100)}
    return dict(f_fit=f + c[0] / (2 * np.pi * B), peak_offset=float(zf[kpk]),
                amp=float(amp.mean()), amp_first=float(amp[:t].mean()), amp_last=float(amp[-t:].mean()),
                resid_sd=float(resid.std()), resid_max=float(np.abs(resid).max()), conc=conc), (zf, z, resid)


def main():
    # optional: compare.py FILE N1,N2,... (for tests on a shorter file)
    global SRC, NS, OUT
    if len(sys.argv) > 2:
        SRC = Path(sys.argv[1])
        NS = [int(float(x)) for x in sys.argv[2].split(",")]
        OUT = HERE / "results" / "compare-test"
    OUT.mkdir(parents=True, exist_ok=True)
    g = load()
    t0 = time.time()
    st = stats(g)
    mean = st[NS[-1]]["mean"]
    print(f"stats {time.time() - t0:.0f} s")
    t0 = time.time()
    f, snaps = welch_snapshots(g, mean)
    print(f"welch {time.time() - t0:.0f} s")
    t0 = time.time()
    dm = demod_all(g, mean)
    print(f"demod {time.time() - t0:.0f} s")

    report = {"N": NS, "stats": {str(N): st[N] for N in NS}, "lines": {}, "demod": {}}
    txt = []
    txt.append("== basic statistics")
    txt.append(f"{'N':>14} {'max':>5} {'first max at':>14} {'mean':>9} {'var':>10} {'rare':>6}")
    for N in NS:
        s = st[N]
        txt.append(f"{N:>14,} {s['max']:>5} {s['first_max_at']:>14,} {s['mean']:>9.3f} {s['var']:>10.2f} {s['rare']:>6}")

    txt.append(f"\n== Welch line lists (segments 2^24, 50% overlap, Hann; lines: power > {THRESH} x local median)")
    zooms = {}
    for N in NS:
        lines, total = find_lines(f, snaps[N])
        for l in lines:
            m = match(l["f"])
            l["comb"] = None if m is None else list(m[0])
        report["lines"][str(N)] = lines
        sh = sum(l["share"] for l in lines)
        sh_m = sum(l["share"] for l in lines if l["comb"] is not None)
        txt.append(f"N = {N:,}: {len(lines)} lines, {100 * sh:.2f}% of the variance in lines, "
                   f"{100 * sh_m:.2f}% in lines matched to a*f0+b*f1+c*D (|coef| <= {K})")
    # one table: the 30 strongest lines at 1e9, their share at each N
    def lab(N):
        return f"{N:.0e}".replace("e+0", "e")
    ref = report["lines"][str(NS[-1])][:30]
    txt.append(f"\nshare of the variance (%) of the 30 strongest lines at N = {lab(NS[-1])}, at each N "
               "('-' = not detected)")
    txt.append(f"{'f':>11} {'comb':>12} " + " ".join(f"{N:>8.0e}".replace("e+0", "e") for N in NS))
    for l in ref:
        row = []
        for N in NS:
            hit = [x for x in report["lines"][str(N)] if abs(x["f"] - l["f"]) <= 2 * MERGE / SEG]
            row.append(f"{100 * hit[0]['share']:>8.3f}" if hit else f"{'-':>8}")
        comb = "—" if l["comb"] is None else ",".join(f"{c:+d}" for c in l["comb"])
        txt.append(f"{l['f']:>11.8f} {comb:>12} " + " ".join(row))
    # lines detected at 1e9 but not at 1e8 and vice versa
    def fs(N):
        return [x["f"] for x in report["lines"][str(N)]]
    new = [x for x in report["lines"][str(NS[-1])] if all(abs(x["f"] - y) > 2 * MERGE / SEG for y in fs(NS[0]))]
    gone = [x for x in report["lines"][str(NS[0])] if all(abs(x["f"] - y) > 2 * MERGE / SEG for y in fs(NS[-1]))]
    txt.append(f"\nlines at {lab(NS[-1])} not detected at {lab(NS[0])}: {len(new)} (strongest: " +
               ", ".join(f"{x['f']:.8f} [{100 * x['share']:.4f}%, "
                         f"{'—' if x['comb'] is None else ','.join(f'{c:+d}' for c in x['comb'])}]" for x in new[:8]) + ")")
    txt.append(f"lines at {lab(NS[0])} not detected at {lab(NS[-1])}: {len(gone)} (" +
               ", ".join(f"{x['f']:.8f} [{100 * x['share']:.4f}%]" for x in gone[:8]) + ")")

    txt.append(f"\n== demodulated lines (block {B}); f_fit from a linear fit of the phase over [0, N)")
    for k, fl in DEMOD.items():
        txt.append(f"-- {k} (demodulated at {fl:.10f})")
        txt.append(f"{'N':>14} {'f_fit':>16} {'period':>13} {'|A|':>7} {'first10%':>8} {'last10%':>8} "
                   f"{'phase sd':>8} {'max':>6} {'zoom: in +-1/N':>14} {'+-10/N':>7} {'+-100/N':>8}")
        report["demod"][k] = {}
        for N in NS:
            r, (zf, z, resid) = demod_report(dm[k], fl, N)
            report["demod"][k][str(N)] = r
            zooms[(k, N)] = (zf, z, resid)
            txt.append(f"{N:>14,} {r['f_fit']:>16.12f} {1 / r['f_fit']:>13.8f} {r['amp']:>7.3f} {r['amp_first']:>8.3f} "
                       f"{r['amp_last']:>8.3f} {r['resid_sd']:>8.2f} {r['resid_max']:>6.2f} "
                       f"{r['conc'][1]:>14.3f} {r['conc'][10]:>7.3f} {r['conc'][100]:>8.3f}")

    (OUT / "compare.txt").write_text("\n".join(txt) + "\n")
    (OUT / "compare.json").write_text(json.dumps(report, indent=1))
    print("\n".join(txt))

    # plots
    cols = plt.cm.viridis(np.linspace(0, 0.9, len(NS)))
    for k in ("f0", "f1", "D", "1-2f0"):
        fig, ax = plt.subplots(2, 1, figsize=(12, 8))
        for N, c in zip(NS, cols):
            zf, z, resid = zooms[(k, N)]
            sel = np.abs(zf) < 1.2e-5
            ax[0].semilogy(zf[sel] * 1e6, z[sel] / z.sum(), lw=0.7, color=c, label=f"N = {N:.0e}")
            ax[1].plot(np.arange(len(resid)) * B, resid, lw=0.5, color=c, label=f"N = {N:.0e}")
        ax[0].set_xlabel(f"frequency offset from {DEMOD[k]:.10f}  (10^-6 cycles per heap size)")
        ax[0].set_ylabel("power share per bin")
        ax[0].set_title(f".6: zoom spectrum of line {k}, resolution 1/N")
        ax[0].legend(fontsize=8)
        ax[1].set_xlabel("n")
        ax[1].set_ylabel("phase - linear fit over [0, N) (rad)")
        fig.tight_layout()
        fig.savefig(OUT / f"zoom_{k.replace('+', 'p').replace('-', 'm')}.png", dpi=110)
        plt.close(fig)
    fig, ax = plt.subplots(figsize=(12, 5))
    for N, c in zip(NS, cols):
        p = snaps[N]
        # smooth for display: max over groups of 256 bins
        q = p[1:1 + (len(p) - 1) // 256 * 256].reshape(-1, 256).max(axis=1)
        ax.semilogy(f[1:1 + len(q) * 256:256], q, lw=0.5, color=c, label=f"N = {N:.0e}")
    ax.set_xlabel("frequency")
    ax.set_title(".6: Welch spectrum (segments 2^24), max over groups of 256 bins")
    ax.legend(fontsize=8)
    fig.tight_layout()
    fig.savefig(OUT / "welch_all_N.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
