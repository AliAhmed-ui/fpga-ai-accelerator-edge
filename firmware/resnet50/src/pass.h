#ifndef PASS_H
#define PASS_H

/* What main.c needs to know about one pass of the network. Each pass*.c
 * compiles the unchanged runtime.h against its own config_pass*.h and fills
 * one of these in passN_describe(). */

#include <stdint.h>
#include "handoff.h"

#define N_PASSES 4

typedef struct {
    int first_bundle, n_bundles;
    uint8_t *mem;                  /* Memory_st of this pass (CPU address) */
    uint32_t mem_bytes;
    uint8_t *w;                    /* weights of this pass's bundles */
    uint32_t w_offset, w_bytes;    /* position inside the exported weights */
    int16_t *b;                    /* all biases, b_offset is model-wide */
    uint32_t b_words;
    uint8_t *x;                    /* input of the first bundle */
    uint32_t x_bytes;
    uint8_t *scratch;              /* y and everything after it */
    uint32_t scratch_bytes;
    float *y;                      /* output of the last bundle, NHWC */
    uint32_t y_words;
    int8_t *add_buffers[2];
    int last_add_out_buffer_idx;   /* residual buffer the next pass reads it from */
    XLayout first_in;              /* tiling the first bundle reads */
    int32_t y_n, y_h, y_w, y_c;    /* NHWC shape of y */
    const int32_t *logits;         /* last bundle before the output clip */
    void (*execute)(void);         /* runs the pass with the unchanged run() */
} PassInfo;

void pass1_describe(PassInfo *info);
void pass2_describe(PassInfo *info);
void pass3_describe(PassInfo *info);
void pass4_describe(PassInfo *info);

#endif
