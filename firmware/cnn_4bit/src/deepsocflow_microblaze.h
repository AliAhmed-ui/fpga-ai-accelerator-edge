#ifndef DEEPSOCFLOW_MICROBLAZE_H
#define DEEPSOCFLOW_MICROBLAZE_H

#include "xparameters.h"
#include "xil_printf.h"
#include "xil_io.h"

#include <stdint.h>
#include <stdio.h>

/*
 * ============================================================
 * MicroBlaze + Nexys A7 + CGRA4ML
 * ============================================================
 *
 * Shared BRAM:
 *   Base address = 0xC0000000
 *   Size         = 64 KB
 *
 * Weights BRAM (read by the weights DMA through its own port):
 *   Base address = 0xC0020000
 *   Size         = 16 KB
 *
 * CGRA AXI-Lite configuration:
 *   Base address = 0x40000000 (CONFIG_BASEADDR in config_fw.h)
 */

#define MEM_BASEADDR      0xC0000000U
#define WEIGHTS_BASEADDR  0xC0020000U



/*
 * ============================================================
 * Cache handling
 * ============================================================
 *
 * The original Zynq version uses DDR cache maintenance.
 *
 * Our MicroBlaze design uses shared BRAM, so we do not need
 * Zynq cache functions here.
 */
static inline void flush_cache(void *addr, uint32_t bytes)
{
    (void)addr;
    (void)bytes;
}


/*
 * ============================================================
 * CGRA4ML runtime
 * ============================================================
 *
 * runtime.h contains:
 *   Memory_st
 *   model_setup()
 *   run()
 *   print_output()
 *   CGRA control registers
 */
#include "runtime.h"


/*
 * ============================================================
 * Hardware setup
 * ============================================================
 *
 * Clock, reset, MicroBlaze and AXI peripherals are already
 * configured by the Vivado hardware design.
 */
static inline void hardware_setup()
{
    init_platform();
}


/*
 * ============================================================
 * Hardware cleanup
 * ============================================================
 */
static inline void hardware_cleanup()
{
    cleanup_platform();
}


#endif
