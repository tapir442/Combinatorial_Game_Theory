/* Independent check of Davis's three-heap results for the four wild quaternary games
 * (literature/Davis-2026-solved-conjectures/liang-slice-period/{PROOF,THREE-HEAPS}.md):
 * the refutation of Liang's Conjecture 4.3 (0.3102, slice with fixed heap 2) and the
 * normal forms of all three-heap positions of 0.3102, 0.3122, 0.3123, 0.3312.
 *
 * Moves come from the octal code (digit d_k, bit 1: take k leaving no heap, bit 2:
 * leaving one heap); nothing uses Davis's descriptions or code.
 *
 * For each game, sorted triples (a, b, c) are written in gap coordinates
 * (a, d, g) = (a, b - a, c - b); each gap is reduced as v -> T + (v - T) mod p above its
 * threshold T (Davis's table).
 *   A  brute force = normal form for all a <= b <= c <= N
 *   B  the normal form obeys the misère recurrence on the representative box
 *      [0, T + 4 + p) in each coordinate (the finite step of the proof)
 *   C  least eventual diagonal period of every fixed-heap slice o(a, x, y), a <= AMAX,
 *      measured straight from brute force, vs Davis's classification
 * and for 0.3102 only:
 *   D  the slice formula: for m = min(x,y) >= 12, g = |x - y|,
 *      o(2, x, y) = P iff (g = 2 and m = 0, 1 mod 4) or (g >= 3 and g = 2 mod 5)
 *   E  Conjecture 4.3 fails: (2, 4k+1, 4k+3) P and (2, 4k+6, 4k+8) N for all k >= 3,
 *      and Liang's Definition 4.2 with t1 = t2 = 5 fails for every (p1, p2) in range
 *
 * Usage: check_three_heaps [N]   (default 1024; needs (N+1)^3 bytes)
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

struct game { const char *code; int T[3], p[3]; };
static const struct game G[4] = {
    { "0.3102", { 3, 12, 3 }, { 5, 20, 5 } },
    { "0.3122", { 16, 10, 6 }, { 7, 7, 7 } },
    { "0.3123", { 20, 18, 12 }, { 7, 7, 7 } },
    { "0.3312", { 19, 15, 8 }, { 6, 3, 3 } },
};

static int N, dig[16], ndig;
static uint8_t *P;
static const struct game *g_cur;

static size_t idx(int a, int b, int c) { return ((size_t)c * (N + 1) + b) * (N + 1) + a; }
static void sort3(int *x, int *y, int *z)
{
    int t;
    if (*x > *y) { t = *x; *x = *y; *y = t; }
    if (*y > *z) { t = *y; *y = *z; *z = t; }
    if (*x > *y) { t = *x; *x = *y; *y = t; }
}
static int isP(int a, int b, int c) { sort3(&a, &b, &c); return P[idx(a, b, c)]; }

typedef int (*val_fn)(int, int, int);
static int recur(int a, int b, int c, val_fn val)
{
    int h[3] = { a, b, c }, nopt = 0;
    for (int i = 0; i < 3; i++)
        for (int k = 1; k <= ndig && k <= h[i]; k++) {
            int r = h[i] - k, d = dig[k];
            if (!((r == 0 && (d & 1)) || (r > 0 && (d & 2)))) continue;
            int o[3] = { h[0], h[1], h[2] };
            o[i] = r;
            nopt++;
            if (val(o[0], o[1], o[2])) return 0;
        }
    return nopt > 0;
}
static int val_table(int a, int b, int c) { return isP(a, b, c); }

static int red(int v, int k) { int T = g_cur->T[k], p = g_cur->p[k]; return v < T ? v : T + (v - T) % p; }
static int nf(int a, int b, int c)
{
    sort3(&a, &b, &c);
    int x = red(a, 0), d = red(b - a, 1), g = red(c - b, 2);
    return isP(x, x + d, x + d + g);
}

/* least p in 1..PMAX with o(a, x+p, y+p) = o(a, x, y) for all L <= x <= y, y+p <= N */
static int least_diag_period(int a, int L, int PMAX)
{
    for (int p = 1; p <= PMAX; p++) {
        int ok = 1;
        for (int x = L; ok && x + p <= N; x++)
            for (int y = x; y + p <= N; y++)
                if (isP(a, x, y) != isP(a, x + p, y + p)) { ok = 0; break; }
        if (ok) return p;
    }
    return -1;
}

/* Davis's classification of the least eventual diagonal period */
static int davis_period(int gi, int a)
{
    switch (gi) {
    case 0: return a % 5 == 2 ? 4 : (a >= 3 && a % 5 == 0) ? 5 : 1;
    case 1: return a % 7 == 2 ? 1 : 7;
    case 2: return 7;
    default: return a == 3 ? 1 : 3;
    }
}

int main(int argc, char **argv)
{
    N = argc > 1 ? atoi(argv[1]) : 1024;
    if (N < 128) { fprintf(stderr, "N must be >= 128\n"); return 2; }
    size_t cells = (size_t)(N + 1) * (N + 1) * (N + 1);
    P = malloc(cells);
    if (!P) { fprintf(stderr, "out of memory (%zu bytes)\n", cells); return 2; }
    const int AMAX = 60;
    int fail = 0;

    for (int gi = 0; gi < 4; gi++) {
        g_cur = &G[gi];
        ndig = 0;
        for (const char *c = g_cur->code + 2; *c; c++) dig[++ndig] = *c - '0';
        for (int c = 0; c <= N; c++)
            for (int b = 0; b <= c; b++)
                for (int a = 0; a <= b; a++)
                    P[idx(a, b, c)] = (uint8_t)recur(a, b, c, val_table);
        printf("== %s  thresholds (%d,%d,%d) periods (%d,%d,%d)\n", g_cur->code,
               g_cur->T[0], g_cur->T[1], g_cur->T[2], g_cur->p[0], g_cur->p[1], g_cur->p[2]);

        long nA = 0, badA = 0;
        for (int c = 0; c <= N; c++)
            for (int b = 0; b <= c; b++)
                for (int a = 0; a <= b; a++) {
                    nA++;
                    if (P[idx(a, b, c)] != nf(a, b, c)) badA++;
                }
        printf("A  brute force vs normal form, a<=b<=c<=%d: %ld positions, %ld mismatches\n", N, nA, badA);

        int R[3];
        for (int k = 0; k < 3; k++) R[k] = g_cur->T[k] + 4 + g_cur->p[k];
        long nB = 0, badB = 0;
        for (int a = 0; a < R[0]; a++)
            for (int d = 0; d < R[1]; d++)
                for (int g = 0; g < R[2]; g++) {
                    nB++;
                    if (recur(a, a + d, a + d + g, nf) != nf(a, a + d, a + d + g)) badB++;
                }
        printf("B  recurrence on the box %dx%dx%d: %ld positions, %ld mismatches\n", R[0], R[1], R[2], nB, badB);

        /* C: the slice o(a, x, y) with both variable heaps >= a + 40 (beyond a + T_d + p_d) */
        long badC = 0;
        int hist[64] = { 0 };
        for (int a = 0; a <= AMAX; a++) {
            int p = least_diag_period(a, a + 40, 40), want = davis_period(gi, a);
            if (p >= 0 && p < 64) hist[p]++;
            if (p != want) {
                if (badC < 5) printf("  C: a = %d: measured %d, Davis %d\n", a, p, want);
                badC++;
            }
        }
        printf("C  least diagonal period of o(a,x,y), 0<=a<=%d, x,y in [a+40, %d]: %ld disagreements; periods seen:",
               AMAX, N, badC);
        for (int p = 1; p < 64; p++) if (hist[p]) printf(" %d (x%d)", p, hist[p]);
        printf("\n");
        fail |= badA || badB || badC;

        if (gi == 0) {
            long nD = 0, badD = 0;
            for (int m = 12; m <= N; m++)
                for (int y = m; y <= N; y++) {
                    int gg = y - m, want = (gg == 2 && (m % 4 == 0 || m % 4 == 1)) || (gg >= 3 && gg % 5 == 2);
                    nD++;
                    if (isP(2, m, y) != want) badD++;
                }
            printf("D  slice formula o(2,x,y), 12<=min, sizes<=%d: %ld positions, %ld mismatches\n", N, nD, badD);

            long nE = 0, badE = 0;
            for (int k = 3; 4 * k + 8 <= N; k++) {
                nE++;
                if (!isP(2, 4 * k + 1, 4 * k + 3) || isP(2, 4 * k + 6, 4 * k + 8)) badE++;
            }
            /* Definition 4.2 for prefix (0, 2) with t1 = t2 = 5: rule (ii) must hold for all
             * x1 >= p1 + 5, x2 >= p2 + 5; find any (p1, p2) <= 200 for which it holds in range */
            int holds = 0;
            for (int p1 = 0; p1 <= 200 && !holds; p1++)
                for (int p2 = 0; p2 <= 200 && !holds; p2++) {
                    int ok = 1;
                    for (int x2 = p2 + 5; ok && x2 <= N; x2++)
                        for (int x1 = x2 > p1 + 5 ? x2 : p1 + 5; x1 <= N; x1++)
                            if (isP(2, x1, x2) != isP(2, x1 - 5, x2 - 5)) { ok = 0; break; }
                    if (ok) holds = 1;
                }
            printf("E  family (2,4k+1,4k+3) P / (2,4k+6,4k+8) N, k>=3: %ld k, %ld failures; "
                   "Def. 4.2 rule (ii) with t2 = 5 holds for some p1,p2 <= 200: %s\n",
                   nE, badE, holds ? "YES" : "no");
            fail |= badD || badE || holds;
        }
    }
    printf(fail ? "FAIL\n" : "all checks pass\n");
    free(P);
    return fail;
}
