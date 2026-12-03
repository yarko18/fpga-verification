# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Adder coverage test HDL parameters and named presets."""

from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    """HDL parameters and domains used by matrix tests."""

    data_width: int = hdl_parameter(
        8,
        name="DATA_WIDTH",
        values=range(2, 16),
    )

    def __post_init__(self):
        if self.data_width < 2:
            raise ValueError("data_width must be at least 2")


PARAMETER_PRESETS = {
    "default": TestConfig(),
    "4bit_adder": TestConfig(data_width=4),
    "8bit_adder": TestConfig(data_width=8),
}
