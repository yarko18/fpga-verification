# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Resolved stream formats for endianity swap DUT configurations."""

from dataclasses import dataclass

from fpga_verification.altera.video import VideoFormat

from .config import TestConfig


@dataclass(frozen=True)
class EndianitySwapLayout:
    """Derived VIP formats.

    Single resolved view used by codecs, agents, models and metrics;
    ``TestConfig`` contains HDL parameters only.
    """

    input_format: VideoFormat
    output_format: VideoFormat

    @classmethod
    def from_config(cls, cfg: TestConfig):
        if not isinstance(cfg, TestConfig):
            raise TypeError("cfg must be a TestConfig")

        stream_format = VideoFormat(
            bits_per_color=cfg.bits_per_symbol,
            pixels_in_parallel=cfg.symbols_per_beat,
        )
        return cls(
            input_format=stream_format,
            output_format=stream_format,
        )
