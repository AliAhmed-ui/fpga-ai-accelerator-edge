"""Evaluate the 4-bit MNIST checkpoint on the official MNIST test set (software model)."""

import argparse
from pathlib import Path

import numpy as np
from keras.datasets import mnist
from keras.utils import to_categorical
from qkeras.utils import load_qmodel

from mnist_model import UserModel  # noqa: F401  registers 'Custom>UserModel' for loading


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkpoint", type=Path, nargs="?",
                        default=Path(__file__).resolve().parent / "checkpoint/mnist.h5")
    args = parser.parse_args()

    (_, _), (x_test, y_test) = mnist.load_data()
    x_test = x_test.astype("float32")[..., np.newaxis] / 256.0  # same scaling as training
    model = load_qmodel(str(args.checkpoint))
    model.compile(loss="categorical_crossentropy", metrics=["accuracy"])
    loss, accuracy = model.evaluate(x_test, to_categorical(y_test, 10), verbose=0)
    print(f"MNIST test: images={len(x_test)} loss={loss:.4f} accuracy={accuracy:.4f}")


if __name__ == "__main__":
    main()
