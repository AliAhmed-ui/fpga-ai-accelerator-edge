# CNN-4BIT: 4-bit residual CNN for MNIST

The first network brought up on the accelerator. Small enough to live entirely in on-chip BRAM, it was used to prove the
complete flow (model → export → RTL → SoC → firmware → board) down to **bit-exact agreement on every layer**.
It was trained for a single epoch as a pipeline test; its accuracy is not the point.

## Architecture

7 bundles (a *bundle* is one accelerator configuration: convolution or dense layer plus the post-processing the CPU
applies to its output). Input 28 × 28 × 1, 4-bit.

| Bundle | Layer | Post-processing (MicroBlaze) |
|---|---|---|
| b1 | conv 7 × 7, 8 filters, stride (2, 1) | ReLU, average pool 3 × 4 / stride (2, 3) |
| b2 | conv 1 × 1, 8 | + residual (b1 output), leaky ReLU (slope 0.125) |
| b3 | conv 7 × 7, 8 | + residual (b2 output), ReLU |
| b4 | conv 5 × 5, 8 | + residual (b1 output), ReLU |
| b5 | conv 3 × 3, 24 | ReLU |
| b6 | conv 1 × 1, 10 | ReLU, flatten |
| b7 | dense → 10 (no bias) | softmax |

Parameters: **14,496** (14,358 trainable). Definition: [`mnist_model.py`](mnist_model.py) (CGRA4ML example model).

## Quantization

`SYS_BITS(x=4, k=4, b=16)`: 4-bit activations and weights, 16-bit biases, all with 0 integer bits (fixed-point
fractions); the accelerator accumulates in 20 bits. Training uses CGRA4ML's QKeras layers (`XConvBN` folds batch
normalisation into the quantized convolution), so training is quantization-aware from the start.

## Files

| File | Purpose |
|---|---|
| [`train_export_mnist.py`](train_export_mnist.py) | Train (1 epoch, Adam 1e-4, batch 64), save `mnist.h5`, export with the deployed hardware parameters |
| [`mnist_model.py`](mnist_model.py) | Model class (needed to load the checkpoint) |
| [`evaluate_mnist.py`](evaluate_mnist.py) | Test-set accuracy of the checkpoint |
| [`checkpoint/mnist.h5`](checkpoint) | Deployed checkpoint (284 KB) |
| [`export/config_fw.h`](export/config_fw.h) | Exported 7-bundle configuration table (same file as `firmware/cnn_4bit/src/config_fw.h`) |
| `export/config_hw.svh`, `config_hw.tcl` | Hardware parameters of the export (`config_hw.svh` = the deployed RTL configuration) |
| [`export/vectors/`](export/vectors) | Golden vectors of the deployed export (`KH_MAX` 9) and the Verilator outputs from the original project (`*_sim.*`) |

## Export, headers and firmware integration

The export (`export_inference`) writes `config_fw.h` (one `Bundle_t` row per bundle: shapes, tiling, byte counts,
quantization shifts, buffer indices, 64-bit stream header) and `wbx.bin` (weights, biases and one input image in the
accelerator's packed 4-bit layout). For the BRAM SoC the model is compiled into the firmware:

- `firmware/cnn_4bit/src/mnist_data.h`: `wbx.bin` as a C array (13,744 B: 12,876 B weights + 98 × 16-bit biases +
  672 B input);
- `firmware/cnn_4bit/src/mnist_samples.h`: ten MNIST test images (one per digit, the first the model classifies
  correctly) in the same tiled 4-bit layout.

`main.c` copies the model into the shared BRAM, copies the weights into the separate weights BRAM, lets the user pick a
digit over the UART (or the debugger via an autorun mailbox), runs the 7 bundles and prints the scores.

## Accelerator configuration

BRAM SoC at 100 MHz, engine 8 × 24 PEs, `KH_MAX` 9. `KH_MAX` must be **larger** than the largest kernel (7): with
`KH_MAX` = 7 the engine computes wrong values even in simulation. Every 7 × 7 / 5 × 5 / 3 × 3 / 1 × 1 layer runs in one
iteration/pass schedule chosen by the exporter.

## Verified results

| Check | Result | Evidence |
|---|---|---|
| Software accuracy, 4-bit, 10,000 test images | **55.98 %** | `evaluate_mnist.py`, re-run December 2026 |
| Fresh export of `mnist.h5` vs. deployed files | weights + biases byte-identical to `mnist_data.h`; bundle table identical except the input-dependent `softmax_max_i` | re-run December 2026 |
| Verilator RTL simulation, deployed RTL | all 7 bundles match the golden model (raw, summed, NHWC, tiled; softmax within 1.5e-6) | re-run December 2026 ([verification](../../verification/README.md)) |
| Board, 10 demo digits | 10/10 correct, layer outputs equal to the golden vectors on all 7 layers | project records, November 2026; UART capture in [results/board](../../results/board/cnn_4bit_uart_mnist_digit4.png) |
| Board latency (digit 9) | 901.5 ms | JTAG-breakpoint timing, December 2026 (project records) |
| Firmware size | see [verification](../../verification/README.md) | 128 KB LMB |

## Reproduce

```sh
cd models/cnn_4bit
python evaluate_mnist.py                 # 55.98 %
python train_export_mnist.py             # retrains (new weights) and exports into the current folder
```

A retrained model needs its `wbx.bin` converted into `mnist_data.h` (a byte array of the same name and size macro)
before the firmware is rebuilt; the original conversion script was not preserved.
