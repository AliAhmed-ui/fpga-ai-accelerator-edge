# ResNet-50: 4-bit, CIFAR-10, same bitstream as ResNet-18

A bottleneck ResNet-50 (3-4-6-3) for CIFAR-10 with 4-bit weights and activations, run on the **unchanged ResNet-18
bitstream**: 54 bundles as four passes of the 16-bundle engine. It demonstrates that a new, larger network needs only
retraining, re-export and recompilation, with no Vivado run.

## Architecture

54 bundles, input 32 × 32 × 3 (4-bit), 10 classes, **23,608,245 parameters**
([`training/resnet50_model.py`](training/resnet50_model.py)).

- **Stem (b0):** conv 7 × 7, 64, stride 2 + max-pool 3 × 3 / 2 → 8 × 8 × 64 (same recipe as ResNet-18).
- **Bottleneck blocks** (1 × 1 → 3 × 3 → 1 × 1 + residual), 3 / 4 / 6 / 3 blocks with 64/256, 128/512, 256/1024,
  512/2048 channels; the first block of each stage has a 1 × 1 projection. All at 8 × 8, stride 1.
- **Head:** global 8 × 8 average pool on b52 → flatten 2,048 → dense 10 (b53) → softmax.

Every tensor read by two bundles is read by 1 × 1 bundles only, so the runtime's first-consumer tiling is always
correct (the problem that needed `retile()` in ResNet-18 cannot occur).

## Training and quantization

Same recipe as ResNet-18 ([`training/train_resnet50.py`](training/train_resnet50.py)):

1. **Float warm-up** in two runs: 10 epochs (`float_part1`, best validation 72.88 %), then 20 more epochs (`float`,
   best validation 85.08 %).
2. **4-bit QAT** from the float weights: the same 25 / 50 / 75 % quantization ramp, then fully quantized training
   planned for 30 epochs and stopped after 14 (epochs 0-13); best validation **81.04 %** at epoch 13. That checkpoint
   is the deployed model.

Logs and per-epoch histories: [`training/logs/`](training/logs).

## Export and deployment files

| Path | What |
|---|---|
| [`hardware.json`](hardware.json) | Same file as ResNet-18's (the deployed bitstream) |
| [`training/export_model.py`](training/export_model.py), [`evaluate_model.py`](training/evaluate_model.py) | Export (golden input = CIFAR-10 test image 0), evaluation |
| [`export/config_fw.h`](export/config_fw.h) | 54-row bundle table: `W_BYTES` 11,868,840, `B_WORDS` 26,978, `NHWC_WORDS` 131,072, `O_BYTES_MAX` 65,536 |
| `export/config_hw.svh` | Identical to `hardware/rtl/cgra4ml/config_hw.svh` |
| [`export/vectors/wbx.bin`](export/vectors) | Model image, 11,925,100 B |
| `export/vectors/{b}_x_sim.bin`, `{b}_y_nhwc_exp.txt`, `y_exp.txt` | Per-bundle golden tensors and final scores |

Per-tile vectors (≈ 66 MB) are not included; `export_model.py` regenerates them.

## Firmware integration

Passes **0-14 | 15-30 | 31-46 | 47-53** (15 + 16 + 16 + 7 bundles); each pass ends on a bottleneck block output.
That tensor is both the next pass's input (read by a 1 × 1 bundle, so no halo rows are needed) and the residual of the
next block. The runtime leaves the last bundle's output in NHWC form in `y`; `tile_nhwc()`
(`firmware/resnet50/src/handoff.h`) tiles it for the next pass and it is copied into the residual buffer. Pass memories
are 16 MB DDR2 slots from `0xCA00_0000`. The ELF uses ≈ 55 KB of the 128 KB LMB (project records; re-measured in
[verification](../../verification/README.md)).

## Verified results

| Check | Result | Evidence |
|---|---|---|
| 4-bit software accuracy, official test set | **79.83 %** (softmax score), **81.30 %** (argmax of raw logits) | `evaluate_model.py`, re-run December 2026 |
| Validation split (5,000) | 81.04 % / 82.36 % | same run |
| Pass split reproducible | regenerated `config_pass1..4.h`, `model_reference.h`, `wbx.bin` byte-identical to the deployed ones | December 2026 |
| Pass hand-over (PC) | b14→b15, b30→b31, b46→b47: 0 mismatching bytes vs golden | `verification/handoff/check_handoff.py` |
| Board, test image #4788 (frog) | **predicted frog (correct)**, frog score 0.995 | [UART capture](../../results/board/resnet50_uart_cifar10_img4788.png) |
| Board, golden image #0 (cat) | predicted cat (correct); cat score 0.991 vs 0.992 in software → golden comparison **FAIL** | project records, 7 Dec 2026 |
| Board vs. golden tensors (JTAG readback) | b14 and b24 outputs: 0 mismatches; b27: 214 of 65,536 values off by ±1; b30: 533; b46: 13,335; final logits up to ≈ 7 % off | project records |
| Board latency (image #4788) | 49,971 ms | JTAG-breakpoint timing (project records) |
| Board accuracy on the full test set | **Not measured** | |

**Known issue:** the board is not bit-exact from the third stage onwards. The suspected cause is bundle 26, the first
3 × 3 layer with 256 input channels, whose input-channel split gives a first pass of a single channel (`cm_p0 = 1`);
working 3 × 3 layers have `cm_p0 ≥ 43`. A Verilator run of that bundle or a re-export with an even channel split would
confirm it; neither has been done.

## Reproduce

```sh
cd models/resnet50/training
python evaluate_model.py /path/to/resnet50_cifar10_4bit_qat.h5    # release asset (95 MB)
python export_model.py   /path/to/resnet50_cifar10_4bit_qat.h5 /tmp/r50_export
cd ../../../firmware/resnet50 && python3 split_config.py ../../models/resnet50/export && python3 build.py
```
