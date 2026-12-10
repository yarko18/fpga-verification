# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Expose one matrix job's tests to cocotb without forcing skipped tests to run."""

import importlib
import json
import os

import cocotb

from ._matrix_execution import MATRIX_TEST_MODULE_ENV, MATRIX_TESTS_ENV
from ._matrix_planning import _is_cocotb_test


def _load_tests(test_module, fullnames):
    """Keep the original test objects, including simulator-resolved skip flags."""
    module = importlib.import_module(test_module)
    available = {
        value.fullname: value
        for value in vars(module).values()
        if _is_cocotb_test(value)
    }
    missing = set(fullnames) - available.keys()
    if missing:
        raise RuntimeError(
            "Planned matrix tests were not registered in the simulator: "
            + ", ".join(sorted(missing))
        )
    return {
        f"matrix_test_{index}": available[fullname]
        for index, fullname in enumerate(fullnames)
    }


if cocotb.is_simulation:
    globals().update(
        _load_tests(
            os.environ[MATRIX_TEST_MODULE_ENV],
            json.loads(os.environ[MATRIX_TESTS_ENV]),
        ),
    )
    # cocotb reads these after discovery. Its runner can restore process-level
    # selectors over extra_env, so clear them at the simulator boundary too.
    os.environ.pop("COCOTB_TEST_FILTER", None)
    os.environ.pop("COCOTB_TESTCASE", None)
