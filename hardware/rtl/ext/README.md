# Third-party RTL used inside the accelerator

Distributed with CGRA4ML and kept unchanged, except for one comment reworded in `axi_crossbar_addr.sv` (no code
change). Copyright headers are preserved in every file that has one.

- Alex Forencich (MIT): `alex_axi_dma_rd.sv`, `alex_axi_dma_wr.sv`, `alex_axilite_ram.sv`, `alex_axilite_rd.sv`,
  `alex_axilite_wr.sv`, `alex_axis_adapter.sv`, `alex_axis_register.v`, `alex_axis_pipeline_register.v`, `arbiter.sv`,
  `priority_encoder.sv`, `axi_axil_adapter*.v`, `axi_crossbar*.sv`, `axi_register_*.sv`.
- Gisselquist Technology / ZipCPU wb2axip (Apache-2.0): `axi_addr.v`.
- No individual header (see [THIRD_PARTY_NOTICES.md](../../../THIRD_PARTY_NOTICES.md#files-without-an-individual-license-header)):
  `alex_axis_adapter_any.sv`, `dual_port_sram.sv`, `ram_read_wider.sv`, `xilinx_sdp.sv`, `xilinx_spwf.v`.
