"""Generate the BSP from the BRAM SoC XSA and build the app with the Vitis 2023.2 tools.

XSA: hardware/build/bram_soc/design_1_wrapper.xsa (hardware/scripts/build.tcl), or set FYP_XSA.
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
XSA = Path(os.environ.get("FYP_XSA", REPO / "hardware/build/bram_soc/design_1_wrapper.xsa"))
VITIS = Path(os.environ.get("XILINX_VITIS", "/tools/Xilinx/Vitis/2023.2"))
TOOLCHAIN = VITIS / "gnu/microblaze/lin/bin"


def main():
    if not XSA.is_file():
        raise FileNotFoundError(f"Build the hardware first (hardware/scripts/build.tcl bram_soc) or set FYP_XSA: {XSA}")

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
        elf = staging / "cnn4bit_app.elf"
        cflags = [
            # Same flags as the original Vitis IDE build of this app; the minimal
            # MicroBlaze has no barrel shifter, no HW multiplier and no divider.
            "-Os", "-g3", "-mcpu=v11.0", "-mlittle-endian", "-mxl-soft-mul",
            "-Wall", "-Wextra", "-I", processor_bsp / "include",
            # Model sources first (BRAM fb_fw_wrap.h, config_fw.h), then the shared runtime.
            "-I", source, "-I", COMMON,
        ]
        objects = []
        for unit in [source / "main.c"]:
            obj = staging / f"{unit.stem}.o"
            run([TOOLCHAIN / "mb-gcc", *cflags, "-c", unit, "-o", obj], check=True)
            objects.append(obj)
        run([
            TOOLCHAIN / "mb-gcc", *cflags, "-Wl,--no-relax,--gc-sections",
            "-L", processor_bsp / "lib", "-T", source / "lscript.ld", *objects,
            "-Wl,--start-group", "-lxil", "-lgcc", "-lc", "-Wl,--end-group",
            "-o", elf,
        ], check=True)
        run([TOOLCHAIN / "mb-size", elf], check=True)

        for artifact in (hardware, bitstream, elf):
            artifact.replace(WORKSPACE / artifact.name)
    print(f"Built {WORKSPACE / 'cnn4bit_app.elf'}")


if __name__ == "__main__":
    main()
