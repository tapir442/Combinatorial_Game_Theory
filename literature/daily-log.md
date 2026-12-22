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

## 2026-12-22 (new or updated since 2026-12-11)

- **The budgetary hierarchy of partizan octal games**, Kai Liang.
  [arXiv 2612.33204](https://arxiv.org/abs/2612.33204) (20 Dec 2026),
  [local](Liang-2026-Budgetary-hierarchy-of-partizan-octal-games.pdf).
  - **Summary:** The paper studies the normal-play outcomes of two-digit partizan octal games.
    A *budget* is an integer weight on each heap size, and the sign of the total decides the
    winner. A budget with one positive and one negative value on two heap sizes already
    rules out deciding the outcomes by a finite automaton. Of the 2556 nontrivial two-digit
    games, 68 have a complete budget (all heap sizes), 22 a proper almost budget (a cofinite
    set) and 167 a proper partial budget (two heap sizes). The outcomes of the first two
    classes are characterised completely. The paper also gives a structure theorem for
    budget supports, a misère analogue and open problems. The counts are finite
    computations, and whether the classification is exhaustive is open.
  - **Bears on:** **Proposals 1 and 4**, as the partizan counterpart to the limits of the
    automaton approach (Liang 2026, already here), and **Proposal 2** through the misère
    section (symlinked into misere-quotients/literature/).
- **Quadratic periods and preperiods in subtraction games with one varying move** (v2,
  accepted in MILANG J. Math. Appl.), Ruiqi Zhao, Qi Zhang and Zhihao Shi.
  [arXiv 2611.28065](https://arxiv.org/abs/2611.28065) (v1 11 Nov, v2 20 Dec 2026),
  [local](Zhao-Zhang-Shi-2026-Quadratic-periods-and-preperiods-subtraction-games-one-varying-move.pdf).
  - **Summary:** The paper studies subtraction games with three fixed moves and a varying
    fourth move x. For {4, 5, 10, x} with x = 43 + 15k, the least period is x + 19 (the same
    for the SG values and the outcomes), the SG preperiod grows quadratically and the outcome
    preperiod is x − 1. For {3, 7, 10, x} with x = 99 + 90k, the common period grows
    quadratically, the SG preperiod is the period − 19, and the outcomes are purely periodic.
    Both families contradict Zhang's linearity conjectures. The proof is a finite check of
    the mex recurrence on row configurations.
  - **Bears on:** **Proposal 1.** These families have long, exactly known preperiods and
    periods, hard test cases for octal `--check` and the period detector.
- **A new combinatorial game, LinkStones: definition and properties**, Hiromi Oginuma and
  Masato Shinoda. [arXiv 2612.31793](https://arxiv.org/abs/2612.31793) (19 Dec 2026),
  [local](Oginuma-Shinoda-2026-LinkStones-a-new-combinatorial-game.pdf).
  - **Summary:** In this impartial placement game, a player places one or more stones adjacent
    to stones already placed. The paper gives weak solutions on rectangular boards with at
    most 3 rows, periodic winning patterns on circular and toroidal boards (via the selective
    sum), and the winner on hypercubes Q1–Q5. On trees, the second player wins exactly when
    the tree has a perfect matching. It is the English version of their IPSJ GPW 2025 paper.
  - **Bears on:** **Proposal 6** (placement games); the perfect-matching criterion relates to
    the matching-structure results (Hanaka et al. 2022).
- **Counterexamples to the 3/7-conjecture for the isolation game**, Brian Hearn, Pedram
  Noohi and Cameron Strachan. [arXiv 2612.22705](https://arxiv.org/abs/2612.22705)
  (14 Dec 2026), [local](Hearn-Noohi-Strachan-2026-Counterexamples-to-3-7-conjecture-isolation-game.pdf).
  - **Summary:** In the isolation game, Dominator and Staller choose vertices until
    G − N[S] has no edges. Dominator wants the game short and Staller wants it long. The
    paper gives trees on which the game lasts at least 10n/23 moves and forests without K2
    components on which it lasts at least 27n/62, refuting both 3/7 conjectures.
  - **Bears on:** marginal. This is a domination game (game length), not CGT values.
- **Updated: Quaternary games with infinite misère quotients** (v3), Kai Liang.
  [arXiv 2611.29198](https://arxiv.org/abs/2611.29198) (v3 19 Dec 2026). The local file was
  replaced with v3 (14 pp., v2 had 13; the misère-quotients symlink follows it).
  - **What changed:** a longer introduction, and a complete written proof of the two-heap
    outcome of 0.3102 (Thm 3.1: o⁻(x, y) = P iff |y − x| ≡ 0, 3 mod 5, for x, y ≥ 3). The
    0.3122 and 0.3123 proofs are spelled out (slice-wise algebraic periodicity, verified to
    variable heaps ≤ 150 with t1 = t2 = 7, plus hierarchical induction).
  - **Notes added (Dec 2026), citing web results by Cinna Davis (itsdavis.com,
    "solved-conjectures"):**
    - The misère quotient of **0.3312 is infinite**, which settles the last of the four
      wild quaternary games (Open Problem 6.1). There is an exact rule for all positions of
      at most three heaps.
    - The bulk of the 0.3123 slice o(1, 2, x, y) has been determined (Open Problem 6.2).
    - Conjecture 4.3 is false: the 0.3102 three-heap slice with fixed heap 2 has least
      period 5 at the edge and 4 in the bulk.
  - It also cites a. daab, *Wildness depth in four quaternary games* (manuscript 2026). It
    does not cite Levinstein's Zenodo note on Conjecture 4.1 (0.3122), which is already here.
  - **Bears on:** **Proposal 2**, directly. With these notes, all four wild quaternary games
    left open by Plambeck–Siegel have infinite quotients (0.3312 rests on Davis's web
    write-up only). The daab manuscript was not found.
  - **Davis sources saved:** literature/Davis-2026-solved-conjectures/ (symlinked into
    misere-quotients/literature/). It holds the three result pages and the proofs, audits and
    checkers (Python, C++) from github.com/1337isnot1337/solved-conjectures (MIT) at a fixed
    commit (see SOURCE.md); the code has not been run here. The 0.3312 proof (PROOF.md)
    writes three heaps as gap coordinates (a, d, e). These coordinates are periodic beyond
    the thresholds (19, 15, 8) with periods (6, 3, 3), and a finite check of the recurrence
    on the 29·22·15 box gives every outcome with at most three heaps. Infinitude: with
    h_j = 21 + 6j, the context (h_i, h_i) separates (h_i + 1) from (h_j + 1), N against P.
    The full quotient is not classified. The 0.3102 slice-period result is formalized in
    Lean; the 0.3312 and 0.3123 results are not.
- **Updated: Jin, Presburger definability** (v3, 20 Dec): reformatted in the LMCS style,
  mathematical content unchanged. Local copy not replaced.

Also checked:
- **Integers, Volume 26 games section:** still G1–G6, nothing new.
- **Misère quotients:** Liang v3 (replaced) and Liang budgetary (new symlink) in
  misere-quotients/literature/.
