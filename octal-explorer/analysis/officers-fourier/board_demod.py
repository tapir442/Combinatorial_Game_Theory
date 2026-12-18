"""Analyse the demodulation records from the FPGA board (fpga-demod branch, demod.sv).

    uv run python analysis/officers-fourier/board_demod.py [RECORDS.bin]

The board sends per sub-block of h0 = 2^18 values and per channel k
    S1 = sum_j z_j,   S2 = sum_j (h0 - j) z_j,   z_j = A (G(n) - 114) e^{-2 pi i f_k n}
(A = 2^17 - 1 the table amplitude, n the absolute heap, f_k = W_k / 2^48 from the file
header).  So zs = S1 / A and zu = sum_j j z_j / A = (h0 S1 - S2) / A are exactly the base
sums of sim_board_demod.base_sums(), and window_sums() builds the windows from them.

The first record of a file is partial (it starts at n0, j0 values into its sub-block) and is
dropped; so is the tail from the first break in the sequence numbers (a record corrupted
when the UART stream lost sync, 2026-12-12).

For comparison the same frequency words are demodulated on the first 2e9 values
(data/officers_2000000000.npy; base sums cached in data/demod_base_2e9_board.npz).

Per channel (triangular windows of 2^20, hop 2^19, as chosen in sim_board_demod part C):
amplitude (mean |sum| / hop), first vs last 10 %, fitted frequency, residual phase sd,
and for the strong lines the phase structure function
    SF(tau) = var(phi(t + tau) - phi(t))   (the mean increment, i.e. the linear drift, removed)
For a phase doing a random walk SF grows like tau; for a bounded wander it levels off at
2 var(phi).  Writes results/board_demod-<n0>.txt and results/board_demod-<n0>_*.png, <n0> from
the record file name demod-<n0>.bin, so each day keeps its own results.
"""
import sys
import time
from pathlib import Path

import numpy as np

from sim_board_demod import base_sums, noise_floor, window_sums

HERE = Path(__file__).parent
REC = Path("/home/tapir/research-disk/octal-demod-wt/octal-explorer/fpga/build/demod/"
           "demod-33987000050000.bin")
G2E9 = HERE / "data" / "officers_2000000000.npy"
CACHE = HERE / "data" / "demod_base_2e9_board.npz"
RES = HERE / "results"
A = (1 << 17) - 1
NAMES = ["f0", "f1", "D", "2D", "f0+D", "f0-D", "f0+2D", "f0-2D", "1-2f0", "1-2f0-D", "f1-f0", "off"]
WIN = 1 << 20
HOP = WIN // 2
STRONG = ["f0", "f1", "f0+2D", "f0-D", "f0-2D", "D", "1-2f0"]   # SNR >> 1 at tri 2^20


def read_records(path):
    """n_first (heap of the first full sub-block), hlog, words, zs, zu (n_rec x nch complex)."""
    d = np.memmap(path, dtype=np.uint8, mode="r")
    assert bytes(d[:4]) == b"DMD1", path
    n0 = int.from_bytes(bytes(d[4:12]), "little")
    j0 = int.from_bytes(bytes(d[12:16]), "little")
    hlog, nch = int(d[16]), int(d[17])
    words = [int.from_bytes(bytes(d[18 + 8 * i:26 + 8 * i]), "little") for i in range(nch)]
    hdr, size = 18 + 8 * nch, 5 + 28 * nch
    nrec = (len(d) - hdr) // size
    r = np.asarray(d[hdr:hdr + nrec * size]).reshape(nrec, size)
    seq = r[:, :4].copy().view("<u4").ravel().astype(np.int64)
    flags = r[:, 4]
    # keep the run of consecutive seq from 1 on (seq 0 is partial), flags 0
    good = (seq == np.arange(nrec)) & (flags == 0)
    stop = int(np.argmin(good[1:])) + 1 if not good[1:].all() else nrec
    keep = slice(1, stop)
    info = dict(n0=n0, j0=j0, nrec=nrec, kept=stop - 1, dropped_tail=nrec - stop)

    def sint(b, w):                        # little-endian signed ints of w bytes
        v = np.zeros(b.shape[0], dtype=np.int64)
        for i in range(w):
            v |= b[:, i].astype(np.int64) << (8 * i)
        if w < 8:
            v = np.where(v >= 1 << (8 * w - 1), v - (1 << (8 * w)), v)
        return v

    h0 = 1 << hlog
    zs = np.empty((stop - 1, nch), dtype=np.complex128)
    zu = np.empty((stop - 1, nch), dtype=np.complex128)
    rr = r[keep]
    for k in range(nch):
        o = 5 + 28 * k
        s1 = sint(rr[:, o:o + 6], 6) + 1j * sint(rr[:, o + 6:o + 12], 6)
        s2 = sint(rr[:, o + 12:o + 20], 8).astype(np.float64) + 1j * sint(rr[:, o + 20:o + 28], 8)
        zs[:, k] = s1 / A
        zu[:, k] = (h0 * s1 - s2) / A
    n_first = n0 - j0 + h0
    return n_first, hlog, words, zs, zu, info


def track(a, hop):
    """frequency offset, mean amplitude, residual phase (after a linear fit) of a window series."""
    m = np.arange(len(a), dtype=np.float64)
    ph = np.unwrap(np.angle(a))
    c = np.polyfit(m, ph, 1)
    return c[0] / (2 * np.pi * hop), np.abs(a).mean() / hop, ph - np.polyval(c, m)


def structure(ph, lags):
    out = []
    for L in lags:
        if L >= len(ph) // 4:
            out.append(np.nan)
            continue
        d = ph[L:] - ph[:-L]
        out.append(float(d.var()))
    return np.array(out)


def main():
    txt = []
    say = lambda s="": (print(s, flush=True), txt.append(s))
    path = Path(sys.argv[1]) if len(sys.argv) > 1 else REC
    tag = "board_demod-" + path.stem.removeprefix("demod-")
    t = time.time()
    n1, hlog, words, zs, zu, info = read_records(path)
    h0 = 1 << hlog
    nb = zs.shape[0]
    fk = {k: w / 2**48 for k, w in zip(NAMES, words)}
    say(f"records: {path}")
    say(f"  n0 = {info['n0']:,}, j0 = {info['j0']}, {info['nrec']:,} records; kept {info['kept']:,} "
        f"full sub-blocks of 2^{hlog} (first partial one dropped, {info['dropped_tail']} at the end "
        f"after the sequence break)")
    say(f"  heaps {n1:,} .. {n1 + nb * h0 - 1:,} ({nb * h0:.4e} values), read in {time.time() - t:.0f} s")

    # 2e9 reference at the same words
    t = time.time()
    if CACHE.exists() and list(np.load(CACHE)["words"]) == words:
        zz = np.load(CACHE)
        rs, ru = zz["zs"], zz["zu"]
    else:
        g = np.load(G2E9, mmap_mode="r")
        a, b, _ = base_sums(g, {k: f for k, f in fk.items()}, h0)
        rs = np.stack([a[k] for k in NAMES], axis=1)
        ru = np.stack([b[k] for k in NAMES], axis=1)
        np.savez(CACHE, words=np.array(words, dtype=np.uint64), zs=rs, zu=ru)
    say(f"  2e9 reference sums at the same words: {time.time() - t:.0f} s")

    # white-noise floor from the variance of G - 114 (stationary; from the 2e9 values)
    g = np.load(G2E9, mmap_mode="r")
    var = float(np.asarray(g[:1 << 28], dtype=np.float64).var())
    floor = noise_floor(var, WIN, "tri")

    say(f"\n== per channel, triangular windows 2^20 (hop 2^19); floor (white noise) {floor:.3f}")
    say("   amp = mean |window sum| / hop; f_fit = f_k + fitted drift; sd = residual phase sd (rad)")
    say(f"{'line':8s} {'f_k (word)':>15s} | {'amp 2e9':>7s} {'f_fit 2e9':>16s} {'sd':>6s} | "
        f"{'amp board':>9s} {'first10%':>8s} {'last10%':>8s} {'f_fit board':>16s} {'sd':>7s} "
        f"{'|a|<3fl':>7s}")
    res = {}
    for i, k in enumerate(NAMES):
        wb = window_sums(zs[:, i], zu[:, i], h0, WIN, "tri")
        wr = window_sums(rs[:, i], ru[:, i], h0, WIN, "tri")
        dfr, ar, phr = track(wr, HOP)
        dfb, ab, phb = track(wb, HOP)
        amp = np.abs(wb) / HOP
        t10 = len(amp) // 10
        low = float((amp < 3 * floor).mean())
        res[k] = dict(wb=wb, wr=wr, phb=phb, phr=phr, ab=ab, ar=ar)
        say(f"{k:8s} {fk[k]:>15.12f} | {ar:>7.3f} {fk[k] + dfr:>16.13f} {phr.std():>6.2f} | "
            f"{ab:>9.3f} {amp[:t10].mean():>8.3f} {amp[-t10:].mean():>8.3f} {fk[k] + dfb:>16.13f} "
            f"{phb.std():>7.2f} {low:>7.3f}")

    # phase structure function of the strong lines; drift removed per data set
    lags = np.unique(np.round(2 ** np.arange(0, 22, 0.5)).astype(int))
    say(f"\n== phase structure function SF(tau) = var(phi(t+tau) - phi(t)) [rad^2], tau in values "
        f"(lag x 2^19); mean increment removed")
    say(f"{'tau':>10s} " + " ".join(f"{k + ' 2e9':>11s} {k + ' brd':>11s}" for k in STRONG[:4]))
    sf = {}
    for k in STRONG:
        sf[k] = (structure(res[k]["phr"], lags), structure(res[k]["phb"], lags))
    for j, L in enumerate(lags):
        if np.isnan(sf["f0"][1][j]):
            continue
        say(f"{L * HOP:>10.2e} " + " ".join(f"{sf[k][0][j]:>11.3f} {sf[k][1][j]:>11.3f}" for k in STRONG[:4]))
    say("\n   slope of log SF vs log tau (board), over lag ranges:")
    for k in STRONG:
        s = sf[k][1]
        row = []
        for lo, hi in ((1, 64), (64, 4096), (4096, 1 << 18), (1 << 18, 1 << 21)):
            m = (lags >= lo) & (lags <= hi) & ~np.isnan(s) & (s > 0)
            if m.sum() >= 2:
                row.append(f"{lo * HOP:.0e}-{hi * HOP:.0e}: {np.polyfit(np.log(lags[m]), np.log(s[m]), 1)[0]:5.2f}")
        say(f"   {k:8s} " + "   ".join(row))

    # random-walk calibration: a pure random walk of the same length, detrended like the data,
    # gives these slopes (the linear fit and the few independent long intervals flatten SF)
    say("\n   the same slopes for a simulated random walk (same length, linear fit removed), "
        "mean +- sd of 20 runs:")
    rng = np.random.default_rng(1)
    ranges = ((1, 64), (64, 4096), (4096, 1 << 18), (1 << 18, 1 << 21))
    sl = []
    for _ in range(20):
        w = np.cumsum(rng.standard_normal(len(res["f0"]["phb"])))
        m = np.arange(len(w), dtype=np.float64)
        w -= np.polyval(np.polyfit(m, w, 1), m)
        s = structure(w, lags)
        row = []
        for lo, hi in ranges:
            mm = (lags >= lo) & (lags <= hi) & ~np.isnan(s)
            row.append(np.polyfit(np.log(lags[mm]), np.log(s[mm]), 1)[0])
        sl.append(row)
    sl = np.array(sl)
    say("   walk     " + "   ".join(f"{lo * HOP:.0e}-{hi * HOP:.0e}: {a:5.2f} +- {b:4.2f}"
                                   for (lo, hi), a, b in zip(ranges, sl.mean(0), sl.std(0))))

    # diffusion constant of each phase: SF(tau) / tau in the linear range 3e7 .. 2e9
    say("\n== phase diffusion constant D_phi = SF(tau) / tau (tau 3e7 .. 2e9), line width "
        "FWHM = D_phi / (2 pi), coherence length 2 / D_phi")
    say(f"{'line':8s} {'D_phi 2e9':>10s} {'D_phi board':>11s} {'FWHM':>9s} {'coh.len':>9s}")
    for k in STRONG:
        m = (lags * HOP >= 3e7) & (lags * HOP <= 2e9)
        dr = np.nanmedian(sf[k][0][m] / (lags[m] * HOP))
        db = np.nanmedian(sf[k][1][m] / (lags[m] * HOP))
        say(f"{k:8s} {dr:>10.3e} {db:>11.3e} {db / (2 * np.pi):>9.2e} {2 / db:>9.2e}")

    # phase locking: the phase of a combination line against the same combination of the
    # phases of f0, f1, D.  Window sum of line k ~ (a/2) e^{i (2 pi (f_true - f_k) n + theta)},
    # so psi = arg w_c - sum c_i arg w_i + 2 pi n dW / 2^48, dW = W_c - sum c_i W_i (mod 2^48).
    # Locked lines give a constant psi (R = |mean e^{i psi}| near 1), the same in both ranges.
    W = dict(zip(NAMES, words))
    combos = {"2D": {"D": 2}, "f0+D": {"f0": 1, "D": 1}, "f0-D": {"f0": 1, "D": -1},
              "f0+2D": {"f0": 1, "D": 2}, "f0-2D": {"f0": 1, "D": -2}, "1-2f0": {"f0": -2},
              "1-2f0-D": {"f0": -2, "D": -1}, "f1-f0": {"f1": 1, "f0": -1}, "off": {"f0": 1, "D": 1}}
    say("\n== phase locking: psi = arg(line) - sum c_i arg(base line), base lines f0, f1, D "
        "(tri 2^20 windows)")
    say("   R = |mean e^{i psi}| (1: locked, ~0: independent); psi0 = arg mean e^{i psi}")
    say(f"{'line':8s} {'= combination':16s} {'R 2e9':>6s} {'psi0 2e9':>8s} {'R board':>8s} {'psi0 brd':>8s}")
    for k, cmb in combos.items():
        dW = (W[k] - sum(c * W[b] for b, c in cmb.items())) % (1 << 48)
        if dW >= 1 << 47:
            dW -= 1 << 48
        out = []
        for key, n_start in (("wr", 0), ("wb", n1)):
            nc = n_start + (np.arange(len(res[k][key])) + 1) * HOP     # window centres
            psi = np.angle(res[k][key]) - sum(c * np.angle(res[b][key]) for b, c in cmb.items())
            psi = psi + 2 * np.pi * np.mod(nc.astype(np.float64) * dW / 2**48, 1.0) if abs(dW) < 1 << 20 \
                else psi + 2 * np.pi * np.array([(int(x) * dW % (1 << 48)) / 2**48 for x in nc])
            e = np.exp(1j * psi).mean()
            out.append((abs(e), np.angle(e)))
        lab = " ".join(f"{c:+d}{b}" for b, c in cmb.items())
        say(f"{k:8s} {lab:16s} {out[0][0]:>6.3f} {out[0][1]:>8.3f} {out[1][0]:>8.3f} {out[1][1]:>8.3f}")

    # plots
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(8, 5.5))
    for k in STRONG:
        l, = ax.loglog(lags * HOP, sf[k][1], label=f"{k} board")
        ax.loglog(lags * HOP, sf[k][0], "--", color=l.get_color(), alpha=0.7)
    x = np.array([HOP, 1e12])
    ax.set_xlabel("lag τ (heap sizes)")
    ax.set_ylabel("var(φ(t+τ) − φ(t))  [rad²]")
    ax.set_title(f"Officers: phase structure function, tri 2²⁰ windows\n"
                 f"solid: board n = {n1:.4e} … {n1 + nb * h0:.4e}; dashed: n < 2·10⁹")
    ax.legend(fontsize=8)
    ax.grid(True, which="both", alpha=0.3)
    fig.tight_layout()
    fig.savefig(RES / f"{tag}_sf.png", dpi=120)

    fig, axs = plt.subplots(3, 1, figsize=(10, 8), sharex=True)
    nn = (n1 + (np.arange(len(res["f0"]["phb"])) + 1) * HOP) / 1e12
    step = max(1, len(nn) // 20000)
    for k in ["f0", "f1", "f0+2D"]:
        axs[0].plot(nn[::step], res[k]["phb"][::step], lw=0.6, label=k)
        axs[1].plot(nn[::step], np.abs(res[k]["wb"][::step]) / HOP, lw=0.4, label=k)
    axs[0].set_ylabel("residual phase [rad]")
    axs[1].set_ylabel("|A| (tri 2²⁰)")
    for k in ["off", "f0+D"]:
        axs[2].plot(nn[::step], np.abs(res[k]["wb"][::step]) / HOP, lw=0.4, label=k)
    axs[2].axhline(floor, color="k", ls=":", label="white-noise floor")
    axs[2].set_ylabel("|A|")
    axs[2].set_xlabel("n / 10¹²")
    for a in axs:
        a.legend(fontsize=8, loc="upper right")
        a.grid(alpha=0.3)
    fig.tight_layout()
    fig.savefig(RES / f"{tag}_series.png", dpi=120)

    out = RES / f"{tag}.txt"
    out.write_text("\n".join(txt) + "\n")
    print(f"-> {out}")


if __name__ == "__main__":
    main()
