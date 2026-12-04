# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

package require -exact qsys 16.1

set_module_property NAME endianity_swap
set_module_property VERSION 1.0
set_module_property DISPLAY_NAME "Endianity Swap"
set_module_property DESCRIPTION "Reverse valid symbols within each VIDEO payload beat"
set_module_property GROUP "FPGA Verification Examples"
set_module_property INSTANTIATE_IN_SYSTEM_MODULE true
set_module_property EDITABLE true
set_module_property VALIDATION_CALLBACK validate_parameters
set_module_property ELABORATION_CALLBACK elaborate_interfaces

add_parameter BITS_PER_SYMBOL INTEGER 8
set_parameter_property BITS_PER_SYMBOL DISPLAY_NAME "Bits per symbol"
set_parameter_property BITS_PER_SYMBOL ALLOWED_RANGES 4:32
set_parameter_property BITS_PER_SYMBOL HDL_PARAMETER true

add_parameter SYMBOLS_PER_BEAT INTEGER 3
set_parameter_property SYMBOLS_PER_BEAT DISPLAY_NAME "Symbols per beat"
set_parameter_property SYMBOLS_PER_BEAT HDL_PARAMETER true

proc validate_parameters {} {
    if {[get_parameter_value SYMBOLS_PER_BEAT] < 2} {
        send_message error "SYMBOLS_PER_BEAT must be at least 2."
    }
}

foreach fileset {QUARTUS_SYNTH SIM_VERILOG} {
    add_fileset $fileset $fileset ""
    set_fileset_property $fileset TOP_LEVEL endianity_swap
    add_fileset_file endianity_swap.sv SYSTEM_VERILOG PATH endianity_swap.sv TOP_LEVEL_FILE
}

add_interface clk clock sink
add_interface_port clk clk clk Input 1

add_interface reset reset sink
set_interface_property reset associatedClock clk
set_interface_property reset synchronousEdges BOTH
add_interface_port reset reset reset Input 1

proc elaborate_interfaces {} {
    set bits [get_parameter_value BITS_PER_SYMBOL]
    set symbols [get_parameter_value SYMBOLS_PER_BEAT]
    set data_width [expr {$bits * $symbols}]

    # ceil(log2(symbols)), matching the RTL's EMPTY_WIDTH default.
    set empty_width 0
    for {set remaining [expr {$symbols - 1}]} {$remaining > 0} {set remaining [expr {$remaining >> 1}]} {
        incr empty_width
    }
    set empty_width [expr {max(1, $empty_width)}]

    foreach {name role data_direction ready_direction} {
        din  sink   Input  Output
        dout source Output Input
    } {
        add_interface $name avalon_streaming $role
        set_interface_property $name associatedClock clk
        set_interface_property $name associatedReset reset
        set_interface_property $name dataBitsPerSymbol $bits
        set_interface_property $name symbolsPerBeat $symbols
        set_interface_property $name firstSymbolInHighOrderBits false
        set_interface_property $name readyLatency 0
        add_interface_port $name ${name}_data data $data_direction $data_width
        add_interface_port $name ${name}_valid valid $data_direction 1
        add_interface_port $name ${name}_ready ready $ready_direction 1
        add_interface_port $name ${name}_startofpacket startofpacket $data_direction 1
        add_interface_port $name ${name}_endofpacket endofpacket $data_direction 1
        add_interface_port $name ${name}_empty empty $data_direction $empty_width
    }
}
