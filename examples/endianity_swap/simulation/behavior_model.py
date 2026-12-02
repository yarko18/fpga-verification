# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Stateful endianity swap value predictions over a pure operation."""

from fpga_verification.altera.video.uvm import VIPResult
from fpga_verification.video import FrameSize

from .config import TestConfig
from .functional_model import swap_beat_symbols
from .layout import EndianitySwapLayout


class EndianitySwapBehaviorModel:
    """Predict output values and delegate the swap to the functional model."""

    def __init__(self, cfg: TestConfig, layout: EndianitySwapLayout):
        if not isinstance(cfg, TestConfig):
            raise TypeError("cfg must be a TestConfig")
        if not isinstance(layout, EndianitySwapLayout):
            raise TypeError("layout must be an EndianitySwapLayout")
        # Contract shared by every behavior model: cfg holds the transported
        # HDL parameters, layout the resolved view.  A shared base class will
        # formalize this plumbing.
        self.cfg = cfg
        self.layout = layout
        self.reset()

    def reset(self):
        """Discard input CONTROL geometry on RTL reset."""
        self.last_input_size = None

    def process_control_packet(self, input_size: FrameSize) -> VIPResult:
        self.last_input_size = input_size
        # The swap preserves geometry; the prediction stays explicit.
        return VIPResult.exact(input_size)

    def process_user_packet(self, payload) -> VIPResult:
        return VIPResult.exact(payload)

    def process_video_packet(self, payload) -> VIPResult:
        if self.last_input_size is None:
            raise AssertionError("Input VIDEO packet arrived before CONTROL packet")

        expected = swap_beat_symbols(
            payload,
            self.layout.input_format.samples_per_beat,
        )
        if len(payload) != self.layout.input_format.frame_symbol_count(
            self.last_input_size
        ):
            # The DUT swaps whatever it receives, so only the converted
            # length can be checked.
            return VIPResult.shape(
                expected,
                reason="input VIDEO length differs from CONTROL geometry",
            )
        return VIPResult.exact(expected)
