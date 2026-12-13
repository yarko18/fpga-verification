<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Stateless stream conversion

Consider a block that groups narrow words into wide words, splits wide words,
or changes a sample width. It has no application history between operations.
It may still need protocol context, such as the most recent frame geometry.

## Choose a value boundary

A symbol-level functional model accepts a list of symbols and a resolved
layout. It returns converted symbols. It should not need clocks, a DUT
handle, or pyuvm.

| Responsibility | Suitable owner |
| --- | --- |
| Independent widths and conversion choice | Configuration. |
| Packing ratio and derived formats | Immutable layout. |
| Grouping, splitting, masking, and padding | Functional model. |
| Remembered input geometry and reset | Thin behavior model, if needed. |
| Packet dispatch and expected queue | Scoreboard. |

A small truly stateless transform can call its functional model directly.
A remembered CONTROL geometry is state even when the arithmetic is stateless.

## Preserve the complete stream contract

For VIP transport, predict each supported input kind explicitly:

| Input | Prediction |
| --- | --- |
| CONTROL | Output geometry, including any sample-count change. |
| USER | Supported payload transformation and final-beat padding. |
| VIDEO | Converted payload symbols and their expected length. |

Keep all expectations in the same FIFO when they share one output stream.
Testing each kind separately does not prove that mixed traffic preserves order.

A payload-level adapter can handle partial or malformed data without first
pretending it is a complete image. If malformed data has only a defined output
length, provide the converted length in a SHAPE prediction. Complete the last
conversion group with zeros when the contract requires a full output beat;
do not truncate the tail or preserve the input length when packing changes it.
See the [VIDEO model contract](../concepts/modeling.md#malformed-input-and-partial-predictions).

## Compare performance in one domain

A converter can accept and produce different physical beat counts.

| Quantity | Definition |
| --- | --- |
| Input efficiency | Accepted input beats / measured input cycles. |
| Output efficiency | Accepted output beats / measured output cycles. |
| Beat conversion ratio | Output beats / input beats. |
| Input-equivalent output efficiency | Output efficiency / beat conversion ratio. |

The generic `PacketObservation` has one beat count. Calculate each side
separately, retain the corresponding side's metrics, and combine them in a
local helper. Do not interpret an efficiency derived using the other side's
beat count.

<!-- DIAGRAM: width-conversion — align one logical payload over different
input/output beat groupings and label partial final beats and timestamps. -->

Useful cases include every legal ratio, a partial last beat, mixed packet
types, continuous traffic, random pauses, and reset between operations.

Next: [stateful frame processing](stateful-transform.md).
