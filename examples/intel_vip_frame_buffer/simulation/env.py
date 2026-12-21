# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Frame Buffer II reader with control, memory and output stream BFMs."""

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, Combine, FallingEdge
from cocotbext.avalon import (
    AvalonMMBus,
    AvalonMMMemoryBFM,
    AvalonSTBus,
    AvalonSTSink,
)
from pyuvm import uvm_active_passive_enum, uvm_env

from fpga_verification.altera.avalon import AvalonMMAgent
from fpga_verification.altera.dma import SparseByteMemory
from fpga_verification.altera.video import VideoFormat, vip_packet_from_symbols


class TestEnv(uvm_env):
    def __init__(self, name, parent, dut, cfg):
        super().__init__(name, parent)
        self.dut = dut
        self.cfg = cfg
        self.clocks = ()

    def build_phase(self):
        dut = self.dut
        dut.main_reset.value = 1
        dut.mem_reset.value = 1

        self.control_agent = AvalonMMAgent(
            "control_agent",
            self,
            bus=AvalonMMBus.from_prefix(dut, "control"),
            clock=dut.main_clock,
            reset=dut.main_reset,
            is_active=uvm_active_passive_enum.UVM_ACTIVE,
            packet_logging=True,
        )
        # VIP identifiers and the first sample occupy the low symbol lane.
        self.video_format = VideoFormat(
            bits_per_color=self.cfg.bits_per_symbol,
            number_of_color_planes=self.cfg.color_planes,
            color_planes_are_in_parallel=self.cfg.parallel_color_planes,
            pixels_in_parallel=self.cfg.pixels_in_parallel,
        )
        self.sink = AvalonSTSink(
            AvalonSTBus.from_prefix(dut, "dout"),
            self.video_format,
            dut.main_clock,
            reset=dut.main_reset,
            ready_latency=self.cfg.ready_latency,
            packets=True,
        )
        # No pause generator or queue limits: ready stays high after reset.
        self.sink.pause = False

        self.memory = SparseByteMemory()
        self.memory_bfm = AvalonMMMemoryBFM.from_prefix(
            dut,
            "mem_master_rd",
            dut.mem_clock,
            reset=dut.mem_reset,
            memory=self.memory,
            byteorder="little",
            read_latency=2,
            randomize=False,
            record_transactions=True,
            packet_logging=False,
        )

    def start_clocks(self):
        self.memory_bfm.start()
        self.clocks = (
            Clock(self.dut.main_clock, 10, unit="ns"),
            Clock(self.dut.mem_clock, 8, unit="ns"),
        )
        for clock in self.clocks:
            clock.start(start_high=False)

    async def reset(self):
        async def reset_domain(clock, reset):
            await ClockCycles(clock, 20)
            await FallingEdge(clock)
            reset.value = 0

        await Combine(
            cocotb.start_soon(reset_domain(self.dut.main_clock, self.dut.main_reset)),
            cocotb.start_soon(reset_domain(self.dut.mem_clock, self.dut.mem_reset)),
        )
        await ClockCycles(self.dut.main_clock, 2)

    async def recv_packet(self):
        frame = await self.sink.recv()
        return vip_packet_from_symbols(
            frame.data, symbols_per_beat=self.video_format.samples_per_beat
        )

    def stop(self):
        self.memory_bfm.stop()
        self.sink.cancel()
        for clock in self.clocks:
            clock.stop()
