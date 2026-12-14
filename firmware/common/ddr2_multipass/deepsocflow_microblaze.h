#ifndef DEEPSOCFLOW_MICROBLAZE_H
#define DEEPSOCFLOW_MICROBLAZE_H

#include <stdint.h>
#include "xil_cache.h"

/* Each pass of the network keeps its own Memory_st in DDR2, PASS_DDR_OFFSET
 * bytes above the base. PASS_DDR_OFFSET comes from config_pass*.h, which
 * runtime.h includes before either macro is used. */

#define MEM_BASEADDR  (0xC8000000U + PASS_DDR_OFFSET)
#define CGRA_DDR_BASE (0x80000000U + PASS_DDR_OFFSET)

/* Bring-up runs with the MicroBlaze data cache disabled. Drain pending stores
 * before releasing a buffer to the accelerator. */
static inline void flush_cache(void *addr, uint32_t bytes)
{
    (void)addr;
    (void)bytes;
    __asm__ volatile ("mbar 1" ::: "memory");
}

#include "runtime.h"

#endif
