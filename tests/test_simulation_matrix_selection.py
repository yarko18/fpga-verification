# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import importlib.util
import sys

import pytest

from fpga_verification.sim._matrix_tests import _load_tests
from fpga_verification.sim._matrix_planning import discover_matrix_tests


def _test_module(monkeypatch, tmp_path, *, control_enabled):
    monkeypatch.setenv("MATRIX_CONTROL_ENABLED", str(int(control_enabled)))
    path = tmp_path / "matrix_skip_cases.py"
    path.write_text('''
import os

import cocotb
import pyuvm


@cocotb.test()
async def active(dut):
    raise AssertionError("This fixture only registers tests")


@cocotb.test(skip=True)
async def disabled(dut):
    raise AssertionError("A skipped test must not execute")


@pyuvm.test(skip=True)
class DisabledTest(pyuvm.uvm_test):
    async def run_phase(self):
        raise AssertionError("A skipped test must not execute")


@pyuvm.test(skip=os.environ["MATRIX_CONTROL_ENABLED"] != "1")
class ControlTest(pyuvm.uvm_test):
    async def run_phase(self):
        raise AssertionError("This fixture only registers tests")
''', encoding="utf-8")
    spec = importlib.util.spec_from_file_location("matrix_skip_cases", path)
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, module)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize("control_enabled", [False, True])
def test_matrix_skip_flags(monkeypatch, tmp_path, control_enabled):
    """Keep static cocotb/pyuvm skips and the current build's conditional skip."""
    module = _test_module(monkeypatch, tmp_path, control_enabled=control_enabled)
    names = [
        "matrix_skip_cases.disabled",
        "matrix_skip_cases.DisabledTest",
        "matrix_skip_cases.ControlTest",
    ]

    selected = list(_load_tests(module.__name__, names).values())

    assert [test.fullname for test in selected] == names
    assert [test.skip for test in selected] == [True, True, not control_enabled]
    assert selected[0] is module.disabled
    assert selected[1] is module.__DisabledTest
    assert selected[2] is module.__ControlTest


def test_matrix_selection(monkeypatch, tmp_path):
    """Export each planned object once; exclude unplanned tests and aliases."""
    module = _test_module(monkeypatch, tmp_path, control_enabled=True)
    module.active_alias = module.active

    selected = _load_tests(module.__name__, ["matrix_skip_cases.active"])

    assert list(selected.values()) == [module.active]


def test_matrix_regression_discovery(monkeypatch, tmp_path):
    """Recognize tests after cocotb imports its simulator regression manager."""
    importlib.import_module("cocotb.regression")
    module = _test_module(monkeypatch, tmp_path, control_enabled=False)
    names = [
        "matrix_skip_cases.active",
        "matrix_skip_cases.disabled",
        "matrix_skip_cases.DisabledTest",
        "matrix_skip_cases.ControlTest",
    ]

    discovered = discover_matrix_tests(module.__name__)
    selected = list(_load_tests(module.__name__, names).values())

    assert [test.fullname for test in discovered] == names
    assert [test.fullname for test in selected] == names
    assert [test.skip for test in selected] == [False, True, True, True]


def test_matrix_missing_test(monkeypatch, tmp_path):
    """Fail clearly if simulator imports do not register a planned test."""
    module = _test_module(monkeypatch, tmp_path, control_enabled=True)

    with pytest.raises(RuntimeError, match="matrix_skip_cases.missing"):
        _load_tests(module.__name__, ["matrix_skip_cases.missing"])
