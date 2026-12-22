# Liang’s slice-period conjecture

**Status:** false. In 0.3102, Liang’s Conjecture 4.3 requires eventual diagonal period five in every three-heap slice. In the fixed-heap-two slice, the actual least bulk diagonal period is four. The outcome at gap two repeats P, P, N, N indefinitely, so arbitrarily large positions contradict period five. An exact recurrence transfer proves the entire slice formula, not just the checked finite instances.

This does not refute the weaker possibility of algebraic periodicity with other periods; in fact this slice has least periods five (edge) and four (bulk). The slice theorem is Lean-verified; the all-three-heap supplement is not.

[Proof](PROOF.md) · [Audit](AUDIT.md) · [Exact checker](check.py) · [Independent check](check_independent.cpp) · [All three-heap slices](THREE-HEAPS.md) · [Lean scope](#lean-verification)

## Lean verification

[LiangSlicePeriod.lean](../../lean/Conjectures/LiangSlicePeriod.lean) proves the exact statement of the written proof as `LiangSlicePeriod.bulk_formula_and_failure`, the least periods 4 and 5 as `exact_periods`, and `not_diagonalPeriod_five : ¬ DiagonalPeriod 5`. The definitions are those of the Prove2Me mission ([Def_Prove2MeLiang03102.lean](../../integrations/prove2me/Definitions/Def_Prove2MeLiang03102.lean)), copied without change. The proof checks a packed outcome table on a 3 × 32 × 32 box with `decide +kernel` and extends it by shift lemmas; it does not follow the written transfer argument. Contributed by [@Jaaaayden](https://github.com/Jaaaayden); the proof was found by Claude Opus 5.5. [Receipt](https://github.com/1337isnot1337/solved-conjectures/blob/7ab4f7d87840/results/liang-slice-period/verification/receipt.json)

## Prove2Me submissions

- [Exact bulk losing positions and arbitrarily late violations of period five](../../integrations/prove2me/missions/liang-slice-period/goal.lean) · [Lean proof](../../integrations/mission-proofs/formalpedia/Solutions/hex_38/hex_67/Sol_Prove2MeLiang03102_bulk_formula_and_failure.lean) · [@N3thunt3r69](https://prove2.me/submissions/7c455e44-1d3a-4078-824c-15092495a6fb) · 2026-12-18. Cites the repository’s argument for the slice, treating the first heap separately.

The fixed slice is the scope of this goal.

The [proof archive](../../integrations/mission-proofs/) records the sources and verification scope.
