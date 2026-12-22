/* Independent check of Davis's solution of Liang's Open Problem 6.2: the bulk of the
 * misère four-heap slice (1, 2, x, y) of 0.3123
 * (literature/Davis-2026-solved-conjectures/liang-03123-slice/PROOF.md).
 *
 * Moves are generated from the octal code (digit d_k, bit 1: take k leaving no heap,
 * bit 2: leaving one heap); nothing uses Davis's description or code.
 *
 * Positions: fixed pair (a, b), 0 <= a <= b <= 2, plus variable heaps x, y <= N.
 * The family is closed under moves (fixed heaps only shrink).
 *
 *   A  brute force = candidate, where the candidate is the brute-force outcome at
 *      (a, b, r19(m), r19(m) + r6(d)), m = min(x,y), d = |x - y|, r_B(v) = v below B,
 *      B + (v - B) mod 7 above; all six prefixes, all x, y <= N
 *   B  the candidate obeys the misère recurrence on the box m < 30, d < 17 for all six
 *      prefixes (3060 positions, the finite step), and on a larger box
 *   C  the bulk rule for prefix (1, 2), straight from brute force: for m >= 13, d = 0
 *      is N, and for d > 0 the position is P iff m mod 7 is in the table row of
 *      d mod 7
 *   D  the ordering obstruction: (14+7l, 25+7l+7k) is N, (35+7l+7k, 25+7l) is P
 *
 * Usage: check_0_3123_slice [N] [code]   (defaults N = 3000, code 0.3123)
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int N, dig[16], ndig;
static uint8_t *P;  /* P[pre][x][y], x <= y; pre indexes (a,b) */

static const int PA[6] = { 0, 0, 0, 1, 1, 2 }, PB[6] = { 0, 1, 2, 1, 2, 2 };
static int pre_of(int a, int b)
{
    if (a > b) { int t = a; a = b; b = t; }
    for (int i = 0; i < 6; i++) if (PA[i] == a && PB[i] == b) return i;
    return -1;
}
static size_t idx(int p, int x, int y)
{
    if (x > y) { int t = x; x = y; y = t; }
    return ((size_t)p * (N + 1) + x) * (N + 1) + y;
}

/* legal results of a move on a heap of size s: out[] gets the remainders */
static int heap_moves(int s, int *out)
{
    int n = 0;
    for (int k = 1; k <= ndig && k <= s; k++) {
        int r = s - k, d = dig[k];
        if ((r == 0 && (d & 1)) || (r > 0 && (d & 2))) out[n++] = r;
    }
    return n;
}

typedef int (*val_fn)(int p, int x, int y);
/* misère recurrence at (pre, x, y) using val() on the options; 1 = P */
static int recur(int p, int x, int y, val_fn val)
{
    int h[4] = { PA[p], PB[p], x, y }, r[16], nopt = 0;
    for (int i = 0; i < 4; i++) {
        int n = heap_moves(h[i], r);
        for (int j = 0; j < n; j++) {
            int g[4] = { h[0], h[1], h[2], h[3] };
            g[i] = r[j];
            nopt++;
            if (val(pre_of(g[0], g[1]), g[2], g[3])) return 0;  /* move to P -> N */
        }
    }
    return nopt > 0;  /* no moves: misère N */
}

static int val_table(int p, int x, int y) { return P[idx(p, x, y)]; }

static int rB(int v, int B) { return v < B ? v : B + (v - B) % 7; }
static int cand(int p, int x, int y)
{
    int m = x < y ? x : y, d = abs(x - y);
    int mm = rB(m, 19), dd = rB(d, 6);
    return P[idx(p, mm, mm + dd)];
}

static long check_box(int M, int D, long *n)
{
    long bad = 0;
    *n = 0;
    for (int p = 0; p < 6; p++)
        for (int m = 0; m < M; m++)
            for (int d = 0; d < D; d++) {
                (*n)++;
                if (recur(p, m, m + d, cand) != cand(p, m, m + d)) {
                    if (bad < 5) printf("  box mismatch at (%d,%d,%d,%d)\n", PA[p], PB[p], m, m + d);
                    bad++;
                }
            }
    return bad;
}

int main(int argc, char **argv)
{
    N = argc > 1 ? atoi(argv[1]) : 3000;
    const char *code = argc > 2 ? argv[2] : "0.3123";
    if (strncmp(code, "0.", 2) != 0 || N < 64) { fprintf(stderr, "usage: [N>=64] [0.dddd]\n"); return 2; }
    for (const char *c = code + 2; *c && ndig < 15; c++) {
        if (*c < '0' || *c > '7') { fprintf(stderr, "bad digit\n"); return 2; }
        dig[++ndig] = *c - '0';
        if (dig[ndig] & 4) { fprintf(stderr, "splitting moves not supported\n"); return 2; }
    }
    size_t cells = (size_t)6 * (N + 1) * (N + 1);
    P = calloc(cells, 1);
    if (!P) { fprintf(stderr, "out of memory\n"); return 2; }

    /* every option is componentwise <= (fixed sizes only drop, variable pair sorted
     * is componentwise <=), so this order evaluates options first */
    for (int y = 0; y <= N; y++)
        for (int x = 0; x <= y; x++)
            for (int p = 0; p < 6; p++)
                P[idx(p, x, y)] = (uint8_t)recur(p, x, y, val_table);
    int fail = 0;

    long nA = 0, badA = 0;
    for (int p = 0; p < 6; p++)
        for (int y = 0; y <= N; y++)
            for (int x = 0; x <= y; x++) {
                nA++;
                if (P[idx(p, x, y)] != cand(p, x, y)) {
                    if (badA < 5) printf("  A mismatch at (%d,%d,%d,%d)\n", PA[p], PB[p], x, y);
                    badA++;
                }
            }
    printf("A  brute force vs candidate, 6 prefixes, x<=y<=%d: %ld positions, %ld mismatches\n", N, nA, badA);
    fail |= badA != 0;

    long nB, badB = check_box(30, 17, &nB);
    printf("B  recurrence on the box m<30, d<17, 6 prefixes: %ld positions, %ld mismatches\n", nB, badB);
    fail |= badB != 0 || nB != 3060;
    int big = N / 2;
    long nB2, badB2 = check_box(big, big, &nB2);
    printf("B' recurrence on the box m<%d, d<%d: %ld positions, %ld mismatches\n", big, big, nB2, badB2);
    fail |= badB2 != 0;

    /* C: Davis's table, P residues of m for each gap residue (d > 0) */
    static const int rowmask[7] = {
        1 << 1,                     /* 0: {1} */
        1 << 5,                     /* 1: {5} */
        (1 << 0) | (1 << 1),        /* 2: {0,1} */
        (1 << 3) | (1 << 4),        /* 3: {3,4} */
        0,                          /* 4: none */
        (1 << 2) | (1 << 3) | (1 << 6), /* 5: {2,3,6} */
        0                           /* 6: none */
    };
    int p12 = pre_of(1, 2);
    long nC = 0, badC = 0;
    for (int m = 13; m <= N; m++)
        for (int y = m; y <= N; y++) {
            int d = y - m, want = d == 0 ? 0 : !!(rowmask[d % 7] & (1 << (m % 7)));
            nC++;
            if (P[idx(p12, m, y)] != want) {
                if (badC < 5) printf("  C mismatch at (1,2,%d,%d)\n", m, y);
                badC++;
            }
        }
    printf("C  bulk table for (1,2,x,y), 13<=min, sizes<=%d (brute force): %ld positions, %ld mismatches\n", N, nC, badC);
    fail |= badC != 0;

    long nD = 0, badD = 0;
    for (int l = 0; 35 + 7 * l <= N; l++)
        for (int k = 0; 35 + 7 * l + 7 * k <= N; k++) {
            nD++;
            if (P[idx(p12, 14 + 7 * l, 25 + 7 * l + 7 * k)] != 0) badD++;
            if (P[idx(p12, 35 + 7 * l + 7 * k, 25 + 7 * l)] != 1) badD++;
        }
    printf("D  ordering obstruction pairs (k,l), sizes<=%d: %ld pairs, %ld failures\n", N, nD, badD);
    fail |= badD != 0;

    printf(fail ? "FAIL\n" : "all checks pass\n");
    free(P);
    return fail;
}
