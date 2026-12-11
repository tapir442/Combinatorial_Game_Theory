"""Comb share: how much of the spectrum of a window of G already sits on the frequencies
j/p of the final period p, for windows before and after the end of the preperiod.

For a window of L = k p values x_0 .. x_{L-1} (mean removed), the DFT bins j k (j = 0 ..
L/k) are exactly the frequencies j/p, and by Parseval

    sum_j |X(j/p)|^2 / sum_all |X|^2 = mean_r (mean_i x[r + i p])^2 / Var(x)  =: comb share

(the variance of the window folded at period p, "epoch folding").  A periodic window has
comb share 1; a window without relation to p has about 1/k (the share of the bins that lie
on the comb).  Windows slide by L/2.

Output: results/prelock.json, results/prelock.png
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import games as gm
from plots import BLUE, INK, INK2, ORANGE, RES

HERE = Path(__file__).parent


def comb_share(x, p, k):
    x = x - x.mean()
    v = x.var()
    if v == 0:
        return 1.0
    f = x[:k * p].reshape(k, p).mean(axis=0)
    return float(np.mean(f ** 2) / v)


def scan(g, p, k, lo=0, hi=None, maxwin=400):
    hi = len(g) if hi is None else hi
    L = k * p
    step = max(L // 2, (hi - lo - L) // maxwin if hi - lo > L else 1)
    out = []
    for s in range(lo, hi - L + 1, step):
        out.append((s + L / 2, comb_share(g[s:s + L].astype(np.float64), p, k)))
    return out


def main():
    info = gm.games()
    codes = sys.argv[1:] or [c for c in info if info[c]["group"] == "solved"]
    res = {}
    for c in codes:
        f = HERE / "data" / f"long_{c}.npy"          # compute_long.sh, past the preperiod
        if not f.exists():
            f = HERE / "data" / f"g_{c}.npy"
        if not f.exists():
            continue
        g = np.load(f, mmap_mode="r")
        p, pre = info[c]["period"], info[c]["preperiod"]
        if pre + 2 * p > len(g) or pre < 4 * p:
            continue                  # not enough of the periodic part, or a preperiod too short to scan
        k = max(2, min(64, pre // (8 * p)))         # windows of at most an eighth of the preperiod
        if k < 3 and not f.name.startswith("long_"):
            continue                                 # too few periods per window to say anything
        hi = min(len(g), pre + max(3 * pre, 8 * k * p))
        pts = scan(g, p, k, 0, hi)
        res[c] = dict(p=p, pre=pre, k=k, N=len(g), pts=pts)
        before = [s for n, s in pts if n + k * p / 2 <= pre]
        print(f"{c:7s} p={p:>10,d} pre={pre:>11,d} k={k:3d} windows={len(pts):4d} "
              f"before: median {np.median(before) if before else float('nan'):.3f} "
              f"max {max(before) if before else float('nan'):.3f} (chance 1/k={1 / k:.3f})")
    (RES / "prelock.json").write_text(json.dumps(res))
    plot(res)


def plot(res):
    codes = sorted(res, key=lambda c: res[c]["pre"])
    n = len(codes)
    cols = 3
    rows = -(-n // cols)
    fig, axs = plt.subplots(rows, cols, figsize=(11, 2.3 * rows), sharey=True)
    for ax in axs.flat[n:]:
        ax.set_visible(False)
    for ax, c in zip(axs.flat, codes):
        r = res[c]
        x = np.array([q[0] for q in r["pts"]]) / r["pre"]
        y = np.array([q[1] for q in r["pts"]])
        L = r["k"] * r["p"]
        pre_side = x + L / 2 / r["pre"] <= 1
        ax.plot(x, y, color=INK2, lw=0.6, zorder=2)
        ax.scatter(x[pre_side], y[pre_side], s=7, color=ORANGE, zorder=3, lw=0)
        ax.scatter(x[~pre_side], y[~pre_side], s=7, color=BLUE, zorder=3, lw=0)
        ax.axhline(1 / r["k"], color=INK2, lw=0.8, ls=(0, (3, 3)))
        ax.axvline(1, color=ORANGE, lw=0.8)
        ax.set_yscale("log")
        ax.set_ylim(3e-3, 1.5)
        ax.set_xlim(0, min(max(x.max(), 1.1), 1.6))
        ax.set_title(c, loc="left", fontsize=9.5, color=INK, fontweight="bold", pad=12)
        ax.text(0, 1.01, f"p = {r['p']:,}, pre = {r['pre']:,}, windows of {r['k']} p", transform=ax.transAxes,
                fontsize=6.8, color=INK2, va="bottom")
    for ax in axs[:, 0]:
        ax.set_ylabel("comb share")
    for ax in axs[-1]:
        ax.set_xlabel("window centre / preperiod")
    fig.suptitle("Share of each window's spectrum on the comb j/p of the final period\n"
                 "orange: window inside the preperiod; blue: it reaches the periodic part; dashed: chance 1/k",
                 x=0.06, ha="left", fontsize=9.5, color=INK)
    fig.subplots_adjust(left=0.07, right=0.98, top=1 - 0.8 / (2.3 * rows), bottom=0.45 / (2.3 * rows),
                        hspace=0.75, wspace=0.08)
    fig.savefig(RES / "prelock.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
