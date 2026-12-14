# Hardware

Two MicroBlaze SoCs on the Digilent Nexys A7-100T (`xc7a100tcsg324-1`), both around the same CGRA4ML accelerator
RTL. Build either with [`scripts/build.tcl`](scripts/build.tcl) (Vivado 2023.2, see [BUILD.md](../BUILD.md)).

| Folder | Contents |
|---|---|
| [`rtl/cgra4ml/`](rtl/cgra4ml) | Accelerator RTL as deployed: top `axi_cgra4ml.v`, `dma_controller.sv`, `dnn_engine.v`, `proc_engine.sv`, streamers, helpers and the generated `config_hw.svh`. |
| [`rtl/ext/`](rtl/ext) | Third-party AXI DMA, AXI-Lite, crossbar and RAM modules used inside the accelerator. |
| [`block_design/`](block_design) | `bram_soc_bd.tcl`, `ddr2_soc_bd.tcl`: complete IP Integrator designs (Vivado `write_bd_tcl`), including all IP configuration and the address map. |
| [`constraints/`](constraints) | `nexys_a7_100t.xdc`: 100 MHz clock, reset button, USB-UART pins, configuration voltage. DDR2 pins come from the MIG configuration in the block design. |
| [`scripts/`](scripts) | `build.tcl`: project → block design → wrapper → synthesis → implementation → bitstream → XSA. |

## The two systems

| | `bram_soc` (CNN-4BIT) | `ddr2_soc` (ResNet-18, ResNet-50) |
|---|---|---|
| Clock | 100 MHz (`clk_wiz_1`) | MIG `ui_clk` ≈ 81.25 MHz (DDR2 at 325 MHz, 4:1) |
| MicroBlaze | minimal: no cache, barrel shifter, multiplier or divider | barrel shifter, HW multiply/divide, pattern compare, 16 KB D-cache (configured; disabled by firmware) |
| Local memory | 128 KB LMB (code + data) | 128 KB LMB |
| Data memory | 64 KB shared BRAM `0xC000_0000` + 16 KB weights BRAM `0xC002_0000` | 128 MB DDR2: CPU `0xC800_0000`, accelerator DMAs `0x8000_0000` |
| Accelerator DMA paths | pixel → SmartConnect → BRAM port A; weights → private BRAM controller; output → SmartConnect → BRAM port B | pixel and weights → 512-deep AXI read FIFOs → SmartConnect → MIG; output → SmartConnect → MIG |
| Accelerator registers | `0x4000_0000` (AXI4-Lite) | `0x4000_0000` |
| UART | AXI UART Lite `0xC001_0000`, 115200 8N1 | same |

Diagrams: [DDR2 SoC](../docs/diagrams/system_architecture_ddr2.svg) · [BRAM SoC](../docs/diagrams/system_architecture_bram.svg) ·
[accelerator internals](../docs/diagrams/cgra_engine.svg). Details: [system architecture](../docs/architecture/system_architecture.md),
[RTL engine](../docs/architecture/rtl_engine.md).

## Why the systems look like this

- **Separate weights BRAM (BRAM SoC).** The pixel and weights DMAs both read continuously. When both went through one
  AXI BRAM controller, whose read channel is in order, each DMA waited for data queued behind the other and the engine
  deadlocked. A private BRAM for the weights removed the shared channel.
- **Read FIFOs (DDR2 SoC).** The pixel and weight reads share the MIG again, so each enters the SmartConnect on its
  own port behind its own 512-deep AXI read FIFO, to avoid the stall pattern that deadlocked the BRAM design. This was
  not formally analysed; no deadlock was observed in the ResNet board runs.
- **Two address maps (DDR2 SoC).** The CPU sees DDR2 at `0xC800_0000`, the accelerator at `0x8000_0000`;
  `firmware/common/ddr2_multipass/fb_fw_wrap.h` translates every address the runtime hands to the accelerator.
- **Module reference.** `axi_cgra4ml` is added to the block design as an RTL module reference (no packaged IP), so
  the RTL in `rtl/cgra4ml/` is the single source of truth.
