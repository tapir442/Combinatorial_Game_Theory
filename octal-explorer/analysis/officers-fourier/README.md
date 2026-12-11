# Fourier analysis of Officers (`.6`): 10⁸ values, compared up to 2·10⁹, block maxima up to 3·10¹³

Done on 2026-12-10.

## Reproduce

From `octal-explorer/`:

```sh
uv run python analysis/officers-fourier/compute_values.py 1e8   # 73 s on 24 threads (rare-value method)
# or the C version (same values, same output line; needs no Python):
(cd analysis/officers-fourier && make && ./compute_values 1e8)   # [threads] [out.npy]
uv run python analysis/officers-fourier/fourier.py              # periodograms, peaks, Welch plots (~1 min)
uv run python analysis/officers-fourier/baseband.py             # follow the main lines along n (~20 s)
uv run python analysis/officers-fourier/lines.py                # list lines, express them in a base (~5 s)
```

`compute_values.py` writes `data/officers_100000000.npy` (uint16, 200 MB, git-ignored).
Check: max G = 325, first reached at n = 19,739,543; CRC-32 of the array is `1686738b`.

## Results

`results/peaks.txt`, `results/lines.txt`, `results/baseband.txt`, `results/summary.json`, and the plots.

1. **The spectrum of G(n) is a set of sharp lines on a flat (white) background.**  The
   lines carry about 41 % of the variance (`lines.txt`); the rest is spread evenly over
   all frequencies.  The Welch spectra of the first and the last 10 % of the sequence look
   the same (`welch_value_rare_bit0.png`), so the structure is stationary.

2. **One dominant line**, at

   f₀ = 0.30359164 (period 3.293898 heap sizes),

   holds 27 % of the variance by itself, or about 31 % with its wings.  Its amplitude is
   constant along n: the demodulated |A| is 27.8 in the first 10 % and in the last 10 %
   (`baseband.txt`, `baseband_f0.png`).  Its phase is not that of a pure tone, though.
   After a linear fit it still wanders like a slow random walk, by up to ±4 rad over 10⁸
   heap sizes.  That is why the line is a few bins wide, with wings ±200–400 bins
   (±2–4·10⁻⁶) away.  So G(n) is far from random: about a quarter of its variance is
   one nearly periodic oscillation with period ≈ 3.2939, which is irrational as far as we
   can tell.  The nearest fractions with small denominators miss it by several bins.

3. **Almost every line is an integer combination of three frequencies**, modulo 1 and up
   to sign:

   | Base | Frequency | Period |
   |---|---|---|
   | f₀ | 0.30359165 | 3.2939 |
   | f₁ | 0.30985442 | 3.2273 |
   | D | 0.00008235 | ≈ 12,143 |

   Lines with |coefficients| ≤ 5 account for 36 % of the variance.  Most of the other
   5 % is in the wings of f₀ and of f₀ + 2D, and each leftover line holds at most
   0.004 %.  Examples:

   - f₀ + mD for m = −3…3 (a modulation of the main oscillation with period ≈ 12,143)
   - 1 − 2f₀ = 0.39281670 (the second harmonic, folded back), and 1 − 2f₀ + mD
   - f₁ − f₀ = 0.0062628 (period 159.67), 2f₀ + f₁ − 1 = 0.0829623,
     1 − 3f₀ − D = 0.0891427, and others

   So, as far as 10⁸ values show, the sequence behaves like a quasi-periodic signal with
   two incommensurate frequencies near 0.30–0.31 and a slow modulation D, plus white noise.

4. **The bits of G(n) carry the same lines** (`peaks.txt`, `welch_bits_loglog.png`).
   f₀ is the strongest line in bits 1–8.  Bit 0 is different: its strongest lines are
   0.3482042 and 0.0445302.  These two add up to the line 0.3927344 = 1 − 2f₀ − D of the
   values.  The low line D (period ≈ 12,142) is strong in bits 3–8.

5. **Rare values** (even popcount of G & `0x1ee`): only 1,584 heap sizes up to 10⁸.
   Their positions show no spectral structure (flat spectrum, no lines).

## Comparison across N = 10⁸, 2·10⁸, 3·10⁸, 4·10⁸, 8·10⁸, 10⁹, 2·10⁹

`compare.py` reads `data/officers_2000000000.npy` (from `make && ./compute_values 2e9`,
610 s on 24 threads; 10⁹ took 437 s.  Its first 10⁹ values equal the 10⁹ file, the first
10⁸ the 10⁸ file, CRC-32 `1686738b`) and analyses each prefix: statistics, Welch spectra
(segments 2²⁴), line shares, and complex demodulation of nine lines.  Output:
`results/compare/compare.txt`, `compare.json`, `welch_all_N.png`, `zoom_*.png`.  About
12 minutes.

**What does not change.**

- Statistics: mean 114.17–114.19, variance 5766, and still exactly 1,584 rare values (no
  new rare value between 10⁸ and 2·10⁹).  The maximum is 325 (first at n = 19,739,543)
  up to 10⁹ and 328 at 2·10⁹ (first at n = 1,560,624,296, the only occurrence).
- The spectrum: 48–50 lines with 35.96 % ± 0.04 of the variance, all of them
  a·f₀ + b·f₁ + c·D.  The shares of the 30 strongest lines agree to ±0.02 percentage
  points across all seven N (f₀ 26.80–26.83 %, f₁ 3.19 %, f₀−2D 1.87 %, …).  No line
  appears; two of ~0.004 % drop just below the threshold.
- Amplitudes of the demodulated lines (f₀ 27.83, f₁ 9.62, …), also between the first and
  last 10 % of each prefix.
- Frequencies, to about 10⁻⁸: f₀ = 0.30359163 (period 3.2938984), f₁ = 0.30985447
  (3.2273215), f₁ − f₀ = 0.00626284 (159.672).

**What changes: the lines have a finite width.**  The longer the run, the more the phase
of each line wanders, and the less of its power falls in the central ±1/N bin:

| line | phase sd 10⁸ → 10⁹ → 2·10⁹ (rad) | power in ±1/N | in ±100/N |
|---|---|---|---|
| f₀ | 1.84 → 3.40 → 7.28 | 0.45 → 0.06 → 0.06 | 0.99 → 0.87 → 0.73 |
| f₁ | 2.90 → 9.55 → 10.2 | 0.25 → 0.02 → 0.009 | 0.96 → 0.58 → 0.32 |
| f₀+2D | 2.82 → 5.18 → 7.20 | 0.16 → 0.02 → 0.009 | 0.83 → 0.45 → 0.27 |
| 1−2f₀ | 3.69 → 6.81 → 14.6 | 0.16 → 0.02 → 0.010 | 0.86 → 0.52 → 0.26 |

A random walk of the phase grows the sd like √N, ×4.5 from 10⁸ to 2·10⁹.  f₀ (×4.0),
f₁ (×3.5) and f₀+2D (×2.6) are at or below that, 1−2f₀ (×4.0) about at it.  Up to 10⁹ f₀ seemed to wander more slowly than a random walk; with 2·10⁹ it does
not (its sd doubled from 10⁹ to 2·10⁹), so the earlier N^0.27 was not a real exponent.
No line is a pure tone: each is a narrow band, ~10⁻⁷ wide for f₀ (coherent over ~10⁷ heap
sizes) and wider for f₁ and D.  Longer runs therefore do not sharpen the lines; they
resolve their shape.

**Correction (leakage).**  `compare.py` demodulates in blocks of 2¹⁴.  Such a block is a
rectangular filter about ±3·10⁻⁵ wide, so f₀ (amplitude 27.8) leaks into channels
8·10⁻⁵ away at about 20 % of its strength.  The channels D, f₀+D and f₀−D in
`compare.txt` are contaminated by that: f₀+D shows f₀'s phase wander because it *is* f₀
(there is no line at f₀+D, or only a very weak one), and the large phase wander of D
(78 rad) and f₀−D (72 rad) and the odd f₀−D frequency are mixtures.  With blocks of
2¹⁸ (`sim_board_demod.py`, part B) the leakage is ~1.5 %, and at 2·10⁹:
D = 8.23864·10⁻⁵ (from D itself and from the 2D line; the 8.2354·10⁻⁵ above is off by
3·10⁻⁸), phase sd of D 6.1 rad and of f₀−D 12.8 rad.  The other lines (f₀, f₁, 2D, f₀+2D,
1−2f₀, 1−2f₀−D, f₁−f₀) come out the same with 2¹⁴ and 2¹⁸ blocks (frequency to 10⁻¹³,
identical phase sd), so the table above stands.

## Maximum per block (n < 2·10⁹)

`block_max.py` → `results/block_max.png`, `results/block_max.txt`.  Medians of the block
maxima: 290 (blocks of 10⁵), 297 (10⁶), 318 (10⁷); overall maximum 328, occurring once,
at n = 1,560,624,296 (325 occurs twice).  The maxima fall in clusters (282–285, 290–293,
296–297, 302–303, 306–309, 312–313, 318–319, 322–325, 328) because the gaps are rare
values (popcount(v & 0x1ee) even), and above 277 no rare value occurs at all.

Along n (`results/block_max_series.png`): no trend.  The 10⁶-block maxima scatter over
290–325 with the same spread from start to end, and the 10⁷-block maxima jump between
302 and 325 with no drift.  The running record grows only at the start (319 by 10⁶,
322 by 10⁷, 325 at 19.7·10⁶) and then once more, to 328 at 1.56·10⁹: records are
isolated spikes, not a rising level.

## Maximum per block of 10⁹ from the FPGA run (n < 3.27·10¹³)

`board_max.py` parses `fpga/build/board-run.log` (one line per block of 10⁹, 32,673
blocks; one block of 2·10⁹ where a log line is missing is left out) →
`results/board_max.png` (log scale), `results/board_max_series.png`,
`results/board_max.txt`.  The first block agrees with the local computation (max 325),
and the board's record G(1,560,624,296) = 328 is the one found above.

- Records: 325 at 1.97·10⁷, 328 at 1.56·10⁹, 335 at 2.14·10⁹, 363 at 7.78·10⁹, 386 at
  3.75·10¹¹, 387 at 4.19·10¹², 388 at 7.01·10¹²; nothing new in the last 2.6·10¹³.
- Block maxima range 323–388, median 329, in clusters (323–325, 328–329, 334–335,
  338–341, 344–345, 350–353, 358–359, 362–365, 368–369, 374–375, 378–381, 386–388) whose
  gaps are again the rare values.
- Stationary: per quarter of the run the share of blocks reaching ≥ 334 is
  0.415 / 0.422 / 0.412 / 0.412, reaching ≥ 350 is 0.139 / 0.145 / 0.145 / 0.137, and the
  median is 329 in every quarter.  The tail (≥ 368: 84 blocks) occurs throughout.

## Demodulation on the board: simulation (`sim_board_demod.py`)

Plan: the FPGA long run also sends demodulated sums, so the lines can be followed
beyond 3·10¹³.  The script models the unit bit-exactly (`board_sums()`, the golden model
for a testbench) and tests it on the 2·10⁹ values.  Results:
`results/sim_board_demod_AB.txt`, `results/sim_board_demod_C.txt`; the per-2¹⁶ base sums
of part C are cached in `data/demod_base_2e9.npz`, so other windows take seconds.

- **A, fixed point** (first 2.7·10⁸ values, blocks of 2¹⁸): 48-bit NCO, sine/cosine
  table of 2¹² entries × 18 bits, 48-bit accumulators, int32 output (shift 12, overflow
  impossible): error ≤ 1.5·10⁻³ of the noise sd of a block sum.  Even 2¹⁰ × 12 bits stays
  below 10⁻².  Precision is not an issue.
- **B, block length**: 2¹⁸ instead of 2¹⁴ gives the same frequencies (to 10⁻¹³) and phase
  sd for all real lines; it exposed the leakage described above.
- **C, window** (amplitude = mean |sum|/hop, white-noise floor in the first row):

| window | floor | f₀ | f₀+2D | f₀+D | off (f₀+D/2, no line) |
|---|---|---|---|---|---|
| rect 2¹⁸ | 0.131 | 27.71 | 7.21 | 0.43 | 0.51 |
| rect 2²⁰ | 0.066 | 27.28 | 6.66 | 0.16 | 0.14 |
| tri 2¹⁸ | 0.152 | 27.75 | 7.26 | 0.20 | 0.23 |
| **tri 2²⁰** | 0.076 | 27.45 | 6.88 | 0.15 | 0.11 |
| tri 2²² | 0.038 | 26.23 | 5.63 | 0.13 | 0.05 |

  Triangular windows of 2²⁰ (hop 2¹⁹) bring the empty channel near the noise floor and
  lose ≤ 5 % amplitude to phase wander; 2²² loses up to 22 % (f₀+2D).  With them f₀+D is
  a real but weak line (0.15, phase sd 6.0 like D), not the 6.0 of the 2¹⁴ analysis.

**Design that follows.**  Per line and sub-block of h₀ = 2¹⁸ values the board sends
S₁ = Σ z and S₂ = Σ (h₀ − j) z (z = x·e^{−2πifn}, j = position in the sub-block).  S₂
needs no multiplier: a second accumulator adds S₁ every step.  From (S₁, S₂) the host
builds rectangular and triangular windows of any length that is a multiple of 2¹⁸
(`window_sums()`), so the window can still be chosen afterwards.  Lines (frequencies
loadable over the UART, not built in): f₀, f₁, D, 2D, f₀±D, f₀±2D, 1−2f₀, 1−2f₀−D,
f₁−f₀, and an empty control channel.  12 channels × (cos, sin) = 24 multiplies per value,
3 DSP slices at one value per 8 clocks.  Data: 95 sub-blocks/s × 12 × 20 bytes ≈ 23 KB/s
(UART 2 Mbaud ≈ 200 KB/s), 2 GB per day.

## Open questions

- Is f₀ the same at larger n, and does its phase wander stay bounded (an exact
  quasi-periodic structure) or diffuse (a random walk)?  The FPGA run (n ≈ 2.8·10¹³) could
  answer this.  It would need to stream a demodulated sum Σ G(n) e^{−2πi f₀ n} per block
  instead of the values.
- Where does the period 3.2939 come from in the mex/XOR dynamics of `.6`?  A first check is
  whether G(n) mod small powers of 2, or the positions of the common values, follow a
  Sturmian (rotation by f₀) pattern.
- Do other open octal games (`.007`, `.14`, `.36`, Grundy's game) have line spectra too?
  The scripts only need the code changed.
