# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Small, continuously running TPG with no control port."""

from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    bits_per_sample    : int = hdl_parameter(8,       name="BPS")
    pixels_in_parallel : int = hdl_parameter(1,       name="PIXELS_IN_PARALLEL")
    width              : int = hdl_parameter(120,     name="FIXED_WIDTH")
    height             : int = hdl_parameter(80,      name="FIXED_HEIGHT")
    interlacing        : int = hdl_parameter(0,       name="FIXED_INTERLACE")
    output_format      : str = hdl_parameter("4.4.4", name="OUTPUT_FORMAT")
    external_mode      : int = hdl_parameter(0,       name="EXTERNAL_MODE")
    runtime_control    : int = hdl_parameter(0,       name="RUNTIME_CONTROL")
    control_input      : int = hdl_parameter(0,       name="ENABLE_CTRL_IN")
    pattern            : int = hdl_parameter(0,       name="CORE_PATTERN_0")


PARAMETER_PRESETS = {
    "default": TestConfig(),
}
