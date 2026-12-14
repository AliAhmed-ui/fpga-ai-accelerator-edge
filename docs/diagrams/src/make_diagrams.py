"""Generate the SVG diagrams in docs/diagrams/ (python3 docs/diagrams/src/make_diagrams.py).

Every block and connection is taken from the implementation:
hardware/block_design/*_bd.tcl (cells, interfaces, address map), hardware/rtl/cgra4ml/*
(engine), firmware/*/src (software flow), models/*/training and firmware/*/split_config.py.
"""

from pathlib import Path

from svg import Svg

OUT = Path(__file__).resolve().parents[1]


def legend_std(d, y):
    d.legend(24, y, [("box", "cpu", "MicroBlaze / software"), ("box", "accel", "CGRA4ML accelerator"),
                     ("box", "mem", "memory"), ("box", "ic", "interconnect"), ("box", "ext", "off-chip"),
                     ("line", "data", "AXI4 data"), ("line", "ctrl", "AXI4-Lite control")])


# --------------------------------------------------------------------------- 1
def system_architecture():
    d = Svg(1040, 660, "DDR2 SoC used for ResNet-18 and ResNet-50 on the Nexys A7-100T")
    d.text(520, 30, "FPGA system architecture: MicroBlaze + CGRA4ML + MIG DDR2 (ResNet-18 / ResNet-50)", 17, "bold")
    d.text(520, 50, "Artix-7 XC7A100T on Digilent Nexys A7-100T  ·  all logic clocked by MIG ui_clk ≈ 81.25 MHz", 12, color="#475569")
    d.group(20, 64, 1000, 460, "FPGA (xc7a100tcsg324-1)")

    d.box(40, 100, 170, 140, "microblaze_0", ["MicroBlaze v11, 32-bit", "barrel shift, HW mul/div,", "pattern compare", "16 KB D-cache configured,", "disabled by firmware"], "cpu", line_size=10.5)
    d.box(100, 270, 110, 60, "LMB BRAM", ["128 KB · 0x0"], "mem", line_size=10.5)
    d.box(40, 420, 170, 60, "mdm_1", ["MicroBlaze debug"], "ic", line_size=10.5)
    d.box(275, 100, 135, 140, "smartconnect_1", ["1 SI → 4 MI", "CPU peripheral bus"], "ic", line_size=10.5)
    d.box(470, 90, 180, 210, "axi_cgra4ml_0", ["8 × 24 PE array", "4-bit × 4-bit MACs", "20-bit accumulators", "registers @ 0x4000_0000", "3 internal AXI DMAs:", "pixel, weights, output"], "accel", line_size=10.5)
    d.box(470, 330, 180, 55, "BRAM 64 KB", ["0xC000_0000 (not used)"], "mem", line_size=10.5)
    d.box(470, 410, 180, 55, "axi_uartlite_0", ["115200 8N1 · 0xC001_0000"], "ic", line_size=10.5)
    d.box(745, 110, 115, 50, "fifo_pixel", ["512-deep read"], "ic", line_size=10.5)
    d.box(745, 190, 115, 50, "fifo_weights", ["512-deep read FIFO"], "ic", line_size=10.5)
    d.box(690, 360, 140, 60, "clk_wiz_1", ["100 MHz → 200 MHz"], "ic", line_size=10.5)
    d.box(885, 100, 125, 200, "smartconnect_ddr", ["5 SI → 1 MI", "SI: pixel, weights,", "output, CPU (via", "smartconnect_1),", "CPU D-cache port"], "ic", line_size=10.5)
    d.box(885, 330, 125, 120, "mig_7series_0", ["DDR2 controller", "4:1 PHY", "ui_clk ≈ 81.25 MHz"], "mem", line_size=10.5)

    d.box(40, 555, 170, 55, "USB-JTAG", ["xsdb: bitstream, ELF, model"], "ext", line_size=10.5)
    d.box(470, 555, 180, 55, "USB-UART", ["results to host PC"], "ext", line_size=10.5)
    d.box(820, 550, 200, 65, "DDR2 SDRAM 128 MB", ["CPU view 0xC800_0000", "CGRA DMA view 0x8000_0000"], "ext", line_size=10.5)

    d.line([(210, 150), (275, 150)], "data", label="M_AXI_DP")
    d.line([(155, 240), (155, 270)], "data", both=True)
    d.line([(70, 420), (70, 240)], "ctrl", label="debug", label_dy=0, label_anchor="end")
    d.line([(410, 130), (470, 130)], "ctrl", label="s_axil")
    d.line([(360, 240), (360, 357), (470, 357)], "data")
    d.line([(300, 240), (300, 437), (470, 437)], "ctrl")
    d.line([(410, 220), (440, 220), (440, 315), (870, 315), (870, 285), (885, 285)], "data", label="CPU → DDR2", label_at=0.75)
    d.line([(650, 135), (745, 135)], "data", label="m_axi_pixel", label_dy=-6)
    d.line([(650, 215), (745, 215)], "data", label="m_axi_weights", label_dy=-6)
    d.line([(860, 135), (885, 135)], "data")
    d.line([(860, 215), (885, 215)], "data")
    d.line([(650, 275), (872, 275), (872, 255), (885, 255)], "data", label="m_axi_output", label_at=0.25)
    d.line([(947, 300), (947, 330)], "data")
    d.line([(830, 390), (885, 390)], "clk", label="sys_clk", label_dy=-6)
    d.line([(125, 480), (125, 555)], "data", both=True)
    d.line([(560, 465), (560, 555)], "data", both=True)
    d.line([(947, 450), (947, 555)], "data", both=True)
    d.legend(24, 645, [("box", "cpu", "MicroBlaze"), ("box", "accel", "CGRA4ML accelerator"), ("box", "mem", "memory"), ("box", "ic", "interconnect"), ("box", "ext", "off-chip"), ("line", "data", "AXI4 data"), ("line", "ctrl", "AXI4-Lite / debug"), ("line", "clk", "clock")])
    return d


# --------------------------------------------------------------------------- 1b
def system_bram():
    d = Svg(1040, 560, "BRAM SoC used for the 4-bit CNN (MNIST)")
    d.text(520, 30, "FPGA system architecture: MicroBlaze + CGRA4ML + on-chip BRAM (CNN-4BIT / MNIST)", 17, "bold")
    d.text(520, 50, "100 MHz from clk_wiz_1  ·  minimal MicroBlaze (no cache, no HW multiplier/divider/barrel shifter)", 12, color="#475569")
    d.group(20, 64, 1000, 430, "FPGA (xc7a100tcsg324-1)")
    d.box(40, 90, 160, 90, "microblaze_0", ["MicroBlaze v11, minimal", "LMB 128 KB @ 0x0"], "cpu", line_size=10.5)
    d.box(40, 220, 160, 60, "mdm_1 · clk_wiz_1", ["JTAG debug · 100 MHz"], "ic", line_size=10.5)
    d.box(250, 90, 160, 110, "smartconnect_1", ["2 SI → 4 MI", "SI: CPU M_AXI_DP,", "CGRA m_axi_output"], "ic", line_size=10.5)
    d.box(440, 90, 120, 50, "axi_uartlite_0", ["0xC001_0000"], "ic", title_size=12, line_size=10.5)
    d.box(580, 115, 170, 60, "axi_bram_ctrl_1", ["CPU + output DMA"], "ic", line_size=10.5)
    d.box(820, 115, 180, 60, "axi_bram_ctrl_w_mb", ["CPU writes weights"], "ic", line_size=10.5)
    d.box(580, 230, 170, 100, "Shared BRAM 64 KB", ["0xC000_0000, dual port", "Memory_st: biases, x,", "out/add buffers, OCM"], "mem", line_size=10.5)
    d.box(820, 230, 180, 100, "Weights BRAM 16 KB", ["0xC002_0000, dual port", "private read path for", "the weights DMA"], "mem", line_size=10.5)
    d.box(580, 385, 170, 60, "axi_bram_ctrl_0", ["via smartconnect_0"], "ic", line_size=10.5)
    d.box(820, 385, 180, 60, "axi_bram_ctrl_w_dma", ["weights DMA port"], "ic", line_size=10.5)
    d.box(250, 360, 160, 110, "axi_cgra4ml_0", ["8 × 24 PEs", "registers @ 0x4000_0000", "3 AXI DMAs"], "accel", line_size=10.5)

    d.line([(200, 135), (250, 135)], "data", label="M_AXI_DP")
    d.line([(410, 115), (440, 115)], "ctrl")
    d.line([(410, 155), (570, 155), (580, 155)], "data")
    d.line([(410, 185), (800, 185), (800, 150), (820, 150)], "data")
    d.line([(370, 200), (370, 360)], "ctrl", label="s_axil", label_dy=0, label_anchor="start", label_at=0.45)
    d.line([(290, 360), (290, 200)], "data", label="m_axi_output", label_dy=0, label_anchor="end", label_at=0.45)
    d.line([(665, 175), (665, 230)], "data", label="port B", label_dy=0, label_anchor="start")
    d.line([(910, 175), (910, 230)], "data", label="port A", label_dy=0, label_anchor="start")
    d.line([(665, 385), (665, 330)], "data", label="port A", label_dy=0, label_anchor="start")
    d.line([(910, 385), (910, 330)], "data", label="port B", label_dy=0, label_anchor="start")
    d.line([(410, 400), (580, 400)], "data", label="m_axi_pixel")
    d.line([(410, 455), (790, 455), (790, 415), (820, 415)], "data", label="m_axi_weights", label_at=0.4)
    d.text(520, 485, "The pixel and weights DMAs never share a read channel: sharing one in-order BRAM port deadlocked the engine.", 11, italic=True, color="#334155")
    legend_std(d, 540)
    return d

# --------------------------------------------------------------------------- 2
def integration():
    d = Svg(1040, 570, "MicroBlaze and accelerator integration")
    d.text(520, 30, "MicroBlaze ↔ accelerator integration: register interface and ping-pong output protocol", 17, "bold")
    d.text(520, 50, "dma_controller.sv registers (word index from CONFIG_BASEADDR 0x4000_0000) · runtime.h run() loop", 12, color="#475569")
    d.box(20, 75, 360, 315, "", [], "cpu")
    d.text(200, 98, "MicroBlaze software (runtime.h)", 13, "bold", color="#1d4ed8")
    steps = ["1 write 8-word config per bundle", "2 WEIGHTS_BASE, OCM_BASE[0/1],", "  N_BUNDLES_1", "3 START = 1",
             "4 poll DONE_WRITE[bank]", "5 read 20-bit sums from ocm[bank]:", "  pass sums, bias, requantize,",
             "  activation, residual, pool, re-tile", "6 DONE_READ[bank] = 1 (bank free)", "7 BUNDLE_DONE = 1 → next bundle",
             "8 last bundle: softmax + raw logits"]
    for i, t in enumerate(steps):
        d.text(36, 124 + i * 24, t, 11, anchor="start", mono=True, color="#1e3a8a")
    d.box(430, 75, 300, 315, "", [], "accel")
    d.text(580, 98, "axi_cgra4ml_0 · dma_controller", 13, "bold", color="#c2410c")
    regs = [("0x0", "START"), ("0x1-0x2", "DONE_READ[0..1]"), ("0x3-0x4", "DONE_WRITE[0..1]"), ("0x5-0x6", "OCM_BASE[0..1]"),
            ("0x7", "WEIGHTS_BASE"), ("0x8", "BUNDLE_DONE"), ("0x9", "N_BUNDLES_1"), ("0xA-0xC", "W/X/O_DONE (debug)"),
            ("16+8·b", "bundle b config, 256 bit")]
    for i, (a, n) in enumerate(regs):
        d.text(448, 128 + i * 29, a, 11, anchor="start", mono=True, color="#9a3412")
        d.text(530, 128 + i * 29, n, 11, anchor="start", mono=True, color="#7c2d12")
    d.box(790, 75, 230, 110, "Weights DMA", ["AXI4 read from WEIGHTS_BASE", "per pass and iteration"], "accel", line_size=10.5)
    d.box(790, 200, 230, 80, "Pixel DMA", ["AXI4 read of the tiled input", "address from config RAM"], "accel", line_size=10.5)
    d.box(790, 295, 230, 95, "Output DMA", ["AXI4 write of one tile", "to ocm[bank]; status sets", "DONE_WRITE[bank]"], "accel", line_size=10.5)
    d.line([(380, 150), (430, 150)], "ctrl", label="write")
    d.line([(430, 220), (380, 220)], "ctrl", label="read")
    d.line([(730, 130), (790, 130)], "data")
    d.line([(730, 240), (790, 240)], "data")
    d.line([(730, 340), (790, 340)], "data")
    d.box(20, 415, 1000, 130, "", [], "note")
    d.text(40, 441, "Ping-pong buffers ocm[0] / ocm[1] (inside Memory_st, in BRAM or DDR2)", 12.5, "bold", anchor="start")
    for i, t in enumerate(["The output DMA writes tile k into ocm[k mod 2] only after the CPU has set DONE_READ for that bank. It clears the flag,",
                           "writes the tile and raises DONE_WRITE when the AXI write response returns. The CPU post-processes one bank while the",
                           "engine fills the other, so MAC work and software post-processing overlap. The CGRA performs only multiply-accumulates;",
                           "everything else in the network runs on the MicroBlaze, which is why the soft CPU bounds end-to-end latency (results/)."]):
        d.text(40, 466 + i * 19, t, 11.5, anchor="start", color="#334155")
    return d

# --------------------------------------------------------------------------- 3
def cgra_engine():
    d = Svg(1040, 520, "CGRA4ML engine internals")
    d.text(520, 30, "CGRA processing architecture (axi_cgra4ml.v, generated by CGRA4ML; deployed configuration)", 17, "bold")
    d.text(520, 50, "ROWS 8 · COLS 24 · X_BITS 4 · K_BITS 4 · Y_BITS 20 · KH_MAX 9 · CI_MAX 256 · XH/XW_MAX 64 · MAX_N_BUNDLES 16 · AXI 32-bit",
           12, color="#475569", mono=True)
    d.group(20, 66, 1000, 430, "axi_cgra4ml (top)")
    d.box(40, 100, 160, 70, "AXIL2RAM", ["alex_axilite_ram", "AXI4-Lite → reg bus"], "ic", line_size=10.5)
    d.box(40, 200, 160, 150, "CONTROLLER", ["dma_controller.sv", "13 registers", "16 × 256-bit config RAM", "W / X / O sequencers", "ping-pong logic"], "accel", line_size=10.5)
    d.box(240, 100, 150, 60, "WEIGHTS_DMA", ["alex_axi_dma_rd"], "ic", line_size=10.5)
    d.box(240, 200, 150, 60, "PIXEL_DMA", ["alex_axi_dma_rd"], "ic", line_size=10.5)
    d.box(240, 400, 150, 60, "OUT_DMA", ["alex_axi_dma_wr"], "ic", line_size=10.5)

    d.group(420, 90, 580, 390, "ENGINE (dnn_engine.v)")
    d.box(440, 120, 180, 80, "WEIGHTS_ROTATOR", ["axis_weight_rotator.sv", "double-buffered RAM", "per column (depth 256)"], "accel", line_size=10.5)
    d.box(440, 220, 180, 80, "PIXELS", ["axis_pixels.sv", "8-row window + halo", "rows (KH_MAX/2 = 4)"], "accel", line_size=10.5)
    d.box(640, 165, 90, 70, "SYNC", ["axis_sync", "valid/ready"], "ic", line_size=10.5)
    d.box(750, 120, 230, 200, "PROC_ENGINE", ["proc_engine.sv", "8 rows × 24 columns = 192 PEs", "pixel → row, weight → column", "4b × 4b multiply (LUTs, 0 DSP)", "20-bit accumulate", "left-neighbour shift chain", "combines kernel columns"], "accel", line_size=10.5)
    d.box(750, 350, 230, 70, "DW (width adapter)", ["alex_axis_adapter_any", "8 × 20-bit → 32-bit stream"], "ic", line_size=10.5)
    d.box(440, 355, 180, 60, "SKID_Y", ["skid_buffer.sv", "(also SKID_X, SKID_W on inputs)"], "ic", line_size=10)

    d.line([(120, 170), (120, 200)], "ctrl")
    d.text(30, 120, "", 1)
    d.line([(5, 150), (40, 150)], "ctrl")
    d.text(8, 143, "s_axil", 10, anchor="start", color="#1d4ed8")
    d.line([(200, 230), (240, 130)], "ctrl", label="descriptor")
    d.line([(200, 250), (240, 230)], "ctrl")
    d.line([(200, 330), (220, 330), (220, 415), (240, 415)], "ctrl")
    d.line([(390, 130), (440, 150)], "data", label="AXIS w")
    d.line([(390, 230), (440, 250)], "data", label="AXIS x")
    d.line([(620, 160), (640, 185)], "data")
    d.line([(620, 260), (640, 215)], "data")
    d.line([(730, 200), (750, 200)], "data")
    d.line([(865, 320), (865, 350)], "data")
    d.line([(750, 385), (620, 385)], "data")
    d.line([(440, 385), (415, 385), (415, 425), (390, 425)], "data", label="AXIS y", label_at=0.5, label_dy=0, label_anchor="start")
    d.line([(240, 450), (120, 450), (120, 350)], "ctrl", label="write status", label_at=0.5)
    d.line([(315, 100), (315, 75)], "data")
    d.line([(315, 200), (315, 175)], "data")
    d.line([(315, 460), (315, 500)], "data")
    d.text(325, 82, "m_axi_weights", 10.5, anchor="start")
    d.text(325, 184, "m_axi_pixel", 10.5, anchor="start")
    d.text(325, 496, "m_axi_output", 10.5, anchor="start")
    return d


# --------------------------------------------------------------------------- 4
def dataflow():
    d = Svg(1040, 580, "Pixel and weight data flow through the PE array")
    d.text(520, 30, "Input-pixel and weight data flow (one 3×3 convolution bundle)", 17, "bold")
    d.text(520, 50, "Rows = 8 output rows of an image block · columns = output channels × kernel columns · input channels and kernel rows summed over time",
           12, color="#475569")

    d.box(30, 80, 230, 130, "Activations in memory", ["4-bit, packed 2 per byte", "tiled per bundle:", "blocks of 8 rows + 4 halo rows", "split into passes of CM channels"], "mem", line_size=10.5)
    d.box(30, 240, 230, 130, "Weights in memory", ["4-bit, packed", "per pass and iteration:", "KH · CM weights per column", "(CM = ⌊256 / KH⌋, 85 for 3×3)"], "mem", line_size=10.5)
    d.box(300, 80, 170, 130, "Pixel streamer", ["axis_pixels.sv", "slides the 8-row", "window one kernel row", "per clock (KH rows)"], "accel", line_size=10.5)
    d.box(300, 240, 170, 130, "Weight rotator", ["axis_weight_rotator.sv", "fills one RAM bank while", "replaying the other for", "every input column"], "accel", line_size=10.5)

    # PE grid
    gx, gy, cw, rh = 565, 90, 18, 30
    d.add(f'<rect x="{gx - 10}" y="{gy - 10}" width="{24 * cw + 20}" height="{8 * rh + 20}" rx="8" fill="#fff7ed" stroke="#c2410c" stroke-width="1.6"/>')
    for r in range(8):
        for c in range(24):
            colour = ["#fed7aa", "#fdba74", "#fb923c"][c % 3]
            d.add(f'<rect x="{gx + c * cw}" y="{gy + r * rh}" width="{cw - 3}" height="{rh - 6}" rx="2" fill="{colour}" stroke="#9a3412" stroke-width="0.6"/>')
    d.text(gx + 25, gy + 8 * rh + 26, "192 PEs = 8 rows × 24 columns; 3×3: 3 columns per output channel → 8 in parallel", 11, anchor="start", color="#7c2d12")
    for r in range(8):
        d.text(gx - 16, gy + r * rh + 17, f"r{r}", 10, anchor="end", color="#7c2d12", mono=True)
    for k, lab in enumerate(["kw0", "kw1", "kw2"]):
        d.text(gx + k * cw + 7, gy - 16, lab, 9, color="#7c2d12", mono=True)
    d.text(gx + 3 * cw + 8, gy - 16, "… co0 | co1 | … | co7", 10, anchor="start", color="#7c2d12")

    d.line([(260, 145), (300, 145)], "data")
    d.line([(260, 305), (300, 305)], "data")
    d.line([(470, 145), (533, 145)], "data", label="8 pixels/clk", label_dy=-8, label_anchor="middle")
    d.line([(470, 305), (500, 305), (500, 390), (568, 390), (568, 343)], "data")
    d.text(580, 404, "24 weights per step, one per PE column", 10.5, anchor="start", color="#1f2937")

    d.box(30, 430, 470, 130, "", [], "note")
    d.text(46, 454, "Inside one PE (proc_engine.sv)", 12.5, "bold", anchor="start")
    for i, s in enumerate(["pixel register chain: column c sees column 0's pixel c clocks later",
                           "product = signed 4-bit pixel × signed 4-bit weight  → 8 bit (LUT logic)",
                           "acc (20 bit) = (sel_shift ? left neighbour's sum : product)",
                           "               + (bypass ? 0 : acc)   → no clear cycle needed",
                           "max |sum| per pass 147,456 < 2^19: the accumulator cannot overflow"]):
        d.text(46, 478 + i * 18, s, 10.5, anchor="start", mono=True, color="#7c2d12")

    d.box(530, 430, 480, 130, "", [], "note")
    d.text(546, 454, "Output path and what the CPU does next", 12.5, "bold", anchor="start")
    for i, s in enumerate(["finished column sums shift out → 32-bit AXI-Stream → output DMA",
                           "→ ping-pong ocm[bank] in memory (one tile per handshake)",
                           "MicroBlaze: add pass partial sums, + bias, requantize (shift/clip),",
                           "activation, residual add, pool, stride, re-tile as next bundle's x",
                           "iterations (output channels) and passes (input channels) repeat"]):
        d.text(546, 478 + i * 18, s, 10.5, anchor="start", color="#334155")
    return d


# --------------------------------------------------------------------------- 5
def model_pipeline():
    d = Svg(1040, 470, "Model training to FPGA deployment pipeline")
    d.text(520, 30, "AI model pipeline: quantization-aware training → export → firmware → FPGA", 17, "bold")
    d.text(520, 50, "Python 3.11.5 · TensorFlow 2.15 · QKeras 0.9.0 · CGRA4ML/DeepSoCFlow export · Vitis 2023.2 (mb-gcc) · xsdb",
           12, color="#475569")
    y = 90
    d.box(20, y, 170, 140, "Train (QAT)", ["train_resnet{18,50}.py", "CIFAR-10 32×32×3", "float warm-up, then", "4-bit QAT (QKeras)", "x 4 b · w 4 b · bias 16 b"], "sw", line_size=10.5)
    d.box(225, y, 170, 140, "Evaluate", ["evaluate_model.py", "10,000 test images", "softmax score and", "FPGA-logit argmax"], "sw", line_size=10.5)
    d.box(430, y, 180, 140, "Export", ["export_model.py →", "deepsocflow", "export_inference()", "hardware.json =", "deployed bitstream"], "sw", line_size=10.5)
    d.box(645, y, 175, 140, "Split into passes", ["split_config.py", "≤ 16 bundles per pass", "checks tiling, buffers,", "hand-over tensor", "→ config_pass1..4.h"], "sw", line_size=10.5)
    d.box(855, y, 165, 140, "Build firmware", ["build.py", "XSA → BSP (hsi)", "mb-gcc -Os", "runtime.h × 4 passes", "→ *_app.elf"], "cpu", line_size=10.5)

    for x1, x2 in [(190, 225), (395, 430), (610, 645), (820, 855)]:
        d.line([(x1, y + 70), (x2, y + 70)], "flow")

    d.box(430, 270, 180, 120, "Export artifacts", ["config_fw.h (bundle table)", "wbx.bin (weights, biases,", "golden input)", "vectors/ (golden per", "bundle, per tile)"], "mem", line_size=10.5)
    d.box(645, 270, 175, 120, "Host checks", ["check_handoff.py", "(pass boundaries vs", "golden, gcc on PC)", "Verilator RTL sim", "(MNIST, all bundles)"], "sw", line_size=10.5)
    d.box(855, 270, 165, 120, "Run on the board", ["run_on_board.tcl", "program FPGA, load ELF", "wbx.bin → DDR2 over", "JTAG, then run;", "results on UART"], "ext", line_size=10.5)
    d.line([(520, 230), (520, 270)], "flow")
    d.line([(610, 330), (645, 330)], "flow")
    d.line([(937, 230), (937, 270)], "flow")
    d.box(20, 270, 375, 120, "", [], "note")
    d.text(36, 294, "Hardware is a parameter of the export, not of the model:", 12, "bold", anchor="start")
    for i, s in enumerate(["all three models were exported against the same", "hardware.json; their config_hw.svh files are",
                           "byte-identical to hardware/rtl/cgra4ml/config_hw.svh,", "so new weights or networks need no Vivado run."]):
        d.text(36, 316 + i * 18, s, 11, anchor="start", color="#334155")
    d.legend(24, 440, [("box", "sw", "PC tool"), ("box", "mem", "generated file"), ("box", "cpu", "MicroBlaze build"),
                       ("box", "ext", "board"), ("line", "flow", "flow")])
    return d


# --------------------------------------------------------------------------- 6
def inference_workflow():
    d = Svg(1040, 600, "Firmware-to-hardware inference workflow (ResNet multi-pass)")
    d.text(520, 30, "Firmware-to-hardware inference workflow (ResNet-18 / ResNet-50, main.c)", 17, "bold")
    d.text(520, 50, "21 or 54 bundles run as 4 passes of the unchanged 16-bundle runtime; each pass is its own compiled copy of runtime.h",
           12, color="#475569")
    lane_x = [20, 360, 700]
    for x, title, kind in zip(lane_x, ["Host PC (xsdb, JTAG)", "MicroBlaze firmware (main.c)", "CGRA + DDR2"], ["ext", "cpu", "accel"]):
        d.group(x, 66, 320, 510, title)
    d.box(40, 100, 280, 70, "run_on_board.tcl", ["prepare_input.py packs a CIFAR-10", "test image into wbx.bin"], "ext", line_size=10.5)
    d.box(40, 190, 280, 60, "fpga -file · dow ELF", ["program bitstream, load app to LMB"], "ext", line_size=10.5)
    d.box(40, 270, 280, 60, "dow -data wbx.bin", ["model + image → DDR2 0xC800_0000"], "ext", line_size=10.5)
    d.box(40, 350, 280, 60, "SampleInfo → DDR2", ["image index, label, CRC; then con"], "ext", line_size=10.5)

    d.box(380, 100, 280, 60, "Start", ["D-cache off (MSR), DDR2 read/write test"], "cpu", line_size=10.5)
    d.box(380, 175, 280, 60, "Model CRC check", ["CRC32 of wbx.bin vs model_reference.h"], "cpu", line_size=10.5)
    d.box(380, 250, 280, 60, "Copy weights per pass", ["into 4 pass memories (16 MB slots)"], "cpu", line_size=10.5)
    d.box(380, 325, 280, 80, "for pass k = 1..4: passk_run()", ["unchanged runtime.h run():", "configure ≤ 16 bundles, START,", "post-process every output tile"], "cpu", line_size=10.5)
    d.box(380, 420, 280, 60, "hand_over(k → k+1)", ["R18: retile() · R50: tile_nhwc()", ], "cpu", line_size=10.5)
    d.box(380, 495, 280, 65, "Result on UART", ["10 class scores, raw logits,", "prediction, CORRECT / WRONG"], "cpu", line_size=10.5)

    d.box(720, 300, 280, 130, "Accelerator", ["reads weights + tiled x from DDR2", "(CGRA DMA view 0x8000_0000)", "writes 20-bit sums to", "ping-pong ocm[0/1]", "DONE_WRITE / DONE_READ handshake"], "accel", line_size=10.5)
    d.box(720, 100, 280, 150, "DDR2 layout (ResNet-50)", ["0xC800_0000 model file (wbx.bin)", "0xC900_0000 probe · 0xC900_1000 SampleInfo", "0xCA/CB/CC/CD00_0000 pass 1-4", "0xCE00_0000 pass .bss (runtime)", "0xCE40_0000 CIFAR-10 test set (opt.)"], "mem", line_size=10.5)

    for a, b in [((180, 170), (180, 190)), ((180, 250), (180, 270)), ((180, 330), (180, 350))]:
        d.line([a, b], "flow")
    d.line([(320, 380), (350, 380), (350, 130), (380, 130)], "ctrl", label="con", label_at=0.5, label_anchor="end")
    for y1, y2 in [(160, 175), (235, 250), (310, 325), (405, 420), (480, 495)]:
        d.line([(520, y1), (520, y2)], "flow")
    d.line([(660, 450), (685, 450), (685, 375), (660, 375)], "flow")
    d.text(612, 418, "k + 1", 10.5, anchor="start", color="#0f766e")
    d.line([(660, 340), (720, 340)], "ctrl", label="AXI4-Lite")
    d.line([(860, 300), (860, 250)], "data", both=True)
    return d


# --------------------------------------------------------------------------- 7
def shared_vs_specific():
    d = Svg(1040, 520, "Shared architecture and model-specific differences")
    d.text(520, 30, "One RTL engine, two SoCs, three deployments", 17, "bold")
    d.text(520, 50, "What is shared (byte-identical files) and what is specific to each model", 12, color="#475569")
    d.box(20, 70, 1000, 90, "Shared by all three models", ["hardware/rtl/cgra4ml + rtl/ext (identical RTL, identical config_hw.svh: 8×24 PEs, 4-bit, KH_MAX 9, 16 bundles)",
          "firmware/common/runtime.h (CGRA4ML runtime ported to MicroBlaze) · hardware/constraints/nexys_a7_100t.xdc"], "accel", line_size=11.5)
    d.box(20, 180, 320, 120, "BRAM SoC (bram_soc)", ["100 MHz, minimal MicroBlaze", "64 KB shared BRAM + 16 KB weights BRAM", "separate weights read path", "WNS −0.041 ns (original build)"], "mem", line_size=11)
    d.box(360, 180, 660, 120, "DDR2 SoC (ddr2_soc): one bitstream for both ResNets", ["MIG DDR2 128 MB, ui_clk ≈ 81.25 MHz, MicroBlaze with barrel/mul/div",
          "512-deep read FIFOs on pixel and weight DMA paths → SmartConnect → MIG",
          "firmware/common/ddr2_multipass: fb_fw_wrap.h (CPU↔DMA address map), pass1..4.c, config_fw.h"], "mem", line_size=11)
    d.box(20, 320, 320, 180, "CNN-4BIT (MNIST)", ["7 bundles, one run", "28×28×1, 14,496 parameters", "weights in C arrays (mnist_data.h)", "10 demo digits (mnist_samples.h)",
          "software acc. 55.98 % (1 epoch)", "board: 10/10 demo digits,", "bit-exact on all 7 layers"], "cpu", line_size=11)
    d.box(360, 320, 320, 180, "ResNet-18 (CIFAR-10)", ["21 bundles → 4 passes (6+5+5+5)", "32×32×3, 11.27 M parameters", "wbx.bin 5.7 MB in DDR2", "hand-over: retile() (halo rows)",
          "software acc. 74.51 % / 74.49 %", "board: correct on shown images,", "scores not bit-exact"], "cpu", line_size=11)
    d.box(700, 320, 320, 180, "ResNet-50 (CIFAR-10)", ["54 bundles → 4 passes (15+16+16+7)", "32×32×3, 23.61 M parameters", "wbx.bin 11.9 MB in DDR2", "hand-over: tile_nhwc()",
          "software acc. 79.83 % / 81.30 %", "board: correct on shown images,", "not bit-exact (first diff. at b27)"], "cpu", line_size=11)
    for x in (180,):
        d.line([(x, 160), (x, 180)], "flow")
    d.line([(690, 160), (690, 180)], "flow")
    d.line([(180, 300), (180, 320)], "flow")
    d.line([(520, 300), (520, 320)], "flow")
    d.line([(860, 300), (860, 320)], "flow")
    return d


def main():
    for name, fn in [("system_architecture_ddr2", system_architecture), ("system_architecture_bram", system_bram),
                     ("microblaze_accelerator_integration", integration), ("cgra_engine", cgra_engine),
                     ("pixel_weight_dataflow", dataflow), ("model_pipeline", model_pipeline),
                     ("inference_workflow", inference_workflow), ("shared_vs_model_specific", shared_vs_specific)]:
        (OUT / f"{name}.svg").write_text(fn().render())
        print(f"wrote docs/diagrams/{name}.svg")


if __name__ == "__main__":
    main()
