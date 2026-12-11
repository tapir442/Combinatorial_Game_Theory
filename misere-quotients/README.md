# misere-quotients

Work on Proposal 2, *Algebra of misère play: quotients, inverses and cancellation*.
Everything done for this proposal lives in this directory: notes, code, data and
write-ups.

- Proposal: `../proposals/src/02-misere-algebra.md` (local only, not in git)
- Task list: `../proposals/tasks/p2-misere-algebra.md` (tasks 2.1–2.16)
- Papers: `literature/`, symlinks to the PDFs in `../literature/` (the PDFs are local, not in git)

## Layout

| Path | Contents |
|---|---|
| `literature/` | symlinks to this proposal's papers in `../literature/` |
| `notes/` | literature notes and working notes (task 2.1 onward) |
| `src/` | the quotient engine and tools (task 2.2 onward) |
| `data/` | computed quotients and the enumeration database |
| `tests/` | tests for `src/` |

Create a subdirectory when it first gets content.

## Reuse

Normal-play Grundy values come from `../octal-explorer` (C backend, Python package
`octalgames`), so they are not reimplemented here.

## Key literature

Linked in `literature/`:

- Plambeck–Siegel, *Misère quotients for impartial games* (2008): the quotient machinery.
- Renault, *Invertibility modulo dead-ending no-P-universes* (2015).
- Davies–Yadav, *Invertibility in the misère multiverse* (2024): conjugate property in
  every universe.
- Davies–Miller–Milley, *On sums of P-free forms under misère play* (2025).
- Siegel, *On the general dead-ending universe of partizan games* (2023).
- Liang, *Quaternary games with infinite misère quotients* (2026): slice-wise algebraic
  periodicity.
- Liang, *A finite automaton approach to combinatorial games* (2026): misère quotients
  for partizan octals.
- Levinstein, Zenodo preprint on Liang's Conjecture 4.1 (2026; unrefereed).
- Nowakowski, *Unsolved problems in combinatorial games* (GONC 6, 2025): problems A15,
  E12, E13.

Also linked: the freely available references of Plambeck–Siegel (2008), among them Siegel's lecture notes and *Structure and classification of misère quotients*, Plambeck's *Taming the wild* and *Advances in losing*, and Allemang's thesis.  `literature/README.md` gives the status of every reference.

Siegel's *Combinatorial Game Theory* (ch. V) is a printed copy.

## Status

| Task | Status |
|---|---|
| 2.1 Background reading | not started |
| 2.2 Quotient engine | not started |
| 2.3 Reproduce known quotients | not started |
