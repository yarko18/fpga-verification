# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Functional coverage for the parameterized adder example."""

from __future__ import annotations

from dataclasses import dataclass

from fpga_verification.sim import CoverageGroup, CoverageScope


_SCOPE = CoverageScope("top.adder_signs")


def _sign(value, width):
    return "-" if value & (1 << (width - 1)) else "+"


@dataclass(frozen=True)
class AdderOperation:
    """One checked addition attached to coverage sampling."""

    a: int
    b: int
    width: int


class OperandSignCoverage(CoverageGroup):
    """Cross the four operand-sign combinations."""

    def __init__(self, scope: CoverageScope = _SCOPE):
        from cocotb_coverage.coverage import CoverCross, CoverPoint

        a_sign = scope.item(
            "a_sign", unit="checked additions", description="Sign of operand A.",
        )
        b_sign = scope.item(
            "b_sign", unit="checked additions", description="Sign of operand B.",
        )
        super().__init__(
            CoverPoint(
                a_sign,
                xf=lambda operation: _sign(operation.a, operation.width),
                bins=["+", "-"],
            ),
            CoverPoint(
                b_sign,
                xf=lambda operation: _sign(operation.b, operation.width),
                bins=["+", "-"],
            ),
            CoverCross(
                scope.item(
                    "cross", unit="checked additions",
                    description="Pairs of operand signs after a successful check.",
                ),
                items=[a_sign, b_sign],
            ),
        )


def get_operand_sign_coverage() -> OperandSignCoverage:
    """Declare and return the operand-sign coverage group."""
    return OperandSignCoverage()
