# CIFAR-10 test image viewer

A small desktop tool to look at any CIFAR-10 test image by its number (0-9999). The board's UART output names the
test image it classified (for example `CIFAR-10 test image #4788. Predicted: frog`); type that number here to see the
picture and its true class. The arrow buttons step to the previous/next image.

```sh
python3 tools/cifar10_image_viewer/showimage.py
```

Needs Python 3 with Tkinter (`sudo apt install python3-tk` on Ubuntu) and the CIFAR-10 test set, either:

- `cifar-10-python.tar.gz` (from <https://www.cs.toronto.edu/~kriz/cifar.html>) placed in this folder, or
- the copy Keras downloads to `~/.keras/datasets/cifar-10-batches-py/` (the training and run scripts use the same one).

The dataset is not included in the repository (170 MB, third-party).
