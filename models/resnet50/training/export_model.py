"""Export a verified 4-bit checkpoint into a new staging directory."""

import argparse
from pathlib import Path
import os
from unittest.mock import patch

import numpy as np
import tensorflow as tf
from qkeras.utils import load_qmodel

from train_resnet50 import DATASET, ResNet50, read_batch
from deepsocflow import Hardware
import deepsocflow.py.xmodel as xmodel

PROJECT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--dataset", type=Path, default=DATASET)
    args = parser.parse_args()
    model = load_qmodel(str(args.checkpoint.resolve()), custom_objects={"ResNet50": ResNet50})
    network = next(layer for layer in model.layers if isinstance(layer, ResNet50))
    if network.float_warmup or (network.sys_bits.x, network.sys_bits.k, network.sys_bits.b) != (4, 4, 16):
        parser.error("the current FPGA requires 4-bit inputs, 4-bit weights, and 16-bit biases")

    images, labels = read_batch(args.dataset / "test_batch")
    golden = tf.constant(images[:1].astype(np.float32) / 256.0)
    output = args.output.resolve()
    output.mkdir(parents=True, exist_ok=False)
    os.chdir(output)
    hw = Hardware.from_json(str(PROJECT / "hardware.json"))
    if hw.KH_MAX != 9:
        parser.error("hardware.json must use max_kernel_size 9 (strictly above the 7x7 stem)")
    hw.export_json()
    hw.export()

    print(f"Golden image label: {labels[0]}", flush=True)
    with patch.object(xmodel.tf.random, "uniform", return_value=golden):
        xmodel.export_inference(model, hw, batch_size=1)


if __name__ == "__main__":
    main()
