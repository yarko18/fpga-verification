# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Coverage observations follow the supported Avalon-ST timing profiles."""

import pytest

pytest.importorskip("cocotb_coverage.coverage")
from cocotb_coverage.coverage import coverage_db

from fpga_verification.protocols.avalon_st import AvalonSTCycleCoverage
from fpga_verification.sim.coverage import CoverageScope, reset_functional_coverage


@pytest.fixture(autouse=True)
def clean_coverage():
    reset_functional_coverage()
    yield
    reset_functional_coverage()


def test_rl1_receiver_pauses():
    """Legal RL=1 traffic covers receiver pauses without inventing held beats."""
    collector = AvalonSTCycleCoverage(
        CoverageScope("top.stream"), ready_latency=1, include_ready_low=True,
    )
    previous_ready = False
    for duration in (1, 2, 4, 8):
        for ready in (True, *([False] * duration), True):
            collector.sample(ready, previous_ready)
            previous_ready = ready
    assert "top.stream.backpressure_cycles" not in coverage_db
    assert coverage_db["top.stream.ready_low_cycles"].detailed_coverage == {
        "one": 1, "short": 1, "medium": 1, "long": 1,
    }
    assert coverage_db["top.stream.cycle_state"].detailed_coverage["valid_only"] == 4


def test_rl0_beat_waits_and_receiver_pauses():
    """A receiver pause can happen without a pending beat; counts stay separate."""
    collector = AvalonSTCycleCoverage(CoverageScope("top.stream"), include_ready_low=True)
    collector.sample(False, False)
    collector.sample(False, False)
    collector.sample(True, False)
    collector.sample(False, True)
    collector.sample(False, True)
    collector.sample(False, True)
    collector.sample(True, True)
    collector.sample(True, True)
    assert coverage_db["top.stream.ready_low_cycles"].detailed_coverage["short"] == 2
    waits = coverage_db["top.stream.backpressure_cycles"].detailed_coverage
    assert waits["short"] == 1
    assert waits["none"] == 1


def test_reset_and_incomplete_pauses():
    """Reset aborts a pending interval; an unfinished interval earns no hit."""
    collector = AvalonSTCycleCoverage(CoverageScope("top.stream"), include_ready_low=True)
    collector.sample(False, True)
    collector.sample(False, True, reset_active=True)
    collector.sample(True, True)
    collector.sample(False, False)
    assert sum(coverage_db["top.stream.ready_low_cycles"].detailed_coverage.values()) == 0
    assert coverage_db["top.stream.backpressure_cycles"].detailed_coverage["none"] == 1


def test_pause_bin_ranges():
    """Receiver-pause bins must cover positive durations without gaps."""
    with pytest.raises(ValueError, match="contiguous from 1"):
        AvalonSTCycleCoverage(
            CoverageScope("top.stream"), ready_low_bins={"any": (0, None)},
        )
