# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Strict ordered scoreboard engine for Altera Avalon-ST Video packets."""

from __future__ import annotations

import logging
from collections import deque
from dataclasses import dataclass
from enum import Enum

import cocotb
from cocotb.triggers import (
    Edge,
    Event,
    NextTimeStep,
    RisingEdge,
    SimTimeoutError,
    with_timeout,
)
from pyuvm import uvm_scoreboard

from fpga_verification.altera.video import (
    VIPAncillaryPacket,
    VIPControlPacket,
    VIPFrameCodec,
    VIPPacket,
    VIPUserPacket,
    VIPVideoPacket,
)
from fpga_verification.sim.analysis.pyuvm import AnalysisImp
from fpga_verification.video import FrameSize, compare_frames


class VIPCheckMode(str, Enum):
    """How an expected packet is verified."""

    EXACT = "exact"
    SHAPE = "shape"


class VIPUserPolicy(str, Enum):
    """USER-packet prediction policy for VIP behavior models."""

    DROP = "drop"
    PASSTHROUGH = "passthrough"


class VIPInputPacketPolicy(str, Enum):
    """How one input VIP packet maps to the output stream."""

    EXACT = "exact"
    SHAPE = "shape"
    DROP = "drop"


@dataclass(frozen=True)
class VIPResult:
    """Standard behaviour-model result for one input VIP packet."""

    policy: VIPInputPacketPolicy
    expected: object = None
    reason: str = ""
    tolerance: int = 0

    def __post_init__(self):
        object.__setattr__(self, "policy", VIPInputPacketPolicy(self.policy))
        object.__setattr__(self, "tolerance", int(self.tolerance))
        if self.tolerance < 0:
            raise ValueError("VIPResult.tolerance must be >= 0")
        if self.policy is VIPInputPacketPolicy.EXACT and self.expected is None:
            raise ValueError("EXACT result requires an expected value")
        if self.policy is VIPInputPacketPolicy.DROP:
            if self.expected is not None:
                raise ValueError("DROP result cannot have an expected value")
            if self.tolerance:
                raise ValueError("DROP result cannot have a tolerance")

    @classmethod
    def exact(cls, expected, *, tolerance=0, reason=""):
        return cls(
            VIPInputPacketPolicy.EXACT,
            expected=expected,
            reason=reason,
            tolerance=tolerance,
        )

    @classmethod
    def shape(cls, expected=None, *, reason=""):
        return cls(
            VIPInputPacketPolicy.SHAPE,
            expected=expected,
            reason=reason,
        )

    @classmethod
    def drop(cls, *, reason=""):
        return cls(VIPInputPacketPolicy.DROP, reason=reason)


@dataclass(frozen=True)
class PacketExpectation:
    """One expected output packet and its explicit comparison contract."""

    packet: VIPPacket
    check: VIPCheckMode = VIPCheckMode.EXACT
    reason: str = ""
    tolerance: int = 0

    def __post_init__(self):
        if not isinstance(self.packet, VIPPacket):
            raise TypeError("PacketExpectation.packet must be a VIPPacket")
        object.__setattr__(self, "check", VIPCheckMode(self.check))
        if int(self.tolerance) < 0:
            raise ValueError("PacketExpectation.tolerance must be >= 0")


class BaseVIPScoreboard(uvm_scoreboard):
    """Ordered protocol-level comparison engine for one VIP output stream.

    Subclasses implement IP semantics through ``process_input_packet()``,
    ``process_control_transaction()`` and ``on_reset()``.  They dispatch to the
    behavior model's explicit ``process_control_packet()`` /
    ``process_user_packet()`` / ``process_video_packet()`` prediction methods
    and queue the returned :class:`VIPResult` predictions through
    :meth:`_add_prediction`; this base class only enforces packet order and the
    selected protocol-level comparison mode.
    """

    def __init__(
        self,
        name,
        parent,
        source_fmt=None,
        sink_fmt=None,
        *,
        clock=None,
        reset=None,
        reset_active_level=True,
        quiet_cycles=0,
    ):
        super().__init__(name, parent)
        if sink_fmt is None:
            raise ValueError("sink_fmt must be provided")
        if int(quiet_cycles) < 0:
            raise ValueError("quiet_cycles must be >= 0")

        self.data_in_export = (
            AnalysisImp("data_in_export", self, self._process_input_packet)
            if source_fmt is not None
            else None
        )
        self.data_out_export = AnalysisImp(
            "data_out_export", self, self._process_output_packet
        )
        self.control_export = AnalysisImp(
            "control_export", self, self._process_control_transaction
        )
        self.log = logging.getLogger(f"cocotb.base_vip_scoreboard.{name}")

        self.vip_input_codec = (
            VIPFrameCodec(source_fmt) if source_fmt is not None else None
        )
        self.vip_output_codec = VIPFrameCodec(sink_fmt)
        self.clock = clock
        self.reset_signal = reset
        self.reset_active_level = bool(reset_active_level)
        self.quiet_cycles = int(quiet_cycles)
        self._in_reset = False

        self.expected_queue = deque()
        self.last_output_size = None
        self.protocol_epoch = 0
        self.input_frames_cnt = 0
        self.output_frames_cnt = 0
        self.waited_frames_cnt = 0

        self._failure = None
        self._frame_checked = Event()
        self._queue_changed = Event()
        self._reset_task = None

    def add_expectation(self, expectation: PacketExpectation):
        """Append exactly one output packet expectation in protocol order."""
        if not isinstance(expectation, PacketExpectation):
            raise TypeError("expectation must be a PacketExpectation")
        if self._failure is not None:
            return
        self.expected_queue.append(expectation)
        self._queue_changed.set()

    def _add_prediction(self, expected, result):
        """Queue one behavior-model prediction as an ordered expectation."""
        if not isinstance(result, VIPResult):
            raise TypeError("behavior-model predictions must be VIPResult objects")
        if result.policy is VIPInputPacketPolicy.DROP:
            return
        self.add_expectation(
            PacketExpectation(
                expected,
                check=VIPCheckMode(result.policy.value),
                reason=result.reason,
                tolerance=result.tolerance,
            )
        )

    def process_input_packet(self, packet: VIPPacket):
        """Map an observed input packet to zero or more output expectations."""

    def process_control_transaction(self, transaction):
        """Apply an observed Avalon-MM/control transaction to IP state."""

    def on_reset(self):
        """Reset transient custom-scoreboard/behaviour-model state."""

    def get_frame_count(self):
        return self.output_frames_cnt

    def process_frame_done(self):
        self.output_frames_cnt += 1
        self._frame_checked.set()

    def _record_failure(self, exc):
        if self._failure is None:
            self._failure = exc
        self._frame_checked.set()
        self._queue_changed.set()

    def _raise_failure(self):
        if self._failure is not None:
            raise self._failure

    def _process_input_packet(self, packet):
        if self._in_reset or self._failure is not None:
            return
        try:
            self.process_input_packet(packet)
            if isinstance(packet, VIPVideoPacket):
                self.input_frames_cnt += 1
        except Exception as exc:
            self._record_failure(exc)

    def _process_control_transaction(self, transaction):
        if self._in_reset or self._failure is not None:
            return
        try:
            self.process_control_transaction(transaction)
        except Exception as exc:
            self._record_failure(exc)

    def _process_output_packet(self, packet):
        """Match one observed output packet against the next expectation."""
        if self._in_reset or self._failure is not None:
            return
        try:
            if not self.expected_queue:
                raise AssertionError(f"Unexpected output {self._packet_name(packet)} packet")

            expectation = self.expected_queue[0]
            if type(packet) is not type(expectation.packet):
                raise AssertionError(
                    f"Unexpected output {self._packet_name(packet)} packet; "
                    f"expected {self._packet_name(expectation.packet)}"
                )

            self.expected_queue.popleft()
            self._queue_changed.set()
            self._compare_packet(packet, expectation)
            if isinstance(packet, VIPControlPacket):
                self.last_output_size = FrameSize(packet.width, packet.height)
            if isinstance(packet, VIPVideoPacket):
                self.process_frame_done()
        except Exception as exc:
            self._record_failure(exc)

    @staticmethod
    def _packet_name(packet):
        if isinstance(packet, VIPAncillaryPacket):
            return "ANCILLARY"
        if isinstance(packet, VIPControlPacket):
            return "CONTROL"
        if isinstance(packet, VIPVideoPacket):
            return "VIDEO"
        if isinstance(packet, VIPUserPacket):
            return f"USER{packet.user_type}"
        return getattr(getattr(packet, "packet_type", None), "name", "UNKNOWN")

    def _compare_packet(self, packet, expectation):
        packet_ref = expectation.packet
        if expectation.check is VIPCheckMode.SHAPE:
            self._compare_shape(packet, packet_ref)
            return

        if isinstance(packet, VIPControlPacket):
            self._compare_control_packet(packet, packet_ref)
        elif isinstance(packet, VIPAncillaryPacket):
            self._compare_payload_packet(
                packet,
                packet_ref,
                name="ANCILLARY",
                exact=True,
            )
        elif isinstance(packet, VIPUserPacket):
            self._compare_user_packet(packet, packet_ref, exact=True)
        elif isinstance(packet, VIPVideoPacket):
            self._compare_video_packet(packet, packet_ref, expectation.tolerance)
        else:
            raise AssertionError(f"Unsupported VIP packet type: {packet.packet_type}")

    def _compare_shape(self, packet, packet_ref):
        if isinstance(packet, VIPControlPacket):
            self._compare_control_packet(packet, packet_ref)
        elif isinstance(packet, VIPAncillaryPacket):
            self._compare_payload_packet(
                packet,
                packet_ref,
                name="ANCILLARY",
                exact=False,
            )
        elif isinstance(packet, VIPUserPacket):
            self._compare_user_packet(packet, packet_ref, exact=False)
        elif isinstance(packet, VIPVideoPacket):
            assert len(packet.payload) == len(packet_ref.payload), (
                f"expected VIDEO payload length {len(packet_ref.payload)}, "
                f"got {len(packet.payload)}"
            )
        else:
            raise AssertionError(f"Unsupported VIP packet type: {packet.packet_type}")

    @staticmethod
    def _compare_control_packet(packet, packet_ref):
        assert packet_ref.width == packet.width, (
            f"expected width {packet_ref.width}, got {packet.width}"
        )
        assert packet_ref.height == packet.height, (
            f"expected height {packet_ref.height}, got {packet.height}"
        )
        assert packet.interlacing.is_interlaced == packet_ref.interlacing.is_interlaced, (
            f"expected interlacing {packet_ref.interlacing}, "
            f"got {packet.interlacing}"
        )

    @staticmethod
    def _compare_payload_packet(packet, packet_ref, *, name, exact):
        if exact:
            assert packet.payload == packet_ref.payload, f"{name} payload mismatch"
        else:
            assert len(packet.payload) == len(packet_ref.payload), (
                f"expected {name} payload length {len(packet_ref.payload)}, "
                f"got {len(packet.payload)}"
            )

    @staticmethod
    def _compare_user_packet(packet, packet_ref, *, exact):
        assert packet.user_type == packet_ref.user_type, (
            f"expected USER{packet_ref.user_type}, got USER{packet.user_type}"
        )
        if exact:
            assert packet.payload == packet_ref.payload, "USER payload mismatch"
        else:
            assert len(packet.payload) == len(packet_ref.payload), (
                f"expected USER payload length {len(packet_ref.payload)}, "
                f"got {len(packet.payload)}"
            )

    def _compare_video_packet(self, packet, packet_ref, tolerance):
        if self.last_output_size is None:
            raise AssertionError("VIDEO packet arrived before CONTROL packet")
        frame_ref = self.vip_output_codec.video_packet_to_frame(packet_ref, self.last_output_size)
        frame_out = self.vip_output_codec.video_packet_to_frame(packet, self.last_output_size)
        compare_frames(frame_out, frame_ref, tolerance=int(tolerance))

    def _reset_active(self):
        try:
            value = bool(int(self.reset_signal.value))
        except ValueError:
            # Top-level inputs can be unresolved before the testbench performs
            # its first drive (notably under Questa).  Defer classification
            # until the first signal change instead of killing the watcher.
            return False
        return value == self.reset_active_level

    def reset(self):
        """Abort pending protocol work while preserving an already-found error."""
        self._in_reset = True
        self.expected_queue.clear()
        self.last_output_size = None
        self.protocol_epoch += 1
        self._queue_changed.set()
        try:
            self.on_reset()
        except Exception as exc:
            self._record_failure(exc)

    async def _watch_reset(self):
        if self._reset_active():
            self.reset()
        while True:
            trigger = getattr(self.reset_signal, "value_change", None)
            await trigger if trigger is not None else Edge(self.reset_signal)
            if self._reset_active():
                self.reset()
            else:
                self._in_reset = False

    async def run_phase(self):
        if self.reset_signal is not None:
            self._reset_task = cocotb.start_soon(self._watch_reset())

    def check_phase(self):
        self._raise_failure()
        if self.expected_queue:
            raise AssertionError(
                f"Missing output packets: {len(self.expected_queue)} expectation(s) remain"
            )

    async def wait_frame_checked(self, timeout=1, timeout_unit="ms", *, after=None):
        """Wait until one more expected VIDEO packet has been checked."""
        target = self.waited_frames_cnt + 1 if after is None else int(after) + 1
        while self.get_frame_count() < target and self._failure is None:
            self._frame_checked.clear()
            try:
                await with_timeout(self._frame_checked.wait(), timeout, timeout_unit)
            except SimTimeoutError as exc:
                raise AssertionError(
                    f"Frame check timeout after {timeout} {timeout_unit}: "
                    f"got {self.get_frame_count()} of {target} expected frames"
                ) from exc
        self._raise_failure()
        self.waited_frames_cnt = max(self.waited_frames_cnt, target)

    async def drain(self, timeout, timeout_unit="ms", *, quiet_cycles=None):
        """Wait for all expectations, then require a quiet output window.

        An output packet during the quiet window is always a failure: by then
        there is no matching expectation left.  ``quiet_cycles=0`` disables the
        additional observation window.
        """
        cycles = self.quiet_cycles if quiet_cycles is None else int(quiet_cycles)
        if cycles < 0:
            raise ValueError("quiet_cycles must be >= 0")
        if cycles and self.clock is None:
            raise RuntimeError("drain quiet window requires scoreboard clock")

        while True:
            while self.expected_queue and self._failure is None:
                self._queue_changed.clear()
                try:
                    await with_timeout(
                        self._queue_changed.wait(),
                        timeout,
                        timeout_unit,
                    )
                except SimTimeoutError as exc:
                    raise AssertionError(
                        f"Drain timeout after {timeout} {timeout_unit}: "
                        f"{len(self.expected_queue)} expectation(s) remain"
                    ) from exc

            self._raise_failure()

            if cycles == 0:
                return

            for _ in range(cycles):
                await RisingEdge(self.clock)
                # Let monitors triggered by the same clock edge publish before
                # deciding whether the output stream remained quiet.
                await NextTimeStep()
                self._raise_failure()
                if self.expected_queue:
                    break
            else:
                return
