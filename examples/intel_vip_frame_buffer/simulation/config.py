# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""One configuration for component generation and the bus models."""

from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    max_width               : int   = hdl_parameter(32,     name="MAX_WIDTH")
    max_height              : int   = hdl_parameter(32,     name="MAX_HEIGHT")

    bits_per_symbol         : int   = hdl_parameter(8,      name="BITS_PER_SYMBOL")
    color_planes            : int   = hdl_parameter(2,      name="NUMBER_OF_COLOR_PLANES")
    parallel_color_planes   : bool  = hdl_parameter(True,   name="COLOR_PLANES_ARE_IN_PARALLEL")
    pixels_in_parallel      : int   = hdl_parameter(1,      name="PIXELS_IN_PARALLEL")

    ready_latency           : int   = hdl_parameter(1,      name="READY_LATENCY")
    clocks_are_separate     : bool  = hdl_parameter(True,   name="CLOCKS_ARE_SEPARATE")

    writer_runtime_control  : bool  = hdl_parameter(False,  name="WRITER_RUNTIME_CONTROL")
    reader_runtime_control  : bool  = hdl_parameter(True,   name="READER_RUNTIME_CONTROL")
    is_frame_reader         : bool  = hdl_parameter(True,   name="IS_FRAME_READER")
    is_frame_writer         : bool  = hdl_parameter(False,  name="IS_FRAME_WRITER")


PARAMETER_PRESETS = {"default": TestConfig()}
