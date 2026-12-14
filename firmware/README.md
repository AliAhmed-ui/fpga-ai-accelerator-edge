# Firmware (MicroBlaze, C)

Bare-metal (standalone BSP) applications for the MicroBlaze, built with the Vitis 2023.2 `mb-gcc` toolchain. The
same CGRA4ML runtime drives the accelerator for all three models.

```
common/
  runtime.h                 CGRA4ML runtime (model_setup, run, post-processing) + our MicroBlaze additions (all models)
  ddr2_multipass/           shared by ResNet-18 and ResNet-50
    deepsocflow_microblaze.h  DDR2 memory bases per pass, cache handling, includes runtime.h
    fb_fw_wrap.h              register access + CPU→DMA address translation (0xC800_0000 → 0x8000_0000)
    config_fw.h               selects config_pass<PASS>.h
    pass1.c … pass4.c         compile runtime.h once per pass (#define PASS n)
cnn_4bit/  src/{main.c, config_fw.h, mnist_data.h, mnist_samples.h, deepsocflow_microblaze.h, fb_fw_wrap.h, lscript.ld}
resnet18/  src/{main.c, handoff.h, pass.h, pass_impl.h, config_pass1..4.h, model_reference.h, cifar_set.h, lscript.ld}
resnet50/  (same structure as resnet18)
```

Each model folder also holds its host-side scripts: `build.py` (+ `generate_bsp.tcl`), `run_on_board.tcl`,
`run_timed.tcl`; the ResNets add `split_config.py`, `prepare_input.py`, `make_cifar_set.py`, `load_model.tcl`,
`create_ide_workspace.py`. Build and run commands: [BUILD.md](../BUILD.md#2-firmware).

## How an inference runs

1. **Load.** xsdb programs the FPGA, downloads the ELF into the 128 KB LMB and (ResNets) the model image `wbx.bin`
   (weights, biases, input) into DDR2.
2. **Check.** ResNets: DDR2 read/write probe, CRC-32 of the model image against `model_reference.h`, `SampleInfo`
   record (image index, label, CRC) from the host.
3. **Configure and run.** `run()` (runtime.h) writes each bundle's 8-word configuration and the base addresses into the
   accelerator, starts it, then loops over every output tile: wait for `DONE_WRITE[bank]`, read the 20-bit partial
   sums, accumulate across input-channel passes, add bias, requantize (shift + clip), apply the activation, add the
   residual, pool/stride, and write the result in the tiled 4-bit layout the next bundle reads; then release the bank
   with `DONE_READ[bank]`. The last bundle produces raw logits and a softmax.
4. **Report.** Ten class scores (×10⁶), raw logits, the prediction and `CORRECT`/`WRONG` on the UART.

## Multi-pass execution (ResNets)

The bitstream holds configurations for at most 16 bundles (`MAX_N_BUNDLES`). Instead of rebuilding the hardware,
`split_config.py` cuts the exported bundle table into four passes and checks that each pass ends on an even number of
output tiles (so the next pass starts on ping-pong bank 0), that no bundle writes outside its pass, and that only the
tensors `main.c` hands over cross a boundary. Each `passN.c` compiles the **unchanged** `runtime.h` against `config_passN.h`, with its
global symbols renamed `passN_*` (`pass_impl.h`), so four independent runtimes link into one ELF; each pass has its
own `Memory_st` in a 16 MB DDR2 slot (8 MB for ResNet-18).

Between passes `main.c` calls `hand_over()`:

| Model | Boundary tensor | Hand-over |
|---|---|---|
| ResNet-18 | input of the 1 × 1 shortcut that ends the pass (b5, b10, b15) | `retile()`: re-tile from the 1 × 1 layout to the 3 × 3 layout of the next bundle (adds 4 halo rows), and copy the shortcut output into the next pass's residual buffer |
| ResNet-50 | bottleneck block output (b14, b30, b46), stored NHWC in `y` | `tile_nhwc()`: tile into the next 1 × 1 bundle's layout, and copy into the residual buffer |

`verification/handoff/check_handoff.py` checks both functions against the exporter's golden tensors.

## Memory placement

| | CNN-4BIT | ResNet-18 | ResNet-50 |
|---|---|---|---|
| Code, stack, heap | LMB 128 KB | LMB 128 KB | LMB 128 KB |
| Model | compiled-in C arrays | DDR2 `0xC800_0000` | DDR2 `0xC800_0000` |
| Runtime buffers (`Memory_st`) | shared BRAM `0xC000_0000` | 4 × 8 MB from `0xC900_0000` | 4 × 16 MB from `0xCA00_0000` |
| Per-pass `.bss` (`last_bundle_raw`, …) | - | DDR2 `0xCB00_0000` | DDR2 `0xCE00_0000` |
| Optional CIFAR-10 test set | - | DDR2 `0xCE40_0000` | DDR2 `0xCE40_0000` |

The linker scripts place the `.bss` of `pass?.o` in DDR2 (`.pass_bss` section) so the four runtime copies fit.
