"""4-bit ResNet-50 (bottleneck blocks 3-4-6-3) for CIFAR-10 on the 8x24 CGRA.

Same recipe as FYP/resnet18/resnet18_model.py: the 7x7 stride-2 stem and the
3x3 stride-2 max-pool bring 32x32 down to 8x8, and every stage stays at 8x8
(the engine processes 8 rows per block). Global 8x8 average pooling feeds the
dense head.

Bundle order (= call order = index in config_fw.h), 54 bundles:
  b0                 stem conv 7x7 64 + max-pool
  per block          [projection 1x1 (first block of a stage only)],
                     a 1x1 relu, b 3x3 relu, c 1x1 + residual add + relu
  stage 1 (64/256)   b1-b10      block outputs b4,  b7,  b10
  stage 2 (128/512)  b11-b23     block outputs b14, b17, b20, b23
  stage 3 (256/1024) b24-b42     block outputs b27, ..., b42
  stage 4 (512/2048) b43-b52     block outputs b46, b49, b52 (+ avg-pool, flatten)
  b53                dense 2048 -> 10, softmax

Every tensor read by two bundles (block outputs, the stem output) is read by
1x1 bundles only, so the runtime's first-consumer tiling is always right.
"""

import sys
# deepsocflow: pip install -e third_party/cgra4ml (see BUILD.md)
from tensorflow import keras
from deepsocflow import *

NB_CLASSES = 10
STAGES = [(64, 3), (128, 4), (256, 6), (512, 3)]   # (bottleneck width, blocks); output = 4 x width
EXPANSION = 4
N_BUNDLES = 54
DENSE = N_BUNDLES - 1
sys_bits = SYS_BITS(x=4, k=4, b=16)


def init():
    return keras.initializers.RandomNormal(stddev=0.12)


def conv(sys_bits, filters, kernel_size, relu):
    return XConvBN(
        k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=kernel_size, strides=1,
        kernel_initializer=init(),
        act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu' if relu else None, slope=0))


def layout():
    """Yields (kind, filters, kernel) per bundle b1..b52 in call order."""
    for s, (width, blocks) in enumerate(STAGES):
        for blk in range(blocks):
            if blk == 0:
                yield 'proj', width * EXPANSION, 1
            yield 'a', width, 1
            yield 'b', width, 3
            yield 'c', width * EXPANSION, 1


@keras.saving.register_keras_serializable()
class UserModel(XModel):
    def __init__(self, sys_bits, x_int_bits, *args, **kwargs):
        super().__init__(sys_bits, x_int_bits, *args, **kwargs)

        self.b0 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=64, kernel_size=7, strides=2,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)),
            pool=XPool(
                type='max', pool_size=3, strides=2, padding='same',
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None))
        )

        self.kinds = ['stem']
        for i, (kind, filters, kernel) in enumerate(layout(), start=1):
            last = i == DENSE - 1
            if kind == 'c':
                bundle = XBundle(
                    core=conv(sys_bits, filters, kernel, relu=False),
                    add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0),
                    pool=XPool(
                        type='avg', pool_size=8, strides=8, padding='same',
                        act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)) if last else None,
                    flatten=last)
            else:
                bundle = XBundle(core=conv(sys_bits, filters, kernel, relu=kind != 'proj'))
            setattr(self, f"b{i}", bundle)
            self.kinds.append(kind)
        assert len(self.kinds) == DENSE

        setattr(self, f"b{DENSE}", XBundle(
            core=XDense(
                k_int_bits=0, b_int_bits=0, units=NB_CLASSES, use_bias=False,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            softmax=True
        ))

    def bundle(self, i):
        return getattr(self, f"b{i}")

    def call(self, x):
        x = self.input_quant_layer(x)
        x = self.b0(x)
        shortcut = x
        for i in range(1, DENSE):
            kind = self.kinds[i]
            if kind == 'proj':
                shortcut = self.bundle(i)(x)
            elif kind == 'a':
                y = self.bundle(i)(x)
            elif kind == 'b':
                y = self.bundle(i)(y)
            else:
                x = shortcut = self.bundle(i)(y, shortcut)
        return self.bundle(DENSE)(x)
