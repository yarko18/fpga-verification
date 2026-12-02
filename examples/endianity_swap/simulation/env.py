# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles
from cocotbext.avalon import AvalonSTBus
from pyuvm import uvm_env

from fpga_verification.altera.video import VIPFrameCodec
from fpga_verification.altera.video.uvm import VIPAgent

from .behavior_model import EndianitySwapBehaviorModel
from .config import TestConfig
from .layout import EndianitySwapLayout
from .scoreboard import Scoreboard


class TestEnv(uvm_env):
    """Clocks, VIP agent, behavior model and scoreboard for the DUT."""

    def __init__(self, name, parent, dut, cfg: TestConfig):
        super().__init__(name, parent)
        self.dut = dut
        self.cfg = cfg
        self.layout = EndianitySwapLayout.from_config(cfg)

        self.main_clk = None
        self.main_reset = None
        self.reset_active_level = 1
        self._clock_task = None

        self.source_bus = None
        self.sink_bus = None
        self.data_agent = None
        self.vip_source_codec = None
        self.behavior_model = None
        self.scoreboard = None

    def build_phase(self):
        self.main_clk = self.dut.clk
        self.main_reset = self.dut.reset
        self.source_bus = AvalonSTBus.from_prefix(self.dut, "din")
        self.sink_bus = AvalonSTBus.from_prefix(self.dut, "dout")
        self.vip_source_codec = VIPFrameCodec(self.layout.input_format)
        self.behavior_model = EndianitySwapBehaviorModel(self.cfg, self.layout)

        self.data_agent = VIPAgent(
            "data_agent",
            self,
            clock=self.main_clk,
            reset=self.main_reset,
            reset_active_level=self.reset_active_level,
            source_bus=self.source_bus,
            sink_bus=self.sink_bus,
            source_fmt=self.layout.input_format,
            sink_fmt=self.layout.output_format,
            packet_logging=True,
        )
        self.scoreboard = Scoreboard(
            "scoreboard",
            self,
            source_fmt=self.layout.input_format,
            sink_fmt=self.layout.output_format,
            behavior_model=self.behavior_model,
            clock=self.main_clk,
            reset=self.main_reset,
            reset_active_level=self.reset_active_level,
        )

    def connect_phase(self):
        self.data_agent.source_analysis_port.connect(
            self.scoreboard.data_in_export
        )
        self.data_agent.sink_analysis_port.connect(
            self.scoreboard.data_out_export
        )

    def start_clock(self):
        self._clock_task = cocotb.start_soon(
            Clock(self.main_clk, 10, unit="ns").start(start_high=False)
        )

    async def reset(self, hold_cycles=5):
        self.main_reset.value = int(self.reset_active_level)
        await ClockCycles(self.main_clk, hold_cycles)
        self.main_reset.value = int(not self.reset_active_level)
        await ClockCycles(self.main_clk, 2)

    async def drain(self):
        await self.scoreboard.drain(50, "us")

    def stop_tasks(self):
        self.data_agent.cancel_bfms()
        if self._clock_task is not None:
            self._clock_task.cancel()
            self._clock_task = None
