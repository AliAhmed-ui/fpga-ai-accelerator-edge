# FYP-I: foundation: MicroBlaze and DDR2 bring-up

## What the archive contains

The project archive's `FYP-I/` folder holds only an **empty directory skeleton** (`microblaze/`, `project_1/`,
`Verilog practicie/`, `DEFENCE I/`, `Reports & Templates/`) with no files in any of them. The FYP-I work is therefore
documented here from the earliest artefacts that survive, which were kept under `FYP-II/` with the same folder names
(`project_1/`, MicroBlaze Tcl scripts). Their dates (September - early October 2026) place them before the accelerator
work. *If additional FYP-I material (report, presentation, RTL exercises) exists elsewhere, it can be added here after
review.*

## Surviving foundation artefacts (`bringup/`)

| File | What it shows |
|---|---|
| [`bringup/microblaze_ddr2_base_bd.tcl`](bringup/microblaze_ddr2_base_bd.tcl) | First block design on the Nexys A7-100T (Vivado `write_bd_tcl`, 27 Sep 2026): MicroBlaze with local memory and debug module, Clocking Wizard, **MIG 7-series DDR2** with its reset block, AXI UART Lite, an AXI interconnect, and a custom AXI4-Lite peripheral. |
| [`bringup/custom_math_ip/`](bringup/custom_math_ip) | That peripheral: a Vivado-generated AXI4-Lite slave template extended with hardware add and multiply of two registers (`hw_add_result = slv_reg0 + slv_reg1`, `hw_mul_result = slv_reg0 * slv_reg1`). It exercised the CPU → AXI → custom-RTL path end to end. |
| [`bringup/integrate_cgra_into_bd.tcl`](bringup/integrate_cgra_into_bd.tcl) | First attempt (4 Oct 2026) to drop the CGRA4ML accelerator into this MicroBlaze + DDR2 design, reading the parameters exported by the framework. |

These scripts reference the original project layout (`project_1`, `deepsocflow/rtl`) and are kept for the record,
not as a supported build.

## Outcome and what carried forward

- The MicroBlaze + MIG DDR2 design was the project's reference when the DDR2 SoC for ResNet-18 was built later
  (`hardware/block_design/ddr2_soc_bd.tcl` has the same MicroBlaze / MIG / clocking structure).
- The first accelerator integration was abandoned because of a configuration mismatch (the design had been set up for
  a 4 × 8 PE array, the target was 8 × 24). The project continued with an all-BRAM system (the CNN-4BIT stage,
  [docs/fyp-ii](../fyp-ii/README.md)) and returned to DDR2 once the accelerator was bit-exact on the board.
