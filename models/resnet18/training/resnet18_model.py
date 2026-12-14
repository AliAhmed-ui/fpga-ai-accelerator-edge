import sys
# deepsocflow: pip install -e third_party/cgra4ml (see BUILD.md)
from tensorflow import keras
from deepsocflow import *

NB_CLASSES = 10
sys_bits = SYS_BITS(x=4, k=4, b=16)

def init():
    return keras.initializers.RandomNormal(stddev=0.12)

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

        filters = 64
        self.b1 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b2 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )
        self.b3 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b4 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )

        filters = 128
        self.b5 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=1, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b6 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b7 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )
        self.b8 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b9 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )

        filters = 256
        self.b10 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=1, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b11 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b12 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )
        self.b13 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b14 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )

        filters = 512
        self.b15 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=1, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b16 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b17 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0)
        )
        self.b18 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0))
        )
        self.b19 = XBundle(
            core=XConvBN(
                k_int_bits=0, b_int_bits=0, filters=filters, kernel_size=3, strides=1,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            add_act=XActivation(sys_bits=sys_bits, o_int_bits=0, type='relu', slope=0),
            pool=XPool(
                type='avg', pool_size=2, strides=2, padding='same',
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            flatten=True
        )

        self.b20 = XBundle(
            core=XDense(
                k_int_bits=0, b_int_bits=0, units=NB_CLASSES, use_bias=False,
                kernel_initializer=init(),
                act=XActivation(sys_bits=sys_bits, o_int_bits=0, type=None)),
            softmax=True
        )

    def call(self, x):
        x = self.input_quant_layer(x)

        x = self.b0(x)
        x_skip = x
        x = self.b1(x)
        x = self.b2(x, x_skip)
        x_skip = x
        x = self.b3(x)
        x = self.b4(x, x_skip)

        x_skip = x
        x_skip = self.b5(x_skip)
        x = self.b6(x)
        x = self.b7(x, x_skip)
        x_skip = x
        x = self.b8(x)
        x = self.b9(x, x_skip)

        x_skip = x
        x_skip = self.b10(x_skip)
        x = self.b11(x)
        x = self.b12(x, x_skip)
        x_skip = x
        x = self.b13(x)
        x = self.b14(x, x_skip)

        x_skip = x
        x_skip = self.b15(x_skip)
        x = self.b16(x)
        x = self.b17(x, x_skip)
        x_skip = x
        x = self.b18(x)
        x = self.b19(x, x_skip)

        x = self.b20(x)
        return x
