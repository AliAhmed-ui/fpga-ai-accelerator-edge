# ResNet-18: 4-bit, CIFAR-10, DDR2 SoC

ResNet-18 for CIFAR-10 with 4-bit weights and activations, executed on the DDR2 SoC as **four passes of the unchanged
16-bundle engine**. Its 5.7 MB of weights do not fit the FPGA's ≈ 607 KB of block RAM, which is why the DDR2 system
was built.

## Architecture

21 bundles, input 32 × 32 × 3 (4-bit), 10 classes, **11,272,852 parameters**
([`training/resnet18_model.py`](training/resnet18_model.py)).

- **Stem (b0):** conv 7 × 7, 64, stride 2 + max-pool 3 × 3 / 2 → 8 × 8 × 64. Every later layer stays at 8 × 8, which
  matches the engine's 8-row blocks.
- **4 stages** of two basic blocks (3 × 3 + 3 × 3 + residual add), 64 / 128 / 256 / 512 channels; stages 2-4 start
  with a 1 × 1 projection shortcut (b5, b10, b15). All convolutions stride 1.
- **Head:** average pool 2 × 2 / 2 on the last block (b19) → flatten 8,192 → dense 10 (b20) → softmax.

The topology is CIFAR-adapted (no spatial down-sampling after the stem), chosen so that every layer fits the engine's
64 × 64 image limit and 8-row tiling.

## Training and quantization

[`training/train_resnet18.py`](training/train_resnet18.py), QKeras quantization-aware training. The CIFAR-10 training set
is split 45,000 / 5,000 (500 validation images per class, seed 42); augmentation is a random horizontal flip and a
random ±12.5 % translation; Adam, batch 64; early stopping on validation accuracy (patience 8):

1. **Float warm-up** (`--float-warmup`, 30 epochs): convolutions in floating point with batch-norm, best validation
   accuracy 76.46 % ([`training/logs/float_history.csv`](training/logs/float_history.csv)).
2. **4-bit QAT** initialised from the float weights: one epoch each at 25 %, 50 % and 75 % quantization strength
   (logged ramp), then 30 epochs fully quantized, with 4-bit weights and activations, 16-bit biases, scaled weight
   quantizer (`ScaledWeightQuantizer`); best validation 74.56 %
   ([`training/logs/qat_history.csv`](training/logs/qat_history.csv)).

Batch normalisation is folded into the quantized convolutions (`QConv2DBatchnorm`), so the exported weights already
include it. The CPU applies a power-of-two requantization shift and clip per bundle.

## Export and deployment files

| Path | What |
|---|---|
| [`hardware.json`](hardware.json) | Hardware description used for the export (8 × 24, 81 MHz, `KH_MAX` 9, 16 bundles) |
| [`training/export_model.py`](training/export_model.py) | Exports a checkpoint, using CIFAR-10 test image 0 as the golden input |
| [`export/config_fw.h`](export/config_fw.h) | 21-row bundle table: `W_BYTES` 5,685,672, `B_WORDS` 4,842, `X_BYTES` 2,304, `NHWC_WORDS` 65,536 |
| `export/config_hw.svh` | Identical to `hardware/rtl/cgra4ml/config_hw.svh` |
| [`export/vectors/wbx.bin`](export/vectors) | Model image: weights + biases + golden input, 5,697,660 B |
| `export/vectors/{b}_x_sim.bin`, `{b}_y_nhwc_exp.txt`, `y_exp.txt` | Per-bundle tiled inputs and NHWC outputs, final scores (golden) |
| `export/export.log`, `export/util.txt`, `export/mem_bytes.txt` | Exporter log, predicted PE utilisation and memory per bundle |

Per-tile vectors (`*_w.txt`, `*_y_exp.txt`, ≈ 28 MB) are not included; `export_model.py` regenerates them.

## Firmware integration

`firmware/resnet18/split_config.py` splits the table into passes **0-5 | 6-10 | 11-15 | 16-20**; each pass ends on a
1 × 1 shortcut. Between passes `retile()` (`firmware/resnet18/src/handoff.h`) re-tiles the main-path tensor for the
next 3 × 3 bundle (adding the 4 halo rows the shortcut's layout lacks) and the shortcut output becomes the next pass's
residual. This fixes a first-consumer tiling bug: the runtime tiles a tensor only for its first consumer. See
[firmware/README.md](../../firmware/README.md#multi-pass-execution-resnets).

## Verified results

| Check | Result | Evidence |
|---|---|---|
| 4-bit software accuracy, official test set | **74.51 %** (softmax score), **74.49 %** (argmax of raw logits, as the FPGA reads them) | `evaluate_model.py`, re-run December 2026, identical to the training log |
| Validation split (5,000) | 74.56 % / 74.80 % | same run |
| Pass split reproducible | `split_config.py` on the committed export regenerates the deployed `config_pass1..4.h`, `model_reference.h` and `wbx.bin` byte-for-byte | December 2026 |
| Pass hand-over (PC) | b5→b6, b10→b11, b15→b16: 0 mismatching bytes vs golden | `verification/handoff/check_handoff.py` |
| Board, golden image #0 (cat) | **predicted cat (correct)**; scores differ from software: cat 0.655 vs 0.758, dog 0.241 vs 0.169 | [UART capture](../../results/board/resnet18_uart_cifar10_img0.png) |
| Board, other images | 3 of 5 test images correct (user observation, no log kept) | project records |
| Board latency (golden #0) | 12,918 ms | JTAG-breakpoint timing (project records) |
| Board accuracy on the full test set | **Not measured** | |

The board output is **not bit-exact** with the software model; the cause has not been isolated.

## Reproduce

```sh
cd models/resnet18/training
python evaluate_model.py /path/to/resnet18_cifar10_4bit_qat.h5    # release asset
python export_model.py   /path/to/resnet18_cifar10_4bit_qat.h5 /tmp/r18_export
cd ../../../firmware/resnet18 && python3 split_config.py ../../models/resnet18/export && python3 build.py
```
