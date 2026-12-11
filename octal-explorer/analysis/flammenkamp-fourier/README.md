# Fourier analysis of the games in Flammenkamp's tables

A side project to the [Officers Fourier analysis](../officers-fourier/README.md): the same
idea, the power spectrum of the nim-sequence G(n), applied to every nontrivial octal game
with at most three digits in [Flammenkamp's tables](https://wwwhomes.uni-bielefeld.de/achim/octal.html).
All values were computed with octal (`octal_extend_rare` / `octal_extend_blocked`). The
questions:

1. What does the spectrum of a **solved** game look like, before and after its period starts?
   Does the preperiod already "know" the period?
2. What do the spectra of the **partly solved** and **open** games look like? Are they
   Officers-like (a few sharp lines on a flat floor) or noise-like, and does that relate
   to their known structure?

## The games

`games.py` reads `data/flammenkamp_tables.json`, parsed from the web page on 2026-12-11, and
sorts the games into three groups.

| Group | Source | Games | Values computed |
|---|---|---|---|
| **solved** | Table 3: period and preperiod known | 20 | 2²⁴ (`.165`, `4.364`: 2²⁰); `.054`, `.104`: 2.5·10⁸; `.454`: 4·10⁸ |
| **partly solved** | Table 2 with a known sparse space (bitmask); 56 with a complete rare set ("final"), 10 still growing (+) | 66 | 2²⁴ where the rare-value method managed it within 60 s (36 games), else 2²⁰ |
| **open** | Table 2, sparse space unknown (`?`) | 8 | 2²⁰ |

`.6111…` is left out (no octal code), and so are the duplicates `.04` = `.007`,
`4.44` = `.776`, and `.37` and Couples, which are shifts of `.6`.

**Check against Flammenkamp.** For `.054`, `.104` and `.454` the values computed past the
preperiod satisfy G(n) = G(n+p) for every n ≥ pre that was checked: 4.7·10⁷, 4.0·10⁷ and
1.8·10⁸ heap sizes, 0 mismatches. G(pre−1) ≠ G(pre−1+p) in all three, so the period and
preperiod in his Table 3 are reproduced exactly. The maxima in the 2²⁴ windows agree
with his table wherever his index of the maximum lies inside the window.

## Method

`spectra.py` computes the following for every game. In the window W20 = [2¹⁹, 2²⁰)
(all games) and, where computed, W24 = [2²³, 2²⁴), it removes a linear fit (some games'
values grow) and takes the Hann-windowed periodogram, normalised so that it sums to the
variance.

- **Line share** is the fraction of the variance in spectral lines. A line is a group of
  bins standing more than 30 times above the local median (blocks of 4,096 bins), merged
  within ±16 bins, with the background subtracted. Lines below 10⁻⁵ of the variance and
  frequencies below 1/4096 (slow drift) are not counted. A periodic sequence has line
  share 1; white noise has about 0.
- **n90** is the number of lines, strongest first, that carry 90 % of the line power.
- **Rank** is the number of incommensurate base frequencies needed to write the 40
  strongest lines as ±Σ aᵢbᵢ + r (mod 1), with |aᵢ| ≤ 6 and r a fraction with
  denominator ≤ 12. Rank is capped at 4, so 4 means "4 or more"; it is a rough measure.

`prelock.py` measures the **comb share**. For a window of L = k·p values, the DFT bins
0, k, 2k, … are exactly the frequencies j/p of the final period. By Parseval, their share
of the window's power equals the variance of the window folded at period p, divided by
its variance (astronomers call this epoch folding). A periodic window has comb share 1;
a window without relation to p has about 1/k. Sliding the window across the end of the
preperiod shows whether the spectrum anticipates the period.

## Results

### 1. Solved games: line spectra, and a preperiod that is (mostly) blind to the period

[![Spectra of the 20 solved games](results/gallery_solved.png)](results/gallery_solved.png)
[enlarge: gallery_solved.png](results/gallery_solved.png)


- **Periodic window (blue panels):** the spectrum is a pure comb at multiples of 1/p, with
  line share 1.00. The examples are `.45` (p = 20, 10 lines k/20), `.127` and `.376`
  (p = 4: lines at 1/4 and 1/2 only), `4.344`, `4.406` and `.56`. `.16` (p = 149,459)
  and `4.064` (p = 16,132) have so many weak lines that they look like a continuum with
  broad bumps (`.16` near 0.335, `4.064` near 0.2 and 0.4).
- **Still in the preperiod (orange panels):** `.454`, `.106`, `4.404`, `.104` and `.054`
  are spectrally almost **white**. Their line share in [2²³, 2²⁴) is 0.00, 0.00, 0.01,
  0.08 and 0.14: a flat floor with a handful of weak lines. These are exactly the games
  whose period starts beyond 10⁸ (`.106`: 4.7·10¹¹). In this window they look nothing like
  Officers (`.6`), whose few strong lines carry a large part of the variance.

Spectrograms (windows sliding along n, log power) show what happens at the end of the
preperiod.

[![.354: broadband, then a sudden comb](results/transition_.354.png)](results/transition_.354.png)
[enlarge: transition_.354.png](results/transition_.354.png)


`.354` (p = 1,180, preperiod 10,061,916) is broadband with faint lines for ten million
values, then switches within one window to the pure comb of period 1,180.

[![.376: periodic long before the preperiod ends](results/transition_.376.png)](results/transition_.376.png)
[enlarge: transition_.376.png](results/transition_.376.png)


`.376` (p = 4) is broadband up to about n ≈ 1.3·10⁶, then periodic with only scattered
exceptions until its last exceptional value at 2,268,247.

[![comb share across the end of the preperiod](results/prelock.png)](results/prelock.png)
[enlarge: prelock.png](results/prelock.png)


The comb share separates two kinds of preperiod (`results/prelock.txt`).

- **Sudden lock:** `.354`, `4.406`, `.56`, `.356`, `.054` and `.104`. Up to the very end of
  the preperiod, the comb share stays at the chance level 1/k: the median over the
  preperiod windows is 0.019 against 1/64 = 0.016 for `.354`, and 0.016 against 0.016 for
  `4.406`. For `.054` and `.104` (k = 2) it is 0.499–0.500 against 0.5. Then it jumps to
  1 within one or two windows. In these games the spectrum gives no warning of the period.
  The only precursor is `.56`, in the last ~10 % of its preperiod.
- **Early lock:** `.376`, `.127`, `4.364` and `.45`. The comb share reaches 1 well before
  the preperiod formally ends: `.376` at 0.6·pre, `4.364` almost at once. The preperiod
  is then a periodic sequence with a few late exceptions, mostly rare values in the
  sense of the sparse space.

For the long-period games, the local spectrum does not change at all at the end of the
preperiod (`.104` below; `.054` and `.454` are in `results/`). A window of 2.6·10⁵ values
cannot tell a period of 1.2·10⁷ from aperiodicity, and the weak lines (0.15, 0.175, 0.25)
run straight through.

[![.104: nothing happens locally](results/transition_.104.png)](results/transition_.104.png)
[enlarge: transition_.104.png](results/transition_.104.png)


### 2. Partly solved and open games: Officers-like line spectra

[![Spectra of 16 partly solved and open games](results/gallery_partial.png)](results/gallery_partial.png)
[enlarge: gallery_partial.png](results/gallery_partial.png)


Most unsolved games have a few **sharp lines on a flat floor**, like Officers.

- **Treblecross:** `.007` has a dominant line at f = 0.18541 with 39 % of the variance.
- **Other single-line games:** `.004` (0.1349), `.114` (0.4664), `.371` (0.4614) and
  `.143` (0.2971, with 64 % of the variance in one line).
- **Open games:** the eight "?" games (`.024`, `.06`, `.414`, …) have the strongest lines
  of all. Their line share has a median of 0.63, and `.024` reaches 0.78 with 60 % in the
  line at 0.3952.
- **Exceptions:**
  - `.14`: lines at 1/3 and on a 1/30 comb, together with broad bumps on the same comb.
  - `.205`: a broadened line near 0.30.
  - `.364`: no line above the detection threshold at all, a white spectrum.

[![line share and rare values](results/share.png)](results/share.png)
[enlarge: share.png](results/share.png)


- **Lines are strong where the sparse set is large (left panel).** Among the 56 partly
  solved games with a complete rare set, the line share rises with the number of rare
  values. The Spearman correlation is ρ = 0.74 (p = 8·10⁻¹¹), and over all 74 unsolved
  games line share against log(max G) gives ρ = 0.50. The median line share is 0.37 for
  "final" games, 0.47 for "growing" ones and 0.63 for the open games, which have more
  than 10⁸ rare values. Games with few rare values (tens to hundreds) and small values,
  such as `4.045`, `4.044`, `.416`, `.174` and `.364`, are close to white, like the
  long-preperiod solved games. A plausible reading: few rare values means G(n) is mostly
  a mex over XORs with a sparse, irregular set, which whitens the sequence. With many rare
  values the sequence is organised by a few quasi-periodic components, as in Officers.
- **The lines fade with n (middle panel).** For 34 of the 36 unsolved games computed to
  2²⁴, the line share is lower in [2²³, 2²⁴) than in [2¹⁹, 2²⁰); the median ratio is
  0.95. Most drop only slightly, but some lose most of their lines: `4.324` 0.16 → 0.07,
  `4.367` 0.14 → 0.03, `.174` 0.12 → 0.05, `4.045` 0.07 → 0.01. Officers is stable
  (0.34 → 0.35), consistent with the stationary line shares found up to 2·10⁹ in the
  Officers analysis.
- **The strongest line clusters near 0.30 (right panel).** 17 of 73 unsolved games have
  their strongest line in [0.28, 0.32). A uniform spread over the observed range 0.1–0.5
  would put about 7 there; the binomial probability of 17 or more is about 10⁻³. The
  cluster includes Officers' f0 = 0.3036, `.342`, `.207`, `.205`, `.74`, `4.007`, `.162`
  and `.264`. Whether this is more than a coincidence of similar rules is open.

[![spectral fingerprints](results/fingerprints.png)](results/fingerprints.png)
[enlarge: fingerprints.png](results/fingerprints.png)


The fingerprint plot shows every game's spectrum as one row (log power, bins of 1/2048),
grouped as solved, partly solved and open, each sorted by line share. The periodic solved
games are white combs. The long-preperiod games and the "few rare values" games are
nearly uniform rows. The open games and the top of the partly solved group show a few
dark lines.

### 3. Walsh spectrum over the value group (`walsh.py`)

The Fourier analysis above runs over the heap size n.  The values form a group too, the
𝔽₂-vector space of bit strings with XOR (see `notes/algebraic_structures.md`), and its
characters are

    χ_m(v) = (−1)^popcount(v & m)      for every mask m.

Flammenkamp's sparse spaces are exactly such characters.  A value is rare when
popcount(G(n) & m) is even, so in a type-0 sparse space the plain mean of χ_m(G(n)) is
almost −1.  In a type-1 space, where the rare class depends on the parity of n, the
mean of the twisted character (−1)ⁿ·χ_m(G(n)) is almost ±1.  One fast Walsh–Hadamard
transform of the value histogram gives all 2ᵏ means at once: for all n, and for even n
minus odd n.  The window is the second half of the computed values; the table is in
`results/walsh.txt`.

[![Walsh spectrum](results/walsh.png)](results/walsh.png)
[enlarge: walsh.png](results/walsh.png)


- **Flammenkamp's bitmasks are recovered.**  Every type-0 game with a known bitmask sits
  at the right edge (mean −1.0000 for, e.g., `.6` with `0x1ee`, `.007` with `0x7b8`,
  `.14`, `.364`).  Every type-1 game sits at the top (|twisted mean| = 1.0000 for `.104`,
  `.106`, `.142`, `.204`, `.205`, `.207`, `.324`; 0.9997 for `.126`).  His mask is the
  single best character in 58 of 66 partly solved games and most solved games.  Where it
  is not, several masks tie at −1.0000 and his is among them (Grundy's game, `.376`, `.56`,
  `4.344`, …).  `.163`, `.334` and `.371`, whose rare sets are large or still growing, have
  only weak biases (−0.2 to −0.4) in this window.  `.005` (type 1) reaches 0.97 with
  `0x257`, against 0.88 for Flammenkamp's mask (`0x317` here).  Why it differs is not
  explained yet; possibly a different offset t.
- **Weak sparse spaces show directly.**  Games with large rare sets (`.004`, `.006`,
  `.224`, `.164`, `.604`) have a best mean of only −0.85 to −0.27.  The value
  (1 + mean)/2 is the share of rare values in the window.
- **No hidden sparse space in the open games.**  For the eight "?" games the best plain
  characters reach only −0.28 to −0.70, and they are high-bit masks (`0x780`, `0x1c00`,
  …). They pick up the magnitude of the values, not a parity structure.  All twisted means
  are at the noise level (|mean| ≤ 0.006, the standard error for 5·10⁵ values is 0.0014).
  The same holds for characters on the low 8 bits twisted by (−1)^⌊n/2⌋ and (−1)^⌊n/4⌋
  (|mean| ≤ 0.005).  So whatever structure the open games have, it is not a linear
  𝔽₂-character of the values, not even one twisted by n mod 2, 4 or 8, at least in
  [2¹⁹, 2²⁰).

### 4. Misère quotients (`misere_all.sh`, `misere.py`)

Siegel's MisereSolver (2.1.1, from the local CGSuite) was run on every game.  Solved games
had a 600 s limit and the others 120 s, at nice 19.  It computes the misère quotient
Q_h of the heaps up to h, raises h until the quotient stops changing, then proves
stability.  The table is in `results/misere.txt`.

[![Misère quotients](results/misere.png)](results/misere.png)
[enlarge: misere.png](results/misere.png)


- **Only 2 of 93 quotients were found within the time limits**, both for solved games:
  - `.156`: |Q| = 34, |P| = 2, **tame**, verified up to heap 11,489.
  - `.644`: |Q| = 172, |P| = 7, **wild**, verified up to heap 11,099.

  For comparison, Kayles (`.77`, not in the table) gives |Q| = 40, |P| = 9 in 0.07 s.
  Grundy's game was left out because it is not an octal code.
- **Periodic in normal play does not mean small in misère play.**  `.45` has normal
  period 20 and a 498-value preperiod, yet its partial quotients grow past
  |Q_h| = 550 at h = 26.  The candidates the solver tried exceed 50,000 elements.  The
  same happens for `.127` and `.376` (period 4).  Normal-play simplicity says nothing
  about the misère monoid.
- **Candidates for a finite quotient** are the games whose partial quotient stayed
  unchanged over a long range of heaps:
  - `.56`: |Q_h| = 130, unchanged up to h = 22,778;
  - `4.064`: 144, unchanged up to h = 236.

  They are worth a longer run.  `.414`, `.764`, `4.007` and `.744` also stay unchanged
  for thousands of heaps, but at |Q_h| ≈ 2ⁿ + small, doubling each time.  That looks like
  quotients that grow with the values, i.e. infinite ones.
- **The partial quotients grow fast for almost all games.**  The median heap up to which
  Q_h was stable is about 20, with |Q_h| typically in the hundreds to thousands.  No
  relation to the normal-play line share or to the rare-value count is visible.  Whether
  these quotients are infinite or just large is beyond a 2-minute run.

## Conclusions

- **The spectrum shows periodicity only once it has happened.** In 6 of 10 solved games
  with a measurable preperiod, the power on the final period's comb stays at chance level
  until the preperiod ends. A Fourier look at a still-unsolved game therefore cannot
  predict a period. It can at most detect one that has already started, by the comb share
  for a candidate p, which is what the period search does in the time domain anyway.
- **The games split into two spectral types.**
  - "White" games: few rare values, small values. This type includes the long-preperiod
    solved games `.454`, `.106`, `4.404`, `.104` and `.054`, and unsolved games such as
    `.364`, `4.044` and `4.045`.
  - "Line" games: many rare values, large values, a few strong quasi-periodic lines.
    This type includes `.6`, `.007`, `.004`, `.114`, `.143` and all open games.
  The solved games with periods beyond 10⁸ are all of the white type. That is weak
  evidence that white-type unsolved games are the better candidates for an eventual
  period.
- **Most unsolved line games lose line share slowly with n; Officers does not.**
- **The algebra over the values gives what the Fourier analysis over n cannot.**  The Walsh
  spectrum recovers every known sparse space with a single coefficient at ±1.  It finds
  none in the open games: their structure, if any, is not a linear character of the
  values.
- **Misère play is much harder.**  Only `.156` (tame, |Q| = 34) and `.644` (|Q| = 172)
  gave finite quotients within 10 minutes.  `.56` and `4.064` are the next candidates.

## Reproduce

```sh
make                      # compute_game (links ../../octal.c)
./compute_all.sh          # data/g_<code>.npy for all 94 games (~1 h, log in data/compute.log)
./compute_long.sh         # .054, .104 to 2.5e8 and .454 to 4e8 (~3 min)
python3 spectra.py > results/spectra.txt
python3 prelock.py > results/prelock.txt
python3 plots.py          # all figures in results/
python3 walsh.py          # Walsh spectrum (seconds)
./misere_all.sh           # MisereSolver on all games (~2.5 h with JOBS=2, nice 19)
python3 misere.py
pandoc README.md -f gfm -s -o README.html -H zoom.html \
  --metadata pagetitle="Fourier, Walsh and misère analysis of Flammenkamp's octal games"
```

`README.pdf` (for Okular) is built with
`pandoc README.md -f gfm -o README.pdf --pdf-engine=xelatex -V mainfont="DejaVu Serif" -V monofont="DejaVu Sans Mono" -V geometry:margin=2cm -V fontsize=10pt -V colorlinks=true`.
Its figures are at full resolution, so zooming in Okular works, and clicking a figure
opens the PNG.  `README.html` is the same report.  Clicking a figure enlarges it in the page; a second
click shows it at full resolution (200 dpi); Esc closes it.  In the Markdown version each
figure links to its PNG.

| File | Contents |
|---|---|
| `games.py` | the game list from `data/flammenkamp_tables.json` (Flammenkamp's Tables 1–3, parsed 2026-12-11) |
| `compute_game.c` | `./compute_game CODE N out.npy [rare\|blocked] [threads]` |
| `results/spectra.json`, `.txt` | line share, n90, rank, the 12 strongest lines with their integer relations, per game and window |
| `results/prelock.json`, `.txt` | comb share per window, solved games |
| `results/walsh.json`, `.txt` | best plain and twisted Walsh characters per game, with Flammenkamp's mask |
| `data/misere/<code>.txt`, `results/misere.json`, `.txt` | MisereSolver output, quotient sizes and the growth of Q_h |
| `results/*.png` | the figures above, plus transitions of `.127`, `.16`, `.56`, `.054`, `.454` |

Caveats:
- The line share depends on resolution: broadened lines, as in Officers, spread over more
  bins than the ±16-bin merge. Compare games only within the same window, as done here.
- 38 of the 74 unsolved games could only be computed to 2²⁰ in this run.
- The rank measure is rough: it is capped at 4 and depends on the tolerance.
