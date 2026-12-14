"""Generate the BSP from the DDR2 SoC XSA and build the app with the Vitis 2023.2 tools.

XSA: hardware/build/ddr2_soc/design_1_wrapper.xsa (hardware/scripts/build.tcl), or set FYP_XSA.
"""

import os
from pathlib import Path
from shutil import copy2
from subprocess import run
from tempfile import TemporaryDirectory
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT / "workspace"
REPO = ROOT.parents[1]
COMMON = REPO / "firmware/common"
XSA = Path(os.environ.get("FYP_XSA", REPO / "hardware/build/ddr2_soc/design_1_wrapper.xsa"))
VITIS = Path(os.environ.get("XILINX_VITIS", "/tools/Xilinx/Vitis/2023.2"))
TOOLCHAIN = VITIS / "gnu/microblaze/lin/bin"


def main():
    if not XSA.is_file():
        raise FileNotFoundError(f"Build the hardware first (hardware/scripts/build.tcl ddr2_soc) or set FYP_XSA: {XSA}")

    WORKSPACE.mkdir(exist_ok=True)
    with TemporaryDirectory(prefix="build-", dir=WORKSPACE) as staging_dir:
        staging = Path(staging_dir)
        hardware = staging / XSA.name
        copy2(XSA, hardware)
        with ZipFile(hardware) as archive:
            bitstreams = [name for name in archive.namelist() if name.endswith(".bit")]
            if len(bitstreams) != 1:
                raise ValueError(f"Expected one bitstream in {XSA}, found {bitstreams}")
            bitstream = staging / "design_1_wrapper.bit"
            bitstream.write_bytes(archive.read(bitstreams[0]))

        bsp = staging / "bsp"
        run([VITIS / "bin/xsdb", ROOT / "generate_bsp.tcl", hardware, bsp], check=True)
        if not (bsp / "Makefile").is_file():
            raise RuntimeError("XSDB did not generate a BSP Makefile")
        env = {**os.environ, "PATH": f"{TOOLCHAIN}{os.pathsep}{os.environ['PATH']}"}
        run(["make", "-C", bsp], env=env, check=True)

        processor_bsp = bsp / "microblaze_0"
        source = ROOT / "src"
        elf = staging / "resnet18_app.elf"
        cflags = [
            "-std=gnu11", "-Os", "-g", "-mcpu=v11.0",
            "-mlittle-endian", "-mno-xl-soft-div", "-mno-xl-soft-mul",
            "-mxl-barrel-shift", "-mxl-pattern-compare",
            "-ffunction-sections", "-fdata-sections", "-I", processor_bsp / "include",
            # Model sources first, then the shared DDR2 multi-pass glue and runtime.
            "-I", source, "-I", COMMON / "ddr2_multipass", "-I", COMMON,
        ]
        # Separate objects so lscript.ld can place the pass*.o buffers in DDR2.
        objects = []
        units = [source / "main.c", *(COMMON / "ddr2_multipass" / f"pass{k}.c" for k in range(1, 5))]
        for unit in units:
            obj = staging / f"{unit.stem}.o"
            run([TOOLCHAIN / "mb-gcc", *cflags, "-c", unit, "-o", obj], check=True)
            objects.append(obj)
        run([
            TOOLCHAIN / "mb-gcc", *cflags, "-Wl,--no-relax,--gc-sections",
            "-L", processor_bsp / "lib", "-T", source / "lscript.ld", *objects,
            "-Wl,--start-group", "-lxil", "-lm", "-lgcc", "-lc", "-Wl,--end-group",
            "-o", elf,
        ], check=True)
        run([TOOLCHAIN / "mb-size", elf], check=True)

        for artifact in (hardware, bitstream, elf):
            artifact.replace(WORKSPACE / artifact.name)
    print(f"Built {WORKSPACE / 'resnet18_app.elf'}")


if __name__ == "__main__":
    main()
