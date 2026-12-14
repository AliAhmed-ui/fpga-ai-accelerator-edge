"""Train the FYP-4 ResNet-50 (CIFAR-10, 4-bit) with the FYP-3 ResNet-18 recipe."""

import argparse
import contextlib
import csv
import os
from pathlib import Path
import pickle
import sys

import numpy as np
import tensorflow as tf
from tensorflow import keras
from qkeras import QConv2DBatchnorm, quantized_bits

FYP = Path(__file__).resolve().parents[2]
DATASET = Path.home() / ".keras/datasets/cifar-10-batches-py"
sys.path.insert(0, str(Path(__file__).resolve().parent))
from resnet50_model import DENSE, N_BUNDLES, NB_CLASSES, SYS_BITS, UserModel, XActivation, XConvBN, XDense, init


class TrainingConvBN(XConvBN):
    def call(self, input_tensor, training=None):
        if self.float_warmup:
            value = tf.nn.conv2d(input_tensor, self.kernel, self.strides, padding="SAME")
            value = tf.nn.bias_add(value, self.bias)
            self.out.ftensor = self.batchnorm(value, training=training)
            self._iteration.assign_add(tf.cast(False if training is None else training, tf.int64))
        else:
            # XConvBN.call omits training, so QKeras used inference statistics in fit().
            self.out.ftensor = QConv2DBatchnorm.call(self, input_tensor, training=training)
        return self.out.ftensor


class ScaledWeightQuantizer(quantized_bits):
    def __init__(self, bits, integer_bits):
        super().__init__(bits, integer=0, keep_negative=True, alpha=1)
        self.step_scale = 2.0 ** integer_bits

    def __call__(self, value):
        return super().__call__(value / self.step_scale) * self.step_scale


class BatchProgress(keras.callbacks.Callback):
    def on_train_batch_end(self, batch, logs=None):
        if (batch + 1) % 50 == 0:
            total = self.params["steps"]
            print(f"  Batch {batch + 1}/{total}, accuracy {logs['accuracy']:.3f}", flush=True)


@keras.saving.register_keras_serializable(package="FYP4")
class ResNet50(UserModel):
    def __init__(self, sys_bits, x_int_bits, head_int_bits=2,
                 bn_folding="batch_stats_folding", float_warmup=False,
                 weight_int_bits=0, **kwargs):
        if isinstance(sys_bits, dict):
            sys_bits = SYS_BITS(**sys_bits)
        super().__init__(sys_bits, x_int_bits, **kwargs)
        self.head_int_bits = head_int_bits
        self.bn_folding = bn_folding
        self.float_warmup = float_warmup
        self.weight_int_bits = weight_int_bits
        for index in range(DENSE):
            bundle = self.bundle(index)
            original = bundle.core
            bundle.core = TrainingConvBN(
                k_int_bits=0, b_int_bits=0, filters=original.filters,
                kernel_size=original.kernel_size, strides=original.strides,
                kernel_initializer=init(), act=original.act,
                folding_mode=bn_folding, momentum=0.9,
            )
            bundle.core.float_warmup = float_warmup
        self.bundle(DENSE).core = XDense(
            k_int_bits=0, b_int_bits=0, units=NB_CLASSES, use_bias=False,
            kernel_initializer=keras.initializers.HeNormal() if weight_int_bits < 0 else init(),
            act=XActivation(sys_bits=self.sys_bits, o_int_bits=head_int_bits, type=None),
        )
        if weight_int_bits < 0:
            for index in range(N_BUNDLES):
                # Apply the finer power-of-two scale around QKeras's Q0 quantizer.
                core = self.bundle(index).core
                quantizer = ScaledWeightQuantizer(self.sys_bits.k, weight_int_bits)
                core.kernel_quantizer_internal = quantizer
                core.quantizers[0] = quantizer
                core.k_frac -= weight_int_bits
        if float_warmup:
            self.set_quantization_level(0.0)

    def set_quantization_level(self, level):
        for layer in self.submodules:
            for attr in ("quantizer", "kernel_quantizer_internal", "bias_quantizer_internal"):
                quantizer = getattr(layer, attr, None)
                if hasattr(quantizer, "update_qnoise_factor"):
                    quantizer.update_qnoise_factor(level)

    def call(self, x, training=None):
        return super().call(x)

    def get_config(self):
        return {
            **super().get_config(),
            "sys_bits": self.sys_bits.get_config(),
            "head_int_bits": self.head_int_bits,
            "bn_folding": self.bn_folding,
            "float_warmup": self.float_warmup,
            "weight_int_bits": self.weight_int_bits,
        }


def read_batch(path):
    with path.open("rb") as source:
        batch = pickle.load(source, encoding="bytes")
    images = batch[b"data"].reshape(-1, 3, 32, 32).transpose(0, 2, 3, 1)
    return images, np.asarray(batch[b"labels"])


def split_training(labels, seed, small):
    rng = np.random.default_rng(seed)
    train, validate = [], []
    for label in range(NB_CLASSES):
        indices = rng.permutation(np.flatnonzero(labels == label))
        if small:
            train.extend(indices[:10])
        else:
            validate.extend(indices[:500])
            train.extend(indices[500:])
    train = rng.permutation(train)
    return train, train if small else rng.permutation(validate)


def evaluate_test(model, network, images, labels, batch_size):
    @tf.function(reduce_retracing=True)
    def predict(batch):
        scores = model(tf.cast(batch, tf.float32) / 256.0, training=False)
        return scores, network.bundle(DENSE).core.out.ftensor

    score_correct = logit_correct = 0
    for start in range(0, len(labels), batch_size):
        end = start + batch_size
        scores, logits = predict(images[start:end])
        expected = labels[start:end]
        score_correct += int(np.count_nonzero(np.argmax(scores, axis=1) == expected))
        logit_correct += int(np.count_nonzero(np.argmax(logits, axis=1) == expected))
    return {
        "images": len(labels),
        "score_accuracy": score_correct / len(labels),
        "fpga_logit_accuracy": logit_correct / len(labels),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--small", action="store_true", help="fit 100 balanced training images without augmentation")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--batch-size", type=int, default=64)
    parser.add_argument("--bits", type=int, choices=[4, 8], default=4)
    parser.add_argument("--head-int-bits", type=int, choices=range(4), default=2)
    parser.add_argument("--weight-int-bits", type=int, choices=range(-3, 1), default=0)
    parser.add_argument("--bn-folding", choices=["batch_stats_folding", "ema_stats_folding"],
                        default="batch_stats_folding")
    parser.add_argument("--learning-rate", type=float, default=3e-4)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--initial-weights", type=Path)
    parser.add_argument("--ramp-epochs", type=int,
                        help="epochs at each partial quantization level after transferring weights")
    parser.add_argument("--float-warmup", action="store_true",
                        help="train in software with quantization disabled")
    parser.add_argument("--dataset", type=Path, default=DATASET)
    parser.add_argument("--require-gpu", action="store_true",
                        help="exit before training if TensorFlow cannot use a GPU")
    args = parser.parse_args()

    keras.utils.set_random_seed(args.seed)
    gpus = tf.config.list_physical_devices("GPU")
    if args.require_gpu and not gpus:
        parser.exit(1, "TensorFlow cannot see a GPU. Training was not started.\n")
    for gpu in gpus:
        tf.config.experimental.set_memory_growth(gpu, True)
    if args.require_gpu:
        with tf.device("/GPU:0"):
            probe = tf.linalg.matmul(tf.ones((2, 2)), tf.ones((2, 2)))
        if not probe.device.endswith("GPU:0"):
            parser.exit(1, "The CUDA device probe did not run on GPU. Training was not started.\n")
        print("Training on GPU:", tf.config.experimental.get_device_details(gpus[0]).get(
            "device_name", gpus[0].name
        ), flush=True)
    args.output.mkdir(parents=True, exist_ok=False)
    batches = [read_batch(args.dataset / f"data_batch_{i}") for i in range(1, 6)]
    images = np.concatenate([batch[0] for batch in batches])
    labels = np.concatenate([batch[1] for batch in batches])
    train_ids, val_ids = split_training(labels, args.seed, args.small)
    if not args.small:
        assert len(train_ids) == 45_000 and len(val_ids) == 5_000
        assert not np.intersect1d(train_ids, val_ids).size

    bits = SYS_BITS(x=args.bits, k=args.bits, b=16)
    inputs = keras.Input((32, 32, 3))
    network = ResNet50(bits, x_int_bits=0, head_int_bits=args.head_int_bits,
                       bn_folding=args.bn_folding, float_warmup=args.float_warmup,
                       weight_int_bits=args.weight_int_bits)
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
        model = keras.Model(inputs, network(inputs))
    if args.initial_weights:
        model.load_weights(args.initial_weights)
    elif args.float_warmup:
        for index in range(N_BUNDLES):
            kernel = network.bundle(index).core.kernel
            kernel.assign(keras.initializers.HeNormal()(kernel.shape, dtype=kernel.dtype))
        # Each block starts as identity (last BN scale 0). Without it the
        # gradient grows ~1e8 from b52 back to b0 and training stays at chance.
        for index in range(1, DENSE):
            if network.kinds[index] == "c":
                gamma = network.bundle(index).core.batchnorm.gamma
                gamma.assign(tf.zeros_like(gamma))

    augment = keras.Sequential([
        keras.layers.RandomFlip("horizontal"),
        keras.layers.RandomTranslation(0.125, 0.125, fill_mode="reflect"),
    ])

    def dataset(ids, train):
        ds = tf.data.Dataset.from_tensor_slices((images[ids], labels[ids]))
        if train:
            ds = ds.shuffle(len(ids), seed=args.seed)
        ds = ds.batch(args.batch_size)

        def preprocess(x, y):
            x = tf.cast(x, tf.float32) / 256.0
            if train and not args.small:
                x = augment(x, training=True)
            return x, y

        options = tf.data.Options()
        options.threading.private_threadpool_size = 2
        return ds.map(preprocess, num_parallel_calls=2).with_options(options).prefetch(1)

    train = dataset(train_ids, train=True)
    validate = dataset(val_ids, train=False)
    model.compile(
        optimizer=keras.optimizers.Adam(args.learning_rate),
        loss=keras.losses.SparseCategoricalCrossentropy(),
        metrics=["accuracy"],
    )
    weights = args.output / "best.weights.h5"
    callbacks = [
        keras.callbacks.ModelCheckpoint(
            str(weights), monitor="val_accuracy", save_best_only=True, save_weights_only=True
        ),
        keras.callbacks.CSVLogger(str(args.output / "history.csv")),
    ]
    if not args.small:
        callbacks.extend([
            BatchProgress(),
            keras.callbacks.ReduceLROnPlateau(monitor="val_loss", patience=3, min_lr=1e-6),
            keras.callbacks.EarlyStopping(monitor="val_accuracy", mode="max", patience=8),
        ])
    baseline = model.evaluate(validate, verbose=0, return_dict=True)
    print(f"Before training: {baseline}", flush=True)
    ramp_epochs = args.ramp_epochs
    if ramp_epochs is None:
        ramp_epochs = 1 if args.initial_weights and not args.float_warmup else 0
    if ramp_epochs:
        for level in (0.25, 0.5, 0.75):
            print(f"Quantization warm-up at {level:.0%}", flush=True)
            network.set_quantization_level(level)
            model.make_train_function(force=True)
            model.make_test_function(force=True)
            model.fit(train, validation_data=validate, epochs=ramp_epochs, verbose=2)
        network.set_quantization_level(1.0)
        model.make_train_function(force=True)
        model.make_test_function(force=True)
    model.fit(train, validation_data=validate, epochs=args.epochs, callbacks=callbacks, verbose=2)
    model.load_weights(weights)
    if int(network.bundle(DENSE - 2).core._iteration.numpy()) < 0:
        raise RuntimeError("Batch normalization never entered training mode")
    result = model.evaluate(validate, verbose=0, return_dict=True)
    split = "100-image training set" if args.small else "validation set"
    print(f"Best checkpoint {split}: {result}", flush=True)
    model.save(str(args.output / "resnet50.h5"), include_optimizer=False)
    probe = tf.cast(images[val_ids[:20]], tf.float32) / 256.0
    with open(os.devnull, "w") as quiet, contextlib.redirect_stdout(quiet):
        scores = model(probe, training=False).numpy()
    last_conv = network.bundle(DENSE - 2).out.ftensor.numpy()
    print(f"Probe: {len(np.unique(last_conv, axis=0))} distinct b{DENSE - 2} activations and "
          f"{len(np.unique(scores, axis=0))} distinct score vectors across {len(probe)} images", flush=True)
    if not args.small and not args.float_warmup and args.bits == 4:
        test_x, test_y = read_batch(args.dataset / "test_batch")
        test = evaluate_test(model, network, test_x, test_y, args.batch_size)
        print(f"Official held-out test: {test}", flush=True)


if __name__ == "__main__":
    main()
