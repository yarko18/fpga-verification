# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import random

import cocotb
import pytest

from fpga_verification.sim import make_rng


def test_rng_uses_current_test_seed(monkeypatch):
    """Resolve the seed at creation time and leave the global RNG untouched."""
    monkeypatch.setattr(cocotb, "is_simulation", True)
    monkeypatch.setattr(cocotb, "RANDOM_SEED", 123, raising=False)
    state = random.getstate()
    first = make_rng()
    monkeypatch.setattr(cocotb, "RANDOM_SEED", 456)
    second = make_rng()
    first_reference = random.Random(123)
    second_reference = random.Random(456)

    assert [first.getrandbits(64) for _ in range(8)] == [
        first_reference.getrandbits(64) for _ in range(8)
    ]
    assert [second.getrandbits(64) for _ in range(8)] == [
        second_reference.getrandbits(64) for _ in range(8)
    ]
    assert random.getstate() == state


def test_rng_requires_seed_outside_simulation(monkeypatch):
    """Host-side test discovery must not silently create unseeded stimulus."""
    monkeypatch.setattr(cocotb, "is_simulation", False)
    monkeypatch.delattr(cocotb, "RANDOM_SEED", raising=False)

    with pytest.raises(RuntimeError, match="pass an explicit seed"):
        make_rng()


@pytest.mark.parametrize("in_simulation", [False, True])
def test_rng_explicit_seed(monkeypatch, in_simulation):
    """An explicit seed, including zero, takes precedence over cocotb's seed."""
    monkeypatch.setattr(cocotb, "is_simulation", in_simulation)
    monkeypatch.setattr(cocotb, "RANDOM_SEED", 456, raising=False)
    rng = make_rng(0)
    reference = random.Random(0)

    assert [rng.getrandbits(64) for _ in range(8)] == [
        reference.getrandbits(64) for _ in range(8)
    ]
