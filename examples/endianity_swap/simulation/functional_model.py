# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Pure endianity swap core operation."""


def swap_beat_symbols(symbols, symbols_per_beat):
    """Reverse the symbols of every beat-sized group of a payload.

    A trailing group shorter than one beat is reversed as-is: on the wire
    its tail lanes are invalid, so the DUT mirrors only the valid symbols
    of that beat.  Takes a sequence of integers, returns a list.
    """
    symbols_per_beat = int(symbols_per_beat)
    if symbols_per_beat <= 0:
        raise ValueError("symbols_per_beat must be positive")

    converted = []
    for start in range(0, len(symbols), symbols_per_beat):
        beat = symbols[start : start + symbols_per_beat]
        converted.extend(reversed(beat))
    return converted
