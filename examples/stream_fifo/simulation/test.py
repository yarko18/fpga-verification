# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import itertools
from random import Random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, ReadOnly, RisingEdge, with_timeout
from cocotbext.avalon import (
    AvalonFormat,
    AvalonSTBus,
    AvalonSTFrame,
    AvalonSTSink,
    AvalonSTSource,
)

from fpga_verification.sim import load_test_config

from .config import TestConfig


def random_gaps(rng):
    """Pause roughly one beat out of three, in a reproducible order."""
    while True:
        yield rng.random() < 1 / 3


class TestFifo:
    """Shared clock/reset/BFM setup and stimulus helpers."""

    def __init__(self, dut):
        self.dut = dut
        self.cfg = load_test_config(TestConfig)
        self.fmt = AvalonFormat(
            bits_per_symbol=self.cfg.fifo_width,
            symbols_per_beat=1,
        )
        self.mask = (1 << self.cfg.fifo_width) - 1
        self.depth = self.cfg.fifo_depth
        self.source = None
        self.sink = None
        self.clock_task = None

    async def start(self):
        self.dut.reset.value = 1
        self.clock_task = cocotb.start_soon(
            Clock(self.dut.clk, 10, unit="ns").start(start_high=False)
        )
        self.source = AvalonSTSource(
            AvalonSTBus.from_prefix(self.dut, "din"),
            self.fmt,
            self.dut.clk,
            reset=self.dut.reset,
            ready_latency=0,
            packets=False,
            idle_value=0,
        )
        self.sink = AvalonSTSink(
            AvalonSTBus.from_prefix(self.dut, "dout"),
            self.fmt,
            self.dut.clk,
            reset=self.dut.reset,
            ready_latency=0,
            packets=False,
        )
        await ClockCycles(self.dut.clk, 5)
        self.dut.reset.value = 0
        await ClockCycles(self.dut.clk, 2)
        self.hold_reads()

    def stop(self):
        self.source.cancel()
        self.sink.cancel()
        self.clock_task.cancel()

    def hold_reads(self):
        """Keep dout_ready low so nothing leaves the FIFO."""
        self.sink.set_pause_generator(itertools.repeat(True))

    def release_beats(self, count):
        """Let exactly ``count`` read beats through, then hold again."""

        def beats():
            for _ in range(count):
                yield False
            while True:
                yield True

        self.sink.set_pause_generator(beats())

    def words(self, count, rng):
        return [rng.randrange(self.mask + 1) for _ in range(count)]

    def distinct_word(self, fill):
        """Return a value that cannot be confused with the fill sequence."""
        extra = (fill[0] + 1) & self.mask
        while extra in fill:
            extra = (extra + 1) & self.mask
        return extra

    def send(self, words):
        return self.source.send(AvalonSTFrame(list(words)))

    async def receive(self, count):
        received = []
        for _ in range(count):
            frame = await with_timeout(self.sink.recv(), 10, "us")
            received.extend(frame.data)
        return received

    @property
    def din_ready(self):
        return bool(int(self.dut.din_ready.value))

    @property
    def dout_valid(self):
        return bool(int(self.dut.dout_valid.value))

    async def wait_full(self):
        """Wait until the FIFO is full: ready drops while data is offered."""
        while True:
            await RisingEdge(self.dut.clk)
            await ReadOnly()
            if not self.din_ready and self.dout_valid:
                return

    async def wait_readable(self):
        """Wait until the FIFO offers data on the output."""
        while True:
            await RisingEdge(self.dut.clk)
            await ReadOnly()
            if self.dout_valid:
                return


@cocotb.test()
async def test_one_write_one_read(dut):
    """One write, then one read returns the same word."""
    fifo = TestFifo(dut)
    try:
        await fifo.start()
        word = 0x5A & fifo.mask
        await fifo.send([word])
        await with_timeout(fifo.wait_readable(), 10, "us")
        fifo.release_beats(1)
        assert await fifo.receive(1) == [word]
    finally:
        fifo.stop()


@cocotb.test()
async def test_write_to_full_then_drain(dut):
    """Fill until ready drops, then read everything back in order."""
    fifo = TestFifo(dut)
    try:
        await fifo.start()
        fill = fifo.words(fifo.depth, Random(0xF1F0))

        await fifo.send(fill)
        await with_timeout(fifo.wait_full(), 10, "us")
        assert not fifo.din_ready
        assert fifo.dout_valid

        fifo.release_beats(fifo.depth)
        assert await fifo.receive(fifo.depth) == fill

        await RisingEdge(dut.clk)
        await ReadOnly()
        assert not fifo.dout_valid
    finally:
        fifo.stop()


@cocotb.test()
async def test_full_fifo_is_not_ready(dut):
    """A full FIFO refuses one more word until space frees up."""
    fifo = TestFifo(dut)
    try:
        await fifo.start()
        fill = fifo.words(fifo.depth, Random(0xF1F0))
        extra = fifo.distinct_word(fill)

        await fifo.send(fill)
        await with_timeout(fifo.wait_full(), 10, "us")

        # The pending write must wait: the FIFO stays not ready.
        pending = cocotb.start_soon(fifo.send([extra]))
        for _ in range(4):
            await RisingEdge(dut.clk)
            await ReadOnly()
            assert not fifo.din_ready

        # The blocked word cannot enter while the FIFO stays full. Letting
        # exactly one fill depth of read beats through still returns the
        # original sequence; the blocked word stays behind the drain.
        fifo.release_beats(fifo.depth)
        assert await fifo.receive(fifo.depth) == fill
        pending.cancel()
    finally:
        fifo.stop()


@cocotb.test()
async def test_full_fifo_accepts_simultaneous_read_write(dut):
    """Full FIFO: one read and one write in the same window, still full."""
    fifo = TestFifo(dut)
    try:
        await fifo.start()
        fill = fifo.words(fifo.depth, Random(0xF1F0))
        extra = fifo.distinct_word(fill)

        await fifo.send(fill)
        await with_timeout(fifo.wait_full(), 10, "us")

        # The extra write waits for space while exactly one word is read.
        pending = cocotb.start_soon(fifo.send([extra]))
        await RisingEdge(dut.clk)
        await ReadOnly()
        assert not fifo.din_ready

        fifo.release_beats(1)
        head = await fifo.receive(1)
        await pending
        assert head == [fill[0]]

        # The freed slot accepted the extra word: the FIFO is full again.
        await with_timeout(fifo.wait_full(), 10, "us")
        assert not fifo.din_ready

        fifo.release_beats(fifo.depth)
        rest = await fifo.receive(fifo.depth)
        assert rest == fill[1:] + [extra]
    finally:
        fifo.stop()


@cocotb.test()
async def test_random_traffic(dut):
    """Random words with pauses on both sides keep the FIFO order."""
    fifo = TestFifo(dut)
    try:
        await fifo.start()
        # cocotb seeds this from COCOTB_RANDOM_SEED: fix or replay a run
        # with the runner's --seed option.
        rng = Random(cocotb.RANDOM_SEED)
        expected = fifo.words(100 * fifo.depth, rng)

        fifo.source.set_pause_generator(random_gaps(rng))
        fifo.sink.set_pause_generator(random_gaps(rng))

        await fifo.send(expected)
        assert await fifo.receive(len(expected)) == expected
    finally:
        fifo.stop()

