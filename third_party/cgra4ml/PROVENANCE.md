# CGRA4ML in this repository

Upstream: <https://github.com/KastnerRG/cgra4ml> (Apache-2.0, see [LICENSE](LICENSE), [CITATION.cff](CITATION.cff)).
`README.md` and `pyproject.toml` are the upstream files.

| Path | Contents | Status |
|---|---|---|
| `deepsocflow/__init__.py`, `deepsocflow/py/` | Python package: QKeras layers (`XBundle`, `XConvBN`, …), dataflow model, `Hardware`, export (`export_inference`) and verification (`verify_inference`) | unmodified |
| `deepsocflow/c/` | reference C runtime (`runtime.h`), simulation driver, Zynq example | unmodified |
| `deepsocflow/firebridge/` | register/memory access wrappers for firmware and simulation | unmodified |
| `upstream_rtl_reference/` | upstream `axi_cgra4ml.v` and `dma_controller.sv`, for diffing against `hardware/rtl/cgra4ml/` | unmodified |

The files were copied from a local clone of the upstream repository taken in August 2026; the clone carried no Git
metadata, so the exact upstream commit is not known. The framework's RTL tree, test benches and example notebooks are
not vendored: the deployed RTL is in `hardware/rtl/`, and the Verilator flow (`Hardware.simulate`) expects the upstream
`deepsocflow/rtl` and `deepsocflow/test/sv` folders next to this package; see
[verification/README.md](../../verification/README.md#rtl-simulation-verilator).

Install for training/export: `pip install -e third_party/cgra4ml` (requires Python 3.11.5, as pinned upstream).
