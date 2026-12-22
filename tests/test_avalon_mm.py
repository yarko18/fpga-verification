# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

import asyncio
import logging

import pytest
from pyuvm import uvm_active_passive_enum, uvm_component, uvm_root

from cocotbext.avalon import AvalonMMBus, AvalonMMMasterBFM
from fpga_verification.altera.avalon import AvalonMMAgent
from fpga_verification.altera.avalon import uvm as avalon_uvm


@pytest.fixture(autouse=True)
def isolated_uvm_hierarchy():
    """Give each unit test a fresh hierarchy, including parametrized cases."""
    uvm_root().clear_children()
    uvm_component.clear_components()
    yield
    uvm_root().clear_children()
    uvm_component.clear_components()


class _Signal:
    def __init__(self, width):
        self.width = width
        self.value = 0

    def __len__(self):
        return self.width


def _bus():
    return AvalonMMBus(
        address=_Signal(8),
        writedata=_Signal(32),
        write=_Signal(1),
        read=_Signal(1),
        readdata=_Signal(32),
        byteenable=_Signal(4),
        label="test_mm",
    )


def test_master_packet_log_level_accepts_string():
    bfm = AvalonMMMasterBFM(
        _bus(),
        clock=object(),
        packet_logging=True,
        packet_log_level="debug",
    )

    assert bfm.packet_logging is True
    assert bfm.packet_log_level == logging.DEBUG


def test_master_set_packet_logging_updates_level():
    bfm = AvalonMMMasterBFM(_bus(), clock=object())

    bfm.set_packet_logging(True, "warning")

    assert bfm.packet_logging is True
    assert bfm.packet_log_level == logging.WARNING


def test_master_packet_log_level_rejects_unknown_string():
    with pytest.raises(ValueError, match="Unknown log level"):
        AvalonMMMasterBFM(_bus(), clock=object(), packet_log_level="verbose")


def test_passive_agent_routes_packet_logging_to_monitor():
    agent = AvalonMMAgent(
        "passive_agent",
        None,
        _bus(),
        clock=object(),
        packet_logging=True,
        packet_log_level="warning",
    )

    agent.build_phase()

    assert agent.monitor.packet_logging is True
    assert agent.monitor.packet_log_level == logging.WARNING
    assert agent.master is None


def test_active_agent_routes_packet_logging_to_master():
    agent = AvalonMMAgent(
        "active_agent",
        None,
        _bus(),
        clock=object(),
        is_active=uvm_active_passive_enum.UVM_ACTIVE,
        packet_logging=True,
        packet_log_level="warning",
    )

    agent.build_phase()

    assert agent.monitor.packet_logging is False
    assert agent.master.packet_logging is True
    assert agent.master.packet_log_level == logging.WARNING


def test_agent_fixed_wait_configuration():
    agent = AvalonMMAgent(
        "fixed_wait_agent", None, _bus(), clock=object(),
        is_active=uvm_active_passive_enum.UVM_ACTIVE,
        read_wait_time=5, write_wait_time=1,
    )
    agent.build_phase()
    for component in (agent.master, agent.monitor):
        assert component.read_wait_time == 5
        assert component.write_wait_time == 1


def _observe_cycles(monkeypatch, cycles, *, waitrequest=False):
    bus = _bus()
    reset = _Signal(1)
    if waitrequest:
        bus.waitrequest = _Signal(1)
    monitor = avalon_uvm.AvalonMMMonitor(
        "fixed_wait_monitor", None, bus, clock=object(), reset=reset,
        read_wait_time=0 if waitrequest else 5,
        write_wait_time=0 if waitrequest else 1,
    )
    observations = []
    cycle_number = 0
    steps = iter(cycles)

    async def edge(clock):
        nonlocal cycle_number
        values = next(steps, None)
        if values is None:
            raise StopAsyncIteration
        cycle_number += 1
        for name, value in values.items():
            signal = reset if name == "reset" else getattr(bus, name)
            signal.value = value

    monkeypatch.setattr(avalon_uvm, "RisingEdge", edge)
    monkeypatch.setattr(
        monitor.analysis_port, "write",
        lambda transaction: observations.append((cycle_number, transaction)),
    )
    with pytest.raises(StopAsyncIteration):
        asyncio.run(monitor.run_phase())
    return observations


def test_monitor_fixed_wait_acceptance(monkeypatch):
    """Publish once per transfer, including consecutive writes without idle."""
    observations = _observe_cycles(monkeypatch, [
        {"write": 1, "address": 4, "writedata": 19}, {},
        {"address": 5, "writedata": 23}, {},
        {"write": 0, "read": 1, "address": 4}, {}, {}, {}, {}, {},
        {"read": 0},
    ])
    assert [(cycle, tx.kind, tx.address, tx.data) for cycle, tx in observations] == [
        (2, "write", 4, 19), (4, "write", 5, 23), (10, "read", 4, None),
    ]


def test_monitor_reset_aborts_fixed_wait(monkeypatch):
    observations = _observe_cycles(monkeypatch, [
        {"read": 1}, {}, {"reset": 1, "read": 0},
        {"reset": 0, "write": 1, "address": 7, "writedata": 11}, {},
        {"write": 0},
    ])
    assert [(cycle, tx.kind, tx.address) for cycle, tx in observations] == [
        (5, "write", 7),
    ]


@pytest.mark.parametrize("change", [{"write": 0}, {"address": 5}, {"writedata": 9}])
def test_monitor_rejects_broken_fixed_request(monkeypatch, change):
    with pytest.raises(RuntimeError, match="fixed wait"):
        _observe_cycles(monkeypatch, [
            {"write": 1, "address": 4, "writedata": 8}, change,
        ])


def test_monitor_waitrequest_acceptance(monkeypatch):
    observations = _observe_cycles(monkeypatch, [
        {"write": 1, "waitrequest": 1}, {}, {"waitrequest": 0},
        {"address": 1}, {"write": 0},
    ], waitrequest=True)
    assert [(cycle, tx.address) for cycle, tx in observations] == [(3, 0), (4, 1)]


@pytest.mark.parametrize("parameter", ["read_wait_time", "write_wait_time"])
def test_monitor_invalid_fixed_wait(parameter):
    bus = _bus()
    with pytest.raises(ValueError, match="non-negative"):
        avalon_uvm.AvalonMMMonitor(
            "invalid_wait", None, bus, object(), **{parameter: -1},
        )
    bus.waitrequest = _Signal(1)
    with pytest.raises(ValueError, match="without waitrequest"):
        avalon_uvm.AvalonMMMonitor(
            "invalid_wait_bus", None, bus, object(), **{parameter: 1},
        )
