# Verification

What was checked, how, and with what result. Levels are kept separate: **static** (files and consistency),
**reproduced on the PC** (scripts re-run, outputs compared), **compiled / implemented** (toolchain run), **simulated**
(RTL), **hardware** (physical FPGA). Hardware results come from the project period; the board was **not** re-run while
preparing this repository.

## Summary

| # | Check | Level | Result |
|---|---|---|---|
| 1 | Deployed RTL configuration identical across models: `config_hw.svh` of all three exports = `hardware/rtl/cgra4ml/config_hw.svh` | static | **identical** |
| 2 | Shared firmware files identical in the original projects (`runtime.h` in all three; `fb_fw_wrap.h`, `deepsocflow_microblaze.h`, pass glue in both ResNets) | static | **identical** (SHA-256) |
| 3 | Links in all Markdown files (relative paths and `#anchors`), Python syntax of every script, no user-specific absolute paths (only overridable tool defaults such as `/tools/Xilinx/...`), no files > 25 MB, no symlinks, no nested Git repositories | static | **pass** |
| 4 | `split_config.py` on the committed exports regenerates `config_pass1..4.h`, `model_reference.h`, `wbx.bin`, `y_exp.txt` | reproduced | **byte-identical** to the deployed files (both ResNets) |
| 5 | Pass hand-over code (`handoff.h`) vs golden tensors at all 6 pass boundaries: [`handoff/check_handoff.py`](handoff/check_handoff.py) | reproduced | **0 mismatching bytes** at every boundary |
| 6 | 4-bit software accuracy on the official test sets with the repository's scripts and the vendored framework | reproduced | CNN-4BIT **55.98 %**; ResNet-18 **74.51 % / 74.49 %**; ResNet-50 **79.83 % / 81.30 %**: equal to the project's recorded figures |
| 7 | Fresh CGRA4ML export of `mnist.h5` vs the deployed firmware data | reproduced | weights and biases **byte-identical** to `mnist_data.h`; bundle table identical except `softmax_max_i` (derived from the export's random input) |
| 8 | Verilator simulation of the deployed RTL running the MNIST model: [`rtl_sim/run_mnist_sim.py`](rtl_sim/run_mnist_sim.py) | simulated | **all 7 bundles match** the golden model (raw sums, summed outputs, NHWC outputs, final output; softmax error 1.5 × 10⁻⁶) |
| 9 | DDR2 SoC rebuilt from this repository (`hardware/scripts/build.tcl ddr2_soc`, Vivado 2023.2) | implemented | **bitstream + XSA generated; WNS +0.322 ns, WHS +0.016 ns; 39,250 LUT / 50,469 FF / 83.5 BRAM / 3 DSP, identical to the original build** |
| 10 | BRAM SoC rebuilt from this repository (`build.tcl bram_soc`) | implemented | bitstream + XSA generated; **utilization identical** to the original (28,595 LUT / 36,744 FF / 80.5 BRAM / 0 DSP); **timing not met: WNS −0.152 ns, TNS −0.387 ns on 4 endpoints** (original build: −0.041 ns, 1 endpoint), on the same `dma_controller.sv` path (state register → configuration-RAM read address, 16 logic levels). The original came from an incrementally re-synthesised project. The rebuilt bitstream has **not** been run on the board; the board-tested one is a release asset. |
| 11 | ResNet-18 / ResNet-50 firmware built with `build.py` against the rebuilt XSA | compiled | **code, read-only data and data sections byte-identical** to the original ELFs (`.text` 35,956 / 35,732 B) |
| 12 | CNN-4BIT firmware built with the new scripted `build.py` (classic HSI BSP), against both the deployed and the rebuilt XSA | compiled | links and fits the LMB: 126,632 B of 131,072 B; identical code for both XSAs. **Not byte-identical** to the deployed ELF (built by the Vitis IDE with the SDT BSP, 129,432 B) and **not tested on the board** |
| 13 | Board runs: MNIST bit-exact on all layers, ResNet-18/50 correct classifications, latencies | hardware | from project records and UART captures; see [results/README.md](../results/README.md) |

## How to re-run

```sh
# 4, 5: no FPGA tools needed
cd firmware/resnet18 && python3 split_config.py ../../models/resnet18/export && cd ../..
python3 verification/handoff/check_handoff.py

# 6: accuracy (checkpoints from the release assets; MNIST checkpoint is in the repo)
python models/cnn_4bit/evaluate_mnist.py
python models/resnet18/training/evaluate_model.py resnet18_cifar10_4bit_qat.h5
python models/resnet50/training/evaluate_model.py resnet50_cifar10_4bit_qat.h5

# 8: RTL simulation (needs Verilator and an upstream CGRA4ML checkout for its test bench)
python verification/rtl_sim/run_mnist_sim.py --cgra4ml /path/to/cgra4ml

# 9-12: see BUILD.md
```

### RTL simulation (Verilator)

`run_mnist_sim.py` assembles, in a temporary directory, the vendored CGRA4ML Python package, **this repository's RTL**
(`hardware/rtl/cgra4ml` + `ext`) and the framework's test bench (`deepsocflow/test/sv` from an upstream checkout,
used read-only), then runs CGRA4ML's `export_inference` + `verify_inference` for the MNIST checkpoint with the
deployed hardware parameters. Verilator 5.032 compiles the full accelerator with the framework's AXI test bench
and C driver; the simulation takes about 15 s. `verify_inference` raises on the first mismatch.

## Not verified / open

- **Board results were not re-run** (programming the FPGA was out of scope for the repository preparation).
- **ResNet-18 and ResNet-50 in RTL simulation**: not run (the framework flow supports it; runtime would be long).
  This is the recommended next step for the ResNet-50 deviation from bundle 27 onwards.
- **Board accuracy on a full test set**: never measured.
- **CNN-4BIT scripted firmware on the board**: the new `build.py` output has not been run on hardware; the deployed
  ELF came from the Vitis IDE flow.
- **Training reproducibility**: training was not re-run (GPU-dependent and non-deterministic); the recorded logs and
  the deployed checkpoints are provided instead.
