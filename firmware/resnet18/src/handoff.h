#ifndef HANDOFF_H
#define HANDOFF_H

/* Moves a 4-bit activation tensor from the tiled layout one bundle reads to
 * the tiled layout another bundle reads. The indexing is the same as
 * write_x() and tile_write() in runtime.h (POOL_NONE, no flatten). */

#include <stdint.h>

#define HANDOFF_PE_ROWS 8

typedef struct {
    int32_t n, h, w, c;          /* NHWC shape of the tensor */
    int32_t l, x_pad, cm, cm_p0; /* tiling of the bundle that reads it */
    int32_t xp_words;
} XLayout;

static int32_t xlayout_index(const XLayout *x, int32_t in, int32_t il, int32_t iw, int32_t ic, int32_t ir)
{
    int32_t first = ic < x->cm_p0;
    int32_t ip    = first ? 0 : (ic - x->cm_p0) / x->cm + 1;
    int32_t icm   = first ? ic : (ic - x->cm_p0) % x->cm;
    int32_t xcm   = first ? x->cm_p0 : x->cm;
    int32_t p_offset = (ip == 0) ? 0 : (x->cm_p0 + (ip - 1) * x->cm) * x->xp_words;

    return p_offset + (((in * x->l + il) * x->w + iw) * xcm + icm) * (HANDOFF_PE_ROWS + x->x_pad) + ir;
}

static int8_t nibble_get(const uint8_t *buf, int32_t index)
{
    uint8_t v = (index & 1) ? (buf[index / 2] >> 4) : (buf[index / 2] & 15);
    return (int8_t)((v & 8) ? (int)v - 16 : (int)v);
}

static void nibble_put(uint8_t *buf, int32_t index, int8_t val)
{
    uint8_t v = (uint8_t)val & 15;
    buf[index / 2] = (index & 1) ? (uint8_t)((buf[index / 2] & 0x0F) | (v << 4))
                                 : (uint8_t)((buf[index / 2] & 0xF0) | v);
}

/* tile_write() for one value at (in, ih, iw, ic): fills the rows below the
 * last image row with zeros and copies the first x_pad rows into the halo. */
static void xlayout_write(const XLayout *x, uint8_t *buf, int32_t in, int32_t ih, int32_t iw, int32_t ic, int8_t val)
{
    int32_t il = ih / HANDOFF_PE_ROWS, ir = ih % HANDOFF_PE_ROWS;
    int32_t sweep = (ih == x->h - 1) ? HANDOFF_PE_ROWS : ir + 1;

    for (int32_t r = ir; r < sweep; r++) {
        nibble_put(buf, xlayout_index(x, in, il, iw, ic, r), val);
        if (r < x->x_pad) {
            int8_t pad_val = (il == 0) ? 0 : val;
            int32_t dest_l = (il == 0) ? x->l - 1 : il - 1;
            nibble_put(buf, xlayout_index(x, in, dest_l, iw, ic, r + HANDOFF_PE_ROWS), pad_val);
        }
        val = 0;
    }
}

static int8_t xlayout_read(const XLayout *x, const uint8_t *buf, int32_t in, int32_t ih, int32_t iw, int32_t ic)
{
    return nibble_get(buf, xlayout_index(x, in, ih / HANDOFF_PE_ROWS, iw, ic, ih % HANDOFF_PE_ROWS));
}

/* dst must be zeroed by the caller. */
static void retile(const XLayout *src, const uint8_t *src_buf, const XLayout *dst, uint8_t *dst_buf)
{
    for (int32_t in = 0; in < src->n; in++)
        for (int32_t ih = 0; ih < src->h; ih++)
            for (int32_t iw = 0; iw < src->w; iw++)
                for (int32_t ic = 0; ic < src->c; ic++)
                    xlayout_write(dst, dst_buf, in, ih, iw, ic, xlayout_read(src, src_buf, in, ih, iw, ic));
}

#endif
