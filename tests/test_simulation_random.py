# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import random

import cocotb
import numpy as np
import pytest

from fpga_verification.altera.video import FrameSize, ImageGenerator, VideoFormat
from fpga_verification.formats import QFormat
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


def test_rng_array_generators(monkeypatch):
    """One root RNG reproduces scalar, image, and fixed-point stimulus."""
    def reject_global(*args, **kwargs):
        raise AssertionError("Explicit RNG must not use global NumPy randomness")

    monkeypatch.setattr(np.random, "randint", reject_global)
    monkeypatch.setattr(np.random, "uniform", reject_global)

    def stimulus():
        rng = make_rng(123)
        images = ImageGenerator(VideoFormat(8), rng=rng)
        qformat = QFormat(8, 0, signed=False)
        return (
            rng.randint(1, 64),
            images.random(FrameSize(8, 4)),
            images.random(FrameSize(8, 4)),
            qformat.randomize(32, rng=rng),
            qformat.randomize(32, rng=rng),
            qformat.randomize(32, raw=False, low=0, high=1, rng=rng),
        )

    first = stimulus()
    second = stimulus()
    for left, right in zip(first, second):
        assert np.array_equal(left, right)
    assert not np.array_equal(first[1], first[2])
    assert not np.array_equal(first[3], first[4])
    assert np.all((first[5] >= 0) & (first[5] < 1))


def test_fixed_point_rng():
    """Keep direct NumPy RNGs and integer seeds available for model users."""
    qformat = QFormat(8, 0, signed=False)
    seeded = qformat.randomize(32, rng=0)
    supplied = qformat.randomize(32, rng=np.random.default_rng(0))

    assert np.array_equal(seeded, supplied)
    assert qformat.randomize(low=7, high=7, rng=make_rng(0)) == 7
