# Program the FPGA with the BRAM SoC and run the MNIST demo (XSDB 2023.2).
# The app waits for a key on the UART (115200 8N1): 0-9 picks a sample.
# Build first: hardware/scripts/build.tcl bram_soc, then python3 build.py.
set root [file dirname [file normalize [info script]]]
set workspace [file join $root workspace]
set xsa [file join $workspace design_1_wrapper.xsa]
set bitstream [file join $workspace design_1_wrapper.bit]
set elf [file join $workspace cnn4bit_app.elf]
foreach path [list $xsa $bitstream $elf] {
    if {![file isfile $path]} { error "Required file missing: $path" }
}

connect
targets -set -filter {jtag_cable_name =~ "Digilent Nexys A7 -100T*" && level==0}
fpga -file $bitstream
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
loadhw -hw $xsa -regs
configparams mdm-detect-bscan-mask 2
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
rst -system
after 3000
targets -set -nocase -filter {name =~ "*microblaze*#0" && bscan=="USER2"}
rst -processor
dow $elf
con
after 1000
puts "STATE: [state]"
disconnect
