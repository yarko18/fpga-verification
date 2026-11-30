# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import asyncio
from itertools import count

import pytest
from cocotb.types import Logic

from fpga_verification.altera.video import (
    FrameSize,
    VIPAncillaryPacket,
    VIPControlPacket,
    VIPUserPacket,
    VIPVideoPacket,
    VideoFormat,
)
from fpga_verification.altera.video.uvm import (
    BaseVIPScoreboard,
    VIPCheckMode,
    PacketExpectation,
    VIPInputPacketPolicy,
    VIPResult,
)
from fpga_verification.altera.video.uvm import scoreboard as scoreboard_module


def _video_packet(fmt, size, value=0):
    return VIPVideoPacket([value] * fmt.frame_symbol_count(size))


_scoreboard_ids = count()


def _scoreboard(fmt=None, **kwargs):
    return BaseVIPScoreboard(
        f"scoreboard_{next(_scoreboard_ids)}",
        None,
        sink_fmt=fmt or VideoFormat(8),
        **kwargs,
    )


def test_sink_format_is_required():
    with pytest.raises(ValueError, match="sink_fmt must be provided"):
        BaseVIPScoreboard("no_sink_scoreboard", None, source_fmt=VideoFormat(8))


def test_add_prediction_queues_exact_shape_and_drop_results():
    scoreboard = _scoreboard()

    scoreboard._add_prediction(
        VIPControlPacket(4, 2), VIPResult.exact(VIPControlPacket(4, 2))
    )
    scoreboard._add_prediction(
        VIPUserPacket(1, [9]),
        VIPResult.shape(VIPUserPacket(1, [1, 2]), reason="warm-up"),
    )
    scoreboard._add_prediction(object(), VIPResult.drop(reason="disabled"))

    assert len(scoreboard.expected_queue) == 2
    exact, shape = scoreboard.expected_queue
    assert exact.check is VIPCheckMode.EXACT
    assert shape.check is VIPCheckMode.SHAPE
    assert shape.reason == "warm-up"
    assert not scoreboard._failure


def test_add_prediction_rejects_non_vip_result_objects():
    scoreboard = _scoreboard()

    with pytest.raises(TypeError, match="VIPResult"):
        scoreboard._add_prediction(VIPControlPacket(4, 2), VIPControlPacket(4, 2))


def test_standard_vip_results_cover_exact_shape_and_drop():
    expected = object()

    exact = VIPResult.exact(expected, tolerance=2, reason="model")
    assert exact.policy is VIPInputPacketPolicy.EXACT
    assert exact.expected is expected
    assert exact.tolerance == 2

    shape = VIPResult.shape(reason="undefined warm-up data")
    assert shape.policy is VIPInputPacketPolicy.SHAPE
    assert shape.expected is None

    drop = VIPResult.drop(reason="accumulating")
    assert drop.policy is VIPInputPacketPolicy.DROP
    assert drop.expected is None


def test_standard_vip_result_rejects_invalid_contracts():
    with pytest.raises(ValueError, match="requires an expected value"):
        VIPResult(VIPInputPacketPolicy.EXACT)
    with pytest.raises(ValueError, match="cannot have an expected value"):
        VIPResult(VIPInputPacketPolicy.DROP, expected=object())
    with pytest.raises(ValueError, match="must be >= 0"):
        VIPResult.exact(object(), tolerance=-1)


def test_exact_control_comparison_rejects_wrong_geometry():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))

    scoreboard.data_out_export.write(VIPControlPacket(3, 2))

    assert isinstance(scoreboard._failure, AssertionError)
    assert "expected width 4" in str(scoreboard._failure)


def test_shape_control_comparison_still_checks_geometry():
    scoreboard = _scoreboard()
    control = VIPControlPacket(4, 2)
    scoreboard.add_expectation(PacketExpectation(control, check=VIPCheckMode.SHAPE))
    scoreboard.data_out_export.write(control)

    assert not scoreboard.expected_queue
    assert scoreboard._failure is None


def test_exact_video_comparison_checks_decoded_frame_content():
    fmt = VideoFormat(8)
    size = FrameSize(2, 2)
    scoreboard = _scoreboard(fmt)
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(2, 2)))
    scoreboard.add_expectation(PacketExpectation(_video_packet(fmt, size, value=0)))
    scoreboard.data_out_export.write(VIPControlPacket(2, 2))
    scoreboard.data_out_export.write(_video_packet(fmt, size, value=1))

    assert isinstance(scoreboard._failure, AssertionError)
    assert "frame mismatch" in str(scoreboard._failure)


def test_exact_video_comparison_supports_parallel_pixels():
    fmt = VideoFormat(10, pixels_in_parallel=2)
    size = FrameSize(3, 2)
    scoreboard = _scoreboard(fmt)
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(3, 2)))
    scoreboard.add_expectation(PacketExpectation(_video_packet(fmt, size, value=7)))

    scoreboard.data_out_export.write(VIPControlPacket(3, 2))
    scoreboard.data_out_export.write(_video_packet(fmt, size, value=7))

    assert scoreboard._failure is None
    assert scoreboard.output_frames_cnt == 1


def test_shape_video_comparison_checks_payload_length_only():
    fmt = VideoFormat(8)
    size = FrameSize(2, 2)
    scoreboard = _scoreboard(fmt)
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(2, 2)))
    scoreboard.add_expectation(
        PacketExpectation(_video_packet(fmt, size), check=VIPCheckMode.SHAPE)
    )
    scoreboard.data_out_export.write(VIPControlPacket(2, 2))
    scoreboard.data_out_export.write(_video_packet(fmt, size, value=7))

    assert not scoreboard.expected_queue
    assert scoreboard.output_frames_cnt == 1
    assert scoreboard._failure is None


def test_exact_and_shape_user_comparisons_have_explicit_contracts():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPUserPacket(1, [1, 2])))
    scoreboard.data_out_export.write(VIPUserPacket(1, [1, 2]))
    assert scoreboard._failure is None

    scoreboard = _scoreboard()
    scoreboard.add_expectation(
        PacketExpectation(VIPUserPacket(1, [1, 2]), check=VIPCheckMode.SHAPE)
    )
    scoreboard.data_out_export.write(VIPUserPacket(1, [7, 8]))
    assert scoreboard._failure is None


def test_exact_and_shape_ancillary_comparisons_have_explicit_contracts():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPAncillaryPacket([1, 2])))
    scoreboard.data_out_export.write(VIPAncillaryPacket([1, 2]))
    assert scoreboard._failure is None

    scoreboard = _scoreboard()
    scoreboard.add_expectation(
        PacketExpectation(VIPAncillaryPacket([1, 2]), check=VIPCheckMode.SHAPE)
    )
    scoreboard.data_out_export.write(VIPAncillaryPacket([7, 8]))
    assert scoreboard._failure is None


def test_default_drop_contract_rejects_any_unexpected_user_output():
    scoreboard = _scoreboard()

    scoreboard.data_out_export.write(VIPUserPacket(1, [1]))

    assert isinstance(scoreboard._failure, AssertionError)
    assert str(scoreboard._failure) == "Unexpected output USER1 packet"


def test_wrong_packet_type_is_fatal_without_consuming_expectation():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))

    scoreboard.data_out_export.write(VIPVideoPacket([0]))

    assert len(scoreboard.expected_queue) == 1
    assert isinstance(scoreboard._failure, AssertionError)


def test_reset_aborts_pending_expectations_and_calls_custom_hook():
    class ResetAwareScoreboard(BaseVIPScoreboard):
        def __init__(self):
            super().__init__("reset_aware", None, sink_fmt=VideoFormat(8))
            self.reset_count = 0

        def on_reset(self):
            self.reset_count += 1

    scoreboard = ResetAwareScoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))

    scoreboard.reset()

    assert not scoreboard.expected_queue
    assert scoreboard.reset_count == 1
    assert scoreboard._failure is None


def test_reset_does_not_mask_an_already_recorded_mismatch():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))
    scoreboard.data_out_export.write(VIPControlPacket(3, 2))

    scoreboard.reset()

    with pytest.raises(AssertionError, match="expected width 4"):
        scoreboard.check_phase()


def test_unresolved_reset_is_inactive_until_the_testbench_drives_it():
    class UnresolvedReset:
        value = Logic("Z")

    scoreboard = _scoreboard(reset=UnresolvedReset())

    assert scoreboard._reset_active() is False


def test_missing_expectation_fails_in_check_phase():
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))

    with pytest.raises(AssertionError, match="Missing output packets"):
        scoreboard.check_phase()


def test_drain_times_out_when_an_expectation_never_arrives(monkeypatch):
    scoreboard = _scoreboard()
    scoreboard.add_expectation(PacketExpectation(VIPControlPacket(4, 2)))

    async def timeout(*args, **kwargs):
        raise scoreboard_module.SimTimeoutError()

    monkeypatch.setattr(scoreboard_module, "with_timeout", timeout)

    with pytest.raises(AssertionError, match="1 expectation.*remain"):
        asyncio.run(scoreboard.drain(1, "us"))


def test_drain_observes_the_configured_quiet_window(monkeypatch):
    scoreboard = _scoreboard(clock=object(), quiet_cycles=3)
    edges = 0

    async def rising_edge(clock):
        nonlocal edges
        edges += 1

    async def next_timestep():
        return None

    monkeypatch.setattr(scoreboard_module, "RisingEdge", rising_edge)
    monkeypatch.setattr(scoreboard_module, "NextTimeStep", next_timestep)

    asyncio.run(scoreboard.drain(1, "us"))

    assert edges == 3


def test_drain_restarts_for_an_expectation_created_during_quiet_window(monkeypatch):
    scoreboard = _scoreboard(clock=object(), quiet_cycles=2)
    expected = VIPControlPacket(4, 2)
    edges = 0

    async def rising_edge(clock):
        nonlocal edges
        edges += 1
        if edges == 1:
            scoreboard.add_expectation(PacketExpectation(expected))

    async def next_timestep():
        return None

    async def complete_late_expectation(awaitable, *args, **kwargs):
        scoreboard.data_out_export.write(expected)

    monkeypatch.setattr(scoreboard_module, "RisingEdge", rising_edge)
    monkeypatch.setattr(scoreboard_module, "NextTimeStep", next_timestep)
    monkeypatch.setattr(scoreboard_module, "with_timeout", complete_late_expectation)

    asyncio.run(scoreboard.drain(1, "us"))

    assert not scoreboard.expected_queue
    assert scoreboard._failure is None
    assert edges == 3


def test_drain_rejects_extra_output_during_quiet_window(monkeypatch):
    scoreboard = _scoreboard(clock=object(), quiet_cycles=2)

    async def rising_edge(clock):
        scoreboard.data_out_export.write(VIPControlPacket(4, 2))

    async def next_timestep():
        return None

    monkeypatch.setattr(scoreboard_module, "RisingEdge", rising_edge)
    monkeypatch.setattr(scoreboard_module, "NextTimeStep", next_timestep)

    with pytest.raises(AssertionError, match="Unexpected output CONTROL packet"):
        asyncio.run(scoreboard.drain(1, "us"))
