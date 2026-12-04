# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

package require -exact qsys 16.1

set_module_property NAME stream_fifo
set_module_property VERSION 1.0
set_module_property DISPLAY_NAME "Stream FIFO"
set_module_property DESCRIPTION "Ready/valid FIFO backed by an Altera scfifo primitive"
set_module_property GROUP "FPGA Verification Examples"
set_module_property INSTANTIATE_IN_SYSTEM_MODULE true
set_module_property EDITABLE true
set_module_property VALIDATION_CALLBACK validate_parameters

add_parameter FIFO_DEPTH INTEGER 16
set_parameter_property FIFO_DEPTH DISPLAY_NAME "FIFO depth"
set_parameter_property FIFO_DEPTH HDL_PARAMETER true

add_parameter FIFO_WIDTH INTEGER 16
set_parameter_property FIFO_WIDTH DISPLAY_NAME "Data width"
set_parameter_property FIFO_WIDTH HDL_PARAMETER true

proc validate_parameters {} {
    set depth [get_parameter_value FIFO_DEPTH]
    set width [get_parameter_value FIFO_WIDTH]
    if {$depth < 2 || ($depth & ($depth - 1)) != 0} {
        send_message error "FIFO_DEPTH must be a power of two of at least 2."
    }
    if {$width <= 0} {
        send_message error "FIFO_WIDTH must be positive."
    }
}

# The component uses the same RTL for synthesis and simulation.
foreach fileset {QUARTUS_SYNTH SIM_VERILOG} {
    add_fileset $fileset $fileset ""
    set_fileset_property $fileset TOP_LEVEL stream_fifo
    add_fileset_file fifo.sv SYSTEM_VERILOG PATH fifo.sv
    add_fileset_file stream_fifo.sv SYSTEM_VERILOG PATH stream_fifo.sv TOP_LEVEL_FILE
}

add_interface clk clock sink
add_interface_port clk clk clk Input 1

add_interface reset reset sink
set_interface_property reset associatedClock clk
set_interface_property reset synchronousEdges BOTH
add_interface_port reset reset reset Input 1

add_interface din avalon_streaming sink
set_interface_property din associatedClock clk
set_interface_property din associatedReset reset
set_interface_property din dataBitsPerSymbol FIFO_WIDTH
set_interface_property din symbolsPerBeat 1
set_interface_property din readyLatency 0
add_interface_port din din_ready ready Output 1
add_interface_port din din_valid valid Input 1
add_interface_port din din_data data Input FIFO_WIDTH

add_interface dout avalon_streaming source
set_interface_property dout associatedClock clk
set_interface_property dout associatedReset reset
set_interface_property dout dataBitsPerSymbol FIFO_WIDTH
set_interface_property dout symbolsPerBeat 1
set_interface_property dout readyLatency 0
add_interface_port dout dout_ready ready Input 1
add_interface_port dout dout_valid valid Output 1
add_interface_port dout dout_data data Output FIFO_WIDTH
