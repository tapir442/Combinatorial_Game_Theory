#!/usr/bin/env python3
"""Bit-exact model of demod.sv: the cosine/sine table and the sums the board sends.

    demod_model.py table OUT.hex            write the table for $readmemh
    demod_model.py vectors DIR N0 COUNT HLOG [J0]   test vectors for tb_demod.sv

The unit demodulates the computed values at NCH fixed frequencies.  Channel k has a
48-bit frequency word W_k (f_k = W_k / 2^48) and a phase register P_k that holds
(n W_k + 2^35) mod 2^48 for the heap n of the next value (the 2^35 rounds the table
index).  For each computed value G(n), with x = G(n) - MEAN:

    i     = P_k >> 36                    (12-bit table index)
    c, ms = TABLE[i]                     round(A cos(2 pi i/4096)), round(-A sin(...)), A = 2^17 - 1
    S1_k += x * (c + j ms)               48-bit complex sum over the sub-block
    S2_k += S1_k                         (after the update) 64-bit: S2 = sum_j (H - j) z_j
    P_k  += W_k

Sub-blocks have H = 2^HLOG values; the sub-block position of the first value after a
configuration is J0.  After the value at position H - 1 the unit hands (S1, S2) of all
channels to the host and starts again from 0.  The host builds rectangular windows
from S1 and triangular ones from S1 and S2 (see analysis/officers-fourier/
sim_board_demod.py, window_sums(): there zu = sum_j j z_j = H S1 - S2).
"""
import math
import sys
from pathlib import Path

MEAN = 114
L = 12
Q = 18
A = (1 << (Q - 1)) - 1
PBITS = 48
MASK48 = (1 << PBITS) - 1
HALF = 1 << (PBITS - L - 1)          # 2^35: rounds the table index
NCH = 12


def table():
    """[(cos, -sin)] as signed ints, 4096 entries."""
    t = []
    for i in range(1 << L):
        a = 2 * math.pi * i / (1 << L)
        t.append((int(round(A * math.cos(a))), int(round(-A * math.sin(a)))))
    return t


def table_hex(t):
    """36 bits per entry: cos in [35:18], -sin in [17:0], two's complement."""
    m = (1 << Q) - 1
    return "".join(f"{((c & m) << Q) | (s & m):09x}\n" for c, s in t)


def phase0(n, w):
    """Phase register for heap n: (n w + 2^35) mod 2^48."""
    return (n * w + HALF) & MASK48


def sums(G, n0, words, hlog, j0, t=None):
    """Records for the values G[0], G[1], ... = G(n0), G(n0+1), ...: a list of
    (seq, [(s1re, s1im, s2re, s2im) per channel]) for every completed sub-block."""
    t = table() if t is None else t
    H = 1 << hlog
    P = [phase0(n0, w) for w in words]
    s1 = [[0, 0] for _ in words]
    s2 = [[0, 0] for _ in words]
    j, seq, out = j0, 0, []
    for g in G:
        x = g - MEAN
        for k, w in enumerate(words):
            c, ms = t[P[k] >> (PBITS - L)]
            s1[k][0] += x * c
            s1[k][1] += x * ms
            s2[k][0] += s1[k][0]
            s2[k][1] += s1[k][1]
            P[k] = (P[k] + w) & MASK48
        j += 1
        if j == H:
            out.append((seq, [(a[0], a[1], b[0], b[1]) for a, b in zip(s1, s2)]))
            seq += 1
            j = 0
            s1 = [[0, 0] for _ in words]
            s2 = [[0, 0] for _ in words]
    return out


FILE_MAGIC = b"DMD1"


def file_header(n0, j0, hlog, words):
    """Header of a record file: magic, n0 (heap of the first value after 'Z'), j0, hlog,
    channel count, the frequency words; then the records as received (seq u32,
    flags u8, per channel s1re s1im i48, s2re s2im i64, little-endian)."""
    return (FILE_MAGIC + n0.to_bytes(8, "little") + j0.to_bytes(4, "little") + bytes([hlog, len(words)])
            + b"".join(w.to_bytes(8, "little") for w in words))


def read_records(path):
    """(n0, j0, hlog, words, [(seq, flags, n_start, [(s1re, s1im, s2re, s2im)] per channel)]);
    n_start = heap of the record's first value (the first record of a file may be partial:
    it starts at n0, not at n_start)."""
    data = Path(path).read_bytes()
    assert data[:4] == FILE_MAGIC, path
    n0 = int.from_bytes(data[4:12], "little")
    j0 = int.from_bytes(data[12:16], "little")
    hlog, nch = data[16], data[17]
    words = [int.from_bytes(data[18 + 8 * i:26 + 8 * i], "little") for i in range(nch)]
    off, size, recs = 18 + 8 * nch, 5 + 28 * nch, []
    base = n0 - j0
    while off + size <= len(data):
        r = data[off:off + size]
        seq, flags = int.from_bytes(r[:4], "little"), r[4]
        ch, o = [], 5
        for _ in range(nch):
            ch.append(tuple(int.from_bytes(r[o + a:o + b], "little", signed=True)
                            for a, b in ((0, 6), (6, 12), (12, 20), (20, 28))))
            o += 28
        recs.append((seq, flags, base + (seq << hlog), ch))
        off += size
    return n0, j0, hlog, words, recs


def default_words():
    """The 12 channels used on the board: f0, f1, D, 2D, f0+-D, f0+-2D, 1-2f0,
    1-2f0-D, f1-f0 and an empty control channel f0 + D/2."""
    f0, f1, D = 0.3035916344, 0.3098544743, 0.0000823864
    fs = [f0, f1, D, 2 * D, f0 + D, f0 - D, f0 + 2 * D, f0 - 2 * D, 1 - 2 * f0, 1 - 2 * f0 - D,
          f1 - f0, f0 + D / 2]
    return [int(round(f * 2**PBITS)) & MASK48 for f in fs]


def main():
    if len(sys.argv) >= 3 and sys.argv[1] == "table":
        Path(sys.argv[2]).write_text(table_hex(table()))
        return
    if len(sys.argv) >= 6 and sys.argv[1] == "vectors":
        import random
        d = Path(sys.argv[2])
        n0, count, hlog = int(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
        j0 = int(sys.argv[6]) if len(sys.argv) > 6 else 5
        d.mkdir(parents=True, exist_ok=True)
        rng = random.Random(1)
        # values with the range of Officers' (0 .. 388), extremes included
        G = [rng.choice((0, 1, 388, 255, 114)) if i % 97 == 0 else rng.randrange(0, 389) for i in range(count)]
        words = default_words()
        words[0] = rng.getrandbits(48)                   # and some arbitrary words
        words[11] = MASK48
        (d / "g.hex").write_text("".join(f"{g:03x}\n" for g in G))
        (d / "cfg.hex").write_text(f"{j0:08x}\n" + "".join(f"{w:012x} {phase0(n0, w):012x}\n" for w in words))
        (d / "table.hex").write_text(table_hex(table()))
        recs = sums(G, n0, words, hlog, j0)
        m48, m64 = (1 << 48) - 1, (1 << 64) - 1
        with open(d / "expect.hex", "w") as f:
            for seq, ch in recs:
                for a, b, c, e in ch:
                    f.write(f"{seq:08x} {a & m48:012x} {b & m48:012x} {c & m64:016x} {e & m64:016x}\n")
        print(f"{d}: {count} values from n0 = {n0}, H = 2^{hlog}, j0 = {j0}: {len(recs)} records")
        return
    sys.exit(__doc__)


if __name__ == "__main__":
    main()
