# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Reproducible random generators for simulation stimulus."""

from random import Random


def make_rng(seed: int | None = None) -> Random:
    """Create a private Python RNG without changing the global random state.

    With no explicit seed, use the current ``cocotb.RANDOM_SEED``. Call this
    during test setup, not at module import time. Outside simulation, pass
    an explicit seed, for example ``make_rng(123)``.

    Each call creates a new generator. Calls with the same seed start the
    same sequence; retain the returned generator for subsequent draws.
    """
    if seed is None:
        import cocotb

        if not cocotb.is_simulation:
            raise RuntimeError(
                "make_rng() requires a running cocotb simulation; "
                "pass an explicit seed outside simulation"
            )
        seed = cocotb.RANDOM_SEED
    return Random(seed)


__all__ = ["make_rng"]
