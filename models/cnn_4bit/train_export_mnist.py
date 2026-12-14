"""Train, quantize and export the 7-bundle 4-bit residual CNN (MNIST) for the BRAM SoC.

Adapted from the CGRA4ML example script run/example.py (Apache-2.0, see
third_party/cgra4ml/LICENSE). Changes for this project: max_kernel_size 7 -> 9
(KH_MAX must exceed the largest 7x7 kernel; KH_MAX == 7 computes wrong values),
and the upstream sys.path hack removed (install third_party/cgra4ml instead).
The exported config_hw.svh must equal hardware/rtl/cgra4ml/config_hw.svh.
"""

import argparse

parser = argparse.ArgumentParser(description="Train and simulate the MNIST example.")
parser.add_argument(
    "--sim",
    choices=("xsim", "verilator"),
    default="verilator",
    help="Simulator to use (default: verilator).",
)
args = parser.parse_args()

import pytest
import itertools
import sys
from tensorflow import keras
from keras.layers import Input
from keras.models import Model, save_model
from keras.datasets import mnist
from keras.optimizers import Adam
from keras.utils import to_categorical
from qkeras.utils import load_qmodel
import numpy as np
import pprint
# import tensorflow as tf
#tf.keras.utils.set_random_seed(0)

from deepsocflow import *

SIM = args.sim

'''
Dataset
'''

NB_EPOCH = 2
BATCH_SIZE = 64
VALIDATION_SPLIT = 0.1
NB_CLASSES = 10

(x_train, y_train), (x_test, y_test) = mnist.load_data()

x_train = x_train.astype("float32")[..., np.newaxis] / 256.0
x_test = x_test.astype("float32")[..., np.newaxis] / 256.0

print(f"train.shape: {x_train.shape}, test.shape: {x_test.shape}")
print("labels[0:10]: ", y_train[0:10])

y_train = to_categorical(y_train, NB_CLASSES)
y_test = to_categorical(y_test, NB_CLASSES)
input_shape = x_train.shape[1:]


'''
Define Model
'''
sys_bits = SYS_BITS(x=4, k=4, b=16)

from mnist_model import UserModel  # noqa: E402  (model definition, also used by evaluate_mnist.py)

x = x_in =  Input(input_shape, name="input")
user_model = UserModel(sys_bits=sys_bits, x_int_bits=0)
x = user_model(x_in)

model = Model(inputs=[x_in], outputs=[x])


'''
Train Model
'''

model.compile(loss="categorical_crossentropy", optimizer=Adam(learning_rate=0.0001), metrics=["accuracy"])
history = model.fit(
        x_train, 
        y_train, 
        batch_size=BATCH_SIZE,
        epochs=NB_EPOCH, 
        initial_epoch=1, 
        verbose=True,
        validation_split=VALIDATION_SPLIT)



'''
Save & Reload
'''

save_model(model, "mnist.h5")
loaded_model = load_qmodel("mnist.h5")

score = loaded_model.evaluate(x_test, y_test, verbose=0)
print(f"Test loss:{score[0]}, Test accuracy:{score[1]}")



'''
Specify Hardware
'''
hw = Hardware (                          # Alternatively: hw = Hardware.from_json('hardware.json')
        processing_elements = (8, 24), # (rows, columns) of multiply-add units
        frequency_mhz       = 100,             # 100 MHz target for Artix-7
        bits_input          = 4,
        bits_weights        = 4,
        bits_sum            = 20,
        bits_bias           = 16,
        max_batch_size      = 64,              # Avoids Verilator zero-width cast bugs
        max_channels_in     = 256,
        max_kernel_size     = 9,               # was 7 upstream; must be > largest kernel (7x7)
        max_image_size      = 64,
        max_n_bundles       = 16,
        ram_weights_depth   = 256,
        ram_edges_depth     = 1024,
        axi_width           = 32,              # 32-bit AXI for MicroBlaze
        config_baseaddr     = "40000000",      # Base address matching your Vivado Address Editor
        target_cpu_int_bits = 32,              # MicroBlaze 32-bit architecture
        valid_prob          = 1,
        ready_prob          = 1,
        data_dir            = 'vectors',
)

hw.export_json()
hw = Hardware.from_json('hardware.json')
hw.export() # Generates config_hw.svh, config_hw.tcl

'''
VERIFY & EXPORT
'''
export_inference(loaded_model, hw, batch_size=1)
# verify_inference(loaded_model, hw, SIM=SIM)  # Uncomment only if running full Verilator testbench

d_perf = predict_model_performance(hw)
pp = pprint.PrettyPrinter(indent=4)
print("Predicted Performance:")
pp.pprint(d_perf)
