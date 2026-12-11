"""Walsh spectrum over the value group: for every mask m, the mean of the character
chi_m(v) = (-1)^popcount(v & m) over the values G(n), n in a window, plain and twisted by (-1)^n:

    mu(m)  = mean_n chi_m(G(n))              (type 0: value sparseness)
    tw(m)  = mean_n (-1)^n chi_m(G(n))       (type 1: position sparseness, rare class by parity of n)

Both come from one fast Walsh-Hadamard transform of a value histogram (of all n, and of even n
minus odd n).  A sparse space with mask m shows up as mu(m) close to -1 (type 0) or |tw(m)|
close to 1 (type 1).  Flammenkamp's bitmask b is the mirrored complement of his bitstring; as a
mask over k value bits it is m = (2^k - 1) XOR int(b, 2).

Window: the second half of the computed values, n in [N/2, N) (N = 2^24 or 2^20).

Output: results/walsh.json, results/walsh.txt, results/walsh.png
"""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

import games as gm
from plots import AQUA, BLUE, COL, INK, INK2, ORANGE, RES

HERE = Path(__file__).parent


def fwht(a):
    a = a.astype(np.float64).copy()
    h = 1
    n = len(a)
    while h < n:
        a = a.reshape(-1, 2 * h)
        x, y = a[:, :h].copy(), a[:, h:].copy()
        a[:, :h], a[:, h:] = x + y, x - y
        a = a.reshape(n)
        h *= 2
    return a


def spectrum(g):
    k = max(1, int(g.max()).bit_length())
    size = 1 << k
    n0 = len(g) // 2
    x = g[n0:].astype(np.int64)
    par = (np.arange(n0, len(g)) & 1).astype(bool)
    h_all = np.bincount(x, minlength=size)
    h_tw = np.bincount(x[~par], minlength=size) - np.bincount(x[par], minlength=size)
    m = len(x)
    return k, fwht(h_all) / m, fwht(h_tw) / m


def flam_mask(bits, k):
    try:
        b = int(bits, 2)
    except (ValueError, TypeError):
        return None
    return ((1 << k) - 1) ^ (b & ((1 << k) - 1))


def main():
    info = gm.games()
    out = []
    for c, gi in info.items():
        f = HERE / "data" / f"g_{c}.npy"
        if not f.exists():
            continue
        g = np.load(f)
        k, mu, tw = spectrum(g)
        mu[0] = tw[0] = 0                          # trivial character
        i_mu = int(np.argmin(mu))                  # most negative plain mean
        i_tw = int(np.argmax(np.abs(tw)))
        # second best (a different mask), to see how unique the best one is
        mu2 = np.sort(mu)[1]
        tw2 = np.sort(np.abs(tw))[-2]
        fm = flam_mask(gi.get("mask"), k)
        typ = gi.get("type")
        r = dict(code=c, group=gi["group"], sub=gi.get("sub"), type=typ, k=k, N=len(g),
                 best_mu_mask=i_mu, best_mu=float(mu[i_mu]), second_mu=float(mu2),
                 best_tw_mask=i_tw, best_tw=float(tw[i_tw]), second_tw=float(tw2),
                 flam_mask=fm, flam_bits=gi.get("mask"))
        if fm is not None and fm:
            r["flam_mu"] = float(mu[fm])
            r["flam_tw"] = float(tw[fm])
            r["flam_found"] = (i_mu == fm) if typ == 0 else (i_tw == fm)
        # rare share under the best mask: (1 + mu) / 2 is the share with even popcount
        r["rare_share_best"] = (1 + float(mu[i_mu])) / 2
        out.append(r)
    (RES / "walsh.json").write_text(json.dumps(out, indent=1))
    with open(RES / "walsh.txt", "w") as fh:
        fh.write(f"{'code':8s} {'group':8s} type  k  best plain mask (mu)      2nd mu   best twisted mask (tw)   2nd |tw|  "
                 f"Flammenkamp mask: mu / tw  found\n")
        for r in sorted(out, key=lambda r: (r["group"], r["code"])):
            fl = (f"{r['flam_mask']:#7x}: {r['flam_mu']:+.4f} / {r['flam_tw']:+.4f}  {r['flam_found']}"
                  if "flam_mu" in r else "-")
            fh.write(f"{r['code']:8s} {r['group']:8s} {str(r['type']):4s} {r['k']:2d}  "
                     f"{r['best_mu_mask']:#7x} ({r['best_mu']:+.4f})  {r['second_mu']:+.4f}   "
                     f"{r['best_tw_mask']:#7x} ({r['best_tw']:+.4f})  {r['second_tw']:.4f}   {fl}\n")
    print(open(RES / "walsh.txt").read())
    plot(out, info)


def plot(out, info):
    fig, axs = plt.subplots(1, 2, figsize=(12, 4.6))
    ax = axs[0]
    for grp, mk in (("solved", "o"), ("partial", "s"), ("open", "^")):
        rs = [r for r in out if r["group"] == grp]
        x = [-r["best_mu"] for r in rs]              # 1 = perfect type-0 sparse space
        y = [abs(r["best_tw"]) for r in rs]           # 1 = perfect type-1 sparse space
        ax.scatter(x, y, s=34, marker=mk, color=COL[grp], edgecolor="white", lw=0.7, label=grp, zorder=3)
        for r, a, b in zip(rs, x, y):
            if r["code"] in (".024", ".414", ".106", ".104", ".005", ".764", ".6", ".604", ".163", "4.367"):
                ax.annotate(r["code"], (a, b), xytext=(4, 3), textcoords="offset points", fontsize=7, color=INK2)
    ax.set_xlim(-0.03, 1.08)
    ax.set_ylim(-0.03, 1.08)
    ax.set_xlabel("best plain character: −mean χ_m(G(n))   (1 = value sparseness, type 0)")
    ax.set_ylabel("best twisted character: |mean (−1)^n χ_m(G(n))|   (1 = type 1)")
    ax.legend(frameon=False, fontsize=8, loc="center")
    ax.set_title("Best Walsh character per game (second half of the values)", loc="left", fontsize=9, color=INK)
    # right: full plain spectrum of three games (sorted means)
    ax = axs[1]
    for c, col in ((".6", BLUE), (".007", ORANGE), (".024", AQUA)):
        f = HERE / "data" / f"g_{c}.npy"
        if not f.exists():
            continue
        k, mu, tw = spectrum(np.load(f))
        mu[0] = 0
        v = np.sort(mu)
        ax.plot(np.arange(1, len(v) + 1), v, color=col, lw=1.2, label=f"{c} (k = {k})")
    ax.set_xscale("log")
    ax.axhline(0, color=INK2, lw=0.6)
    ax.set_xlabel("masks, sorted by mean")
    ax.set_ylabel("mean of χ_m(G(n))")
    ax.legend(frameon=False, fontsize=8)
    ax.set_title("Sorted Walsh spectrum: one outlier at −1 = a sparse space", loc="left", fontsize=9, color=INK)
    fig.tight_layout()
    fig.savefig(RES / "walsh.png")
    plt.close(fig)


if __name__ == "__main__":
    main()
