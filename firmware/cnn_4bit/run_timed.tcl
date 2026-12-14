# Same as run_on_board.tcl, but autoruns a sample (argument 0-9, default random)
# and measures the inference time.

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
set elf [file join $workspace cnn4bit_app.elf]
connect
targets -set -filter {jtag_cable_name =~ "Digilent Nexys A7 -100T*" && level==0}
fpga -file [file join $workspace design_1_wrapper.bit]
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
loadhw -hw [file join $workspace design_1_wrapper.xsa] -regs
configparams mdm-detect-bscan-mask 2
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
rst -system
after 3000
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
rst -processor
dow $elf
# Autorun mailbox: pick the sample (0-9) without a key press.
set sample [expr {[llength $argv] ? [lindex $argv 0] : int(rand() * 10)}]
mwr 0xC0023FFC [expr {0xA070A000 | $sample}]
puts "Running MNIST sample $sample."
time_inference $elf
disconnect
