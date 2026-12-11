"""Compute G(0..N-1) of .6 (Officers) with the rare-value method and save as data/officers_<N>.npy (uint16)."""
import sys, time, zlib
from pathlib import Path
import numpy as np
import octalgames as og

N = int(float(sys.argv[1])) if len(sys.argv) > 1 else 10**8
t = time.time()
s = og.compute("0.6", N, method="rare")
v = np.asarray(s.values, dtype=np.uint16)
dt = time.time() - t
out = Path(__file__).parent / "data" / f"officers_{N}.npy"
np.save(out, v)
print(f"N={N}  time={dt:.1f}s  max={v.max()}  argmax={v.argmax()}  crc32={zlib.crc32(v.tobytes()):08x}  -> {out}")
