/*
 * Compute G(0..N-1) of any octal game and save it as a .npy file (uint16).
 *
 *   ./compute_game CODE N out.npy [rare|blocked] [threads]
 *
 * N may be written as 1e7.  rare (default): octal_extend_rare(), exact for every
 * game (it falls back to brute force while no good mask exists); blocked:
 * octal_extend_blocked(), better for games without a sparse space.  Called in
 * growing chunks (half the values done so far) for progress; the chunking does
 * not change the values.  Prints: CODE N seconds max crc32.
 */
#define _POSIX_C_SOURCE 200809L
#include <errno.h>
#include <libgen.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <time.h>
#include <zlib.h>

#include "octal.h"

static double now(void) {
    struct timespec ts;
    clock_gettime(CLOCK_MONOTONIC, &ts);
    return ts.tv_sec + 1e-9 * ts.tv_nsec;
}

/* .npy format 1.0, little-endian uint16, 1-D. */
static int save_npy(const char *path, const uint16_t *v, long n) {
    char hdr[128];
    int len = snprintf(hdr, sizeof hdr,
                       "{'descr': '<u2', 'fortran_order': False, 'shape': (%ld,), }", n);
    int total = 10 + len + 1;                 /* magic+version+hlen, dict, '\n' */
    int pad = (64 - total % 64) % 64;
    memset(hdr + len, ' ', pad);
    hdr[len + pad] = '\n';
    uint16_t hlen = (uint16_t)(len + pad + 1);

    FILE *f = fopen(path, "wb");
    if (!f) return -1;
    unsigned char pre[10] = {0x93, 'N', 'U', 'M', 'P', 'Y', 1, 0,
                             (unsigned char)(hlen & 0xff), (unsigned char)(hlen >> 8)};
    int ok = fwrite(pre, 1, 10, f) == 10 && fwrite(hdr, 1, hlen, f) == hlen &&
             fwrite(v, sizeof *v, (size_t)n, f) == (size_t)n;   /* host is little-endian */
    return (fclose(f) == 0 && ok) ? 0 : -1;
}

int main(int argc, char **argv) {
    if (argc < 4) { fprintf(stderr, "usage: compute_game CODE N out.npy [rare|blocked] [threads]\n"); return 2; }
    const char *code = argv[1];
    long N = (long)strtod(argv[2], NULL);
    const char *out = argv[3];
    int blocked = argc > 4 && strcmp(argv[4], "blocked") == 0;
    int threads = argc > 5 ? atoi(argv[5]) : 0;
    if (N <= 0) { fprintf(stderr, "bad N\n"); return 2; }
    uint16_t *G = calloc((size_t)N, sizeof *G);
    if (!G) { fprintf(stderr, "out of memory\n"); return 1; }
    double t0 = now();
    long done = 0, chunk = 1L << 16;
    while (done < N) {
        long stop = done + chunk < N ? done + chunk : N;
        int rc = blocked ? octal_extend_blocked(code, G, done, stop, threads)
                         : octal_extend_rare(code, G, done, stop, threads);
        if (rc) { fprintf(stderr, "%s: extend failed: %d at %ld\n", code, rc, done); return 1; }
        done = stop;
        chunk = done / 2 > (1L << 16) ? done / 2 : (1L << 16);
    }
    unsigned mx = 0;
    for (long i = 0; i < N; i++) if (G[i] > mx) mx = G[i];
    unsigned long crc = crc32(0L, (const unsigned char *)G, (unsigned)(N * sizeof *G));
    if (save_npy(out, G, N)) { fprintf(stderr, "cannot write %s\n", out); return 1; }
    printf("%s %ld %.2f %u %08lx\n", code, N, now() - t0, mx, crc);
    return 0;
}
