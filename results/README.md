# Results and their evidence

Three kinds of evidence are kept apart:

- **Board**: observed on the physical Nexys A7-100T during the project (November-December 2026). Not re-run while
  preparing this repository.
- **Software**: the 4-bit QKeras model evaluated on the PC.
- **Re-measured**: re-computed from this repository's files and scripts in December 2026 (see
  [verification/README.md](../verification/README.md)).

## Comparison of the three deployments

| Metric | CNN-4BIT | ResNet-18 | ResNet-50 | Evidence |
|---|---|---|---|---|
| Dataset, input | MNIST, 28 × 28 × 1 | CIFAR-10, 32 × 32 × 3 | CIFAR-10, 32 × 32 × 3 | model code |
| Precision (act. / weights / bias / accumulator) | 4 / 4 / 16 / 20 bit | same | same | `config_hw.svh`, `SYS_BITS` |
| Parameters | 14,496 | 11,272,852 | 23,608,245 | re-measured (`count_params` on the checkpoints) |
| Accelerator bundles / passes | 7 / 1 | 21 / 4 | 54 / 4 | `config_fw.h`, `split_config.py` |
| Software test accuracy (10,000 images) | 55.98 % | 74.51 % softmax · 74.49 % logit | 79.83 % softmax · 81.30 % logit | re-measured (`evaluate_*.py`); ResNet-18 also in `qat.log` |
| Board classification | 10/10 demo digits | correct on images run | correct on images run | board (UART captures below, project records) |
| Board output vs. software model | bit-exact, all 7 layers | not bit-exact | not bit-exact | board |
| Board accuracy on the test set | Not measured | Not measured | Not measured | - |
| End-to-end latency on the board | 901.5 ms | 12,918 ms | 49,971 ms | board (JTAG timing, project records) |
| Clock | 100 MHz | 81.25 MHz | 81.25 MHz | block design |
| WNS (routed) | −0.041 ns | +0.322 ns | same bitstream | `vivado/*_timing_summary.rpt` |
| LUT (whole SoC) | 28,595 · 45.1 % | 39,250 · 61.9 % | same bitstream | `vivado/*_utilization.rpt` |
| Flip-flops (whole SoC) | 36,744 · 29.0 % | 50,469 · 39.8 % | same bitstream | same |
| Block RAM tiles (whole SoC) | 80.5 / 135 · 59.6 % | 83.5 / 135 · 61.9 % | same bitstream | same |
| DSP slices (whole SoC) | 0 | 3 (MicroBlaze) | same bitstream | same |
| Accelerator alone (LUT / FF / BRAM / DSP) | 21,535 / 29,155 / 28.5 / 0 ¹ | 21,526 / 29,191 / 28.5 / 0 | same bitstream | re-measured, hierarchical reports of the rebuilds |
| Weights in memory (`W_BYTES`) | 12,876 B | 5,685,672 B | 11,868,840 B | `config_fw.h` |
| Model image (`wbx.bin`) | 13,744 B | 5,697,660 B | 11,925,100 B | export |
| Firmware ELF in 128 KB LMB (text + data) | 126,196 B (deployed IDE build) | 41,816 B | 45,948 B | `mb-size`; ResNet ELFs rebuilt byte-identical |

¹ From the from-source rebuild (whose whole-SoC utilization equals the original); the original report is not hierarchical.

**Latency** was measured without a timer IP: `run_timed.tcl` sets a JTAG breakpoint on `timing_mark()`, which the
firmware calls immediately before and after the inference; the host time-stamps the hits and subtracts the measured
breakpoint round-trip (≈ 107 ms). Weight loading and UART printing are excluded; accuracy ≈ ±1 ms. The MicroBlaze's
post-processing over uncached DDR2 dominates: the project's own estimate of the accelerator's pure arithmetic time is
0.07 ms, 46.9 ms and 98.4 ms respectively (MACs / 192 PEs / clock), i.e. under 1 % of the measured latency.

## Board captures (`board/`)

UART terminal screenshots taken on 7 December 2026:

| File | Shows |
|---|---|
| [`cnn_4bit_uart_mnist_digit4.png`](board/cnn_4bit_uart_mnist_digit4.png) | MNIST digit 4 sent to the accelerator (ASCII art), scores, prediction 4, `CORRECT` |
| [`resnet18_uart_cifar10_img0.png`](board/resnet18_uart_cifar10_img0.png) | DDR2 test and model CRC passed, four passes, ten scores beside the software reference, prediction cat for test image 0, `CORRECT`: scores differ from the reference |
| [`resnet50_uart_cifar10_img4788.png`](board/resnet50_uart_cifar10_img4788.png) | 54 bundles in four passes, prediction frog (0.995) for test image 4788, `CORRECT` |

Other board observations, recorded in the project's notes but without a kept log: MNIST layer-by-layer readback equal
to the golden vectors on all 7 layers and 10/10 demo digits; ResNet-18 3 of 5 test images correct; ResNet-50 test image
0 correct (cat 0.991 vs. 0.992) with the golden score comparison failing, and JTAG readback of intermediate tensors (0
mismatches up to bundle 24, first mismatches at bundle 27).

## Vivado reports (`vivado/`)

Reports of the builds that produced the bitstreams used on the board (machine paths and host name redacted):

| File | Build |
|---|---|
| `bram_soc_utilization.rpt`, `bram_soc_timing_summary.rpt` | BRAM SoC, 11 Nov 2026 (the MNIST bitstream; file names in the original project said `after_mwd_addr_fix`) |
| `ddr2_soc_utilization.rpt`, `ddr2_soc_timing_summary.rpt` | DDR2 SoC, 4 Dec 2026 (the ResNet-18/50 bitstream) |

Reports of the from-source rebuilds made while preparing this repository (December 2026) are in
[`vivado/rebuild/`](vivado/rebuild): utilization (whole SoC and hierarchical) and the timing-summary header. The DDR2
rebuild reproduces the original exactly (WNS +0.322 ns, same utilization); the BRAM rebuild has the same utilization
but WNS −0.152 ns (see [verification](../verification/README.md)).

Training histories and logs are next to each model in `models/*/training/logs/`.
