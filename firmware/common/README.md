# Shared firmware

- `runtime.h`: byte-identical in all three applications. CGRA4ML's C runtime (Apache-2.0) with our additions:
  `WEIGHTS_BASEADDR` (weights read from a separate memory), `last_bundle_raw` (raw last-layer accumulators for argmax),
  `trace_printf` UART trace (off unless `RUNTIME_TRACE` is defined), and `xil_printf` output. Note: this file has CRLF
  line endings, kept as deployed.
- `ddr2_multipass/`: shared by ResNet-18 and ResNet-50 (byte-identical in both original projects). It holds the DDR2 platform
  header, the CPU→DMA address translation, the per-pass config selector and the four pass translation units.

Builds add include paths in this order: model `src/`, `common/ddr2_multipass/` (ResNets only), `common/`.
