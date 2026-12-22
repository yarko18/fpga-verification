# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Helpers for Quartus component generation and simulation models."""

from ._installation import resolve_quartus_root
from .simulation import prepare_intel_libraries, resolve_quartus_sim_lib

__all__ = [
    "prepare_intel_libraries",
    "resolve_quartus_root",
    "resolve_quartus_sim_lib",
]
