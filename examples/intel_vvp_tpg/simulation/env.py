# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Clock, reset and an always-ready AXI-Stream sink; no VVP decoding."""

import logging

from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge
from cocotbext.axi import AxiStreamBus, AxiStreamSink
from pyuvm import uvm_env


class TestEnv(uvm_env):
    def __init__(self, name, parent, dut):
        super().__init__(name, parent)
        self.dut = dut

    def build_phase(self):
        self._build_clocks_and_resets()
        self._build_buses()
        self._build_bfm()

    def _build_clocks_and_resets(self):
        self.clock = Clock(self.dut.main_clock_clk, 10, unit="ns")
        self.dut.main_reset_reset.value = 1

    def _build_buses(self):
        self.output_bus = AxiStreamBus.from_prefix(self.dut, "axi4s_vid_out")

    def _build_bfm(self):
        self.sink = AxiStreamSink(
            self.output_bus,
            self.dut.main_clock_clk,
            reset=self.dut.main_reset_reset,
            reset_active_level=True,
        )
        # Hold the BFM in reset even before the HDL reset signal changes.
        self.sink.assert_reset(True)
        # No pauses or queue limits: the sink keeps tready high after reset.
        self.sink.pause = False
        self.sink.log.setLevel(logging.WARNING)

    def start_clock(self):
        self.clock.start(start_high=False)

    async def reset(self):
        await ClockCycles(self.dut.main_clock_clk, 256)
        await FallingEdge(self.dut.main_clock_clk)
        self.dut.main_reset_reset.value = 0
        self.sink.assert_reset(False)
        await ClockCycles(self.dut.main_clock_clk, 2)

    def stop(self):
        self.sink.assert_reset(True)
        self.sink.clear()
        self.clock.stop()
