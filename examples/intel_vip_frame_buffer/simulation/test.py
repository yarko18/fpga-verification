# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Clock/reset smoke test and one frame read from memory through Frame Buffer II."""

import cocotb
import pyuvm
from cocotb.triggers import ClockCycles, ReadOnly, RisingEdge, with_timeout
from pyuvm import uvm_test

from fpga_verification.altera.video import (
    FrameSize,
    ImageGenerator,
    VIPControlPacket,
    VIPFrameCodec,
    VIPInterlacing,
    VIPVideoPacket,
)
from fpga_verification.sim import load_test_config, make_rng

from .config import TestConfig
from .env import TestEnv


@pyuvm.test(timeout_time=10, timeout_unit="us")
class ClocksAndResetTest(uvm_test):
    def build_phase(self):
        super().build_phase()
        self.env = TestEnv("env", self, cocotb.top, load_test_config(TestConfig))

    async def run_phase(self):
        self.raise_objection()
        try:
            self.env.start_clocks()
            await self.env.reset()
            assert self.env.control_agent.master is not None

            for _ in range(100):
                await RisingEdge(self.env.dut.main_clock)
                await ReadOnly()
                assert self.env.dut.main_reset.value == 0
                assert self.env.dut.mem_reset.value == 0
                assert self.env.dut.dout_ready.value == 1
                assert self.env.dut.control_read.value == 0
                assert self.env.dut.control_write.value == 0
            self.logger.info("Clock/reset smoke completed with control and stream BFMs")
        finally:
            self.env.stop()
            self.drop_objection()


@pyuvm.test(timeout_time=100, timeout_unit="us")
class ControlGo(uvm_test):
    """Program a reader descriptor and compare a complete output frame."""

    def build_phase(self):
        super().build_phase()
        self.env = TestEnv("env", self, cocotb.top, load_test_config(TestConfig))

    async def run_phase(self):
        self.raise_objection()
        try:
            self.env.start_clocks()
            await self.env.reset()
            assert self.env.control_agent.master is not None

            cfg = self.env.cfg
            assert cfg.is_frame_reader and cfg.reader_runtime_control
            # One byte per sample, with no multi-pixel empty count in DDR.
            assert cfg.bits_per_symbol == 8 and cfg.pixels_in_parallel == 1
            size = FrameSize(width=cfg.max_width, height=cfg.max_height)
            codec = VIPFrameCodec(self.env.video_format)
            frame = ImageGenerator(self.env.video_format, rng=make_rng()).random(size)
            expected_video = codec.frame_to_video_packet(frame, size)
            frame_address = 0x1000  # Aligned to the default 32-word DDR bursts.
            self.env.memory.write(frame_address, bytes(expected_video.payload))

            master = self.env.control_agent.master
            await master.write(0, 1)  # Control.Go
            assert (await master.read(0)) & 1, "Control.Go did not latch"

            async def wait_reader_ready():
                while True:
                    reader = await master.read(7)
                    if reader & (1 << 26):
                        return reader
                    await ClockCycles(self.env.dut.main_clock, 1)

            reader = await with_timeout(wait_reader_ready(), 10, "us")
            assert ((reader >> 13) & 0x1FFF) == size.width
            assert (reader & 0x1FFF) == size.height

            interlacing = VIPInterlacing.PROGRESSIVE_FRAME
            frame_info = (interlacing << 26) | (size.width << 13) | size.height
            await master.write(5, frame_info)  # Frame Information
            await master.write(6, frame_address)  # Frame Start Address: enqueue frame

            control = await with_timeout(self.env.recv_packet(), 50, "us")
            assert isinstance(control, VIPControlPacket), "Expected CONTROL before VIDEO"
            codec.validate_control_packet(control, size)
            assert control.interlacing == interlacing

            video = await with_timeout(self.env.recv_packet(), 50, "us")
            assert isinstance(video, VIPVideoPacket), "Expected a complete VIDEO packet"
            assert len(video.payload) == len(expected_video.payload), "Wrong frame length"
            assert video.payload == expected_video.payload, "Frame differs from DDR contents"
            assert self.env.memory_bfm.read_transactions, "No DDR reads were observed"
            self.logger.info(
                "Read %dx%d frame from 0x%X: %d symbols verified on dout",
                size.width, size.height, frame_address, len(video.payload),
            )

            await master.write(6, frame_address)  # Frame Start Address: enqueue frame
            control = await with_timeout(self.env.recv_packet(), 50, "us")
            assert isinstance(control, VIPControlPacket), "Expected CONTROL before VIDEO"
            codec.validate_control_packet(control, size)
            assert control.interlacing == interlacing
            video = await with_timeout(self.env.recv_packet(), 50, "us")
            assert isinstance(video, VIPVideoPacket), "Expected a complete VIDEO packet"
            assert len(video.payload) == len(expected_video.payload), "Wrong frame length"
            assert video.payload == expected_video.payload, "Frame differs from DDR contents"
            self.logger.info(
                "Read %dx%d frame from 0x%X: %d symbols verified on dout",
                size.width, size.height, frame_address, len(video.payload),
            )

            # Leave the final EOP visible in the waveform before stopping clocks.
            await ClockCycles(self.env.dut.main_clock, 5)
        finally:
            self.env.stop()
            self.drop_objection()
