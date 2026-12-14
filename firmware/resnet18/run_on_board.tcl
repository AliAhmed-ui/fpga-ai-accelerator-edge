# Run with XSDB 2023.2 and the Nexys A7-100T connected.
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
    con
    puts "Application started. Check the board's UART for DDR2 and inference results."
} message options]
file delete $model
if {$failed} {
    if {$connected} {catch {disconnect}}
    return -options $options $message
}
disconnect
