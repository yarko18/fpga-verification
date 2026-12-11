# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from fpga_verification.sim import make_rng

@cocotb.test()
async def test_portA(dut):
    """Test port A"""
    dut.reset_n.value = 0
    
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    dut.a.value = 10
    dut.b.value = 0

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 10
    assert int(dut.overflow.value) == 0
    
    clock_task.cancel()

@cocotb.test()
async def test_portB(dut):
    """Test port B"""
    dut.reset_n.value = 0
    
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    dut.a.value = 0
    dut.b.value = 11

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 11
    assert int(dut.overflow.value) == 0
    
    clock_task.cancel()

@cocotb.test()
async def test_portsAB(dut):
    """Test A and B ports"""
    dut.reset_n.value = 0
    
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    dut.a.value = 10
    dut.b.value = 11

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 10+11
    assert int(dut.overflow.value) == 0
    
    clock_task.cancel()


@cocotb.test()
async def test_overflow(dut):
    """Test sum overflow"""
    dut.reset_n.value = 0
    
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    # max value is 2^8-1 = 127
    dut.a.value = 125
    dut.b.value = 3
    # 125 + 3 = 128 --> overflow for signed

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 128
    assert int(dut.overflow.value) == 1
    
    clock_task.cancel()
    
@cocotb.test()
async def test_reset(dut):
    """Test output values during reset"""
    dut.reset_n.value = 0
    
    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    dut.a.value = 20
    dut.b.value = 30

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 20+30
    assert int(dut.overflow.value) == 0
    
    dut.reset_n.value = 0
    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 0
    assert int(dut.overflow.value) == 0
    
    clock_task.cancel()


@cocotb.test()
async def test_random(dut):
    """Drive the DUT ports randomly and check registered addition."""
    dut.reset_n.value = 0

    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )

    try:
        await ClockCycles(dut.clk, 2)
        dut.reset_n.value = 1

        width = len(dut.a)
        mask = (1 << width) - 1
        sign_bit = 1 << (width - 1)
        # cocotb seeds this from COCOTB_RANDOM_SEED: fix or replay a run
        # with the runner's --seed option.
        rng = make_rng()
        cases = [
            (0x00, 0x00),
            (0x12, 0x34),
            (0x7F, 0x01),
            (0x80, 0xFF),
            (0xFF, 0x01),
        ]
        cases.extend(
            (rng.randrange(mask + 1), rng.randrange(mask + 1))
            for _ in range(20)
        )

        for a, b in cases:
            await FallingEdge(dut.clk)
            dut.a.value = a
            dut.b.value = b

            await RisingEdge(dut.clk)
            await ReadOnly()

            expected_sum = (a + b) & mask
            expected_overflow = bool(
                ((a ^ b) & sign_bit) == 0
                and ((a ^ expected_sum) & sign_bit) != 0
            )
            
            sum = int(dut.sum.value)
            overflow = bool(int(dut.overflow.value))
            
            print(f"{a} + {b} = {sum}, overflow:{overflow}")
            
            assert int(dut.sum.value) == expected_sum
            assert int(dut.overflow.value) == expected_overflow
    finally:
        clock_task.cancel()
