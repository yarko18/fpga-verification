<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Stateful frame processing

Consider a frame processor with manual and automatic modes. Manual mode uses
two register coefficients. Automatic mode derives coefficients from a history
of earlier frames. The arithmetic alone cannot predict the next output:
the model must also know the mode and history.

## Divide the responsibilities

| Part | Owns | Example |
| --- | --- | --- |
| Functional model | Calculation on explicit values. | Apply coefficients; compute frame statistics. |
| Behavior model | Mode, registers, history, and reset defaults. | Choose the coefficients for this frame. |
| Scoreboard | Packet dispatch and output comparison. | Wrap predicted symbols as an expected packet. |
| Environment | Register writes, stream connections, task lifecycle. | Connect accepted control writes to the model. |

An automatic algorithm may use only **previous** frames. Predict before adding
the current frame to the history if that is the hardware contract.

<!-- DIAGRAM: frame-history — show which previous frames determine the current
prediction, where the current frame enters history, and the warm-up interval. -->

Commit frame-derived state only after a complete valid frame. A malformed or
reset-aborted frame must not change state used by later packets of any type.
See the [VIDEO input rules](../concepts/modeling.md#malformed-input-and-partial-predictions).

## Warm-up is still an output contract

Suppose output data is undefined until the history window is full, but the
DUT must still emit one correctly sized frame. In a VIP behavior model, use a
shape prediction with an encodable carrier.

This private frame-processing fragment returns an array; the public
`process_video_packet()` encodes it to output symbols. It assumes `frame_in`
has the expected output geometry and `expected` is calculated in the ready branch:

```python
import numpy as np
from fpga_verification.altera.video.uvm import VIPResult


def predict_with_history(frame_in, history_ready, calculate, allowed_error=0):
    if not history_ready:
        return VIPResult.shape(
            np.zeros_like(frame_in),
            reason="history warm-up",
        )
    expected = calculate(frame_in)
    return VIPResult.exact(expected, tolerance=allowed_error)
```

When output geometry or sample representation differs, allocate a zero array
in that output format instead. Do not copy arbitrary input values into a
narrower output format merely because SHAPE ignores their values.

SHAPE still requires output. DROP means no output should exist.
See [policy versus comparison mode](../concepts/vip-verification.md#prediction-policy-versus-comparison-mode).

## Control ordering and reset

Update model registers from accepted writes. State exactly when a frame
captures the active coefficients. A write during a frame might affect the
current frame or only the next one; the test must follow the documented rule.

| Scenario | What to check |
| --- | --- |
| First frame after reset | Reset mode and warm-up output contract. |
| First frame after history fills | Transition from SHAPE to EXACT. |
| Manual coefficient boundary | Arithmetic range and overflow behavior. |
| Changed history depth | Which history is retained or discarded. |
| Several frames in flight | Predictions remain ordered despite output latency. |
| Reset during activity | Cancelled work and restarted history. |
| Sustained traffic | Throughput measured separately from value checks. |

Next: [memory-backed processing](memory-backed-component.md).
