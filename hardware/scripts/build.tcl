# ==============================================================================
# Rebuild one of the two SoCs from source: project -> block design -> wrapper ->
# synthesis -> implementation -> bitstream -> XSA (hardware platform for Vitis).
#
#   vivado -mode batch -source hardware/scripts/build.tcl -tclargs <soc> [jobs]
#
#   <soc>  bram_soc  MicroBlaze + on-chip BRAM, 100 MHz       (CNN-4BIT / MNIST)
#          ddr2_soc  MicroBlaze + MIG DDR2, ~81 MHz ui_clk    (ResNet-18, ResNet-50)
#
# Tools : Vivado 2023.2 (the block-design scripts refuse other versions)
# Board : Digilent Nexys A7-100T (xc7a100tcsg324-1); Digilent board files required
# Output: hardware/build/<soc>/{design_1_wrapper.bit, design_1_wrapper.xsa, reports/}
#
# Derived from FYP_3_More_Accuracy/vivado/scripts/build.tcl (the script that
# produced the ResNet bitstream); paths made relative and the SoC selectable.
# ==============================================================================

set soc  [lindex $argv 0]
set jobs [expr {[llength $argv] > 1 ? [lindex $argv 1] : 8}]
if {$soc ni {bram_soc ddr2_soc}} {
    error "Usage: vivado -mode batch -source build.tcl -tclargs <bram_soc|ddr2_soc> \[jobs\]"
}

set hw_dir   [file normalize [file join [file dirname [info script]] ..]]
set rtl_dir  [file join $hw_dir rtl cgra4ml]
set ext_dir  [file join $hw_dir rtl ext]
set out_dir  [file join $hw_dir build $soc]
set rpt_dir  [file join $out_dir reports]
set proj_dir [file join $out_dir vivado_project]
file mkdir $rpt_dir

# --- Sanity: all three models were exported against this engine configuration --
set fh [open [file join $rtl_dir config_hw.svh] r]; set svh [read $fh]; close $fh
foreach {name value} {ROWS 8 COLS 24 KH_MAX 9 MAX_N_BUNDLES 16 X_BITS 4 K_BITS 4} {
    if {![regexp "`define $name\\s+$value\\s" $svh]} {
        error "rtl/cgra4ml/config_hw.svh: expected $name = $value (deployed configuration)"
    }
}

# --- Project -------------------------------------------------------------------
create_project fyp_$soc $proj_dir -part xc7a100tcsg324-1 -force
set_property board_part digilentinc.com:nexys-a7-100t:part0:1.3 [current_project]
set_property target_language Verilog [current_project]

add_files -norecurse [concat \
    [glob [file join $rtl_dir *.svh]] \
    [glob [file join $rtl_dir *.sv]] \
    [glob [file join $rtl_dir *.v]] \
    [glob [file join $ext_dir *.sv]] \
    [glob [file join $ext_dir *.v]]]
set_property include_dirs [list $rtl_dir] [get_filesets sources_1]
add_files -fileset constrs_1 -norecurse [list [file join $hw_dir constraints nexys_a7_100t.xdc]]
update_compile_order -fileset sources_1

# --- Block design (axi_cgra4ml is instantiated as an RTL module reference) -----
source [file join $hw_dir block_design ${soc}_bd.tcl]
set bd_file [get_files design_1.bd]
validate_bd_design
save_bd_design

set wrapper [make_wrapper -files $bd_file -top]
add_files -norecurse [list $wrapper]
set_property top design_1_wrapper [current_fileset]
update_compile_order -fileset sources_1
generate_target all $bd_file

# --- Synthesis -----------------------------------------------------------------
launch_runs synth_1 -jobs $jobs
wait_on_run synth_1
set synth_status [get_property STATUS [get_runs synth_1]]
puts "Synthesis status: $synth_status"
if {[string first "Complete" $synth_status] < 0} {
    error "Synthesis failed, see $proj_dir/fyp_$soc.runs/synth_1/runme.log"
}

# --- Implementation + bitstream ------------------------------------------------
launch_runs impl_1 -to_step write_bitstream -jobs $jobs
wait_on_run impl_1
set impl_status [get_property STATUS [get_runs impl_1]]
puts "Implementation status: $impl_status"
if {[string first "Complete" $impl_status] < 0} {
    error "Implementation failed, see $proj_dir/fyp_$soc.runs/impl_1/runme.log"
}
set bit [glob -nocomplain [file join $proj_dir fyp_$soc.runs impl_1 *.bit]]
if {[llength $bit] == 0} { error "No bitstream found under impl_1" }

# --- Reports and hardware platform -------------------------------------------
open_run impl_1
report_timing_summary -file [file join $rpt_dir timing_summary.rpt]
report_utilization    -file [file join $rpt_dir utilization.rpt]
report_utilization -hierarchical -file [file join $rpt_dir utilization_hierarchical.rpt]
report_drc            -file [file join $rpt_dir drc.rpt]
set wns [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -setup]]
set whs [get_property SLACK [get_timing_paths -max_paths 1 -nworst 1 -hold]]

file copy -force [lindex $bit 0] [file join $out_dir design_1_wrapper.bit]
write_hw_platform -fixed -include_bit -force -file [file join $out_dir design_1_wrapper.xsa]

puts "\n================================================"
puts "BUILD COMPLETED ($soc)"
puts "Synthesis : $synth_status"
puts "Impl      : $impl_status"
puts "WNS / WHS : $wns ns / $whs ns"
puts "Bitstream : [file join $out_dir design_1_wrapper.bit]"
puts "XSA       : [file join $out_dir design_1_wrapper.xsa]"
puts "================================================\n"
