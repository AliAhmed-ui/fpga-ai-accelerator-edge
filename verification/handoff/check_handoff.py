"""Check the firmware's pass hand-over code on the PC against the exporter's golden vectors.

ResNet-18 and ResNet-50 run as four passes of the 16-bundle engine. Between passes
main.c re-tiles one tensor for the next pass's first bundle (handoff.h). This script
compiles the real handoff.h of each model with the host gcc, feeds it the golden
tensor at each pass boundary, and compares the result byte for byte with the
exporter's tiled input of the next bundle ({b+1}_x_sim.bin).

    python3 verification/handoff/check_handoff.py

Needs only gcc and Python 3 (no FPGA, no Vitis).
"""

from pathlib import Path
import re
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
LAYOUT = ("n", "h", "w", "ci", "l", "x_pad", "cm", "cm_p0", "xp_words")  # XLayout order in pass_impl.h

# model -> (hand-over function, last bundle of passes 1-3)
MODELS = {
    "resnet18": ("retile", (5, 10, 15)),
    "resnet50": ("nhwc", (14, 30, 46)),
}


def bundle_rows(config_fw):
    rows = re.findall(r"^   \{.*\},?$", config_fw.read_text(), flags=re.M)

    def field(row, name):
        return int(re.search(rf"\.{name}=\s*(-?\d+)", row).group(1))

    return [{name: field(r, name) for name in LAYOUT} for r in rows]


def layout_args(row):
    return [str(row[name]) for name in LAYOUT]


def main():
    failures = 0
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        for model, (mode, boundaries) in MODELS.items():
            exe = tmp / f"handoff_{model}"
            define = "-DHAVE_RETILE" if mode == "retile" else "-DHAVE_TILE_NHWC"
            subprocess.run(["gcc", "-std=gnu11", "-O2", "-Wall", define,
                            "-I", REPO / "firmware" / model / "src", HERE / "handoff_host.c", "-o", exe],
                           check=True)
            export = REPO / "models" / model / "export"
            rows = bundle_rows(export / "config_fw.h")
            vectors = export / "vectors"
            for b in boundaries:
                expected = (vectors / f"{b + 1}_x_sim.bin").read_bytes()
                out = tmp / f"{model}_{b}.bin"
                if mode == "nhwc":
                    args = [exe, "nhwc", *layout_args(rows[b + 1]), vectors / f"{b}_y_nhwc_exp.txt"]
                else:
                    args = [exe, "retile", *layout_args(rows[b]), *layout_args(rows[b + 1]), vectors / f"{b}_x_sim.bin"]
                subprocess.run([*args, out, str(len(expected))], check=True)
                got = out.read_bytes()
                mismatches = sum(a != e for a, e in zip(got, expected)) + abs(len(got) - len(expected))
                status = "PASS" if mismatches == 0 else "FAIL"
                failures += mismatches != 0
                print(f"{model}: b{b} -> b{b + 1} ({mode}, {len(expected)} bytes): "
                      f"{mismatches} mismatching bytes  {status}")
    print("ALL PASS" if failures == 0 else f"{failures} boundary check(s) FAILED")
    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main())
