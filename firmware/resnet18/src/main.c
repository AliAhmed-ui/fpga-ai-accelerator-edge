#include <stddef.h>
#include <string.h>
#include "xil_printf.h"
#include "model_reference.h"
#include "cifar_set.h"
#include "pass.h"

/* ResNet-18 (21 bundles) on the FYP_2 engine, which holds at most 16 bundle
 * configs (MAX_N_BUNDLES=16). The unchanged runtime runs the network as four
 * passes, bundles 0-5, 6-10, 11-15 and 16-20. Each of the first three passes
 * ends on a 1x1 shortcut bundle (b5, b10, b15). Between passes main.c
 *   - stores the shortcut output in the next pass's residual buffer, and
 *   - re-tiles the main-path activations for the next pass's 3x3 bundle
 *     (b6, b11, b16), which reads them with 4 halo rows the 1x1 bundle
 *     does not have.
 *
 * XSDB loads the exported wbx.bin (weights, biases, packed input) at DDR_BASE.
 * Each pass keeps its own Memory_st higher up in DDR2 (config_pass*.h).
 *
 * Input image: run_on_board.tcl writes its image into wbx.bin and a SampleInfo,
 * which is used once. Without one (Run in the Vitis IDE), main.c picks a random
 * image from the CIFAR-10 test set load_model.tcl put at CIFAR_SET_ADDR. */

#define DDR_BASE           0xC8000000U
#define DDR_PROBE_OFFSET   0x00800000U
#define DDR_PROBE_WORDS    256U
#define SAMPLE_INFO_OFFSET 0x00801000U
#define SAMPLE_INFO_MAGIC  0x43494652U
#define RANDOM_SEED_OFFSET 0x00802000U
#define PASS_AREA_OFFSET   0x01000000U
#define SCORE_SCALE        1000000
#define SCORE_TOLERANCE    100

typedef struct {
    uint32_t magic;
    uint32_t index;
    uint32_t label;
    uint32_t payload_crc;
} SampleInfo;

_Static_assert(WBX_FILE_BYTES == MODEL_W_BYTES + 2 * MODEL_B_WORDS + MODEL_X_BYTES, "Unexpected model file length");
_Static_assert(WBX_FILE_BYTES <= DDR_PROBE_OFFSET, "DDR test would overlap the model file");
_Static_assert(DDR_PROBE_OFFSET + DDR_PROBE_WORDS * sizeof(uint32_t) <= SAMPLE_INFO_OFFSET,
               "DDR test would overlap the sample information");
_Static_assert(SAMPLE_INFO_OFFSET + sizeof(SampleInfo) <= PASS_AREA_OFFSET,
               "Sample information would overlap the pass memories");
_Static_assert(sizeof(SampleInfo) == 16, "Unexpected XSDB sample information layout");
_Static_assert(SAMPLE_INFO_OFFSET + sizeof(SampleInfo) <= RANDOM_SEED_OFFSET &&
               RANDOM_SEED_OFFSET + sizeof(uint32_t) <= PASS_AREA_OFFSET,
               "Random seed would overlap the sample information or pass memories");
_Static_assert(MODEL_WB_BYTES == MODEL_W_BYTES + 2 * MODEL_B_WORDS, "cifar_set.h is from another model");
_Static_assert(CIFAR_SET_ADDR >= 0xCB100000U, "Test set would overlap the runtime buffers");

typedef struct {
    uint32_t magic;
    uint32_t count;
    uint32_t image_bytes;
    uint32_t reserved;
} CifarSetHeader;

static PassInfo passes[N_PASSES];

/* Clears MSR[DCE] directly. Xil_DCacheDisable() in the Vitis 2023.2 SDT BSP
 * never returns on this MicroBlaze: its invalidate loop only advances for a
 * write-back cache, and this data cache is write-through, so nothing needs
 * flushing before it is turned off. */
static void dcache_disable(void)
{
    uint32_t msr;

    __asm__ volatile ("mfs %0, rmsr" : "=r"(msr));
    __asm__ volatile ("mts rmsr, %0\n\tnop" :: "r"(msr & ~0x80U) : "memory");
}

static int test_ddr(void)
{
    volatile uint32_t *probe = (volatile uint32_t *)(DDR_BASE + DDR_PROBE_OFFSET);
    const uint32_t patterns[] = {0xAAAAAAAAU, 0x55555555U};

    for (unsigned int pass = 0; pass < sizeof(patterns) / sizeof(patterns[0]); ++pass) {
        for (unsigned int i = 0; i < DDR_PROBE_WORDS; ++i)
            probe[i] = patterns[pass] ^ i;
        __asm__ volatile ("mbar 1" ::: "memory");
        for (unsigned int i = 0; i < DDR_PROBE_WORDS; ++i) {
            uint32_t actual = probe[i];
            uint32_t expected = patterns[pass] ^ i;
            if (actual != expected) {
                xil_printf("DDR2 mismatch at %08x: read %08x, expected %08x\r\n",
                           (unsigned int)(uintptr_t)&probe[i], actual, expected);
                return 0;
            }
        }
    }
    return 1;
}

static uint32_t crc32(const uint8_t *data, size_t bytes)
{
    uint32_t crc = UINT32_MAX;

    for (size_t i = 0; i < bytes; ++i) {
        crc ^= data[i];
        for (unsigned int bit = 0; bit < 8; ++bit)
            crc = (crc >> 1) ^ ((crc & 1U) ? 0xEDB88320U : 0U);
    }
    return ~crc;
}

static int same_shape(const XLayout *a, const XLayout *b)
{
    return a->n == b->n && a->h == b->h && a->w == b->w && a->c == b->c;
}

/* Checks the pass table against the model file before anything is copied. */
static int describe_passes(void)
{
    pass1_describe(&passes[0]);
    pass2_describe(&passes[1]);
    pass3_describe(&passes[2]);
    pass4_describe(&passes[3]);

    uint32_t w_offset = 0;
    int next_bundle = 0;
    for (int k = 0; k < N_PASSES; ++k) {
        const PassInfo *p = &passes[k];
        if (p->first_bundle != next_bundle || p->w_offset != w_offset || p->b_words != MODEL_B_WORDS) {
            xil_printf("Pass %d does not match the model file\r\n", k + 1);
            return 0;
        }
        if ((uintptr_t)p->mem < DDR_BASE + PASS_AREA_OFFSET ||
            (k > 0 && (uintptr_t)p->mem < (uintptr_t)passes[k - 1].mem + passes[k - 1].mem_bytes)) {
            xil_printf("Pass %d memory overlaps\r\n", k + 1);
            return 0;
        }
        if (k > 0 && (passes[k - 1].last_add_out_buffer_idx < 0 ||
                      !same_shape(&passes[k - 1].last_in_layout, &p->first_in))) {
            xil_printf("Pass %d cannot take over from pass %d\r\n", k + 1, k);
            return 0;
        }
        w_offset += p->w_bytes;
        next_bundle += p->n_bundles;
    }
    if (w_offset != MODEL_W_BYTES || passes[0].x_bytes != MODEL_X_BYTES) {
        xil_printf("Passes do not cover the model file\r\n");
        return 0;
    }
    return 1;
}

static void load_passes(const uint8_t *file, const uint8_t *image)
{
    for (int k = 0; k < N_PASSES; ++k) {
        const PassInfo *p = &passes[k];
        memcpy(p->w, file + p->w_offset, p->w_bytes);
        memcpy(p->b, file + MODEL_W_BYTES, MODEL_B_WORDS * sizeof(int16_t));
        memset(p->x, 0, p->x_bytes);
        memset(p->scratch, 0, p->scratch_bytes);
    }
    memcpy(passes[0].x, image, MODEL_X_BYTES);
}

/* Steps a xorshift32 state kept in DDR2. Loading the ELF and resetting the
 * processor leave it in place, so every run picks a different image. */
static uint32_t next_random(void)
{
    volatile uint32_t *state = (volatile uint32_t *)(DDR_BASE + RANDOM_SEED_OFFSET);
    uint32_t x = *state;

    if (x == 0)
        x = 0x9E3779B9U;
    x ^= x << 13;
    x ^= x >> 17;
    x ^= x << 5;
    *state = x;
    return x;
}

/* Picks a random test image from the set load_model.tcl loaded. */
static const uint8_t *random_sample(SampleInfo *sample)
{
    const CifarSetHeader *set = (const CifarSetHeader *)CIFAR_SET_ADDR;
    if (set->magic != CIFAR_SET_MAGIC || set->count != CIFAR_SET_COUNT || set->image_bytes != MODEL_X_BYTES) {
        xil_printf("CIFAR-10 test set missing. Run load_model.tcl once after programming the FPGA.\r\n");
        return NULL;
    }

    const uint8_t *labels = (const uint8_t *)(set + 1);
    const uint32_t *crcs = (const uint32_t *)(labels + ((CIFAR_SET_COUNT + 3U) & ~3U));
    const uint8_t *images = (const uint8_t *)(crcs + CIFAR_SET_COUNT);
    uint32_t index = next_random() % CIFAR_SET_COUNT;
    const uint8_t *image = images + index * MODEL_X_BYTES;

    if (labels[index] >= 10 || crc32(image, MODEL_X_BYTES) != crcs[index]) {
        xil_printf("CIFAR-10 test image #%u is corrupted. Run load_model.tcl again.\r\n", (unsigned int)index);
        return NULL;
    }
    sample->magic = SAMPLE_INFO_MAGIC;
    sample->index = index;
    sample->label = labels[index];
    return image;
}

/* from's last bundle is a 1x1 shortcut. Its output (NHWC in from->y) goes to
 * the residual buffer the next pass adds it from. Its input is the main-path
 * tensor the first bundle of 'to' reads, but tiled for a 1x1 kernel. */
static void hand_over(const PassInfo *from, const PassInfo *to)
{
    int8_t *add = to->add_buffers[from->last_add_out_buffer_idx];
    for (uint32_t i = 0; i < from->y_words; ++i)
        add[i] = (int8_t)(int32_t)from->y[i];

    memset(to->x, 0, to->x_bytes);
    retile(&from->last_in_layout, from->last_in, &to->first_in, to->x);
    __asm__ volatile ("mbar 1" ::: "memory");
}

/* No timer IP in this design: run_timed.tcl breaks on timing_mark(), timestamps
 * each hit over JTAG and writes the inference time here before resuming. */
volatile uint32_t timing_result_us;

void __attribute__((noinline)) timing_mark(void)
{
    __asm__ volatile ("" ::: "memory");
}

static void print_inference_time(void)
{
    uint32_t us = timing_result_us;
    if (us)
        xil_printf("Inference time: %d.%03d ms\r\n", (int)(us / 1000), (int)(us % 1000));
    else
        xil_printf("Inference time: not measured (launch with run_timed.tcl)\r\n");
}

/* image is the packed input: the one in wbx.bin for a SampleInfo run,
 * otherwise a random test image (is_random). */
static void test_inference(const SampleInfo *sample, const uint8_t *image, int is_random)
{
    const uint8_t *file = (const uint8_t *)DDR_BASE;

    if (sample->magic != SAMPLE_INFO_MAGIC || sample->label >= 10) {
        xil_printf("Sample information missing or invalid. Launch with run_on_board.tcl.\r\n");
        return;
    }

    /* The XSDB scripts check the whole file. A random run checks the weights
     * and biases, and random_sample() has already checked the image. */
    uint32_t crc = crc32(file, is_random ? MODEL_WB_BYTES : WBX_FILE_BYTES);
    uint32_t expected = is_random ? MODEL_WB_CRC32 : sample->payload_crc;
    if (crc != expected) {
        xil_printf("Model CRC mismatch: read %08x, expected %08x%s\r\n", crc, expected,
                   is_random ? ". Run load_model.tcl again." : "");
        return;
    }
    if (!describe_passes())
        return;

    load_passes(file, image);
    xil_printf("Model CRC passed. Running 21 bundles as %d passes of at most 16.\r\n", N_PASSES);

    timing_mark();
    timing_mark(); /* second hit calibrates the breakpoint overhead */
    for (int k = 0; k < N_PASSES; ++k) {
        const PassInfo *p = &passes[k];
        xil_printf("Pass %d: bundles %d-%d\r\n", k + 1, p->first_bundle, p->first_bundle + p->n_bundles - 1);
        p->execute();
        if (k + 1 < N_PASSES)
            hand_over(p, &passes[k + 1]);
    }
    timing_mark();
    print_inference_time();

    const PassInfo *out = &passes[N_PASSES - 1];
    static const char *const classes[10] = {
        "airplane", "automobile", "bird", "cat", "deer",
        "dog", "frog", "horse", "ship", "truck",
    };
    int check_reference = sample->index == 0 && crc32(image, MODEL_X_BYTES) == GOLDEN_X_CRC32;
    int predicted = 0;
    int reference_matches = 1;
    for (int i = 0; i < 10; ++i) {
        float score = out->y[i];
        if (!(score >= 0.0f && score <= 1.0f)) {
            xil_printf("%s: invalid score\r\n", classes[i]);
            reference_matches = 0;
            continue;
        }
        int scaled = (int)(score * SCORE_SCALE + 0.5f);
        if (check_reference) {
            int delta = scaled - reference_scores[i];
            if (delta < -SCORE_TOLERANCE || delta > SCORE_TOLERANCE)
                reference_matches = 0;
            xil_printf("%s: %d/%d, reference %d/%d, logit %d\r\n",
                       classes[i], scaled, SCORE_SCALE, reference_scores[i],
                       SCORE_SCALE, (int)out->logits[i]);
        } else {
            xil_printf("%s: %d/%d, logit %d\r\n",
                       classes[i], scaled, SCORE_SCALE, (int)out->logits[i]);
        }
    }
    for (int i = 1; i < 10; ++i) {
        if (out->logits[i] > out->logits[predicted])
            predicted = i;
    }
    xil_printf("CIFAR-10 test image #%u. Predicted: %s. Dataset label: %s. %s\r\n",
               (unsigned int)sample->index, classes[predicted], classes[sample->label],
               (unsigned int)predicted == sample->label ? "CORRECT" : "WRONG");
    if (check_reference)
        xil_printf("Golden score comparison: %s\r\n", reference_matches ? "PASS" : "FAIL");
}

int main(void)
{
    dcache_disable();
    xil_printf("\r\nCGRA4ML ResNet-18 on the 4-bit CNN engine (MAX_N_BUNDLES=16) with DDR2\r\n");

    if (test_ddr()) {
        xil_printf("DDR2 read/write test passed.\r\n");
        volatile SampleInfo *loaded = (volatile SampleInfo *)(DDR_BASE + SAMPLE_INFO_OFFSET);
        SampleInfo sample = *loaded;
        const uint8_t *image = (const uint8_t *)DDR_BASE + MODEL_W_BYTES + MODEL_B_WORDS * sizeof(int16_t);
        if (sample.magic == SAMPLE_INFO_MAGIC) {
            loaded->magic = 0; /* one run only; the next Run picks a random image */
            test_inference(&sample, image, 0);
        } else {
            image = random_sample(&sample);
            if (image)
                test_inference(&sample, image, 1);
        }
    }

    for (;;)
        ;
}
