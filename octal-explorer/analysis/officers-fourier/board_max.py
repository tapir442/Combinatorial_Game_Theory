"""Block maxima of Officers (.6) from the FPGA long run (fpga/build/board-run.log).

    uv run python analysis/officers-fourier/board_max.py [board-run.log]

Each "n = X: block crc ..., max M" line of the log is one block of 10⁹ values, ending at
X - 1 (the board started at n = 50,000).  Blocks logged more than once (restarts) are
taken once; a block that spans 2·10⁹ because one log line is missing is left out of the
histogram.  Also reads the "new maximum: G(n) = v" records, and cross-checks the first
blocks against data/officers_2000000000.npy when present.

Writes results/board_max.png (histogram), results/board_max_series.png (along n, with
the record) and results/board_max.txt.
"""
import re
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
LOG = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE.parents[1] / "fpga" / "build" / "board-run.log"
BLOCK = 10**9
BLUE, ORANGE, INK, INK2, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e5e5e5"

blk = re.compile(r"^n = ([\d,]+): block crc ([0-9a-f]+), G\(\d+\) = \d+, max (\d+)")
rec = re.compile(r"^new maximum: G\(([\d,]+)\) = (\d+)")
blocks, records = {}, []
for line in LOG.open():
    if m := blk.match(line):
        n, crc, mx = int(m[1].replace(",", "")), m[2], int(m[3])
        if n in blocks and blocks[n] != (crc, mx):
            raise SystemExit(f"conflicting entries for n = {n:,}")
        blocks[n] = (crc, mx)
    elif m := rec.match(line):
        records.append((int(m[1].replace(",", "")), int(m[2])))
ends = np.array(sorted(blocks))
mx = np.array([blocks[n][1] for n in ends])
size = np.diff(ends, prepend=50_000)
ok = size == BLOCK
records = sorted(set(records))

out = HERE / "results"
out.mkdir(exist_ok=True)
txt = [f"{LOG}: {len(ends):,} blocks, last ends at n = {ends[-1]:,}",
       f"blocks of 10^9: {ok.sum():,}; left out (other size): "
       + ", ".join(f"[{e - s:,}, {e:,}) size {s:,}" for e, s in zip(ends[~ok], size[~ok])),
       f"block maxima: min {mx[ok].min()}, median {int(np.median(mx[ok]))}, max {mx[ok].max()}",
       "records: " + ", ".join(f"G({n:,}) = {v}" for n, v in records)]

# cross-check with the locally computed values
npy = HERE / "data" / "officers_2000000000.npy"
if npy.exists():
    g = np.load(npy, mmap_mode="r")
    for e in ends[:2]:
        if e <= len(g):
            local = int(g[e - BLOCK:e].max())
            txt.append(f"check block [{e - BLOCK:,}, {e:,}): board max {blocks[e][1]}, "
                       f"local max {local} -> {'ok' if local == blocks[e][1] else 'MISMATCH'}")

vals, cnt = np.unique(mx[ok], return_counts=True)
txt.append("\nhistogram of the 10^9-block maxima (value, blocks):")
txt += [f"  {v:4d} {c:6,d}" for v, c in zip(vals, cnt)]
# stationarity: the histogram of each quarter of the run
q = np.array_split(np.flatnonzero(ok), 4)
txt.append("\nshare of blocks with max >= 334 / >= 350 / >= 362, per quarter of the run:")
for i, idx in enumerate(q):
    m = mx[idx]
    txt.append(f"  Q{i + 1} n < {ends[idx[-1]]:.3g}: {np.mean(m >= 334):.3f} / {np.mean(m >= 350):.3f} / "
               f"{np.mean(m >= 362):.4f}, median {int(np.median(m))}")
(out / "board_max.txt").write_text("\n".join(txt) + "\n")
print("\n".join(txt[:5 + (2 if npy.exists() else 0)]))


def style(ax):
    ax.grid(axis="y", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    ax.tick_params(colors=INK2)


# histogram
fig, ax = plt.subplots(figsize=(10, 4))
ax.bar(vals, cnt, width=0.8, color=BLUE, edgecolor="white", linewidth=0.5)
ax.set_xlabel("largest nim-value in the block", color=INK2)
ax.set_ylabel("blocks (log scale)", color=INK2)
ax.set_yscale("log")
style(ax)
ax.set_title(f"Officers (.6), FPGA run: maximum per block of 10⁹  "
             f"({ok.sum():,} blocks, n < {ends[-1]:.3g})", loc="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(out / "board_max.png", dpi=130)

# along n
fig, ax = plt.subplots(figsize=(11, 4.5))
x = (ends - BLOCK / 2) / 1e12
ax.plot(x[ok], mx[ok], "o", ms=1.6, color=BLUE, alpha=0.35, mec="none", label="max per block of 10⁹")
rn = np.array([n for n, _ in records] + [ends[-1]]) / 1e12
rv = np.array([v for _, v in records] + [records[-1][1]])
ax.step(rn, rv, where="post", color=ORANGE, lw=1.5, label="running record")
for n, v in records:
    if n > 1e11:
        ax.annotate(f"{v}", (n / 1e12, v), xytext=(2, 4), textcoords="offset points",
                    fontsize=8, color=INK2)
ax.set_xlabel("heap size n (×10¹²)", color=INK2)
ax.set_ylabel("largest nim-value", color=INK2)
ax.set_xlim(0, ends[-1] / 1e12)
style(ax)
ax.legend(frameon=False, loc="lower right", bbox_to_anchor=(1, 1), ncol=2, fontsize=9)
ax.set_title("Officers (.6), FPGA run: maximum per block of 10⁹ along n",
             loc="left", fontsize=12, color=INK)
fig.tight_layout()
fig.savefig(out / "board_max_series.png", dpi=130)
