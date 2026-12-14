#!/usr/bin/env python3
"""Show a CIFAR-10 test image by its number (0-9999).

Reads the test set from cifar-10-python.tar.gz if it sits next to this script,
otherwise from the copy Keras downloads to ~/.keras/datasets (used by the
training scripts). Nothing needs to be extracted.
Run: python3 showimage.py
"""

import pickle
import tarfile
import tkinter as tk
from pathlib import Path

ARCHIVE = Path(__file__).resolve().parent / "cifar-10-python.tar.gz"
KERAS_BATCH = Path.home() / ".keras/datasets/cifar-10-batches-py/test_batch"
CLASSES = ["airplane", "automobile", "bird", "cat", "deer",
           "dog", "frog", "horse", "ship", "truck"]
ZOOM = 10  # 32x32 pixels shown as 320x320


def load_test_set():
    # The official CIFAR-10 python release is a pickle file.
    if ARCHIVE.is_file():
        with tarfile.open(ARCHIVE) as archive:
            with archive.extractfile("cifar-10-batches-py/test_batch") as batch_file:
                batch = pickle.load(batch_file, encoding="bytes")
    elif KERAS_BATCH.is_file():
        with KERAS_BATCH.open("rb") as batch_file:
            batch = pickle.load(batch_file, encoding="bytes")
    else:
        raise FileNotFoundError(f"CIFAR-10 not found: put cifar-10-python.tar.gz next to this script ({ARCHIVE}) "
                                f"or download it with Keras ({KERAS_BATCH})")
    return batch[b"data"], batch[b"labels"]


def to_photo(row):
    """CIFAR-10 stores R, G, B planes of 32x32; Tk wants a PPM (RGB per pixel)."""
    planes = bytes(row)
    pixels = bytearray()
    for i in range(32 * 32):
        pixels += bytes((planes[i], planes[1024 + i], planes[2048 + i]))
    photo = tk.PhotoImage(data=b"P6 32 32 255\n" + bytes(pixels), format="PPM")
    return photo.zoom(ZOOM)


class Viewer:
    def __init__(self, root, data, labels):
        self.data, self.labels = data, labels
        root.title("CIFAR-10 test image viewer")
        root.resizable(False, False)

        controls = tk.Frame(root, padx=10, pady=10)
        controls.pack()
        tk.Label(controls, text=f"Image number (0-{len(labels) - 1}):").pack(side=tk.LEFT)
        self.entry = tk.Entry(controls, width=8, font=("TkDefaultFont", 14))
        self.entry.pack(side=tk.LEFT, padx=6)
        self.entry.bind("<Return>", lambda _event: self.show())
        tk.Button(controls, text="Show", command=self.show).pack(side=tk.LEFT)
        tk.Button(controls, text="◀", command=lambda: self.step(-1)).pack(side=tk.LEFT, padx=(10, 0))
        tk.Button(controls, text="▶", command=lambda: self.step(1)).pack(side=tk.LEFT)

        self.image = tk.Label(root, width=32 * ZOOM, height=32 * ZOOM, bg="#222")
        self.image.pack(padx=10)
        self.caption = tk.Label(root, font=("TkDefaultFont", 16, "bold"), pady=10)
        self.caption.pack()

        self.entry.insert(0, "0")
        self.show()
        self.entry.focus_set()

    def show(self):
        text = self.entry.get().strip()
        if not text.isdigit() or int(text) >= len(self.labels):
            self.caption.config(text=f"Enter a number from 0 to {len(self.labels) - 1}", fg="red")
            return
        index = int(text)
        self.photo = to_photo(self.data[index])  # keep a reference so Tk does not drop it
        label = self.labels[index]
        self.image.config(image=self.photo, width=32 * ZOOM, height=32 * ZOOM)
        self.caption.config(text=f"#{index}: {CLASSES[label]} (class {label})", fg="black")
        self.entry.select_range(0, tk.END)

    def step(self, delta):
        text = self.entry.get().strip()
        index = int(text) if text.isdigit() else 0
        index = (index + delta) % len(self.labels)
        self.entry.delete(0, tk.END)
        self.entry.insert(0, str(index))
        self.show()


def main():
    data, labels = load_test_set()
    root = tk.Tk()
    Viewer(root, data, labels)
    root.mainloop()


if __name__ == "__main__":
    main()
