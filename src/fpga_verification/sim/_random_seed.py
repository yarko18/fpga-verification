# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Cocotb random-seed handling shared by runners and matrix reporting."""

from __future__ import annotations

import os
import xml.etree.ElementTree as ET
from pathlib import Path


def apply_random_seed(seed: int | None, *, quiet: bool = False) -> None:
    """Fix the cocotb random seed for this run and every matrix worker."""
    if seed is None:
        return
    os.environ["COCOTB_RANDOM_SEED"] = str(seed)
    if not quiet:
        print(f"Random seed: {seed}", flush=True)


def read_results_random_seed(results_xml) -> int | None:
    """Return the cocotb random seed recorded in a simulator results file."""
    try:
        properties = ET.parse(results_xml).getroot().iter("property")
    except (OSError, ET.ParseError):
        return None
    for prop in properties:
        if prop.get("name") == "random_seed":
            value = prop.get("value")
            if value is not None and value.isdigit():
                return int(value)
    return None


def report_random_seed(results_xml) -> None:
    """Print the seed used by one simulation run, with a rerun hint.

    Fixed seeds were already announced before the run; only auto-generated
    seeds are reported here, next to the recorded results.
    """
    seed = read_results_random_seed(results_xml)
    if seed is None:
        return
    if os.environ.get("COCOTB_RANDOM_SEED") == str(seed):
        return
    print(f"Random seed: {seed} (rerun with: --seed {seed})", flush=True)


__all__ = [
    "apply_random_seed",
    "read_results_random_seed",
    "report_random_seed",
]
