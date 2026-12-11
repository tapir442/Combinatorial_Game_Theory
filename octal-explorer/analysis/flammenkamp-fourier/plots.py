"""Figures for README.md from data/g_<code>.npy and results/spectra.json.

  results/gallery_solved.png     spectra of the 20 solved games (second half of the values)
  results/gallery_partial.png    spectra of a selection of partly solved games
  results/fingerprints.png       all games: spectrum as one row of a heat map, sorted by line share
  results/share.png              line share and concentration (n90) per game, by group
  results/transition_<code>.png  spectrogram across the end of the preperiod
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.colors import LinearSegmentedColormap

import games as gm

HERE = Path(__file__).parent
RES = HERE / "results"
BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
COL = {"solved": BLUE, "partial": ORANGE, "open": AQUA}
SEQ = LinearSegmentedColormap.from_list("blues", ["#ffffff", "#cce3fd", "#84b9f3", "#338ced", "#1b64be", "#0e3d7e"])
plt.rcParams.update({"font.size": 9, "axes.edgecolor": INK2, "axes.labelcolor": INK, "xtick.color": INK2,
                     "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "figure.dpi": 110, "savefig.dpi": 200, "savefig.bbox": "tight"})


def load(code):
    return np.load(HERE / "data" / f"g_{code}.npy")


def welch(x, seg=1 << 14):
    m = len(x) // seg
    w = np.hanning(seg)
    blk = x[:m * seg].reshape(m, seg)
    blk = (blk - blk.mean(axis=1, keepdims=True)) * w
    p = (np.abs(np.fft.rfft(blk, axis=1)) ** 2).mean(axis=0)
    p /= p[1:].sum()                      # sum = 1: share of the variance per bin
    p[0] = np.nan
    return np.arange(len(p)) / seg, p


def spectrum_panel(ax, code, color, note):
    g = load(code)
    x = g[len(g) // 2:].astype(np.float64)
    f, p = welch(x)
    ax.semilogy(f, np.maximum(p, 1e-12), color=color, lw=0.6)
    ax.set_xlim(0, 0.5)
    ax.set_ylim(1e-8, 1)
    ax.set_title(code, loc="left", fontsize=9.5, color=INK, pad=22, fontweight="bold")
    ax.text(0, 1.015, note, transform=ax.transAxes, ha="left", va="bottom", fontsize=6.8, color=INK2,
            linespacing=1.15)
    ax.tick_params(labelsize=7)


def fmt(n):
    if n >= 10 ** 6:
        e = int(np.floor(np.log10(n)))
        return f"{n / 10 ** e:.1f}e{e}"
    return f"{n:,}"


def gallery_solved(S, info):
    codes = [c for c in info if info[c]["group"] == "solved"]
    fig, axs = plt.subplots(5, 4, figsize=(11, 12), sharex=True, sharey=True)
    for ax, c in zip(axs.flat, codes):
        r = S[c].get("w24", S[c])
        per, pre = info[c]["period"], info[c]["preperiod"]
        periodic = pre + per <= len(load(c)) // 2
        note = f"p = {fmt(per)}, pre = {fmt(pre)}\nline share {r['line_share']:.2f}, n90 = {r['n90']}"
        spectrum_panel(ax, c, BLUE if periodic else ORANGE, note)
    for ax in axs[-1]:
        ax.set_xlabel("frequency (cycles per heap size)")
    for ax in axs[:, 0]:
        ax.set_ylabel("share of variance per bin")
    fig.suptitle("Solved games (Flammenkamp, Table 3): spectra of G(n), n in [2^23, 2^24) (.165, 4.364: [2^19, 2^20))\n"
                 "blue: the window lies in the periodic part; orange: still (partly) in the preperiod;  Welch spectra, Hann windows of 2^14",
                 x=0.06, ha="left", fontsize=10, color=INK)
    fig.subplots_adjust(left=0.07, right=0.98, top=0.9, bottom=0.05, hspace=0.62, wspace=0.12)
    fig.savefig(RES / "gallery_solved.png")
    plt.close(fig)


def gallery_partial(S, info, codes):
    n = len(codes)
    cols = 4
    rows = (n + cols - 1) // cols
    fig, axs = plt.subplots(rows, cols, figsize=(11, 2.2 * rows), sharex=True, sharey=True)
    for ax in axs.flat[n:]:
        ax.set_visible(False)
    for ax, c in zip(axs.flat, codes):
        r = S[c].get("w24", S[c])
        grp = info[c]["group"]
        note = f"{'rare ' + str(info[c]['rare']) if grp == 'partial' else 'structure unknown'}\n" \
               f"line share {r['line_share']:.2f}, rank {r['rank']}"
        spectrum_panel(ax, c, COL[grp], note)
    for ax in axs[-1]:
        ax.set_xlabel("frequency")
    fig.suptitle("Partly solved (orange) and open (aqua) games: spectra of G(n), second half of the values (2^23..2^24 or 2^19..2^20)",
                 x=0.06, ha="left", fontsize=10, color=INK)
    fig.subplots_adjust(left=0.07, right=0.98, top=1 - 0.95 / (2.2 * rows), bottom=0.3 / (2.2 * rows),
                        hspace=0.7, wspace=0.12)
    fig.savefig(RES / "gallery_partial.png")
    plt.close(fig)


def fingerprints(S, info):
    order = sorted(S, key=lambda c: ({"solved": 0, "partial": 1, "open": 2}[S[c]["group"]], -S[c]["line_share"]))
    rows = []
    for c in order:
        g = load(c)
        x = g[len(g) // 2:].astype(np.float64)
        _, p = welch(x, 1 << 11)
        rows.append(np.log10(np.maximum(p[1:], 1e-8)))
    img = np.array(rows)
    fig, ax = plt.subplots(figsize=(10, 0.13 * len(order) + 1.2))
    im = ax.imshow(img, aspect="auto", cmap=SEQ, vmin=-4.5, vmax=-0.5, extent=(0, 0.5, len(order), 0),
                   interpolation="nearest")
    fig.colorbar(im, ax=ax, pad=0.01, fraction=0.03, shrink=0.3, anchor=(0, 1)).set_label("log10 share", fontsize=8)
    ax.set_yticks(np.arange(len(order)) + 0.5)
    ax.set_yticklabels(order, fontsize=5.5)
    for t, c in zip(ax.get_yticklabels(), order):
        t.set_color(COL[S[c]["group"]])
    b = [sum(1 for c in order if S[c]["group"] == g) for g in ("solved", "partial")]
    for y in (b[0], b[0] + b[1]):
        ax.axhline(y, color=INK, lw=0.8)
    ax.grid(False)
    ax.set_xlabel("frequency (cycles per heap size)")
    ax.set_title("Spectral fingerprints of all games (log power, second half of the values); "
                 "groups: solved / partly solved / open, each sorted by line share",
                 loc="left", fontsize=9, color=INK)
    fig.savefig(RES / "fingerprints.png")
    plt.close(fig)


def rare_count(info, c):
    r = str(info[c].get("rare", "")).replace("≥", "").strip()
    return float(r) if r.isdigit() else None


def share_plot(S, info):
    """Left: line share (W20) against Flammenkamp's number of rare values; middle: W20 against
    W24 share; right: histogram of the strongest line's frequency."""
    fig, axs = plt.subplots(1, 3, figsize=(12.5, 4.2), gridspec_kw=dict(width_ratios=[1.25, 1, 1]))
    ax = axs[0]
    for grp, sub, mk, lab in (("partial", "final", "s", "partly solved, rare set complete"),
                              ("partial", "growing", "D", "partly solved, rare set growing"),
                              ("open", None, "^", "open (sparse space unknown; ≥ count)"),
                              ("solved", None, "o", "solved")):
        cs = [c for c in S if S[c]["group"] == grp and (sub is None or S[c]["sub"] == sub)
              and rare_count(info, c)]
        ax.scatter([rare_count(info, c) for c in cs], [S[c]["line_share"] for c in cs], s=30, marker=mk,
                   color=COL[grp], edgecolor="white", lw=0.7, label=lab, zorder=3, alpha=0.95 if sub != "growing" else 0.6)
    for c in (".6", ".007", "grundy", ".364", ".143", ".024", ".454", ".106"):
        if c in S and rare_count(info, c):
            ax.annotate(c, (rare_count(info, c), S[c]["line_share"]), xytext=(4, 3), textcoords="offset points",
                        fontsize=7, color=INK2)
    ax.set_xscale("log")
    ax.set_xlabel("number of rare values (Flammenkamp)")
    ax.set_ylabel("line share of the variance, n in [2^19, 2^20)")
    ax.legend(frameon=True, framealpha=0.9, edgecolor="none", fontsize=7, loc="lower right")
    ax.set_title("Lines are strong where the sparse set is large", loc="left", fontsize=9, color=INK)
    ax = axs[1]
    cs = [c for c in S if "w24" in S[c] and S[c]["group"] != "solved"]
    x = [S[c]["line_share"] for c in cs]
    y = [S[c]["w24"]["line_share"] for c in cs]
    ax.plot([0, 1], [0, 1], color=INK2, lw=0.8, ls=(0, (3, 3)))
    ax.scatter(x, y, s=30, color=ORANGE, edgecolor="white", lw=0.7, zorder=3)
    for c, a, b in zip(cs, x, y):
        if c in (".6", "grundy", ".14", "4.324", "4.367"):
            ax.annotate(c, (a, b), xytext=(4, -9), textcoords="offset points", fontsize=7, color=INK2)
    ax.set_xlim(0, 0.75)
    ax.set_ylim(0, 0.75)
    ax.set_aspect("equal")
    ax.set_xlabel("line share, n in [2^19, 2^20)")
    ax.set_ylabel("line share, n in [2^23, 2^24)")
    ax.set_title(f"16 times further: {sum(b < a for a, b in zip(x, y))} of {len(cs)} lose line share",
                 loc="left", fontsize=9, color=INK)
    ax = axs[2]
    f = [S[c]["top"][0]["f"] for c in S if S[c]["group"] != "solved" and S[c]["top"]]
    ax.hist(f, bins=np.linspace(0, 0.5, 26), color=ORANGE, edgecolor="white", lw=1.5)
    ax.axvline(0.30359, color=BLUE, lw=1)
    ax.text(0.30, ax.get_ylim()[1] * 0.99, "f0 of .6 (0.3036) ", color=BLUE, fontsize=7, va="top", ha="right")
    ax.set_xlabel("frequency of the strongest line")
    ax.set_ylabel("games (partly solved and open)")
    ax.set_title("Where the strongest line sits", loc="left", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(RES / "share.png")
    plt.close(fig)


def transition(code, info, seg=1 << 14, lo=None, hi=None, fmax=0.5):
    f = HERE / "data" / f"long_{code}.npy"
    g = np.load(f, mmap_mode="r") if f.exists() else load(code)
    pre = info[code]["preperiod"]
    lo = 0 if lo is None else lo
    hi = len(g) if hi is None else hi
    x = g[lo:hi].astype(np.float64)
    m = len(x) // seg
    step = max(1, m // 400)
    cols = []
    for i in range(0, m, step):
        b = x[i * seg:(i + 1) * seg]
        b = (b - b.mean()) * np.hanning(seg)
        p = np.abs(np.fft.rfft(b)) ** 2
        p /= max(p[1:].sum(), 1e-30)
        cols.append(np.log10(np.maximum(p, 1e-9)))
    img = np.array(cols).T
    kmax = int(fmax * seg)
    fig, ax = plt.subplots(figsize=(10, 4))
    im = ax.imshow(img[:kmax + 1], aspect="auto", origin="lower", cmap=SEQ, vmin=-6, vmax=-0.5,
                   extent=(lo, lo + len(cols) * step * seg, 0, fmax), interpolation="nearest")
    fig.colorbar(im, ax=ax, pad=0.01, fraction=0.03).set_label("log10 share of the window's variance", fontsize=8)
    ax.axvline(pre, color=ORANGE, lw=1.2)
    right = pre > lo + 0.6 * (hi - lo)
    ax.text(pre, fmax * 0.98, f"end of the preperiod ({pre:,})  " if right else f"  end of the preperiod ({pre:,})",
            color=ORANGE, va="top", ha="right" if right else "left", fontsize=8,
            bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1))
    ax.grid(False)
    ax.set_xlabel("heap size n (window start)")
    ax.set_ylabel("frequency")
    ax.set_title(f"{code}: spectrogram (windows of {seg:,} values), period {info[code]['period']:,}",
                 loc="left", fontsize=9, color=INK)
    fig.savefig(RES / f"transition_{code}.png")
    plt.close(fig)


def main():
    info = gm.games()
    S = {r["code"]: r for r in json.loads((RES / "spectra.json").read_text())}
    what = sys.argv[1:] or ["solved", "partial", "fingerprints", "share", "transitions"]
    if "solved" in what:
        gallery_solved(S, info)
    if "partial" in what:
        sel = [".6", "grundy", ".007", ".004", ".143", ".14", ".371", ".114", ".205", ".166", ".774", ".364",
               ".024", ".06", ".414", ".346"]
        gallery_partial(S, info, [c for c in sel if c in S])
    if "fingerprints" in what:
        fingerprints(S, info)
    if "share" in what:
        share_plot(S, info)
    if "transitions" in what:
        for c, seg, hi in ((".376", 1 << 14, 4_500_000), (".56", 1 << 12, 700_000), (".127", 1 << 11, 120_000),
                           (".16", 1 << 14, 1_200_000), (".354", 1 << 16, 1 << 24),
                           (".054", 1 << 18, None), (".104", 1 << 18, None), (".454", 1 << 18, None)):
            if c in S and (hi is not None or (HERE / "data" / f"long_{c}.npy").exists()):
                transition(c, info, seg, hi=hi)


if __name__ == "__main__":
    main()
