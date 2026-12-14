# Quantization and model deployment

![Pipeline](../diagrams/model_pipeline.svg)

## Number formats

| Quantity | Format | Where |
|---|---|---|
| Activations | 4-bit signed fixed point, 0 integer bits (`SYS_BITS.x = 4`) | between layers, in memory and on the PE inputs |
| Weights | 4-bit signed (`SYS_BITS.k = 4`), batch-norm folded in | weight RAMs |
| Products | 8-bit | PE multiplier |
| Accumulators | 20-bit signed | PE |
| Biases | 16-bit (`SYS_BITS.b = 16`) | added by the CPU |
| Partial sums across passes, residual sums | 32-bit integer | CPU |
| Softmax | float on the CPU | last bundle |

Requantization to the next layer's 4 bits is a power-of-two shift with saturation, computed by the exporter per bundle
(`ca_shift`, `aa_shift`, `pa_shift`, `b_val_shift`, … in `config_fw.h`). The 4-bit softmax output saturates and ties,
so the firmware takes the prediction from the raw last-layer accumulators (`last_bundle_raw`); the evaluation scripts
report both ("softmax score" and "FPGA logit argmax") accuracy.

## Quantization-aware training

All models are built from CGRA4ML's QKeras-based layers (`XBundle`, `XConvBN`, `XDense`, `XActivation`, `XPool`):

- **CNN-4BIT:** trained quantized from the start (CGRA4ML example recipe, 1 epoch).
- **ResNet-18 / ResNet-50:** our recipe: a floating-point warm-up with batch-norm statistics, then QAT initialised
  from the float weights with a three-step quantization ramp (25 %, 50 %, 75 %, one epoch each) before fully quantized
  training, with a scaled weight quantizer (`ScaledWeightQuantizer`). Data: CIFAR-10 with horizontal
  flips and ±12.5 % translations; 5,000 training images held out for validation; the official test set only for the
  final measurement.

## Export

`export_model.py` / `export_inference()` (CGRA4ML) runs the quantized model on one golden input (CIFAR-10 test
image 0; for MNIST a random tensor) and writes:

| Output | Used by |
|---|---|
| `config_fw.h`: one `Bundle_t` row per bundle: shapes, tiling (`l`, `cm`, `cm_p0`, `x_pad`, …), byte counts, buffer indices, shifts, 64-bit stream header | firmware (`runtime.h`) |
| `config_hw.svh`, `config_hw.tcl`, `hardware.json` | must match the deployed RTL |
| `vectors/wbx.bin` | model image loaded into memory |
| `vectors/*` | golden per-bundle and per-tile tensors (verification) |

The export is valid only for the hardware described in `hardware.json`; all three models use the deployed
configuration, and their `config_hw.svh` files are byte-identical to `hardware/rtl/cgra4ml/config_hw.svh`.

## Deployment

| Step | CNN-4BIT | ResNets |
|---|---|---|
| Fit the 16-bundle engine | 7 bundles, no split | `split_config.py` → `config_pass1..4.h` |
| Model reaches the board | compiled into the ELF (`mnist_data.h`) | `wbx.bin` downloaded to DDR2 over JTAG, CRC-checked |
| Input image | one of 10 compiled-in digits | packed by `prepare_input.py` into the model image (or picked from the preloaded test set) |
| Golden check | layer readback vs. `vectors/*_exp.txt` | final scores vs. `model_reference.h` |

Changing the weights of a deployed network (retraining) needs only re-export, re-split and recompilation. A new
network within the engine limits (kernels ≤ 7 × 7, ≤ 64 × 64, 4-bit) needs the same; ResNet-50 was deployed on the
ResNet-18 bitstream this way.
