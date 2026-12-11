"""Follow the strongest spectral lines of .6 along n (complex demodulation).

For a line at frequency f, the signal x(n) = G(n) - mean is multiplied by exp(-2 pi i f n)
and averaged over blocks of B heap sizes.  The result is a slowly varying complex
amplitude A(m), one per block.  If the line is a pure tone at f, |A| is constant and
arg A grows linearly (slope 2 pi (f_true - f) B per block); a wandering phase means
the frequency drifts.

Output: results/baseband.txt and results/baseband_<name>.png.
"""
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

HERE = Path(__file__).parent
B = 1 << 14         # block length
CH = 1 << 22        # chunk for the complex multiply (bounded memory)


def demod(x, f):
    n = len(x) - len(x) % B
    out = np.empty(n // B, dtype=np.complex128)
    for s in range(0, n, CH):
        e = min(n, s + CH)
        idx = np.arange(s, e, dtype=np.float64)
        # phase mod 1 in float64: f*idx exact enough for idx < 2^27 (error < 1e-8 cycles)
        ph = np.mod(f * idx, 1.0)
        z = x[s:e] * np.exp(-2j * np.pi * ph)
        out[s // B:e // B] = z.reshape(-1, B).mean(axis=1)
    return out


def main():
    files = sorted((HERE / "data").glob("officers_*.npy"))
    g = np.load(sys.argv[1] if len(sys.argv) > 1 else files[-1])
    N = len(g)
    x = g.astype(np.float64) - g.mean()
    f0 = 30359165 / 1e8
    lines = {"f0": f0, "f0+D": 30367401 / 1e8, "1-2f0": 1 - 2 * f0, "D": 8236 / 1e8,
             "f3": 30985442 / 1e8, "f4": 39273438 / 1e8}
    rep = [f"N = {N:,}, block B = {B}"]
    res = HERE / "results"
    for name, f in lines.items():
        a = demod(x, f)
        m = np.arange(len(a))
        ph = np.unwrap(np.angle(a))
        amp = np.abs(a)
        # linear fit of the phase -> refined frequency
        c = np.polyfit(m, ph, 1)
        f_fit = f + c[0] / (2 * np.pi * B)
        resid = ph - np.polyval(c, m)
        # quadratic term -> frequency drift
        c2 = np.polyfit(m * B / N, ph, 2)
        rep.append(f"{name:6} f = {f:.10f}  fitted f = {f_fit:.12f}  period {1 / f_fit:.9f}  "
                   f"|A| mean {amp.mean():.3f} (sd {amp.std():.3f}, first 10% {amp[:len(a) // 10].mean():.3f}, "
                   f"last 10% {amp[-len(a) // 10:].mean():.3f})  phase residual sd {resid.std():.3f} rad, "
                   f"max {np.abs(resid).max():.2f} rad, quadratic coeff {c2[0]:.3f} rad")
        fig, ax = plt.subplots(2, 1, figsize=(12, 6), sharex=True)
        ax[0].plot(m * B, amp, lw=0.4)
        ax[0].set_ylabel("|A|")
        ax[0].set_title(f".6: demodulated line {name} at f = {f_fit:.10f} (block {B})")
        ax[1].plot(m * B, resid, lw=0.4)
        ax[1].set_ylabel("phase - linear fit (rad)")
        ax[1].set_xlabel("n")
        fig.tight_layout()
        fig.savefig(res / f"baseband_{name.replace('+', 'p').replace('-', 'm')}.png", dpi=110)
        plt.close(fig)
        print(rep[-1])
    (res / "baseband.txt").write_text("\n".join(rep) + "\n")


if __name__ == "__main__":
    main()
