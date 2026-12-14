# =====================================================================
# vivado.tcl - MicroBlaze + CGRA Accelerator Integration
# Target: Nexys A7-100T (MicroBlaze + MIG DDR2)
# =====================================================================

# ---------------------------------------------------------------------
# 1. Resolve Paths Dynamically
# ---------------------------------------------------------------------
set SCRIPT_DIR [file dirname [file normalize [info script]]]
set FYP_DIR    [file normalize "$SCRIPT_DIR/.."]

set CONFIG_DIR $FYP_DIR
set RTL_DIR    [file join $FYP_DIR "deepsocflow" "rtl"]
set EXT_DIR    [file join $FYP_DIR "deepsocflow" "rtl" "ext"]

# Ensure RTL directory uses the freshly generated config_hw.svh
file copy -force [file join $CONFIG_DIR "config_hw.svh"] [file join $RTL_DIR "config_hw.svh"]

# Source hardware parameters exported by example.py
source [file join $CONFIG_DIR "config_hw.tcl"]

# ---------------------------------------------------------------------
# 2. Open Project and Target Block Design
# ---------------------------------------------------------------------
current_project project_1
open_bd_design [get_files design_1.bd]

# ---------------------------------------------------------------------
# 3. Clean Up Old IPs (if present on canvas)
# ---------------------------------------------------------------------
if {[get_bd_cells -quiet custom_math_ip_0] ne ""} {
    puts "INFO: Removing old custom_math_ip_0..."
    delete_bd_objs [get_bd_cells custom_math_ip_0]
}
if {[get_bd_cells -quiet axi_cgra4ml_0] ne ""} {
    puts "INFO: Removing previous axi_cgra4ml_0 instance..."
    delete_bd_objs [get_bd_cells axi_cgra4ml_0]
}

# ---------------------------------------------------------------------
# 4. Add Synthesizable RTL, Extensions, and Headers
# ---------------------------------------------------------------------
puts "INFO: Adding RTL sources and headers..."
add_files -quiet -fileset sources_1 [glob $CONFIG_DIR/*.svh] [glob $RTL_DIR/*.svh] [glob $RTL_DIR/*.v] [glob $RTL_DIR/*.sv] [glob $EXT_DIR/*]

set_property file_type "Verilog Header" [get_files -filter {NAME =~ "*.svh"}]
set_property include_dirs [list $CONFIG_DIR $RTL_DIR] [current_fileset]
update_compile_order -fileset sources_1

# ---------------------------------------------------------------------
# 5. Instantiate axi_cgra4ml Module & Associate All 4 AXI Ports with clk
# ---------------------------------------------------------------------
set_property top axi_cgra4ml [current_fileset]
update_compile_order -fileset sources_1

create_bd_cell -type module -reference axi_cgra4ml axi_cgra4ml_0

# Associate all 4 AXI interfaces with the clk pin to prevent DRC errors
set_property CONFIG.ASSOCIATED_BUSIF {m_axi_output:m_axi_pixel:m_axi_weights:s_axil} [get_bd_pins axi_cgra4ml_0/clk]

# ---------------------------------------------------------------------
# 6. Expand AXI Interconnect & Wire All 4 Ports Directly
# ---------------------------------------------------------------------
puts "INFO: Expanding microblaze_0_axi_periph to 6 Slave ports and wiring CGRA..."
set_property -dict [list CONFIG.NUM_SI {6} CONFIG.NUM_MI {3}] [get_bd_cells microblaze_0_axi_periph]

# 1x AXI-Lite Slave (Control from MicroBlaze via M01_AXI)
connect_bd_intf_net [get_bd_intf_pins microblaze_0_axi_periph/M01_AXI] [get_bd_intf_pins axi_cgra4ml_0/s_axil]

# 3x AXI-Full Masters (DMAs to DDR2 MIG via S03_AXI, S04_AXI, S05_AXI)
connect_bd_intf_net [get_bd_intf_pins axi_cgra4ml_0/m_axi_pixel]   [get_bd_intf_pins microblaze_0_axi_periph/S03_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_cgra4ml_0/m_axi_weights] [get_bd_intf_pins microblaze_0_axi_periph/S04_AXI]
connect_bd_intf_net [get_bd_intf_pins axi_cgra4ml_0/m_axi_output]  [get_bd_intf_pins microblaze_0_axi_periph/S05_AXI]

# ---------------------------------------------------------------------
# 7. Connect Clocks and Resets
# ---------------------------------------------------------------------
puts "INFO: Connecting Clocks and Resets..."
connect_bd_net [get_bd_pins clk_wiz_1/clk_out1] \
    [get_bd_pins axi_cgra4ml_0/clk] \
    [get_bd_pins microblaze_0_axi_periph/M01_ACLK] \
    [get_bd_pins microblaze_0_axi_periph/S03_ACLK] \
    [get_bd_pins microblaze_0_axi_periph/S04_ACLK] \
    [get_bd_pins microblaze_0_axi_periph/S05_ACLK]

connect_bd_net [get_bd_pins rst_clk_wiz_1_100M/peripheral_aresetn] \
    [get_bd_pins axi_cgra4ml_0/rstn] \
    [get_bd_pins microblaze_0_axi_periph/M01_ARESETN] \
    [get_bd_pins microblaze_0_axi_periph/S03_ARESETN] \
    [get_bd_pins microblaze_0_axi_periph/S04_ARESETN] \
    [get_bd_pins microblaze_0_axi_periph/S05_ARESETN]

# ---------------------------------------------------------------------
# 8. Address Space Mapping
# ---------------------------------------------------------------------
puts "INFO: Assigning memory-mapped address spaces..."
assign_bd_address -offset $CONFIG_BASEADDR -range 64K \
  -target_address_space [get_bd_addr_spaces microblaze_0/Data] \
  [get_bd_addr_segs axi_cgra4ml_0/s_axil/reg0] -force

assign_bd_address -offset 0x80000000 -range 128M \
  -target_address_space [get_bd_addr_spaces axi_cgra4ml_0/m_axi_pixel] \
  [get_bd_addr_segs mig_7series_0/memmap/memaddr] -force

assign_bd_address -offset 0x80000000 -range 128M \
  -target_address_space [get_bd_addr_spaces axi_cgra4ml_0/m_axi_weights] \
  [get_bd_addr_segs mig_7series_0/memmap/memaddr] -force

assign_bd_address -offset 0x80000000 -range 128M \
  -target_address_space [get_bd_addr_spaces axi_cgra4ml_0/m_axi_output] \
  [get_bd_addr_segs mig_7series_0/memmap/memaddr] -force

# Map any remaining visible segments on the shared crossbar so validation passes cleanly
assign_bd_address

# ---------------------------------------------------------------------
# 9. Validate Block Design and Save
# ---------------------------------------------------------------------
puts "INFO: Validating and saving design..."
validate_bd_design
save_bd_design

# ---------------------------------------------------------------------
# 10. Update Top-Level HDL Wrapper
# ---------------------------------------------------------------------
set BD_FILE [get_files design_1.bd]
generate_target all $BD_FILE
make_wrapper -files $BD_FILE -top
set WRAPPER_FILE [glob -nocomplain [file join $FYP_DIR "project_1" "project_1.srcs" "sources_1" "bd" "design_1" "hdl" "*wrapper*.v"]]
if {$WRAPPER_FILE ne ""} {
    add_files -norecurse $WRAPPER_FILE
    set_property top [file rootname [file tail $WRAPPER_FILE]] [current_fileset]
    update_compile_order -fileset sources_1
}

puts "=================================================================="
puts " SUCCESS: CGRA Accelerator connected to MicroBlaze and MIG DDR2! "
puts "=================================================================="
