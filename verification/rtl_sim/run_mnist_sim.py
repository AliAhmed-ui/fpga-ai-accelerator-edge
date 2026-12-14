"""Simulate the deployed accelerator RTL on the CNN-4BIT (MNIST) model with Verilator.

Uses CGRA4ML's own flow (export_inference + verify_inference), but with this repository's RTL
(hardware/rtl/cgra4ml, hardware/rtl/ext) in place of the framework's. verify_inference compares, for
every bundle, the simulated raw sums, summed outputs, NHWC outputs and the final tiled/softmax output
with the golden model and raises on any mismatch.

    python verification/rtl_sim/run_mnist_sim.py --cgra4ml /path/to/cgra4ml-checkout [--keep DIR]

The upstream checkout only provides the test bench (deepsocflow/test/sv); it is not modified.
Needs: the Python environment of requirements.txt, Verilator 5.x, a C++ compiler.
"""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

REPO = Path(__file__).resolve().parents[2]

DRIVER = '''
import sys
from qkeras.utils import load_qmodel
from deepsocflow import *
from mnist_model import UserModel  # registers Custom>UserModel
hw = Hardware(processing_elements=(8, 24), frequency_mhz=100, bits_input=4, bits_weights=4, bits_sum=20,
              bits_bias=16, max_batch_size=64, max_channels_in=256, max_kernel_size=9, max_image_size=64,
              max_n_bundles=16, ram_weights_depth=256, ram_edges_depth=1024, axi_width=32,
              config_baseaddr="40000000", target_cpu_int_bits=32, valid_prob=1, ready_prob=1, data_dir="vectors")
hw.export_json(); hw = Hardware.from_json("hardware.json"); hw.export()
model = load_qmodel(sys.argv[1])
export_inference(model, hw, batch_size=1)
verify_inference(model, hw, SIM="verilator")
print("RESULT: all bundles match the golden model")
'''


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cgra4ml", type=Path, required=True, help="upstream CGRA4ML checkout (for test/sv)")
    parser.add_argument("--keep", type=Path, help="work in this (new) directory and keep it")
    args = parser.parse_args()
    testbench = args.cgra4ml / "deepsocflow" / "test" / "sv"
    if not testbench.is_dir():
        parser.error(f"no test bench at {testbench}")

    work = args.keep or Path(tempfile.mkdtemp(prefix="cnn4bit_sim_"))
    work.mkdir(parents=True, exist_ok=bool(args.keep is None))
    pkg = work / "pkg" / "deepsocflow"
    shutil.copytree(REPO / "third_party/cgra4ml/deepsocflow", pkg)
    shutil.copytree(REPO / "hardware/rtl/cgra4ml", pkg / "rtl")
    shutil.copytree(REPO / "hardware/rtl/ext", pkg / "rtl" / "ext")
    shutil.copytree(testbench, pkg / "test" / "sv")
    for name in ("README.md",):
        (pkg / "rtl" / name).unlink(missing_ok=True)
        (pkg / "rtl" / "ext" / name).unlink(missing_ok=True)
    run = work / "run"
    run.mkdir()
    (run / "sim_mnist.py").write_text(DRIVER)

    env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1", "CUDA_VISIBLE_DEVICES": "-1",
           "PYTHONPATH": os.pathsep.join([str(work / "pkg"), str(REPO / "models/cnn_4bit")])}
    checkpoint = REPO / "models/cnn_4bit/checkpoint/mnist.h5"
    result = subprocess.run([sys.executable, "sim_mnist.py", str(checkpoint)], cwd=run, env=env)
    print(f"work directory: {work}")
    return result.returncode


if __name__ == "__main__":
    sys.exit(main())
