"""Measure a 4-bit checkpoint on the validation split and the official CIFAR-10 test set."""

import argparse
import contextlib
import os
from pathlib import Path

import numpy as np
import tensorflow as tf
from qkeras.utils import load_qmodel

from train_resnet50 import DATASET, ResNet50, evaluate_test, read_batch, split_training


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, help="saved model (.h5)")
    parser.add_argument("--weights", type=Path, help="best.weights.h5 to load on top of the model")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    for gpu in tf.config.list_physical_devices("GPU"):
        tf.config.experimental.set_memory_growth(gpu, True)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
        model = load_qmodel(str(args.checkpoint.resolve()), custom_objects={"ResNet50": ResNet50})
    network = next(layer for layer in model.layers if isinstance(layer, ResNet50))
    print(f"sys_bits x={network.sys_bits.x} k={network.sys_bits.k} b={network.sys_bits.b}, "
          f"float_warmup={network.float_warmup}", flush=True)

    if args.weights:
        saved = [w.numpy().copy() for w in model.weights]
        model.load_weights(args.weights)
        same = all(np.array_equal(a, w.numpy()) for a, w in zip(saved, model.weights))
        print(f"Saved model already holds {args.weights.name}: {same}", flush=True)

    batches = [read_batch(args.dataset / f"data_batch_{i}") for i in range(1, 6)]
    images = np.concatenate([batch[0] for batch in batches])
    labels = np.concatenate([batch[1] for batch in batches])
    _, val_ids = split_training(labels, args.seed, small=False)
    val = evaluate_test(model, network, images[val_ids], labels[val_ids], args.batch_size)
    print(f"Validation split: {val}", flush=True)

    test_x, test_y = read_batch(args.dataset / "test_batch")
    test = evaluate_test(model, network, test_x, test_y, args.batch_size)
    print(f"Official held-out test: {test}", flush=True)


if __name__ == "__main__":
    main()
