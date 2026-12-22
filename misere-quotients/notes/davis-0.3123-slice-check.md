# Independent check of Davis's solution of Liang's Open Problem 6.2 (0.3123 slice)

Source: `literature/Davis-2026-solved-conjectures/liang-03123-slice/PROOF.md`.
Claim: in misère 0.3123, the four-heap slice (1, 2, x, y) with m = min(x, y) ≥ 13 and
d = |x − y| is N on the diagonal d = 0. For d > 0 it is P exactly when m mod 7 lies in
the row of d mod 7:

| d mod 7 | 0 | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|---|
| m mod 7 giving P | 1 | 5 | 0, 1 | 3, 4 | none | 2, 3, 6 | none |

The proof works with the fixed pair (a, b), a ≤ b ≤ 2 (six prefixes, closed under moves),
and the certificate: the outcome at (a, b, m, m + d) equals the outcome at
(a, b, r₁₉(m), r₁₉(m) + r₆(d)), where each r reduces modulo 7 above its threshold. A
finite check on the box m < 30, d < 17 is extended to all sizes by option transport.

Checker: `src/check_0_3123_slice.c`, written from scratch. It takes the moves from the
octal code and uses neither Davis's description nor his code.

```
gcc -O2 -o check_0_3123_slice src/check_0_3123_slice.c && ./check_0_3123_slice 3000   # 1.0 s, 54 MB
```

## Result (2026-12-22, N = 3000): all checks pass

| Check | Scope | Result |
|---|---|---|
| A: brute force = reduced candidate | 6 prefixes, all x ≤ y ≤ 3000 (27.0 M positions) | 0 mismatches |
| B: candidate obeys the recurrence on the box m < 30, d < 17 (the finite step) | 3,060 positions | 0 mismatches |
| B′: same check on m, d < 1500 | 13.5 M positions | 0 mismatches |
| C: the bulk table, compared with brute force directly (not through the candidate) | (1, 2, x, y), 13 ≤ min, sizes ≤ 3000: 4.47 M positions | 0 mismatches |
| D: the ordering obstruction, (14+7l, 25+7l+7k) N and (35+7l+7k, 25+7l) P | 90,100 pairs (k, l) | 0 failures |

**Controls:**
- *Wrong certificate:* lowering the m-threshold to 18 or the d-threshold to 5 makes A
  (40 and 81 mismatches to N = 300) and B (2 each) fail.
- *Wrong game:* with code 0.3122, A and B pass but C and D fail (12,669 and 741). So
  0.3122 has the same mod-7 slice structure with another table.

## The argument, re-read

- In 0.3123 every heap of size ≥ 5 has the same moves (subtract 1, 3 or 4). Whole
  removals happen only at sizes 1, 2 and 4, and every move lowers one size by at most 4.
- Representatives are taken at ≥ threshold + 4, so m ≥ 23 and d ≥ 10. A shift of m moves
  both variable heaps, all ≥ 5, by a multiple of 7; a shift of d moves only the larger
  heap. Neither shift changes which moves are legal, and with d ≥ 10 the two variable
  heaps cannot change order.
- The fixed heaps form their own prefix and do not interact with the thresholds, and
  every changed coordinate stays at or above its threshold after any move.

The transport is sound, and B′ on a box about 50 times larger in m and 90 times in d
agrees. This settles Open Problem 6.2 for the slice (1, 2, x, y). It says nothing about
general sums in 0.3123. Liang's proof that Q(0.3123) is infinite uses other slices and is
separate.
