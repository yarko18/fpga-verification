# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Preserve scfifo's invalid write-pipeline entries in two-state simulation."""

import re

from ...model import ModelFix


def apply(model):
    """Use an extra address bit instead of X for an unfilled pipeline stage.

    Intel's show-ahead model resets delayed write addresses to X. Verilator
    turns them into zero, exposing address zero a cycle early and consuming
    its pending-data flag before the empty flag can clear. Keep invalid
    entries distinct from every address, including the last FIFO location.
    """
    matches = list(re.finditer(r"(?ms)^module\s+scfifo\s*\(.*?^endmodule\b", model))
    if len(matches) != 1:
        raise ValueError("Expected one scfifo module in altera_mf.v")
    match = matches[0]
    body = match.group()

    def replace(pattern, replacement, expected):
        nonlocal body
        body, count = re.subn(pattern, replacement, body)
        if count != expected:
            raise ValueError(
                f"Unexpected scfifo write-latency model: expected {expected} "
                f"matches for {pattern!r}, found {count}"
            )

    invalid = "{(lpm_widthu+1){1'b1}}"
    replace(
        r"reg\s+\[lpm_widthu-1:0\]\s+(write_latency[123]);",
        rf"reg [lpm_widthu:0] \1 = {invalid};",
        3,
    )
    replace(r"(write_latency[12]) <= 1'bx;", rf"\1 <= {invalid};", 4)
    replace(r"(write_latency[12]) !== 1'bx", r"!\1[lpm_widthu]", 2)
    # Invalid array reads must remain false for comparisons with either 0 or 1.
    replace(
        r"data_shown\[(write_latency[12])\]\s*==\s*(1'b[01])",
        r"(!\1[lpm_widthu] && data_shown[\1] == \2)",
        4,
    )
    replace(
        r"if \((write_latency[23]) !== (write_latency[12])\)",
        r"if (!\2[lpm_widthu] && (\1 !== \2))",
        3,
    )
    return model[:match.start()] + body + model[match.end():]


PATCH = ModelFix(name="scfifo_write_latency", transform=apply)
