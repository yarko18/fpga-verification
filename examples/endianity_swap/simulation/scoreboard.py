# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

from fpga_verification.altera.video import (
    VIPControlPacket,
    VIPUserPacket,
    VIPVideoPacket,
)
from fpga_verification.altera.video.uvm import BaseVIPScoreboard
from fpga_verification.video import FrameSize


class Scoreboard(BaseVIPScoreboard):
    """Queue behavior-model predictions for ordered VIP packet comparison."""

    def __init__(
        self,
        name,
        parent,
        source_fmt,
        sink_fmt,
        behavior_model,
        *,
        clock,
        reset,
        reset_active_level,
    ):
        super().__init__(
            name,
            parent,
            source_fmt,
            sink_fmt,
            clock=clock,
            reset=reset,
            reset_active_level=reset_active_level,
            quiet_cycles=2,
        )
        self.behavior_model = behavior_model

    def process_input_packet(self, packet):
        if isinstance(packet, VIPControlPacket):
            result = self.behavior_model.process_control_packet(
                FrameSize(packet.width, packet.height)
            )
            expected = self.vip_output_codec.control_packet(
                result.expected,
                interlacing=packet.interlacing,
            )
        elif isinstance(packet, VIPUserPacket):
            result = self.behavior_model.process_user_packet(packet.payload)
            expected = VIPUserPacket(packet.user_type, result.expected)
        elif isinstance(packet, VIPVideoPacket):
            result = self.behavior_model.process_video_packet(packet.payload)
            expected = VIPVideoPacket(result.expected)
        else:
            raise AssertionError(
                f"Unsupported input packet type: {packet.packet_type}"
            )
        self._add_prediction(expected, result)

    def on_reset(self):
        self.behavior_model.reset()
