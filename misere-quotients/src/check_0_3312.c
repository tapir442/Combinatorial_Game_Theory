/* Independent check of Davis's three-heap certificate for misère 0.3312
 * (literature/Davis-2026-solved-conjectures/plambeck-siegel-03312/PROOF.md).
 *
 * Moves are generated from the octal code itself (digit d_k, bit 1: take k
 * tokens leaving no heap, bit 2: leaving one heap, bit 4: leaving two heaps);
 * nothing below uses Davis's description of the rules or his code.
 *
 *   A  brute-force misère outcome of every position of <= 3 heaps, sizes <= N,
 *      compared with the certificate T (rho-normalised gap coordinates)
 *   B  T satisfies the misère recurrence on the representative box
 *      29 x 22 x 15 (the finite step of the proof), and on a larger box
 *   C  the infinitude witnesses: context (h_i, h_i) separates the singletons
 *      h_i + 1 and h_j + 1, h_k = 21 + 6k
 *   D  side claims: (h,h,h) N iff 3 | h and (h,h,h+4) opposite, h >= 19;
 *      two heaps (x,y) and (x+3,y) agree for x >= 13
 *
 * Usage: check_0_3312 [N] [code]   (defaults N = 1024, code 0.3312)
 * Exit 0 if every check passes.
 */
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

static int N;                 /* heap sizes 0..N */
static uint8_t *P;            /* P[idx(a,b,c)] = 1 if P-position, a<=b<=c */
static int dig[16], ndig;     /* octal digits d_1..d_ndig */

static size_t idx(int a, int b, int c) { return ((size_t)c * (N + 1) + b) * (N + 1) + a; }

static void sort3(int *x, int *y, int *z)
{
    int t;
    if (*x > *y) { t = *x; *x = *y; *y = t; }
    if (*y > *z) { t = *y; *y = *z; *z = t; }
    if (*x > *y) { t = *x; *x = *y; *y = t; }
}

/* misère outcome from the table; o = 1 means P */
static int isP(int a, int b, int c) { sort3(&a, &b, &c); return P[idx(a, b, c)]; }

/* Enumerate options of the sorted triple h[0..2]; calls f on each sorted option.
 * Returns the number of options (for the empty-position test). */
typedef int (*optfn)(int, int, int, void *);
static int options(const int h[3], optfn f, void *ctx, int *stop)
{
    int n = 0;
    for (int i = 0; i < 3; i++) {
        int s = h[i];
        if (i > 0 && h[i] == h[i - 1]) continue;  /* same heap size: same options */
        for (int k = 1; k <= ndig && k <= s; k++) {
            int d = dig[k], r = s - k, ok = 0;
            if (r == 0 && (d & 1)) ok = 1;
            if (r > 0 && (d & 2)) ok = 1;
            if (!ok) continue;
            int o[3] = { h[0], h[1], h[2] };
            o[i] = r;
            sort3(&o[0], &o[1], &o[2]);
            n++;
            if (f && f(o[0], o[1], o[2], ctx)) { *stop = 1; return n; }
        }
    }
    return n;
}

static int opt_isP(int a, int b, int c, void *ctx) { (void)ctx; return P[idx(a, b, c)]; }

static void build(void)
{
    int stop;
    for (int c = 0; c <= N; c++)
        for (int b = 0; b <= c; b++)
            for (int a = 0; a <= b; a++) {
                int h[3] = { a, b, c };
                stop = 0;
                int n = options(h, opt_isP, NULL, &stop);
                /* misère: no move -> mover wins (N); P iff some move exists and
                 * no option is P */
                P[idx(a, b, c)] = (n > 0 && !stop);
            }
}

/* certificate */
static const int TB[3] = { 19, 15, 8 }, TP[3] = { 6, 3, 3 };
static int rho(int x, int k) { return x < TB[k] ? x : TB[k] + (x - TB[k]) % TP[k]; }
static int T(int a, int b, int c)  /* T on a sorted triple via gap coords */
{
    sort3(&a, &b, &c);
    int g0 = rho(a, 0), g1 = rho(b - a, 1), g2 = rho(c - b, 2);
    return isP(g0, g0 + g1, g0 + g1 + g2);
}

static int opt_T(int a, int b, int c, void *ctx) { (void)ctx; return T(a, b, c); }

/* recurrence check on gap box [0,A) x [0,D) x [0,E) */
static long check_box(int A, int D, int E, long *checked)
{
    long bad = 0;
    *checked = 0;
    for (int a = 0; a < A; a++)
        for (int d = 0; d < D; d++)
            for (int e = 0; e < E; e++) {
                int h[3] = { a, a + d, a + d + e }, stop = 0;
                int n = options(h, opt_T, NULL, &stop);
                int rec = (n > 0 && !stop);
                (*checked)++;
                if (rec != T(h[0], h[1], h[2])) {
                    if (bad < 5) printf("  box mismatch at (%d,%d,%d)\n", h[0], h[1], h[2]);
                    bad++;
                }
            }
    return bad;
}

int main(int argc, char **argv)
{
    N = argc > 1 ? atoi(argv[1]) : 1024;
    const char *code = argc > 2 ? argv[2] : "0.3312";
    if (strncmp(code, "0.", 2) != 0) { fprintf(stderr, "code must look like 0.3312\n"); return 2; }
    ndig = 0;
    for (const char *p = code + 2; *p && ndig < 15; p++) {
        if (*p < '0' || *p > '7') { fprintf(stderr, "bad digit\n"); return 2; }
        dig[++ndig] = *p - '0';
        if (dig[ndig] & 4) { fprintf(stderr, "splitting moves not supported\n"); return 2; }
    }
    /* the certificate needs heaps up to its box plus the largest move; the
     * box (29,22,15) gives sorted triples up to 28+21+14 = 63 */
    if (N < 64) { fprintf(stderr, "N must be >= 64\n"); return 2; }

    size_t cells = (size_t)(N + 1) * (N + 1) * (N + 1);
    P = calloc(cells, 1);
    if (!P) { fprintf(stderr, "out of memory (%zu bytes)\n", cells); return 2; }
    build();
    int fail = 0;

    /* A */
    long nA = 0, badA = 0;
    for (int c = 0; c <= N; c++)
        for (int b = 0; b <= c; b++)
            for (int a = 0; a <= b; a++) {
                nA++;
                if (P[idx(a, b, c)] != T(a, b, c)) {
                    if (badA < 5) printf("  A mismatch at (%d,%d,%d)\n", a, b, c);
                    badA++;
                }
            }
    printf("A  brute force vs certificate, all a<=b<=c<=%d: %ld positions, %ld mismatches\n", N, nA, badA);
    fail |= badA != 0;

    /* B */
    long nB, badB = check_box(29, 22, 15, &nB);
    printf("B  recurrence on the representative box 29x22x15: %ld triples, %ld mismatches\n", nB, badB);
    fail |= badB != 0 || nB != 9570;
    int big = (N - 8) / 3;  /* keep every option inside the table (normalisation only shrinks) */
    long nB2, badB2 = check_box(big, big, big, &nB2);
    printf("B' recurrence on the larger box %dx%dx%d: %ld triples, %ld mismatches\n", big, big, big, nB2, badB2);
    fail |= badB2 != 0;

    /* C: for i<j with all heaps <= N: (h_i,h_i,h_i+1) N and (h_i,h_i,h_j+1) P */
    long nC = 0, badC = 0;
    for (int i = 0; 21 + 6 * i + 1 <= N; i++) {
        int hi = 21 + 6 * i;
        if (isP(hi, hi, hi + 1)) { badC++; printf("  C: (%d,%d,%d) is P\n", hi, hi, hi + 1); }
        for (int j = i + 1; 21 + 6 * j + 1 <= N; j++) {
            int hj = 21 + 6 * j;
            nC++;
            if (!isP(hi, hi, hj + 1)) { if (badC < 5) printf("  C: (%d,%d,%d) is N\n", hi, hi, hj + 1); badC++; }
        }
    }
    printf("C  separating contexts (h_i,h_i), h = 21+6k <= %d: %ld pairs i<j, %ld failures\n", N - 1, nC, badC);
    fail |= badC != 0;

    /* D */
    long badD = 0, nD = 0;
    for (int h = 19; h + 4 <= N; h++) {
        int nh = !isP(h, h, h);
        nD++;
        if (nh != (h % 3 == 0)) badD++;
        if (isP(h, h, h + 4) == isP(h, h, h)) badD++;
    }
    long badD2 = 0, nD2 = 0;
    for (int x = 13; x + 3 <= N; x++)
        for (int y = 0; y <= N; y++) {
            nD2++;
            if (isP(0, x, y) != isP(0, x + 3, y)) badD2++;
        }
    printf("D  (h,h,h) N iff 3|h and (h,h,h+4) opposite, 19<=h<=%d: %ld h, %ld failures\n", N - 4, nD, badD);
    printf("D' two heaps (x,y) ~ (x+3,y), x>=13, sizes<=%d: %ld pairs, %ld failures\n", N, nD2, badD2);
    fail |= badD != 0 || badD2 != 0;

    printf(fail ? "FAIL\n" : "all checks pass\n");
    free(P);
    return fail;
}
