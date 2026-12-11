# Algebraic structures on and with octal games

*Overview note, 2026-12-11 (typeset version: algebraic_structures.pdf).  Statements marked **(check)** are from memory and should be
verified against the sources before they are cited.*

Octal games are impartial, so their algebra comes from two places:

- **normal play**, which leads to nimbers and XOR;
- **misère play**, which leads to commutative quotient monoids.

The sections below cover these two and then the structures in between: sparse spaces,
characters, rule codes and automata.

---

## 1. Normal play: the group of nimbers

### Sprague–Grundy

Every impartial game is equivalent to a nimber \*g, and the disjoint sum becomes XOR:

```text
G(A + B) = G(A) ⊕ G(B)
```

So the values form the elementary abelian 2-group (𝔽₂)^∞, and an octal
game is completely described by its **nim-sequence** G(0), G(1), G(2), …

### Splitting a heap is XOR

For a code d₀.d₁d₂d₃…, removing *i* tokens and leaving the heap split into *j*
parts is allowed if bit *j* of dᵢ is set.  A move that leaves heaps *a* and *b* has value
G(a) ⊕ G(b), so

```text
G(n) = mex( { G(n−i) : no split }  ∪  { G(a) ⊕ G(b) : a + b = n − i,  a, b ≥ 1 } )
```

taken over the allowed *i*.  The recursion mixes the **group operation** (⊕) with an
**order-theoretic** one (mex).  Almost all of the difficulty of octal games sits in that mix.

### Nim-multiplication

With nim-multiplication the nimbers become a field: Conway's On₂, of
characteristic 2, with the finite subfields 𝔽 of order 2^(2^k).  Nim-multiplication has
a game meaning for **product games**: Lenstra's coin-turning games and the Tartan theorem.
It has none for octal games in general.

### Periodicity

- **Guy–Smith.**  Let *t* be the last nonzero digit of a finite octal game.  If
  G(n + p) = G(n) holds for all *n* with pre ≤ n < 2·pre + p + t, then it
  holds for all n ≥ pre.  So periodicity is decidable once it has happened.  Whether
  every finite octal game is eventually periodic is **open** (Guy's conjecture).
- **Arithmetic periodicity**, G(n + p) = G(n) + s with saltus *s*, occurs in games that may
  split a heap into three or more parts, such as hexadecimal codes.  Austin and
  Howse–Nowakowski proved theorems of this kind **(check: exact formulations)**.
- **Infinite subtraction games** can have periodic outcomes but aperiodic Grundy values
  (Liang 2026,
  [local](../literature/Liang-2026-Infinite-subtraction-games-periodic-outcomes-aperiodic-SG.pdf)).
- **Pure periodicity is now characterised for three-move subtraction games** (Manabe 2026,
  [local](../literature/Manabe-2026-Purely-periodic-three-move-subtraction-games.pdf)).

---

## 2. The sparse space: a linear structure over 𝔽₂

This part matters most for our computations (octal's `--rare`, Grossman's algorithm, the
FPGA core).

### Rare and common values

A bitmask *m* defines the linear form

```text
λₘ(v) = popcount(v & m) mod 2,        λₘ : (𝔽₂)ᵏ → 𝔽₂
```

A value *v* is **rare** if λₘ(v) = 0 and **common** if λₘ(v) = 1.  So the rare
values form the hyperplane ker λₘ, a subgroup, and the common values its coset.
Since λₘ is linear,

```text
common ⊕ common = rare
```

In a sparse-space game only a few heap sizes have rare values.  The value of a common heap
must therefore be reached through pairs that involve one of the few rare heaps.  This is what
makes the rare-value algorithm fast: about constant work per heap size instead of O(n).

### Flammenkamp's two types

- **Type 0 (value sparseness):** the rare class is the fixed set ker λₘ.  Example:
  `.6` (Officers), mask `0x1ee`, 1,584 rare values known.
- **Type 1 (position sparseness):** the rare class depends on the parity of *n*.  For a code
  with exactly one digit greater than 3, at index *t*, *v* is rare at heap *n* iff
  λₘ(v) ≡ n − t (mod 2).  Example: `.106`, 15 sparse positions, the last at
  1,103.  See `octal-explorer/docs/rare-values.md`.

### Masks are Walsh characters

```text
χₘ(v) = (−1)^λₘ(v) = (−1)^popcount(v & m)
```

is a character of the value group (𝔽₂)ᵏ, and every character has this form.  A
sparse space means that **one character has mean almost exactly ±1** over the sequence:

```text
μ̂(m) = (1/N) · Σ_{n<N} χₘ(G(n))  ≈  −1
```

So the Walsh–Hadamard transform of the value distribution is a natural **second Fourier
analysis**, over the value group instead of over *n*.  For type 1 the same works with the
characters (−1)ⁿ·χₘ, that is, on the group ℤ₂ × (𝔽₂)ᵏ.

**Proposal.**  For all 94 games in Flammenkamp's tables, compute μ̂(m) for every mask
*m* (and its position-twisted version).  This would show:

- the known sparse spaces as coefficients near −1, a check against his bitmasks;
- weaker biases, or biases that depend on n mod 2ʲ, in the **open games** (`.06`, `.024`,
  `.414`, …) where his table has "?".

It is cheap: 2ᵏ masks with k ≤ 14, on the 2²⁰–2²⁴ values already in
`octal-explorer/analysis/flammenkamp-fourier/data/`.  As far as I know it has not been done
systematically.

### The Fourier analysis over *n* (done)

See `octal-explorer/analysis/flammenkamp-fourier/README.md`.  The spectrum of G(n) does
**not** anticipate a period: before the period starts, the power on the final comb j/p stays
at chance level.  The line share grows with the size of the sparse set (Spearman ρ = 0.74).

---

## 3. Misère play: commutative monoids

### Misère quotients

Plambeck (2005, 2009) and Plambeck–Siegel (2008) introduced misère quotients.

- **Construction.**  Fix a set 𝒜 of games closed under sums and options, for
  example all sums of heaps of one octal game.  Two games G, H are **indistinguishable
  modulo 𝒜** if G + X and H + X have the same misère outcome for every
  X ∈ 𝒜.
- **The quotient.**  Indistinguishability is a congruence.  The **misère quotient**
  Q = 𝒜/≡ is a commutative monoid, together with its **P-portion**
  P ⊆ Q, the classes of misère P-positions.  This pair (Q, P), a bipartite monoid,
  solves the game: the outcome of any sum is read off in Q.
- **Normal play.**  The same construction gives ℤ₂ᵏ, i.e. the nimbers again.
  Misère play is where the algebra becomes interesting.
- **Tame and wild.**
  - Tame games have quotients of nim type, described by Conway's genus theory.
  - Wild games have genuinely new monoids.  Their quotients can be large, or **infinite**: Liang
    (2026, [local](../literature/Liang-2026-Quaternary-games-with-infinite-misere-quotients.pdf))
    shows this for some quaternary games.

### Known structure

- **Finite quotients.**  Many octal games with 2 or 3 digits have finite quotients, computed
  with Siegel's MisereSolver.  MisereSolver 2.1.1 (in CGSuite) gives for misère Kayles (`.77`) a quotient with |Q| = 40, |P| = 9, found at heap 253 (quotient period 12, preperiod 71; checked 2026-12-11).
- **Classification for |P| = 2.**  Siegel classified the quotients with |P| = 2 and
  counted the non-isomorphic quotients of small order
  ([local](../literature/Siegel-2007-Structure-and-classification-of-misere-quotients.pdf)).
- **Stabilisation.**  Plambeck's periodicity-like criterion: if the quotient of heaps up to *n*
  is stable over a long enough range, it is the full quotient.  It works like the Guy–Smith
  check **(check: exact statement)**.
- **Open questions:**
  - Which octal games have finite misère quotients?
  - How do the monoids look: idempotents, Green's relations, the kernel?
  - Is the quotient always computable when it is finite?

### Partizan misère and universes (context for Proposal 2)

Mostly outside octal games, since they are impartial, but octal-type rulesets serve as test
cases.

- **Universes:** dead-ending, dicot and the general dead-ending universe (Siegel 2023,
  [local](../literature/Siegel-2023-General-dead-ending-universe-of-partizan-games.pdf)).
- **Invertibility and cancellation:**
  - Renault 2015, [local](../literature/Renault-2015-Invertibility-modulo-dead-ending-no-P-universes.pdf);
  - Davies–Yadav 2024, [local](../literature/Davies-Yadav-2024-Invertibility-in-the-misere-multiverse.pdf);
  - Davies–Miller–Milley 2025, [local](../literature/Davies-Miller-Milley-2025-Sums-of-P-free-forms-under-misere-play.pdf).

---

## 4. Other algebraic angles

### Code equivalences

Shifts and standard forms give a small algebra on the rule codes themselves.  For example,
`.04` ≅ `.007`, `4.44` ≅ `.776`, and Couples-are-forever is a shifted `.6`.  Flammenkamp
reduces the 2 · 8³ = 1024 codes with at most 3 digits to **172 standard forms**.

### Scoring play

Scoring versions of octal games give different, **ordered, non-cancellative monoids**:

- Stewart's scoring play;
- Johnson's well-tempered scoring games;
- guaranteed scoring games (Larsson–Neto–Nowakowski–Santos 2015,
  [local](../literature/Larsson-Neto-Nowakowski-Santos-2015-Guaranteed-scoring-games.pdf)).

### Automata and logic

- **One dimension.**  An eventually periodic sequence is exactly a **regular language** over a
  one-letter alphabet.  Liang's finite-automaton approach
  ([local](../literature/Liang-2026-Finite-automaton-approach-to-combinatorial-games.pdf))
  solves many games this way.
- **Two dimensions.**  For multi-heap subtraction games the analogue of periodicity is
  **semilinearity**, i.e. Presburger definability (Jin 2026,
  [local](../literature/Jin-2026-Presburger-definability-of-losing-positions-2D-subtraction-games.pdf)).
- **Words.**  Word subtraction games give regular and context-free languages of positions
  (Inoue–Inazu 2026, [local](../literature/Inoue-Inazu-2026-Word-subtraction-games.pdf)).

---

## 5. Summary

| Structure | Operation | Where it acts | Status for octal games |
|---|---|---|---|
| Nimbers (𝔽₂)^∞ | XOR = disjoint sum | values (normal play) | complete theory; the open part is the sequence G(n) |
| Nim field On₂ | nim-product | product games | no meaning for octal games |
| Hyperplane ker λₘ / Walsh characters | linear forms over 𝔽₂ | values (type 0); values × parity of *n* (type 1) | sparse spaces known for most 3-digit games; unknown for 8 |
| Misère quotient (Q, P) | commutative monoid | sums under misère play | finite for many games, infinite for some; classification open |
| Scoring monoids | ordered, non-cancellative | scoring variants | partly developed |
| Regular / semilinear sets | automata, Presburger arithmetic | the positions themselves | periodicity ⇔ regularity (1-D), semilinearity (2-D) |

## 6. Possible next steps

**Status 2026-12-11:** both done as a first pass, see
`octal-explorer/analysis/flammenkamp-fourier/README.md` (sections 3 and 4).

- **Walsh spectrum:** it recovers Flammenkamp's bitmasks, and the open games show no
  character, plain or twisted, beyond noise.
- **MisereSolver** (at most 10 min per game) found quotients only for `.156` (|Q| = 34, tame) and
  `.644` (|Q| = 172, wild).  `.56` (|Q_h| = 130 up to h = 22,778) and `4.064` are the
  candidates for longer runs.

Original plan:

1. **Walsh spectrum over the value group** for all games in Flammenkamp's tables
   (Section 2).  Cheap, and it could find hidden sparse spaces in the open games.  Belongs to
   Proposal 1.
2. **Misère quotients of the 20 solved games** (Section 3), in `misere-quotients/`: which of
   them have finite quotients, and of which order?  A table next to Flammenkamp's, and the
   start of Proposal 2, tasks 2.1/2.2.  Not started yet; waiting for a decision.

## Sources

- **In `literature/`:** Plambeck 2005, 2009; Plambeck–Siegel 2008; Siegel 2006, 2007, 2023;
  Renault 2015; Davies–Yadav 2024; Davies–Miller–Milley 2025; Larsson–Neto–Nowakowski–Santos
  2015; Liang 2026 (three papers); Manabe 2026; Jin 2026; Inoue–Inazu 2026;
  Grossman 2017 (rare values, Officers).
- **Not local:**
  - Berlekamp–Conway–Guy, *Winning Ways*, chapters 4 and 13 (octal games, misère genus);
  - Conway, *On Numbers and Games* (the field On₂);
  - Siegel, *Combinatorial Game Theory* (AMS 2013);
  - Flammenkamp's [octal tables](https://wwwhomes.uni-bielefeld.de/achim/octal.html).
