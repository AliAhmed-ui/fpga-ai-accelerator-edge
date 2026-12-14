## ---------------------------------------------------------------------------
## Board Configuration Constraints (Nexys A7 / Artix-7)
## ---------------------------------------------------------------------------
set_property CFGBVS VCCO [current_design]
set_property CONFIG_VOLTAGE 3.3 [current_design]

## ---------------------------------------------------------------------------
## Clock Signal (100 MHz System Oscillator)
## ---------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN E3    IOSTANDARD LVCMOS33 } [get_ports { sys_clock }]
create_clock -add -name sys_clk_pin -period 10.00 -waveform {0 5} [get_ports { sys_clock }]

## ---------------------------------------------------------------------------
## Reset Signal (Dedicated Red CPU Reset Button - Active LOW)
## ---------------------------------------------------------------------------
set_property -dict { PACKAGE_PIN C12   IOSTANDARD LVCMOS33 } [get_ports { ext_reset_in_0 }]

## ---------------------------------------------------------------------------
## USB-UART Interface (FTDI Bridge)
## ---------------------------------------------------------------------------
## FPGA RX / PC -> FPGA
set_property -dict { PACKAGE_PIN C4    IOSTANDARD LVCMOS33 } [get_ports { usb_uart_rxd }]

## FPGA TX / FPGA -> PC
set_property -dict { PACKAGE_PIN D4    IOSTANDARD LVCMOS33 } [get_ports { usb_uart_txd }]