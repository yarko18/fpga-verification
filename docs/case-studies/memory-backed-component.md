<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Memory-backed processing

Consider a streaming component with registers, external coefficient arrays,
and a command that recalculates those arrays. It may also have separate clock
domains and a completion interrupt.

The challenge is keeping the model and DUT aligned about which values are
active and when they become active.

## Name the state groups

| State | Model owner | Reset question |
| --- | --- | --- |
| Mode and scalar coefficients | Behavior model. | Which registers return to defaults? |
| Arrays in external memory | Memory BFM, mirrored in prediction state as needed. | Does RAM retain its contents? |
| Pending command | Behavior model and command checker. | Is work aborted or completed? |
| Frame geometry and partial traffic | Protocol observer and scoreboard. | Which context is discarded? |
| Completion and interrupt state | Control/status checker. | When does acknowledgement clear it? |

One reset method that blindly clears everything is unlikely to match all
these contracts.

## Install memory through one helper

The following environment fragment assumes `self.memory` supports byte writes,
`self.behavior_model` stores coefficient copies, and `values` already has
the required byte order and storage dtype:

```python
def set_coefficient(self, address, values):
    self.memory.write(address, values.tobytes())
    self.behavior_model.set_coefficient(address, values.copy())
```

Validate byte order, element width, alignment, and address range at this
boundary. Keeping a copy prevents later stimulus edits from silently changing
the reference state.

Runtime address changes must select the same array in the DUT-visible memory
map and the model. Test address changes independently of arithmetic changes.

## Separate prediction, checking, and commit

| Phase | Action | Why it is separate |
| --- | --- | --- |
| Predict | Calculate the expected new array without changing active state. | The command has not completed. |
| Observe | Wait for memory writes, status, and interrupt behavior. | Data and completion can have different timing. |
| Check | Compare actual memory and completion against the contract. | A completion signal alone does not prove correct data. |
| Commit | Make the checked result the model's active state. | Later frames must use the completed update. |

<!-- DIAGRAM: memory-update — show prediction, DUT memory writes, completion,
comparison, and commit; separate retained memory from resettable state. -->

## Cover interactions deliberately

Useful scenarios include independent coefficient groups, runtime addresses,
command completion and acknowledgement, memory latency, stream backpressure,
unsupported geometry followed by recovery, and reset during active work.

For multiple clock domains, observe each interface using its own clock.
Measure latency between domains only with a defined common time reference;
the single-clock [stream analyzer](../concepts/performance.md) does not infer
a clock-domain relationship.

See [registers, memory, and DMA](../how-to/control-and-memory.md) for the available
bus models, then use the [example guide](../examples/index.md) to choose a
smaller starting project.
