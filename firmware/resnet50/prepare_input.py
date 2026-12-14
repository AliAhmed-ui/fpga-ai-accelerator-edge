"""Prepare a ResNet-50 DDR image from the locally cached CIFAR-10 test set."""

import argparse
from pathlib import Path
import pickle
import secrets
import zlib

ROOT = Path(__file__).resolve().parent
TEST_BATCH = Path.home() / ".keras/datasets/cifar-10-batches-py/test_batch"
IMAGE_SIZE = 32
CHANNELS = 3
TILE_ROWS = 8
HALO_ROWS = 4
PACKED_INPUT_BYTES = 2304


def pack_image(planar_rgb):
    if len(planar_rgb) != CHANNELS * IMAGE_SIZE**2:
        raise ValueError("Expected a 32×32 CIFAR-10 RGB image")
    # The exporter normalizes by 256, then quantizes to signed Q0.3.
    quantized = [min(round(pixel / 32), 7) for pixel in planar_rgb]
    words = []
    for tile_start in range(0, IMAGE_SIZE, TILE_ROWS):
        for column in range(IMAGE_SIZE):
            for channel in range(CHANNELS):
                channel_offset = channel * IMAGE_SIZE**2
                for row in range(tile_start, tile_start + TILE_ROWS + HALO_ROWS):
                    pixel_index = channel_offset + row * IMAGE_SIZE + column
                    words.append(quantized[pixel_index] if row < IMAGE_SIZE else 0)
    # The accelerator reads the low nibble first.
    return bytes(low | (high << 4) for low, high in zip(words[::2], words[1::2]))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--golden", action="store_true", help="use the bundled reference image")
    selection.add_argument("--sample", type=int, help="use a specific CIFAR-10 test index")
    args = parser.parse_args()

    payload = (ROOT / "model/wbx.bin").read_bytes()
    if args.golden:
        index, label = 0, 3
    else:
        if not TEST_BATCH.is_file():
            parser.error(f"CIFAR-10 test batch missing at {TEST_BATCH}. Use --golden for the bundled image.")
        with TEST_BATCH.open("rb") as batch_file:
            batch = pickle.load(batch_file, encoding="bytes")
        labels = batch[b"labels"]
        index = secrets.randbelow(len(labels)) if args.sample is None else args.sample
        if not 0 <= index < len(labels):
            parser.error(f"sample index must be between 0 and {len(labels) - 1}")
        label = labels[index]
        packed = pack_image(bytes(batch[b"data"][index]))
        payload = payload[:-PACKED_INPUT_BYTES] + packed

    args.output.write_bytes(payload)
    # Read by XSDB and passed to the firmware alongside the payload.
    print(index, label, f"0x{zlib.crc32(payload):08X}")


if __name__ == "__main__":
    main()
