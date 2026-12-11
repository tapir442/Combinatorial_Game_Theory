/*
 * Compute G(0..N-1) of .6 (Officers) with the rare-value method and save it
 * as data/officers_<N>.npy (uint16), like compute_values.py.
 *
 *   ./compute_values [N] [threads] [out.npy]
 *
 * N may be written as 1e9; threads <= 0 (default) uses all cores.  Calls
 * octal_extend_rare() from ../../octal.c in growing chunks (half the values
 * done so far), so it can print progress; the chunking does not change the values.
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
    long N = argc > 1 ? (long)strtod(argv[1], NULL) : 100000000L;
    int threads = argc > 2 ? atoi(argv[2]) : 0;
    if (N <= 0) { fprintf(stderr, "bad N\n"); return 2; }

    char out[4096];
    if (argc > 3) {
        snprintf(out, sizeof out, "%s", argv[3]);
    } else {                                  /* data/ next to the binary */
        char self[4096];
        snprintf(self, sizeof self, "%s", argv[0]);
        snprintf(out, sizeof out, "%s/data/officers_%ld.npy", dirname(self), N);
    }

    uint16_t *G = calloc((size_t)N, sizeof *G);
    if (!G) { fprintf(stderr, "out of memory (%ld values)\n", N); return 1; }

    double t0 = now(), last = t0;
    long done = 0, chunk = 256;
    while (done < N) {
        long stop = done + chunk < N ? done + chunk : N;
        int rc = octal_extend_rare(".6", G, done, stop, threads);
        if (rc) { fprintf(stderr, "octal_extend_rare failed: %d at %ld\n", rc, done); return 1; }
        done = stop;
        /* Every call re-chooses the mask by scanning G[0..done) on one core, an
         * O(done) setup.  So chunks must grow with done, never shrink: with
         * chunk ~ done/2 the setup costs at most a constant factor overall.  (A
         * chunk sized by time collapses once the setup alone exceeds the target.) */
        chunk = done / 2 > (1L << 16) ? done / 2 : (1L << 16);
        if (now() - last > 5 || done == N) {
            last = now();
            double el = last - t0;
            fprintf(stderr, "\r%ld / %ld (%.1f %%)  %.0f s  eta %.0f s   ", done, N,
                    100.0 * done / N, el, el * (N - done) / done);
        }
    }
    fputc('\n', stderr);
    double dt = now() - t0;

    long amax = 0;
    for (long i = 1; i < N; i++)
        if (G[i] > G[amax]) amax = i;
    uLong crc = crc32(0L, Z_NULL, 0);
    for (size_t off = 0, n = (size_t)N * 2; off < n;) {   /* crc32 takes uInt lengths */
        uInt k = n - off > (1u << 30) ? (1u << 30) : (uInt)(n - off);
        crc = crc32(crc, (const Bytef *)G + off, k);
        off += k;
    }
    if (save_npy(out, G, N)) { fprintf(stderr, "cannot write %s: %s\n", out, strerror(errno)); return 1; }
    printf("N=%ld  time=%.1fs  max=%u  argmax=%ld  crc32=%08lx  -> %s\n",
           N, dt, G[amax], amax, crc, out);
    free(G);
    return 0;
}
