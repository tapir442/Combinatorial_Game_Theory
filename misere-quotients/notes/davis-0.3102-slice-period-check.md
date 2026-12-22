# Independent check of Davis's refutation of Liang's Conjecture 4.3, and of the three-heap normal forms

Sources: `literature/Davis-2026-solved-conjectures/liang-slice-period/PROOF.md` and
`THREE-HEAPS.md`.

**Liang (Def. 4.2, Conj. 4.3, arXiv 2611.29198):**
- *Definition 4.2:* a slice o(a, b, x, y) is algebraically periodic with parameters
  (p₁, t₁, p₂, t₂) if, for x₁ = max ≥ p₁ + t₁:
  - (i) for x₂ = min < p₂ + t₂, the outcome is unchanged by x₁ → x₁ − t₁ (the edge);
  - (ii) for x₂ ≥ p₂ + t₂, it is unchanged by (x₁, x₂) → (x₁ − t₂, x₂ − t₂) (the bulk).
- *Conjecture 4.3* asks for this with t₁ = t₂ = the single-heap period (5 for 0.3102) for
  every three-heap slice (a, 0) and (0, b), among others.

**Davis's claims:**
- For 0.3102 and m = min(x, y) ≥ 12, g = |x − y|: o(2, x, y) = P iff (g = 2 and
  m ≡ 0, 1 mod 4) or (g ≥ 3 and g ≡ 2 mod 5). The bulk period is 4 and the edge period
  5, so rule (ii) with t₂ = 5 fails for every (p₁, p₂).
- The supplement gives normal forms for *all* three-heap positions of the four games.
  Each gap coordinate (a, b − a, c − b) is reduced modulo p above a threshold T:

  | Game | Thresholds T | Periods p |
  |---|---|---|
  | 0.3102 | 3, 12, 3 | 5, 20, 5 |
  | 0.3122 | 16, 10, 6 | 7, 7, 7 |
  | 0.3123 | 20, 18, 12 | 7, 7, 7 |
  | 0.3312 | 19, 15, 8 | 6, 3, 3 |

- The supplement also gives the least diagonal period of every fixed-heap slice:

  | Game | Least diagonal period of the slice with fixed heap a |
  |---|---|
  | 0.3102 | 4 if a ≡ 2 mod 5, 5 if a ≥ 3 and a ≡ 0 mod 5, 1 otherwise |
  | 0.3122 | 1 if a ≡ 2 mod 7, 7 otherwise |
  | 0.3123 | 7 for every a |
  | 0.3312 | 1 if a = 3, 3 otherwise |

Checker: `src/check_three_heaps.c`, written from scratch. It takes the moves from the
octal codes and uses neither Davis's descriptions nor his code.

```
gcc -O2 -o check_three_heaps src/check_three_heaps.c && ./check_three_heaps 1024   # 14 s, 0.5 GB
```

## Result (2026-12-22, N = 1024): all checks pass

| Check | 0.3102 | 0.3122 | 0.3123 | 0.3312 |
|---|---|---|---|---|
| A: brute force = normal form, all 180 M sorted triples ≤ 1024 | 0 | 0 | 0 | 0 |
| B: normal form obeys the recurrence on the box [0, T+4+p)³ | 5,184 / 0 | 9,639 / 0 | 20,677 / 0 | 9,570 / 0 |
| C: least diagonal period of o(a, x, y), measured for a ≤ 60 (x, y ≥ a + 40) vs the classification | 0 disagreements (1 ×37, 4 ×12, 5 ×12) | 0 (1 ×9, 7 ×52) | 0 (7 ×61) | 0 (1 ×1, 3 ×60) |

**0.3102 only:**
- **D (slice formula):** o(2, x, y) for min ≥ 12 and sizes ≤ 1024, 513,591 positions,
  0 mismatches.
- **E (the conjecture fails):**
  - (2, 4k+1, 4k+3) is P and (2, 4k+6, 4k+8) is N for all 252 values k ≥ 3 in range.
  - Searching all (p₁, p₂) ≤ 200 finds none for which rule (ii) with t₂ = 5 holds.
  - Positive control: with shift 4 the rule does hold for some (p₁, p₂).

**Controls on the normal form (N = 300):** each of these makes both A and B fail:
- the middle threshold 12 → 11 (6,734 mismatches in A, 6 in B);
- the middle period 20 → 10 (3,990 and 4);
- the first threshold 3 → 2 (11,572 and 10).

## Assessment

- **The refutation is elementary and certain:**
  - The family in E needs only finitely many outcomes per k, and they are directly
    computed.
  - The only unbounded step is that the pattern continues for all k. That follows from
    the slice formula D, which is the (a = 2) part of the three-heap normal form.
  - The normal form is proved by the same option-transport argument as for 0.3312 and the
    0.3123 slice. The argument needs that every heap of size ≥ 5 has the same moves, which
    holds for all four codes (0.3102: subtract 1 or 4; whole removal only at sizes 1, 2).
  - Davis states this part is also formalized in Lean.
- **Liang's v3 already accepts it (note added to Conjecture 4.3).** The slices with fixed
  heap a ≡ 2 mod 5 in 0.3102 are the *only* three-heap exceptions to Conjecture 4.3. They
  remain algebraically periodic once the edge period (5) and the bulk period (4) may differ.
- **Not covered:** the four-heap slices of Conjecture 4.3, and Liang's Open Problem 6.5.
- **Note on C:** the measured periods come from a finite window (x, y ≤ 1024). The proof
  of the classification is the normal form (A, B) together with Davis's period argument.
