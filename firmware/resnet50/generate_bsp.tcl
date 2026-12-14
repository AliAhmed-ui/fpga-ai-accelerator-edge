# XSDB entry point used by build.py.
set hw [hsi::open_hw_design [lindex $argv 0]]
hsi::create_sw_design resnet50_bsp -proc microblaze_0 -os standalone -app empty_application
hsi::set_property CONFIG.stdin axi_uartlite_0 [hsi::get_os]
hsi::set_property CONFIG.stdout axi_uartlite_0 [hsi::get_os]
hsi::generate_bsp -dir [lindex $argv 1]
hsi::close_hw_design $hw
