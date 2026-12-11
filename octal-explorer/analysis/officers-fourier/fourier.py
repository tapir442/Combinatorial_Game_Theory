"""Fourier analysis of the nim-sequence of .6 (Officers).

Reads data/officers_<N>.npy (written by compute_values.py) and analyses these signals:

  value   G(n) - mean
  rare    1 if G(n) is rare (even popcount of G(n) & 0x1ee, the Officers mask; about
          0.0016% of the heap sizes up to 10^8), else 0
  bit j   bit j of G(n), j = 0..8

For each signal it computes
  * the full-length periodogram |FFT|^2 / N (N = 10^8 -> 5*10^7 frequency bins), and
    lists the strongest peaks relative to the local background (median of +-512 bins),
    with the frequency k/N, the period N/k and the nearest fraction with a small
    denominator;
  * a Welch-averaged spectrum (Hann window, segments of 2^16) for the plots, both for
    the whole sequence and for its first and last tenth (to check stationarity).

Output: results/peaks.txt, results/summary.json and PNG plots in results/.
"""
import json
import sys
import time
from fractions import Fraction
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
MASK = 0x1EE
SEG = 1 << 16
TOP = 25           # peaks listed per signal
LOCAL = 512        # half-width of the background window, in bins


def popcount_parity(v):
    v = v & MASK
    p = np.zeros(v.shape, dtype=np.uint8)
    for j in range(9):
        p ^= ((v >> j) & 1).astype(np.uint8)
    return p


def signals(g):
    yield "value", g.astype(np.float64)
    yield "rare", (1 - popcount_parity(g)).astype(np.float64)
    for j in range(9):
        yield f"bit{j}", ((g >> j) & 1).astype(np.float64)


def welch(x, seg=SEG):
    m = len(x) // seg
    w = np.hanning(seg)
    acc = np.zeros(seg // 2 + 1)
    # in batches, to bound memory
    for i in range(0, m, 64):
        blk = x[i * seg:min(m, i + 64) * seg].reshape(-1, seg)
        blk = (blk - blk.mean(axis=1, keepdims=True)) * w
        acc += (np.abs(np.fft.rfft(blk, axis=1)) ** 2).sum(axis=0)
    return np.fft.rfftfreq(seg), acc / (m * (w ** 2).sum())


def peaks(x):
    n = len(x)
    p = np.abs(np.fft.rfft(x - x.mean())) ** 2 / n
    p[0] = 0
    mean_p = p[1:].mean()
    cand = np.argpartition(p, -40 * TOP)[-40 * TOP:]
    cand = cand[np.argsort(-p[cand])]
    out, taken = [], []
    for k in cand:
        if k < 2 or any(abs(k - t) <= 2 for t in taken):
            continue
        lo, hi = max(1, k - LOCAL), min(len(p), k + LOCAL + 1)
        bg = np.median(p[lo:hi])
        taken.append(k)
        f = k / n
        fr = Fraction(int(k), n).limit_denominator(4096)
        out.append(dict(k=int(k), freq=f, period=n / k, power=float(p[k]),
                        rel_mean=float(p[k] / mean_p), rel_local=float(p[k] / bg),
                        fraction=f"{fr.numerator}/{fr.denominator}",
                        fraction_err_bins=float(abs(float(fr) - f) * n)))
        if len(out) == TOP:
            break
    out.sort(key=lambda d: -d["rel_local"])
    total = float(p.sum())
    low = float(p[1:n // 1000].sum())  # power below f = 1/1000
    del p
    return out, dict(mean_power=float(mean_p), total_power=total, frac_low=low / total)


def main():
    files = sorted((HERE / "data").glob("officers_*.npy"))
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else files[-1]
    g = np.load(src)
    n = len(g)
    res = HERE / "results"
    res.mkdir(exist_ok=True)
    print(f"{src.name}: N = {n:,}, max = {g.max()}, mean = {g.mean():.3f}")
    summary = dict(source=src.name, N=n, max=int(g.max()), mean=float(g.mean()),
                   rare_fraction=float(1 - popcount_parity(g).mean()), signals={})
    lines = []
    welch_all = {}
    for name, x in signals(g):
        t = time.time()
        pk, stats = peaks(x)
        f, s_all = welch(x)
        _, s_first = welch(x[: n // 10])
        _, s_last = welch(x[-(n // 10):])
        welch_all[name] = (f, s_all, s_first, s_last)
        summary["signals"][name] = dict(mean=float(x.mean()), var=float(x.var()), **stats, peaks=pk)
        lines.append(f"\n== {name}  (mean {x.mean():.4f}, var {x.var():.4f}, "
                     f"power below f=1e-3: {100 * stats['frac_low']:.2f}%)")
        lines.append(f"{'k':>11} {'freq':>12} {'period':>14} {'P/mean':>9} {'P/local':>9}  fraction (err bins)")
        for d in pk:
            lines.append(f"{d['k']:>11} {d['freq']:>12.8f} {d['period']:>14.3f} {d['rel_mean']:>9.1f} "
                         f"{d['rel_local']:>9.1f}  {d['fraction']} ({d['fraction_err_bins']:.2f})")
        print(f"  {name}: {time.time() - t:.1f} s, top P/local {pk[0]['rel_local']:.1f} at period {pk[0]['period']:.3f}")
    (res / "peaks.txt").write_text("\n".join(lines) + "\n")
    (res / "summary.json").write_text(json.dumps(summary, indent=1))

    # plots
    fig, axes = plt.subplots(3, 1, figsize=(12, 11))
    for ax, name in zip(axes, ["value", "rare", "bit0"]):
        f, s, s1, s2 = welch_all[name]
        ax.semilogy(f[1:], s[1:], lw=0.6, color="k", label="all")
        ax.semilogy(f[1:], s1[1:], lw=0.5, color="tab:blue", alpha=0.6, label="first 10%")
        ax.semilogy(f[1:], s2[1:], lw=0.5, color="tab:red", alpha=0.6, label="last 10%")
        ax.set_title(f".6 (Officers), N = {n:.0e}: Welch spectrum of {name} (segments 2^16, Hann)")
        ax.set_xlabel("frequency (cycles per heap size)")
        ax.legend(loc="upper right", fontsize=8)
    fig.tight_layout()
    fig.savefig(res / "welch_value_rare_bit0.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 6))
    for j in range(9):
        f, s, _, _ = welch_all[f"bit{j}"]
        ax.loglog(f[1:], s[1:], lw=0.6, label=f"bit {j}")
    ax.set_title(f".6 (Officers), N = {n:.0e}: Welch spectra of the bits of G(n)")
    ax.set_xlabel("frequency (cycles per heap size)")
    ax.legend(fontsize=8, ncol=3)
    fig.tight_layout()
    fig.savefig(res / "welch_bits_loglog.png", dpi=120)
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(12, 5))
    f, s, _, _ = welch_all["value"]
    ax.loglog(f[1:], s[1:], lw=0.6, color="k")
    ax.set_title(f".6 (Officers), N = {n:.0e}: Welch spectrum of G(n), log-log")
    ax.set_xlabel("frequency (cycles per heap size)")
    fig.tight_layout()
    fig.savefig(res / "welch_value_loglog.png", dpi=120)
    plt.close(fig)
    print("wrote", res)


if __name__ == "__main__":
    main()
