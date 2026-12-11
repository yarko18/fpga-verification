# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import cocotb
import pyuvm
from cocotb.triggers import ClockCycles
from pyuvm import uvm_test

from fpga_verification.altera.video import (
    FrameSize,
    ImageGenerator,
    VIPUserPacket,
    VIPVideoPacket,
)
from fpga_verification.altera.video.uvm import VIPSequence
from fpga_verification.sim import (
    balance,
    exhaustive,
    load_test_config,
    make_rng,
    parameter_matrix,
)

from .config import TestConfig
from .env import TestEnv


FRAME_SIZE = FrameSize(width=4, height=4)
# 16 symbols per frame: with SYMBOLS_PER_BEAT of 2, 3 and 4 the VIDEO
# payload ends on a complete beat, a partial beat of two, and a complete
# beat respectively - the DUT swap must mirror only the valid symbols.
USER_PACKET = VIPUserPacket(user_type=1, payload=[0xA1, 0xB2, 0xC3])


class EndianitySwapIPTest(uvm_test):
    """Common environment setup and stimulus helpers."""

    def build_phase(self):
        super().build_phase()
        self.cfg = load_test_config(TestConfig)
        self.env = TestEnv("env", self, cocotb.top, self.cfg)
        # cocotb seeds this from COCOTB_RANDOM_SEED: fix or replay a run
        # with the runner's --seed option.
        self.gen = ImageGenerator(
            self.env.layout.input_format,
            rng=make_rng(),
        )

    async def body(self):
        raise NotImplementedError

    async def run_phase(self):
        self.raise_objection()
        try:
            self.env.start_clock()
            await self.env.reset()
            await self.body()
            await self.env.drain()
        finally:
            # Keep the clock running after a failed comparison as well. This
            # makes the final end-of-packet pulse and idle state visible in
            # a debug waveform.
            await ClockCycles(self.env.main_clk, 5)
            self.env.stop_tasks()
            self.drop_objection()

    def control_packet(self):
        return self.env.vip_source_codec.control_packet(FRAME_SIZE)

    def video_packet(self):
        frame = self.gen.random(FRAME_SIZE)
        return self.env.vip_source_codec.frame_to_video_packet(frame, FRAME_SIZE)

    def symbols(self, count):
        mask = self.env.layout.input_format.sample_mask
        return [(index * 7) % (mask + 1) for index in range(count)]


@parameter_matrix(
    vary=("bits_per_symbol", "symbols_per_beat"),
    strategy=exhaustive(),
)
@pyuvm.test()
class PacketFlowTest(EndianitySwapIPTest):
    """CONTROL and USER pass through; VIDEO symbols swap within every beat."""

    async def body(self):
        packets = [
            self.control_packet(),
            USER_PACKET,
            self.video_packet(),
        ]
        await VIPSequence.from_packets(packets, name="packet_flow").start(
            self.env.data_agent.sequencer
        )


@parameter_matrix(
    vary=("bits_per_symbol", "symbols_per_beat"),
    strategy=balance(),
)
@pyuvm.test()
class MalformedVideoTest(EndianitySwapIPTest):
    """An undersized VIDEO packet is checked by its converted shape."""

    async def body(self):
        frame_symbols = self.env.layout.input_format.frame_symbol_count(
            FRAME_SIZE
        )
        undersized = VIPVideoPacket(self.symbols(frame_symbols - 1))
        packets = [
            self.control_packet(),
            undersized,
            self.video_packet(),
        ]
        await VIPSequence.from_packets(packets, name="malformed_video").start(
            self.env.data_agent.sequencer
        )
