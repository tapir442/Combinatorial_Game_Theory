"""Histogram of the maximum nim-value per block of Officers (.6), for several block sizes.

    uv run python analysis/officers-fourier/block_max.py [file.npy]

Default input: data/officers_2000000000.npy.  Writes results/block_max.png and
results/block_max.txt (counts per maximum, per block size).
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE / "data" / "officers_2000000000.npy"
SIZES = [10**5, 10**6, 10**7]
CH = 10**8                                   # read in chunks of 1e8 (a multiple of every size)
BLUE, INK, INK2 = "#257de0", "#191919", "#666666"

g = np.load(SRC, mmap_mode="r")
N = len(g) // CH * CH
maxima = {B: [] for B in SIZES}
for s in range(0, N, CH):
    x = np.asarray(g[s:s + CH])
    for B in SIZES:
        maxima[B].append(x.reshape(-1, B).max(axis=1))
maxima = {B: np.concatenate(v) for B, v in maxima.items()}

out = HERE / "results"
out.mkdir(exist_ok=True)
lines = [f"maximum nim-value per block, G(0..{N - 1}) of .6"]
fig, axes = plt.subplots(len(SIZES), 1, figsize=(9, 2.6 * len(SIZES)), sharex=True)
lo = min(int(m.min()) for m in maxima.values())
hi = max(int(m.max()) for m in maxima.values())
for ax, B in zip(axes, SIZES):
    m = maxima[B]
    vals, cnt = np.unique(m, return_counts=True)
    lines.append(f"\nblock {B:,}: {len(m):,} blocks, min {m.min()}, median {int(np.median(m))}, max {m.max()}")
    lines += [f"  {v:4d} {c:8,d}" for v, c in zip(vals, cnt)]
    ax.bar(vals, cnt, width=0.8, color=BLUE, edgecolor="white", linewidth=0.5)
    ax.set_title(f"block size {B:,}  ({len(m):,} blocks, median max {int(np.median(m))})",
                 loc="left", fontsize=10, color=INK)
    ax.set_ylabel("blocks", color=INK2)
    ax.grid(axis="y", color="#e5e5e5", linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=INK2)
axes[-1].set_xlabel("largest nim-value in the block", color=INK2)
axes[-1].set_xlim(lo - 1, hi + 1)
fig.suptitle(f"Officers (.6): maximum per block, n < {N:.0e}".replace("e+0", "e"),
             x=0.01, ha="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(out / "block_max.png", dpi=130)
(out / "block_max.txt").write_text("\n".join(lines) + "\n")
print("\n".join(l for l in lines if l.startswith("\nblock") or l.startswith("maximum")))

# ---- time series: block maximum against n (blocks of 1e6 and 1e7), with the running record
ORANGE = "#f47230"
fig, ax = plt.subplots(figsize=(11, 4.5))
m6, m7 = maxima[10**6], maxima[10**7]
x6 = (np.arange(len(m6)) + 0.5) * 10**6 / 1e9
x7 = np.arange(len(m7) + 1) * 10**7 / 1e9
ax.plot(x6, m6, "o", ms=2.5, color=BLUE, alpha=0.55, mec="none", label="max per block of 10⁶")
ax.step(x7, np.append(m7, m7[-1]), where="post", color=ORANGE, lw=1.5, label="max per block of 10⁷")
rec_n = np.flatnonzero(np.diff(np.maximum.accumulate(m6), prepend=-1) > 0)
for i in rec_n[-2:]:
    ax.annotate(f"{m6[i]}", (x6[i], m6[i]), xytext=(0, 6), textcoords="offset points",
                ha="center", fontsize=8, color=INK2)
ax.set_xlabel("heap size n (×10⁹)", color=INK2)
ax.set_ylabel("largest nim-value in the block", color=INK2)
ax.set_xlim(0, N / 1e9)
ax.set_ylim(lo - 3, hi + 5)
ax.grid(axis="y", color="#e5e5e5", linewidth=0.6)
ax.set_axisbelow(True)
for s in ("top", "right"):
    ax.spines[s].set_visible(False)
ax.tick_params(colors=INK2)
ax.legend(frameon=False, loc="lower right", fontsize=9)
ax.set_title(f"Officers (.6): maximum per block along n < {N:.0e}".replace("e+0", "e"),
             loc="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(out / "block_max_series.png", dpi=130)
print("records of the 1e6-block maxima (block start, value):",
      [(int(i) * 10**6, int(m6[i])) for i in rec_n])
