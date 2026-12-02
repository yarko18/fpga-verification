# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

from pathlib import Path
from random import Random

import cocotb
from cocotb.clock import Clock
from cocotb.triggers import ClockCycles, FallingEdge, ReadOnly, RisingEdge

from fpga_verification.sim import (
    exhaustive,
    functional_coverage_enabled,
    load_test_config,
    parameter_matrix,
    report_functional_coverage,
    reset_functional_coverage,
)

from .config import TestConfig
from .coverage import AdderOperation, get_operand_sign_coverage


@cocotb.test()
async def test_portA(dut):
    """Test port A"""
    dut.reset_n.value = 0

    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    dut.a.value = 3
    dut.b.value = 0

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 3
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
    dut.b.value = 4

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 4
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
    dut.a.value = 3
    dut.b.value = 4

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 3 + 4
    assert int(dut.overflow.value) == 0

    clock_task.cancel()


@cocotb.test()
async def test_overflow(dut):
    """Test sum overflow for the configured DATA_WIDTH"""
    cfg = load_test_config(TestConfig)
    sign_bit = 1 << (cfg.data_width - 1)

    dut.reset_n.value = 0

    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )
    await ClockCycles(dut.clk, 2)

    dut.reset_n.value = 1
    # sign_bit - 1 is the largest positive value; + 1 crosses into the
    # sign bit, so the registered sum wraps and overflow is set.
    dut.a.value = sign_bit - 1
    dut.b.value = 1

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == sign_bit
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
    dut.a.value = 3
    dut.b.value = 4

    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 3 + 4
    assert int(dut.overflow.value) == 0

    dut.reset_n.value = 0
    await ClockCycles(dut.clk, 2)
    assert int(dut.sum.value) == 0
    assert int(dut.overflow.value) == 0

    clock_task.cancel()


@parameter_matrix(vary=("data_width",), strategy=exhaustive())
@cocotb.test()
async def test_random(dut):
    """Drive random additions and, with --coverage, sample operand signs."""
    cfg = load_test_config(TestConfig)
    width = cfg.data_width
    mask = (1 << width) - 1
    sign_bit = 1 << (width - 1)
    # cocotb seeds this from COCOTB_RANDOM_SEED: fix or replay a run
    # with the runner's --seed option.
    rng = Random(cocotb.RANDOM_SEED)

    coverage = None
    if functional_coverage_enabled():
        reset_functional_coverage()
        coverage = get_operand_sign_coverage()

    dut.reset_n.value = 0

    clock_task = cocotb.start_soon(
        Clock(dut.clk, 10, unit="ns").start(start_high=False)
    )

    try:
        await ClockCycles(dut.clk, 2)
        dut.reset_n.value = 1

        # Four directed sign combinations guarantee full operand-sign
        # coverage; the random tail keeps the checked traffic varied.
        cases = [
            (1, 1),
            (1, mask),
            (mask, 1),
            (mask, mask),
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

            assert sum == expected_sum
            assert overflow == expected_overflow
            if coverage is not None:
                coverage.write(AdderOperation(a, b, width))

        if coverage is not None:
            report_functional_coverage(
                dut._log.info,
                node="top.adder_signs",
                filename=Path(__file__).with_name("adder_coverage.xml"),
            )
    finally:
        clock_task.cancel()
