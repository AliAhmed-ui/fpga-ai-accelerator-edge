# Build, deploy and reproduce

Everything below runs on Linux (the project used Ubuntu) from the repository root unless stated otherwise. The
toolchain versions are the ones the project used; **do not migrate to a newer Vivado/Vitis**: the block-design
scripts refuse to run in any version other than 2023.2.

What has been verified for each step while preparing this repository is listed in
[verification/README.md](verification/README.md); steps that need the physical board were **not** re-run.

## 0. Prerequisites

| Tool | Version | Needed for |
|---|---|---|
| AMD Vivado | 2023.2 (`/tools/Xilinx/Vivado/2023.2`) | hardware build |
| AMD Vitis (classic tools: `xsdb`, `mb-gcc`, `hsi`) | 2023.2 | firmware build, programming the board |
| Digilent board files | `digilentinc.com:nexys-a7-100t:part0:1.3` from <https://github.com/Digilent/vivado-boards> | hardware build |
| Python | 3.11.5 + [requirements.txt](requirements.txt) | training, export, `split_config.py`, `build.py` |
| gcc | any recent | host verification |
| Verilator | 5.032 (optional) | RTL simulation |
| Board | Digilent Nexys A7-100T, micro-USB (JTAG + UART) | running |

```sh
source /tools/Xilinx/Vivado/2023.2/settings64.sh   # puts vivado, xsdb on PATH
export XILINX_VITIS=/tools/Xilinx/Vitis/2023.2      # build.py / run_timed.tcl default to this path

conda create -n cgra4ml python=3.11.5 && conda activate cgra4ml
pip install -r requirements.txt
pip install -e third_party/cgra4ml                 # the 'deepsocflow' package (CGRA4ML)
```

Large files that are not in the git tree (checkpoints > 25 MB, pre-built bitstreams) are intended to be published as
GitHub Release assets; see [Pre-built artefacts](#pre-built-artefacts).

## 1. Hardware: bitstream and XSA

One script builds either SoC from the sources in `hardware/` (RTL, constraints, block-design Tcl):

```sh
vivado -mode batch -source hardware/scripts/build.tcl -tclargs ddr2_soc   # ResNet-18 / ResNet-50
vivado -mode batch -source hardware/scripts/build.tcl -tclargs bram_soc   # CNN-4BIT (MNIST)
# optional 2nd argument: parallel jobs (default 8)
```

Steps performed: create project for `xc7a100tcsg324-1` with the Nexys A7 board → add RTL (`rtl/cgra4ml`, `rtl/ext`)
and constraints → re-create the block design (`block_design/<soc>_bd.tcl`, which configures all Xilinx IP and
instantiates the accelerator as a module reference) → validate → HDL wrapper → synthesis → implementation → bitstream →
timing/utilization/DRC reports → `write_hw_platform -fixed -include_bit`.

Outputs in `hardware/build/<soc>/` (git-ignored): `design_1_wrapper.bit`, `design_1_wrapper.xsa`,
`reports/{timing_summary,utilization,utilization_hierarchical,drc}.rpt`, and the throw-away Vivado project.

Verified with Vivado 2023.2 (December 2026): `ddr2_soc` reproduces the original build exactly (WNS +0.322 ns,
39,250 LUT, about 18 minutes with 6 jobs); `bram_soc` builds with identical utilization but **WNS −0.152 ns** at
100 MHz (the board-tested original was −0.041 ns). Use the board-tested bitstreams from the release assets if you need
the exact hardware that produced the results.

The script first checks that `hardware/rtl/cgra4ml/config_hw.svh` is the deployed configuration (8 × 24, 4-bit,
`KH_MAX` 9, 16 bundles): every exported model depends on it.

> **Changing the RTL configuration** (e.g. `MAX_N_BUNDLES`) means re-exporting every model against the new
> `hardware.json`; the firmware headers encode the hardware parameters.

## 2. Firmware

Each firmware folder has a scripted build (`build.py`: XSA → BSP with `hsi` → `mb-gcc` → ELF) and xsdb scripts to run
it. `build.py` takes the XSA from `hardware/build/<soc>/`; set `FYP_XSA=/path/to/design_1_wrapper.xsa` to use a
pre-built one.

### CNN-4BIT (MNIST, BRAM SoC)

```sh
cd firmware/cnn_4bit
python3 build.py                  # -> workspace/cnn4bit_app.elf (+ copy of the XSA and bitstream)
xsdb run_on_board.tcl             # program FPGA, load ELF, run; then press 0-9 on the UART for a digit
xsdb run_timed.tcl 7              # same, autoruns digit 7 and measures the inference time over JTAG
```

The model is compiled into the ELF (`src/mnist_data.h`, `src/mnist_samples.h`); the ELF must fit the 128 KB LMB.

### ResNet-18 / ResNet-50 (DDR2 SoC)

```sh
cd firmware/resnet18              # or firmware/resnet50
python3 split_config.py ../../models/resnet18/export   # -> src/config_pass{1..4}.h, src/model_reference.h, model/wbx.bin
python3 build.py                  # -> workspace/resnet18_app.elf
xsdb run_on_board.tcl --golden    # CIFAR-10 test image 0, compares the 10 scores with the export
xsdb run_on_board.tcl --sample 42 # a given test image (needs ~/.keras/datasets/cifar-10-batches-py)
xsdb run_timed.tcl --golden       # also measures the inference time
```

`run_on_board.tcl` packs the chosen image into a copy of `wbx.bin` (`prepare_input.py`), programs the FPGA, loads the
ELF, checks a DDR2 read/write probe, downloads the model to DDR2 at `0xC8000000` over JTAG and writes a
`SampleInfo` record (index, label, CRC) that `main.c` checks. Output on the UART (115200 8N1): DDR2 test, model CRC,
the passes, ten class scores with raw logits, prediction and `CORRECT`/`WRONG`.

Optional Vitis IDE flow: `vitis -s create_ide_workspace.py` creates `ide_workspace/` (platform + application with the
same sources); `python3 make_cifar_set.py` + `xsdb load_model.tcl` preload the whole CIFAR-10 test set so that every
IDE *Run* picks a random image. Reprogramming the FPGA erases DDR2, so the IDE launch must not program the device.

## 3. Models: train, evaluate, export

The checkpoints are needed only to re-export or evaluate; the committed exports are sufficient to build and run the
firmware. Datasets are downloaded by Keras to `~/.keras/datasets/`.

```sh
# CNN-4BIT: train 1 epoch, export against the deployed hardware, evaluate
cd models/cnn_4bit && python train_export_mnist.py && python evaluate_mnist.py

# ResNet-18 (ResNet-50 identical with train_resnet50.py / resnet50)
cd models/resnet18/training
python train_resnet18.py runs/float --float-warmup --epochs 30 --require-gpu
python train_resnet18.py runs/qat --initial-weights runs/float/best.weights.h5 --epochs 30 --require-gpu
python evaluate_model.py runs/qat/resnet18.h5            # official 10,000-image test set
python export_model.py runs/qat/resnet18.h5 /tmp/r18_export  # output folder must not exist
```

The training lines show the scripts' documented options; the exact command lines of the recorded runs were not
saved (their logs and histories are in `models/*/training/logs/`). The export writes `config_fw.h`, `config_hw.svh`
(must equal `hardware/rtl/cgra4ml/config_hw.svh`), `wbx.bin` and per-bundle golden vectors; point `split_config.py`
at it to deploy.

## 4. Verification (no board needed)

```sh
python3 verification/handoff/check_handoff.py      # pass hand-over code vs golden tensors (gcc)
```

The Verilator RTL simulation of the MNIST model and the other checks are described in
[verification/README.md](verification/README.md).

## Pre-built artefacts

Not stored in git (size or derived data). Suggested GitHub Release assets, subject to publication clearance:

| File | Size | Regenerate with |
|---|---|---|
| `resnet18_cifar10_4bit_qat.h5` | 45 MB | `train_resnet18.py` (non-deterministic GPU training) |
| `resnet50_cifar10_4bit_qat.h5` | 95 MB | `train_resnet50.py` |
| `ddr2_soc_design_1_wrapper.{bit,xsa}` | 3.8 MB / 1.6 MB | `hardware/scripts/build.tcl ddr2_soc` |
| `bram_soc_design_1_wrapper.{bit,xsa}` | 3.8 MB / 1.2 MB | `hardware/scripts/build.tcl bram_soc` |
| `cifar_set.bin` | 23 MB | `firmware/resnet18/make_cifar_set.py` (from CIFAR-10) |

## Known toolchain issues

- **Keep the checkout path free of spaces.** The builds were verified from a folder with a space in its name and
  succeeded, but one Xilinx tool step left a stray empty file at the path truncated at the space.
- `Xil_DCacheDisable()` hangs on this MicroBlaze with the 2023.2 BSP; the firmware clears MSR[DCE] directly.
- The Vitis IDE programs its own copy of the bitstream (`<app>/_ide/bitstream/`); after a hardware rebuild, copy the new
  `.bit`/`.mmi` there or use the xsdb scripts, which always use the freshly built files.
- Vitis' CMake needs `libssl.so.10`; if the IDE build fails, use `build.py` or set
  `LD_LIBRARY_PATH=$XILINX_VITIS/tps/lnx64/cmake-3.24.2/libs/Ubuntu`.
- `xsdb` sets `LD_LIBRARY_PATH`; the xsdb scripts therefore run Python as `env -u LD_LIBRARY_PATH /usr/bin/python3`.
- The accelerator is a module reference synthesised out of context. If you edit RTL inside an *existing* Vivado project,
  run `update_module_reference` and delete the cached accelerator checkpoint, or Vivado keeps using the old netlist.
  `hardware/scripts/build.tcl` always creates a fresh project, which avoids this.
