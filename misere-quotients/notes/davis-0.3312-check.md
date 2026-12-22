# Independent check of Davis's certificate: Q(0.3312) is infinite

Source: `literature/Davis-2026-solved-conjectures/plambeck-siegel-03312/PROOF.md`
(cited in Liang, arXiv 2611.29198v3, notes added in Dec 2026). Checker:
`src/check_0_3312.c`, written from scratch. It takes the moves from the octal code
digits and uses neither Davis's description of the rules nor his `verify.py` /
`check_independent.cpp`.

```
gcc -O2 -o check_0_3312 src/check_0_3312.c && ./check_0_3312 1024   # 4.1 s, 0.5 GB
```

## Result (2026-12-22, N = 1024): all checks pass

| Check | Scope | Result |
|---|---|---|
| A: brute-force misère outcome = certificate T | all 180,007,425 positions of ≤ 3 heaps, sizes ≤ 1024 | 0 mismatches |
| B: T obeys the misère recurrence on the representative box (the finite step of the proof) | 29·22·15 = 9,570 triples | 0 mismatches |
| B′: same recurrence on a larger box | 338³ = 38,614,472 triples | 0 mismatches |
| C: context (h_i, h_i) gives N with h_i + 1 and P with h_j + 1, h_k = 21 + 6k | 14,028 pairs i < j, heaps ≤ 1023 | 0 failures |
| D: (h,h,h) is N iff 3 \| h, and (h,h,h+4) has the opposite outcome, h ≥ 19 | 19 ≤ h ≤ 1020 | 0 failures |
| D′: two heaps, (x, y) and (x+3, y) have the same outcome for x ≥ 13 | 1,034,225 pairs | 0 failures |

**Controls:**
- *Wrong game:* with code 0.3313 the checks C and D fail. A and B still pass, so 0.3313
  seems to have the same three-heap periodicity with other values.
- *Wrong certificate:* lowering any threshold by one (19→18, 15→14, 8→7) or shortening
  the first period (6→3) makes A and B fail (61–7110 mismatches in A to N = 200, 4–27 in
  B). The certificate is tight in each of these directions.

## The argument, re-read

The finite check (B) extends to all sizes through Davis's option-transport argument:
- In 0.3312 every heap of size ≥ 5 has the same moves (subtract 1, 2 or 4). The only
  removals of a whole heap are of heaps of size 1–3, so a move changes each sorted gap
  coordinate by at most 4.
- The representatives sit at ≥ threshold + 4 > 4. So shifting the base by 6, or a gap by
  3, translates whole groups of heaps that all have size ≥ 5. Their option lists then
  match after normalisation.

This holds, and B′ on a box 35 times larger in each direction finds no exception either.
Induction on the total size then makes T the true outcome for ≤ 3 heaps. Check C uses only
outcomes, so it proves that the singletons h_k + 1 are pairwise inequivalent and that
Q(0.3312) is infinite.

The full quotient is not classified. The certificate covers only positions of at most three
heaps.
