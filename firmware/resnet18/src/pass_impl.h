/* Compiles the unchanged runtime.h for one pass. Include from pass*.c after
 * defining PASS. The runtime's global names get a passN_ prefix so the four
 * copies link together. */

#include <stddef.h>
#include "pass.h"

#define PASS_CAT_(p, name) pass##p##_##name
#define PASS_CAT(p, name)  PASS_CAT_(p, name)

#define bundles        PASS_CAT(PASS, bundles)
#define p_config       PASS_CAT(PASS, p_config)
#define fb_read_reg32  PASS_CAT(PASS, fb_read_reg32)
#define fb_write_reg32 PASS_CAT(PASS, fb_write_reg32)
#define fb_addr_64to32 PASS_CAT(PASS, fb_addr_64to32)
#define model_setup    PASS_CAT(PASS, model_setup)
#define run            PASS_CAT(PASS, run)
#define print_output   PASS_CAT(PASS, print_output)

#include "deepsocflow_microblaze.h"

_Static_assert(sizeof(Memory_st) <= PASS_DDR_BYTES, "Pass memory overlaps the next pass");
_Static_assert(N_BUNDLES <= 16, "The engine holds at most 16 bundle configs (MAX_N_BUNDLES)");
_Static_assert(N_ADD_BUF == 2, "pass.h expects two residual buffers");

#define PASS_MEM ((Memory_st *)MEM_BASEADDR)

static void PASS_CAT(PASS, run_pass)(void)
{
    run(PASS_MEM);
}

static XLayout PASS_CAT(PASS, layout)(Bundle_t *bp)
{
    XLayout x = { bp->n, bp->h, bp->w, bp->ci, bp->l, bp->x_pad, bp->cm, bp->cm_p0, bp->xp_words };
    return x;
}

void PASS_CAT(PASS, describe)(PassInfo *info)
{
    Memory_st *mp = PASS_MEM;
    Bundle_t *last = &bundles[N_BUNDLES - 1];

    info->first_bundle  = PASS_FIRST_BUNDLE;
    info->n_bundles     = N_BUNDLES;
    info->mem           = (uint8_t *)mp;
    info->mem_bytes     = sizeof(Memory_st);
    info->w             = (uint8_t *)mp->w;
    info->w_offset      = PASS_W_OFFSET;
    info->w_bytes       = W_BYTES;
    info->b             = mp->b;
    info->b_words       = B_WORDS;
    info->x             = (uint8_t *)mp->x;
    info->x_bytes       = X_BYTES;
    info->scratch       = (uint8_t *)mp->y;
    info->scratch_bytes = sizeof(Memory_st) - offsetof(Memory_st, y);
    info->y             = mp->y;
    info->y_words       = O_WORDS;
    info->add_buffers[0] = mp->add_buffers[0];
    info->add_buffers[1] = mp->add_buffers[1];
    info->last_add_out_buffer_idx = last->add_out_buffer_idx;
    info->last_in        = last->in_buffer_idx < 0 ? (uint8_t *)mp->x
                                                   : (uint8_t *)mp->out_buffers[last->in_buffer_idx];
    info->first_in       = PASS_CAT(PASS, layout)(&bundles[0]);
    info->last_in_layout = PASS_CAT(PASS, layout)(last);
    info->logits         = last_bundle_raw;
    info->execute        = PASS_CAT(PASS, run_pass);
}
