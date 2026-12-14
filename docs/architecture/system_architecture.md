# System architecture

The project runs CNN inference on a Digilent Nexys A7-100T. The FPGA (Artix-7 `xc7a100tcsg324-1`) has 63,400 LUTs,
126,800 flip-flops, 135 36-Kb block RAMs (≈ 607 KB), 240 DSP slices and no hard processor; the board adds 128 MB of
DDR2 and a USB-JTAG/UART bridge.

Two SoCs were built around one accelerator. Both are recreated from `hardware/block_design/*.tcl` by
`hardware/scripts/build.tcl`.

![DDR2 SoC](../diagrams/system_architecture_ddr2.svg)

## Components (DDR2 SoC, used by ResNet-18 and ResNet-50)

| Block | Configuration | Role |
|---|---|---|
| `microblaze_0` | MicroBlaze v11.0, 32-bit, barrel shifter, HW multiply and divide, pattern compare, 16 KB write-through D-cache over `0x8000_0000-0x87FF_FFFF` (left disabled by the firmware) | runs the firmware |
| LMB BRAM | 128 KB at `0x0` (instruction and data) | code, stack, heap |
| `axi_cgra4ml_0` | CGRA4ML engine, 8 × 24 PEs, AXI4-Lite slave + 3 AXI4 masters (32-bit) | all multiply-accumulates |
| `smartconnect_1` | 1 SI → 4 MI | CPU peripheral bus: accelerator registers, UART, BRAM, path to DDR2 |
| `fifo_pixel`, `fifo_weights` | AXI data FIFO, 512-deep read, no write FIFO | buffer the two accelerator read streams |
| `smartconnect_ddr` | 5 SI → 1 MI | pixel, weights, output, CPU data and CPU cache ports → MIG |
| `mig_7series_0` | DDR2 (MT47H64M16HR-25E), 16-bit, 325 MHz, 4:1 PHY, 128-bit AXI | 128 MB DDR2 |
| `clk_wiz_1` | 100 MHz in → 200 MHz | MIG system/reference clock |
| `axi_uartlite_0`, `mdm_1` | 115200 8N1; MicroBlaze debug over JTAG | console, program loading |
| BRAM 64 KB | `axi_bram_ctrl_1` at `0xC000_0000` | kept from the BRAM design, unused by the ResNet firmware |

All synchronous logic runs on the MIG user clock, **81.25 MHz** (`ui_clk` = 325 MHz / 4). Timing closes with
WNS +0.322 ns.

### Address maps

| Address (CPU) | Target | Address (accelerator DMAs) |
|---|---|---|
| `0x0000_0000` | LMB, 128 KB | - |
| `0x4000_0000` | accelerator registers (`CONFIG_BASEADDR`) | - |
| `0xC000_0000` | BRAM 64 KB | - |
| `0xC001_0000` | UART Lite | - |
| `0xC800_0000` | DDR2, 128 MB | `0x8000_0000` |

Because the two views of DDR2 differ, the runtime converts every buffer address it gives to the accelerator
(`fb_addr_64to32()` in `firmware/common/ddr2_multipass/fb_fw_wrap.h`).

## BRAM SoC (used by the 4-bit MNIST CNN)

![BRAM SoC](../diagrams/system_architecture_bram.svg)

A minimal MicroBlaze (no cache, multiplier, divider or barrel shifter) at 100 MHz, with all data on chip:

| Address | Target |
|---|---|
| `0x4000_0000` | accelerator registers |
| `0xC000_0000` | shared BRAM, 64 KB (`blk_mem_gen_0`, true dual port): CPU + output DMA on port B, pixel DMA on port A |
| `0xC001_0000` | UART Lite |
| `0xC002_0000` | weights BRAM, 16 KB (`blk_mem_gen_w`): CPU writes on port A, weights DMA reads on port B |

The accelerator sees the same addresses as the CPU, so no translation is needed. The separate weights BRAM exists
because a shared in-order BRAM read channel deadlocked the two read DMAs.

## Resource use

| | BRAM SoC (original build) | DDR2 SoC (original build = rebuild) | Accelerator only (DDR2 SoC) |
|---|---|---|---|
| LUT | 28,595 (45.1 %) | 39,250 (61.9 %) | 21,526 (34.0 %) |
| Flip-flop | 36,744 (29.0 %) | 50,469 (39.8 %) | 29,191 (23.0 %) |
| Block RAM tiles | 80.5 (59.6 %) | 83.5 (61.9 %) | 28.5 (21.1 %) |
| DSP | 0 | 3 (MicroBlaze multiplier) | **0** |
| WNS | −0.041 ns @ 100 MHz | +0.322 ns @ 81.25 MHz | |

The accelerator's 192 multipliers are 4 × 4-bit and are built from LUTs. Reports: [results/vivado](../../results/vivado).

## Division of work

The accelerator computes only multiply-accumulates. The MicroBlaze configures it, waits for each output tile, and
performs partial-sum accumulation across input-channel passes, bias addition, requantization, activation, residual
addition, pooling, strided subsampling, flattening, re-tiling for the next layer and the final softmax. See
[firmware_architecture.md](firmware_architecture.md).
