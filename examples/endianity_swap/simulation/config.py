# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Endianity swap test HDL parameters, matrix domains and named presets."""

from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    """HDL parameters and domains used by matrix tests."""

    bits_per_symbol: int = hdl_parameter(
        8,
        name="BITS_PER_SYMBOL",
        values=(4, 8, 12, 16),
    )
    symbols_per_beat: int = hdl_parameter(
        3,
        name="SYMBOLS_PER_BEAT",
        values=(2, 3, 4),
    )

    def __post_init__(self):
        if not 4 <= self.bits_per_symbol <= 32:
            raise ValueError("bits_per_symbol must be between 4 and 32")
        if self.symbols_per_beat < 2:
            raise ValueError("symbols_per_beat must be at least 2")


PARAMETER_PRESETS = {
    "default": TestConfig(),
    "custom1": TestConfig(
        bits_per_symbol=4,
         symbols_per_beat=4,
    ),
}
