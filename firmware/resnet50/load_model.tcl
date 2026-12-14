# Run with XSDB 2023.2 before pressing Run in the Vitis IDE.
# Loads this folder's model file and, unless it is already there, the CIFAR-10
# test set (make_cifar_set.py) into DDR2, but no ELF. Every Run in the IDE then
# picks a random test image. The FPGA is only programmed if it is not yet,
# because reprogramming it loses the DDR2 contents. The test set address is the
# same for ResNet-18 and ResNet-50, so switching models only reloads the model.
#   xsdb load_model.tcl [--reload-set]
set ddr_probe   0xC9000000
set sample_info 0xC9001000

set root [file dirname [file normalize [info script]]]
set workspace [file join $root workspace]
set xsa [file join $workspace design_1_wrapper.xsa]
set bitstream [file join $workspace design_1_wrapper.bit]
set model [file join $root model wbx.bin]
set test_set [file join $root model cifar_set.bin]
# Must match CIFAR_SET_ADDR and the header in src/cifar_set.h.
set set_addr 0xCE400000
set set_header [list 0x54455343 10000 2304 0]

if {$argv ni {{} --reload-set}} {
    error "Usage: xsdb load_model.tcl \[--reload-set\]"
}
foreach path [list $xsa $bitstream $model $test_set] {
    if {![file isfile $path]} {
        error "Required file missing: $path"
    }
}

set connected 0
set failed [catch {
    connect
    set connected 1
    configparams mdm-detect-bscan-mask 2
    set cpu_filter {name =~ "*microblaze*#0" && bscan == "USER2"}
    if {[catch {targets -set -nocase -filter $cpu_filter}]} {
        puts "Programming the FPGA..."
        targets -set -filter {jtag_cable_name =~ "Digilent Nexys A7 -100T*" && level == 0}
        fpga -file $bitstream
        after 3000
        targets -set -nocase -filter $cpu_filter
    } else {
        puts "FPGA already programmed, keeping the DDR2 contents."
    }
    loadhw -hw $xsa -regs
    rst -processor
    targets -set -nocase -filter $cpu_filter

    set pattern 0x5A3CC3A5
    mwr $ddr_probe $pattern
    if {[mrd -value $ddr_probe] != $pattern} {
        error "DDR2 readback failed at $ddr_probe. Check MIG calibration."
    }

    set have_set 1
    foreach word [mrd -value $set_addr 4] expected $set_header {
        if {$word != $expected} {
            set have_set 0
        }
    }
    if {$have_set && $argv ne "--reload-set"} {
        puts "CIFAR-10 test set already in DDR2."
    } else {
        puts "Loading the CIFAR-10 test set (23 MB, about 2 minutes)..."
        dow -data $test_set $set_addr
    }
    puts "Loading the model..."
    dow -data $model 0xC8000000
    # No SampleInfo (main.c), so every Run picks a random image.
    mwr $sample_info 0
    puts "Ready. Press Run in the Vitis IDE."
} message options]
if {$failed} {
    if {$connected} {catch {disconnect}}
    return -options $options $message
}
disconnect
