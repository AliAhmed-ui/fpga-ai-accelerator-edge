# Memory architecture and data movement

## Data layouts

- **Weights** are exported in the order the weights DMA streams them: per bundle, per input-channel pass, per
  output-channel iteration, 4-bit packed. Each bundle's 64-bit header (`config_fw.h` field `header`) travels on the
  stream's user signal and configures the engine for that bundle.
- **Activations** are 4-bit, packed two per byte, in a *tiled* layout per bundle: blocks of 8 rows plus
  `KH_MAX/2` = 4 halo rows copied from the neighbouring block, split into input-channel passes. The CPU writes this
  layout when it finishes a layer, for the layer that reads it next.
- **Outputs** leave the engine as 20-bit sums (32-bit words) in tiles of `PE_ROWS × PE_COLS`.
- **Biases** are 16-bit and applied by the CPU.

The model image `wbx.bin` is `weights ‖ biases ‖ input` exactly as the runtime's `Memory_st` expects them.

## `Memory_st` (runtime.h)

One contiguous structure per runtime instance; its address is `MEM_BASEADDR`:

| Field | Contents | Access |
|---|---|---|
| `w`, `b`, `x` | weights, biases, first-layer input (= `wbx.bin`) | DMA reads `w` (or a separate weights memory), `x` |
| `y` | final output (NHWC float) | CPU |
| `ocm[2][PE_COLS·PE_ROWS]` | ping-pong output tiles | output DMA writes, CPU reads |
| `nhwc` | full-precision layer output being assembled | CPU |
| `out_buffers[N][O_BYTES_MAX]` | tiled 4-bit inputs for later bundles | CPU writes, pixel DMA reads |
| `add_buffers[N][NHWC_WORDS]` | tensors kept for residual additions | CPU |

## Per system

| | CNN-4BIT (BRAM SoC) | ResNet-18 (DDR2 SoC) | ResNet-50 (DDR2 SoC) |
|---|---|---|---|
| Weights in memory (`W_BYTES`) | 12,876 B | 5,685,672 B | 11,868,840 B |
| Biases (`B_WORDS` × 16 bit) | 98 | 4,842 | 26,978 |
| Model image `wbx.bin` | 13,744 B (compiled in) | 5,697,660 B | 11,925,100 B |
| Largest tiled tensor (`O_BYTES_MAX`) | 2,800 B | 32,768 B | 65,536 B |
| Largest NHWC tensor (`NHWC_WORDS`) | 6,272 | 65,536 | 131,072 |
| Where `Memory_st` lives | shared BRAM `0xC000_0000` | 4 pass slots × 8 MB, DDR2 from `0xC900_0000` | 4 pass slots × 16 MB, DDR2 from `0xCA00_0000` |
| Weights read from | separate 16 KB BRAM `0xC002_0000` | the pass slot in DDR2 | the pass slot in DDR2 |

DDR2 maps (CPU addresses), from `firmware/resnet{18,50}/src/main.c` and the linker scripts:

| Region | ResNet-18 | ResNet-50 |
|---|---|---|
| model image (`wbx.bin`, from the host) | `0xC800_0000` | `0xC800_0000` |
| DDR2 probe / `SampleInfo` | `0xC880_0000` / `0xC880_1000` | `0xC900_0000` / `0xC900_1000` |
| pass memories | `0xC900_0000` + *k* · 8 MB | `0xCA00_0000` + *k* · 16 MB |
| per-pass `.bss` of the runtime copies | `0xCB00_0000` (1 MB) | `0xCE00_0000` (4 MB) |
| optional CIFAR-10 test set (`cifar_set.bin`) | `0xCE40_0000` | `0xCE40_0000` |

At start-up `main.c` copies each pass's slice of the weights from the model image into its pass memory.

## Data movement during one bundle

1. Weights DMA streams the bundle's weights (per pass, per iteration) into the double-buffered weight rotator.
2. Pixel DMA streams the tiled input; the pixel streamer re-uses each row for all kernel rows.
3. The output DMA writes each finished tile into `ocm[bank]`; the CPU reads it, post-processes it into `nhwc` /
   `out_buffers` / `add_buffers`, and releases the bank.
4. At the end of the bundle the CPU sets `BUNDLE_DONE`, which lets the pixel DMA read the next bundle's input, i.e. the
   tensor the CPU has just written.

The framework's predicted PE utilisation per bundle is in `models/*/export/util.txt` (e.g. ≈ 0.99 for most ResNet
3 × 3 layers, ≈ 0.05 for the dense head).
