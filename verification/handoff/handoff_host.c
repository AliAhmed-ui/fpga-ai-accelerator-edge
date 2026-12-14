/* Host harness for the firmware's pass hand-over code (firmware/<model>/src/handoff.h).
 * Compiled by check_handoff.py with -I pointing at one model's src/ directory.
 *
 *   handoff_host nhwc   <dst layout x9> <y_nhwc_exp.txt> <out.bin> <out_bytes>   (ResNet-50: tile_nhwc)
 *   handoff_host retile <src layout x9> <dst layout x9> <x_sim.bin> <out.bin> <out_bytes>  (ResNet-18: retile)
 *
 * A layout is the nine XLayout fields n h w c l x_pad cm cm_p0 xp_words, taken
 * from the bundle row in config_fw.h exactly as pass_impl.h does. */

#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "handoff.h"

static XLayout parse_layout(char **argv)
{
    XLayout x = { atoi(argv[0]), atoi(argv[1]), atoi(argv[2]), atoi(argv[3]), atoi(argv[4]),
                  atoi(argv[5]), atoi(argv[6]), atoi(argv[7]), atoi(argv[8]) };
    return x;
}

#ifdef HAVE_RETILE
static long file_size(FILE *f)
{
    fseek(f, 0, SEEK_END);
    long n = ftell(f);
    fseek(f, 0, SEEK_SET);
    return n;
}
#endif

static int write_out(const char *path, const uint8_t *buf, long bytes)
{
    FILE *f = fopen(path, "wb");
    if (!f || fwrite(buf, 1, bytes, f) != (size_t)bytes) { perror(path); return 1; }
    fclose(f);
    return 0;
}

int main(int argc, char **argv)
{
#ifdef HAVE_TILE_NHWC
    if (argc == 14 && strcmp(argv[1], "nhwc") == 0) {
        XLayout dst = parse_layout(argv + 2);
        long out_bytes = atol(argv[13]);
        long count = (long)dst.n * dst.h * dst.w * dst.c;
        float *y = malloc(sizeof(float) * count);
        FILE *f = fopen(argv[11], "r");
        if (!f) { perror(argv[11]); return 1; }
        for (long i = 0; i < count; i++) {
            int v;
            if (fscanf(f, "%d", &v) != 1) { fprintf(stderr, "short input at %ld\n", i); return 1; }
            y[i] = (float)v;
        }
        fclose(f);
        uint8_t *out = calloc(out_bytes, 1);
        tile_nhwc(y, &dst, out);
        return write_out(argv[12], out, out_bytes);
    }
#endif
#ifdef HAVE_RETILE
    if (argc == 23 && strcmp(argv[1], "retile") == 0) {
        XLayout src = parse_layout(argv + 2), dst = parse_layout(argv + 11);
        long out_bytes = atol(argv[22]);
        FILE *f = fopen(argv[20], "rb");
        if (!f) { perror(argv[20]); return 1; }
        long in_bytes = file_size(f);
        uint8_t *in = malloc(in_bytes);
        if (fread(in, 1, in_bytes, f) != (size_t)in_bytes) { perror(argv[20]); return 1; }
        fclose(f);
        uint8_t *out = calloc(out_bytes, 1);
        retile(&src, in, &dst, out);
        return write_out(argv[21], out, out_bytes);
    }
#endif
    fprintf(stderr, "bad arguments, see the header of handoff_host.c\n");
    return 2;
}
