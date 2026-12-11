# Daily literature log

New CGT work found by the daily search (arXiv math.CO / cs.GT / cs.DM / cs.CC / cs.FL via the
arXiv API, Integers, IJGT, Games of No Chance).  Proposals: 1 periods and aperiodicity in
take-and-break games; 2 misère algebra; 3 loopy temperature; 4 complexity; 5 scoring, loopy and
four-outcome games; 6 placement games.

## 2026-12-11 (first run: new since 2026-12-01)

- **Blue–Red Hackenbush is PSPACE-complete**, Kengo Hashimoto.
  [arXiv 2612.16682](https://arxiv.org/abs/2612.16682) (10 Dec 2026),
  [local](Hashimoto-2026-Blue-Red-Hackenbush-is-PSPACE-complete.pdf).
  - **Summary:** Settles a long-open problem (Winning Ways had only NP-hardness, via Steiner
    tree): deciding whether Left wins normal-play Blue–Red Hackenbush moving first is
    PSPACE-complete. The proof is a polynomial reduction from the Maker–Breaker game. Misère
    Blue–Red Hackenbush (Stewart) remains polynomial.
  - **Bears on:** **Proposal 4.** A flagship partizan ruleset now has a PSPACE-completeness
    proof. That is a model reduction for other open cases, and it sharpens the contrast with
    the polynomial misère case. It also relates to the sums and values questions in 6.
- **Purely periodic three-move subtraction games** (v3), Hikaru Manabe.
  [arXiv 2609.05358](https://arxiv.org/abs/2609.05358) (v3 8 Dec 2026),
  [local](Manabe-2026-Purely-periodic-three-move-subtraction-games.pdf).
  - **Summary:** For S = {a, b, c} with gcd 1 and c ≠ a+b, pure periodicity of the
    Sprague–Grundy sequence is equivalent to one of three explicit arithmetic conditions on
    a, b and c mod (a+b). In those cases the least period is the smallest of a+b, c+a, c+b
    whose condition holds, with closed formulas for the P-positions. v3 completes the
    necessity direction.
  - **Bears on:** **Proposal 1.** These are exact period results for a whole family, a
    template for proved periods and a test set for octal / `--check` and the period detector.
- **Reflexivity criteria and minimality in subtraction games**, Takuto Maki.
  [arXiv 2612.03458](https://arxiv.org/abs/2612.03458) (2 Dec 2026),
  [local](Maki-2026-Reflexivity-criteria-and-minimality-in-subtraction-games.pdf).
  - **Summary:** A new criterion for when a multi-heap subtraction set S is reflexive,
    (S\*)\* = S, where S\* is the set of nonzero P-positions. Larsson's criterion follows from
    it, and every reflexive S is minimal among the subtraction sets with the same P-positions.
  - **Bears on:** **Proposal 1** (structure of P-positions in subtraction / take-away games),
    marginal.
- **Extremal elements of the family of subtraction sets with common P-positions**,
  Takuto Maki.
  [arXiv 2612.03786](https://arxiv.org/abs/2612.03786) (2 Dec 2026),
  [local](Maki-2026-Extremal-subtraction-sets-with-common-P-positions.pdf).
  - **Summary:** For a position set W it studies the family 𝒮(W) of subtraction sets whose
    P-positions are exactly W. It shows that a maximum exists and describes it, and gives a
    non-emptiness criterion, a sufficient condition for a minimum, and convexity.
  - **Bears on:** **Proposal 1**, marginal (an inverse problem: which rules give a prescribed
    P-set).
- **Presburger definability of losing positions in a family of two-dimensional subtraction
  games**, Jiaheng Jin.
  [arXiv 2612.10523](https://arxiv.org/abs/2612.10523) (7 Dec 2026),
  [local](Jin-2026-Presburger-definability-of-losing-positions-2D-subtraction-games.pdf).
  - **Summary:** For the two-heap games with moves (1,2), (n+1,2n), (n+2,2n+2) it gives a
    piecewise-congruence description of the losing positions. This settles a question of
    Larsson–Saha–Yokoo (2024), and the description is a semilinear (Presburger) set for each
    n. No single Presburger formula works uniformly in n.
  - **Bears on:** **Proposals 1 and 4.** Periodicity becomes semilinearity in 2-D, the
    automata / logic view next to Liang's finite-automaton approach. The non-uniformity
    result is a definability lower bound.
- **Word subtraction games** (v2, lecture-note style, 73 pp.), Yusuke Inoue and Hiroki Inazu.
  [arXiv 2611.09157](https://arxiv.org/abs/2611.09157) (v2 2 Dec 2026),
  [local](Inoue-Inazu-2026-Word-subtraction-games.pdf).
  - **Summary:** In these games players remove a suffix from a prescribed subtraction set of
    words. The note relates the subtraction set to the languages of winning and losing
    positions: finite, regular and context-free subtraction sets, and variants.
  - **Bears on:** **Proposals 1 and 4.** The language-theoretic analogue of "periodic
    nim-sequence = regular language", a complement to the automaton approach (Liang 2026)
    already in literature/.
- **The Gordon game of a group of order at most 22: a complete table, two corrections, and
  the parity of the prolonger**, Tong Niu.
  [arXiv 2612.15582](https://arxiv.org/abs/2612.15582) (1 Dec 2026),
  [local](Niu-2026-Gordon-game-of-groups-of-order-at-most-22.pdf).
  - **Summary:** Isbell's impartial Gordon game consists of extending a partial directed
    terrace of a finite group. The paper determines the winner for all 57 groups of order
    2–22 with independently verified strategy witnesses, and corrects two published values
    (DS10 / Frenk). It also proves a parity principle for maximal plays and extends the
    cyclic data to Z23.
  - **Bears on:** **Proposal 4** (computer-certified solutions of impartial games), and
    method-wise on the verification and `--check` practice of Proposal 1.

Also checked:
- **Integers, Volume 26 games section:** it lists G1 (Huntemann–Maciosowski, already here)
  and G2–G6 (SNORT automorphisms; Slow A-Nim P-positions; 4-pile Princess and the Roses;
  additive Euclid; the game of Flatten). The page gives no dates, so none of them were
  downloaded today.
- **No new misère-quotient papers**, so no new symlinks in misere-quotients/literature/.
