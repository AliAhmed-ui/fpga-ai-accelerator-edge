#include "xil_printf.h"
#include "deepsocflow_microblaze.h"
#include "mnist_data.h"
#include "mnist_samples.h"
#include "xuartlite_l.h"

#include <stdint.h>
#include <stdlib.h>
#include <string.h>

#define AUTORUN_ADDR   (WEIGHTS_BASEADDR + 0x3FFCU)
#define AUTORUN_MAGIC  0xA070A000U

/* Hardware layout: ((l*28 + w)*X_TILE_ROWS + r) nibbles, low nibble first.
 * Image row = l*8 + r, pixel values 0-7. */
#define X_TILE_ROWS  (PE_ROWS + KH_MAX / 2)
static void print_image(const uint8_t *x)
{
    const char *shade = " .:-=+*#";

    xil_printf("\r\nINPUT IMAGE SENT TO CGRA:\r\n");

    for (int h = 0; h < 28; h++)
    {
        int l = h / 8, r = h % 8;

        for (int w = 0; w < 28; w++)
        {
            int idx = (l * 28 + w) * X_TILE_ROWS + r;
            uint8_t b = x[idx / 2];
            int px = (idx & 1) ? (b >> 4) : (b & 15);

            xil_printf("%c%c", shade[px & 7], shade[px & 7]);
        }

        xil_printf("\r\n");
    }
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

int main(void)
{
    Memory_st *p_mem = (Memory_st *)MEM_BASEADDR;

    xil_printf("\r\n================================================\r\n");
    xil_printf("          CGRA4ML MNIST INFERENCE DEMO          \r\n");
    xil_printf("================================================\r\n");
    xil_printf("Nexys A7-100T | MicroBlaze | CGRA4ML 8x24 | 100 MHz | 4-bit\r\n");
    xil_printf("Shared BRAM : 0x%08X   CGRA ctrl : 0x%08X\r\n", MEM_BASEADDR, CONFIG_BASEADDR);
    xil_printf("Model data  : %u bytes  Samples : %d\r\n", (unsigned int)WBX_SIZE, N_SAMPLES);

    /* Load weights + biases (the wbx blob also carries an old input image) */
    memset(p_mem, 0, sizeof(Memory_st));
    memcpy(p_mem->w, wbx_data, WBX_SIZE);
    /* The weights DMA reads from its own BRAM, biases stay in shared BRAM */
    memcpy((void *)WEIGHTS_BASEADDR, p_mem->w, W_BYTES);
    xil_printf("[OK] Model loaded: weights @ 0x%08X, rest in shared BRAM.\r\n", WEIGHTS_BASEADDR);

    /* JTAG test hook: a debugger writes AUTORUN_MAGIC | sample into the last
     * word of the weights BRAM to start without a key. Sample >= N_SAMPLES
     * keeps the image baked into wbx_data (the export's test vector). */
    volatile uint32_t *p_autorun = (volatile uint32_t *)AUTORUN_ADDR;
    int k;

    if ((*p_autorun & 0xFFFFFF00U) == AUTORUN_MAGIC)
    {
        k = (int)(*p_autorun & 0xFFU);
        *p_autorun = 0;
    }
    else
    {
        /* Drop keys typed before this prompt, they would make the seed constant */
        while (!XUartLite_IsReceiveEmpty(STDIN_BASEADDRESS))
        {
            (void)XUartLite_RecvByte(STDIN_BASEADDRESS);
        }

        xil_printf("\r\nPress 0-9 to run that sample, any other key for a random one...\r\n");

        volatile uint32_t random_counter = 0;

        while (XUartLite_IsReceiveEmpty(STDIN_BASEADDRESS))
        {
            random_counter++;
        }

        uint8_t received_key = XUartLite_RecvByte(STDIN_BASEADDRESS);

        srand(random_counter ^ ((uint32_t)received_key << 24));

        k = (received_key >= '0' && received_key < '0' + N_SAMPLES)
                ? received_key - '0'
                : rand() % N_SAMPLES;
    }

    int true_label = -1;

    if (k < (int)N_SAMPLES)
    {
        /* Must be AFTER the wbx memcpy, it overwrites the baked-in image */
        memcpy(p_mem->x, x_samples[k], X_BYTES);
        true_label = x_labels[k];
    }

    xil_printf("\r\nSELECTED INPUT : sample %d of %d\r\n", k, N_SAMPLES);
    xil_printf("TRUE LABEL     : %d\r\n", true_label);

    print_image((const uint8_t *)p_mem->x);

    xil_printf("\r\n[*] Starting CGRA inference...\r\n");

    timing_mark();
    timing_mark(); /* second hit calibrates the breakpoint overhead */
    run(p_mem);
    timing_mark();

    xil_printf("[OK] Inference completed.\r\n");
    print_inference_time();

    xil_printf("\r\n================================================\r\n");
    xil_printf("              MNIST OUTPUT RESULT              \r\n");
    xil_printf("================================================\r\n");

    /* The 4-bit output clips, so several classes can tie in the softmax.
     * Pick the class from the accumulator values before that clip. */
    int predicted_digit = 0;
    int max_score = 0;

    for (int i = 0; i < O_WORDS; i++)
    {
        int score_1000 = (int)(1000 * p_mem->y[i]);

        xil_printf("Class %d : %d/1000   raw %d\r\n", i, score_1000, (int)last_bundle_raw[i]);

        if (last_bundle_raw[i] > last_bundle_raw[predicted_digit])
        {
            predicted_digit = i;
        }
    }
    max_score = (int)(1000 * p_mem->y[predicted_digit]);

    xil_printf("------------------------------------------------\r\n");
    xil_printf("Predicted Digit : %d (score %d/1000)\r\n", predicted_digit, max_score);
    xil_printf("True label: %d  ->  %s\r\n", true_label,
               (predicted_digit == true_label) ? "CORRECT" : "WRONG");
    xil_printf("================================================\r\n");

    while (1)
    {
        /* Idle */
    }

    return 0;
}
