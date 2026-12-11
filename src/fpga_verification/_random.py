# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Adapt explicit random sources for array generation without global seeding."""

from random import Random

import numpy as np


def as_numpy_rng(rng):
    """Use a NumPy RNG directly, or derive one from a Python RNG or seed."""
    if isinstance(rng, np.random.Generator):
        return rng
    if isinstance(rng, Random):
        rng = rng.getrandbits(128)
    return np.random.default_rng(rng)
