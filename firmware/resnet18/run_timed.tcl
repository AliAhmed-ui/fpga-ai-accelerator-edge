# Run with XSDB 2023.2 and the Nexys A7-100T connected.
# Same as run_on_board.tcl, but also measures the inference time.

proc elf_symbol {elf name} {
    set vitis [expr {[info exists ::env(XILINX_VITIS)] ? $::env(XILINX_VITIS) : "/tools/Xilinx/Vitis/2023.2"}]
    foreach line [split [exec [file join $vitis gnu/microblaze/lin/bin/mb-nm] $elf] \n] {
        if {[llength $line] == 3 && [lindex $line 2] eq $name} {
            return 0x[lindex $line 0]
        }
    }
    error "$name not found in $elf"
}

# main.c calls timing_mark() twice before the inference and once after it.
# Hits 1->2 measure the breakpoint round trip, hits 2->3 the inference plus one
# round trip; the difference is written to timing_result_us for main.c to print.
proc time_inference {elf} {
    set bp [bpadd -addr [elf_symbol $elf timing_mark]]
    set hits {}
    for {set i 0} {$i < 3} {incr i} {
        con -block -timeout 3600
        lappend hits [clock microseconds]
    }
    bpremove $bp
    lassign $hits t0 t1 t2
    set overhead [expr {$t1 - $t0}]
    set us [expr {$t2 - $t1 - $overhead}]
    mwr [elf_symbol $elf timing_result_us] $us
    con
    puts [format "Inference time: %.3f ms (breakpoint overhead %.3f ms subtracted)" \
        [expr {$us / 1000.0}] [expr {$overhead / 1000.0}]]
}
set root [file dirname [file normalize [info script]]]
set workspace [file join $root workspace]
set xsa [file join $workspace design_1_wrapper.xsa]
set bitstream [file join $workspace design_1_wrapper.bit]
set elf [file join $workspace resnet18_app.elf]

foreach path [list $xsa $bitstream $elf] {
    if {![file isfile $path]} {
        error "Required file missing: $path"
    }
}

set model [exec mktemp /tmp/fyp3-model.XXXXXX]
set connected 0
set failed [catch {
    lassign [exec env -u LD_LIBRARY_PATH /usr/bin/python3 [file join $root prepare_input.py] $model {*}$argv] index label crc
    puts "Selected CIFAR-10 test image #$index."

    connect
    set connected 1
    targets -set -filter {jtag_cable_name =~ "Digilent Nexys A7 -100T*" && level == 0}
    fpga -file $bitstream
    configparams mdm-detect-bscan-mask 2
    after 3000

    set cpu_filter {name =~ "*microblaze*#0" && bscan == "USER2"}
    targets -set -nocase -filter $cpu_filter
    loadhw -hw $xsa -regs
    rst -processor
    targets -set -nocase -filter $cpu_filter
    dow $elf
    set probe 0xC8800000
    set pattern 0x5A3CC3A5
    mwr $probe $pattern
    if {[mrd -value $probe] != $pattern} {
        error "DDR2 readback failed at $probe. Check MIG calibration."
    }
    dow -data $model 0xC8000000
    # Must match the SampleInfo layout in main.c.
    set sample_info 0xC8801000
    foreach word [list 0x43494652 $index $label $crc] {
        mwr $sample_info $word
        incr sample_info 4
    }
    puts "Application started. Timing the inference over JTAG..."
    time_inference $elf
} message options]
file delete $model
if {$failed} {
    if {$connected} {catch {disconnect}}
    return -options $options $message
}
disconnect
