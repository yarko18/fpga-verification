# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Transport smoke test only: received bytes are not interpreted as VVP."""

import cocotb
import pyuvm
from cocotb.triggers import ClockCycles, FallingEdge, with_timeout
from pyuvm import uvm_test

from .env import TestEnv


@pyuvm.test(timeout_time=100, timeout_unit="us")
class StreamTest(uvm_test):
    """Receive two TLAST-delimited AXI frames with no backpressure."""

    def build_phase(self):
        super().build_phase()
        self.env = TestEnv("env", self, cocotb.top)

    async def run_phase(self):
        self.raise_objection()
        ready_task = None
        try:
            self.env.start_clock()
            await self.env.reset()
            ready_task = cocotb.start_soon(self._check_ready())

            for index in range(2):
                # An AXI frame ends at TLAST; it is not necessarily a video frame.
                frame = await with_timeout(self.env.sink.recv(), 40, "us")
                assert frame.tdata, "Received an empty AXI-Stream frame"
                self.logger.info(
                    "AXI-Stream frame %d: %d bytes accepted",
                    index + 1, len(frame.tdata),
                )

            await ClockCycles(self.env.dut.main_clock_clk, 5)
        finally:
            if ready_task is not None:
                ready_task.cancel()
            self.env.stop()
            self.drop_objection()

    async def _check_ready(self):
        while True:
            await FallingEdge(self.env.dut.main_clock_clk)
            assert self.env.output_bus.tready.value == 1, "Sink applied backpressure"
