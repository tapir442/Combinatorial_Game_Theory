"""Simulate demodulation on the FPGA board, bit-exactly, before building it.

    uv run python analysis/officers-fourier/sim_board_demod.py

Hardware model (one value G(n) every 8 clocks; per line k):
    x      = G(n) - MEAN                                   signed, 9 bits
    P_k(n) = (P0_k + n * W_k) mod 2^48,  W_k = round(f_k * 2^48)   NCO, 48 bits
    i      = round(P_k(n) / 2^(48-L)) mod 2^L                 table index
    c, s   = round(A cos(2 pi i / 2^L)), round(A sin(...)),  A = 2^(Q-1) - 1
    re_k  += x * c,   im_k -= x * s                           48-bit accumulators
    every BLK values: send (re_k >> SHIFT, im_k >> SHIFT) as int32 pairs, clear
The host then has sum_n x e^{-2 pi i f_k n} over each block, scaled by A / 2^SHIFT,
at the exactly known frequency f_k = W_k / 2^48.  `board_sums()` is the golden model
for the testbench.

Part A: precision of the fixed-point sums against float sums at the same f_k (first
2^28 values), for several (L, Q).  Part B: the block length 2^18 against 2^14 (used so
far) on all 2e9 values, float: do phase, amplitude and frequency come out the same?
Writes results/sim_board_demod.txt.
"""
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).parent
SRC = HERE / "data" / "officers_2000000000.npy"
OUT = HERE / "results" / "sim_board_demod.txt"
MEAN = 114
PBITS = 48
MASK = (1 << PBITS) - 1
BLK = 1 << 18
CH = 1 << 24                       # chunk of values per numpy pass (multiple of BLK)

F0, F1, D = 0.3035916344, 0.3098544743, 0.0000823540      # f0, f1 from the 2e9 fit
LINES = {"f0": F0, "f1": F1, "D": D, "2D": 2 * D, "f0+D": F0 + D, "f0-D": F0 - D,
         "f0+2D": F0 + 2 * D, "1-2f0": 1 - 2 * F0, "1-2f0-D": 1 - 2 * F0 - D, "f1-f0": F1 - F0}
WORD = {k: int(round(f * 2**PBITS)) & MASK for k, f in LINES.items()}


def shift_for(Q, blk=BLK, xmax=211):
    """Smallest SHIFT with which the worst case |sum| fits in int32 (no overflow possible)."""
    worst = xmax * ((1 << (Q - 1)) - 1) * blk
    s = 0
    while worst >> s >= 1 << 31:
        s += 1
    return s


def tables(L, Q):
    A = (1 << (Q - 1)) - 1
    t = 2 * np.pi * np.arange(1 << L) / (1 << L)
    return np.round(A * np.cos(t)).astype(np.int64), np.round(A * np.sin(t)).astype(np.int64)


def board_sums(g, words, L, Q, n0=0, blk=BLK, shift=None):
    """Golden model: int32 (re, im) per block and line for G = g[0:], first index n0."""
    shift = shift_for(Q, blk) if shift is None else shift
    C, S = tables(L, Q)
    nb = len(g) // blk
    out = {k: np.empty((nb, 2), dtype=np.int64) for k in words}
    for s0 in range(0, nb * blk, CH):
        e = min(nb * blk, s0 + CH)
        x = np.asarray(g[s0:e], dtype=np.int64) - MEAN
        n = np.arange(n0 + s0, n0 + e, dtype=np.uint64)
        for k, W in words.items():
            P = (n * np.uint64(W)) & np.uint64(MASK)                 # P0 = n0 * W folded in
            i = ((P + np.uint64(1 << (PBITS - L - 1))) >> np.uint64(PBITS - L)) & np.uint64((1 << L) - 1)
            i = i.astype(np.int64)
            re = (x * C[i]).reshape(-1, blk).sum(axis=1)
            im = -(x * S[i]).reshape(-1, blk).sum(axis=1)
            assert np.abs(re).max() < 1 << 47 and np.abs(im).max() < 1 << 47
            out[k][s0 // blk:e // blk, 0] = re >> shift                 # arithmetic shift = floor
            out[k][s0 // blk:e // blk, 1] = im >> shift
    for k in out:
        assert np.abs(out[k]).max() < 1 << 31
    return out, shift


def float_sums(g, freqs, blk, n0=0):
    """Exact complex sums of (G - MEAN) e^{-2 pi i f n} per block."""
    nb = len(g) // blk
    out = {k: np.empty(nb, dtype=np.complex128) for k in freqs}
    for s0 in range(0, nb * blk, CH):
        e = min(nb * blk, s0 + CH)
        x = np.asarray(g[s0:e], dtype=np.float64) - MEAN
        n = np.arange(n0 + s0, n0 + e, dtype=np.float64)
        for k, f in freqs.items():
            ph = np.mod(f * n, 1.0)       # f*n < 1e9: float64 keeps ~1e-7 of a cycle
            out[k][s0 // blk:e // blk] = (x * np.exp(-2j * np.pi * ph)).reshape(-1, blk).sum(axis=1)
    return out


def base_sums(g, freqs, h0=1 << 16):
    """Per sub-block of h0 values: zs = sum z, zu = sum z * (n mod h0), z = (G - MEAN) e^{-2 pi i f n}.
    Rectangular and triangular windows of any length (multiple of 2 h0) are composed from these."""
    nh = len(g) // h0
    zs = {k: np.empty(nh, dtype=np.complex128) for k in freqs}
    zu = {k: np.empty(nh, dtype=np.complex128) for k in freqs}
    u = np.tile(np.arange(h0, dtype=np.float64), CH // h0)
    for s0 in range(0, nh * h0, CH):
        e = min(nh * h0, s0 + CH)
        x = np.asarray(g[s0:e], dtype=np.float64) - MEAN
        n = np.arange(s0, e, dtype=np.float64)
        for k, f in freqs.items():
            z = x * np.exp(-2j * np.pi * np.mod(f * n, 1.0))
            zs[k][s0 // h0:e // h0] = z.reshape(-1, h0).sum(axis=1)
            zu[k][s0 // h0:e // h0] = (z * u[: e - s0]).reshape(-1, h0).sum(axis=1)
    return zs, zu, h0


def window_sums(zs, zu, h0, length, kind):
    """Sums over rectangular blocks (hop = length) or triangular windows (hop = length/2),
    normalised so that a tone of amplitude a gives a * hop, i.e. track(..., hop) returns a."""
    if kind == "rect":
        m = length // h0
        return zs[: len(zs) // m * m].reshape(-1, m).sum(axis=1)
    H = length // 2                      # rising half: weight u = n mod H, falling: H - u
    m = H // h0
    s = zs[: len(zs) // m * m].reshape(-1, m)
    rise = (s * (np.arange(m) * h0)).sum(axis=1) + zu[: len(zs) // m * m].reshape(-1, m).sum(axis=1)
    fall = H * s.sum(axis=1) - rise
    return (rise[:-1] + fall[1:]) / H


def noise_floor(var, length, kind):
    """Mean |window sum| / hop for white noise of variance var (Rayleigh mean)."""
    if kind == "rect":
        v = var / length
    else:                                 # sum w^2 = 2 H^3 / 3, normalised by H^2
        v = var * 2 / (3 * (length // 2))
    return np.sqrt(np.pi / 4 * v)


def track(a, blk):
    """Phase tracking as in compare.py: fitted frequency offset, amplitude, residual phase sd."""
    m = np.arange(len(a))
    ph = np.unwrap(np.angle(a))
    c = np.polyfit(m, ph, 1)
    resid = ph - np.polyval(c, m)
    return c[0] / (2 * np.pi * blk), np.abs(a).mean() / blk, resid.std()


def main():
    txt = []
    say = lambda s="": (print(s, flush=True), txt.append(s))
    g = np.load(SRC, mmap_mode="r")
    exactf = {k: W / 2**PBITS for k, W in WORD.items()}
    say(f"lines and 48-bit frequency words (f = W / 2^48; |W/2^48 - f| <= 1.8e-15):")
    for k, W in WORD.items():
        say(f"  {k:8s} f = {LINES[k]:.10f}  W = 0x{W:012x}")
    var = float(np.asarray(g[:1 << 28], dtype=np.float64).var())
    noise = np.sqrt(BLK * var / 2)        # sd of the re or im part of a block sum from white noise

    import sys
    only_c = "C" in sys.argv[1:]
    # ---- A: precision
    NA = 1 << 28 if not only_c else 0
    say(f"\n== A: fixed point vs float, first {NA:,} values, block 2^18 "
        f"(noise sd of a block sum's re/im part: {noise:,.0f})")
    t = time.time()
    ref = float_sums(g[:NA], exactf, BLK)
    say(f"   float reference: {time.time() - t:.0f} s")
    say(f"{'L':>3} {'Q':>3} {'shift':>5}  {'line':8s} {'rms err/noise':>13} {'max err/noise':>13} "
        f"{'max |dphase| rad':>16} {'max |damp|/amp':>14}  table bits")
    for L, Q in ([] if only_c else [(10, 12), (10, 16), (12, 18), (14, 18)]):
        t = time.time()
        bs, sh = board_sums(g[:NA], WORD, L, Q)
        scale = (2**sh) / ((1 << (Q - 1)) - 1)
        first = True
        for k in WORD:
            z = (bs[k][:, 0] + 1j * bs[k][:, 1]) * scale
            err = z - ref[k]
            dph = np.abs(np.angle(z / ref[k]))
            dam = np.abs(np.abs(z) - np.abs(ref[k])) / np.abs(ref[k])
            bits = f"{2 * (1 << L) * Q:,}" if first else ""
            say(f"{L:>3} {Q:>3} {sh:>5}  {k:8s} {np.sqrt(np.mean(np.abs(err) ** 2) / 2) / noise:>13.2e} "
                f"{np.abs(err).max() / noise:>13.2e} {dph.max():>16.2e} {np.median(dam):>14.2e}  {bits}")
            first = False
        say(f"   ({time.time() - t:.0f} s)")

    # ---- B: block length, all values, float
    say(f"\n== B: block 2^18 vs 2^14, all {len(g):,} values, float sums")
    say(f"{'line':8s} {'f_fit 2^14':>16} {'f_fit 2^18':>16} {'diff':>9}  {'amp 2^14':>8} {'amp 2^18':>8}  "
        f"{'phase sd 2^14':>13} {'2^18':>6}")
    t = time.time()
    s14 = {} if only_c else float_sums(g, exactf, 1 << 14)
    say(f"   2^14: {time.time() - t:.0f} s")
    for k, f in ([] if only_c else exactf.items()):
        a14 = s14[k]
        a18 = a14[: len(a14) // 16 * 16].reshape(-1, 16).sum(axis=1)   # 16 blocks of 2^14 = one of 2^18
        f14, m14, r14 = track(a14, 1 << 14)
        f18, m18, r18 = track(a18, BLK)
        say(f"{k:8s} {f + f14:>16.12f} {f + f18:>16.12f} {f18 - f14:>9.1e}  {m14:>8.3f} {m18:>8.3f}  "
            f"{r14:>13.2f} {r18:>6.2f}")

    # ---- C: leakage.  Rectangular blocks leak a line at offset df with ~1/(pi df B); f0
    # (amplitude 27.8) 8.2e-5 away then shows up in the f0+-D channels.  Compare rectangular
    # 2^18, rectangular 2^20 and triangular 2^18 (hop 2^17), with D refined from the 2D line.
    Dr = 0.0000823864
    fr = {"f0": F0, "D": Dr, "f0+D": F0 + Dr, "f0-D": F0 - Dr, "f0+2D": F0 + 2 * Dr,
          "f0-2D": F0 - 2 * Dr, "f0+3D": F0 + 3 * Dr, "off": F0 + 0.5 * Dr}
    fr = {k: (int(round(f * 2**PBITS)) & MASK) / 2**PBITS for k, f in fr.items()}
    say(f"\n== C: leakage, D = {Dr} (from the 2D line); 'off' = f0 + D/2, no line expected")
    say(f"{'line':6s} {'rect 2^18 amp':>13} {'sd':>6}  {'rect 2^20 amp':>13} {'sd':>6}  "
        f"{'tri 2^18 amp':>12} {'sd':>6}  f_fit tri")
    cache = HERE / "data" / "demod_base_2e9.npz"
    t = time.time()
    if cache.exists():
        zz = np.load(cache)
        zs = {k: zz["s_" + k] for k in fr}
        zu = {k: zz["u_" + k] for k in fr}
        h0 = int(zz["h0"])
    else:
        zs, zu, h0 = base_sums(g, fr)
        np.savez(cache, h0=h0, **{"s_" + k: v for k, v in zs.items()}, **{"u_" + k: v for k, v in zu.items()})
    say(f"   base sums: {time.time() - t:.0f} s")
    var = float(np.asarray(g[:1 << 28], dtype=np.float64).var())
    cfg = [("rect", 1 << 18), ("rect", 1 << 20), ("tri", 1 << 18), ("tri", 1 << 20), ("tri", 1 << 22)]
    say("amplitude (mean |sum|/hop) and residual phase sd per window; floor = white-noise level")
    say(f"{'line':6s} " + " ".join(f"{k + ' 2^' + str(L.bit_length() - 1):>16s}" for k, L in cfg))
    say(f"{'floor':6s} " + " ".join(f"{noise_floor(var, L, k):>9.3f}{'':7s}" for k, L in cfg))
    for k, f in fr.items():
        row = []
        for kind, L in cfg:
            hop = L if kind == "rect" else L // 2
            _, m, r = track(window_sums(zs[k], zu[k], h0, L, kind), hop)
            row.append(f"{m:>9.3f} {r:>6.2f}")
        say(f"{k:6s} " + " ".join(row))

    OUT.write_text("\n".join(txt) + "\n")
    print(f"-> {OUT}")


if __name__ == "__main__":
    main()
