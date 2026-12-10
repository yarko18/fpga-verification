<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Reference models and state

A reference model predicts the result required by the design's contract.
It should be simpler to inspect than the RTL. Reproducing the RTL's pipeline
and internal registers in Python can reproduce the same mistake.

There are two useful model roles. They can be ordinary Python functions and
classes; the library does not require a model base class.

## Calculation versus history

| Question | Functional model | Behavior model |
| --- | --- | --- |
| What does it receive? | Values plus explicit calculation parameters. | Accepted operations and current configuration. |
| What does it remember? | Usually nothing between calls. | Modes, registers, prior frames, pending commands. |
| Does it know simulation time? | No. | Usually no; events describe relevant ordering. |
| What does reset do? | Nothing to a pure function. | Restores state according to the design contract. |
| How can it be tested? | Ordinary Python assertions. | Ordinary Python sequences of method calls. |

For a stateless adder, a short calculation inside the test is enough, as in
the [repository walkthrough](../tutorial/index.md).
For a configurable transform, keep the arithmetic in a function and the
accepted coefficient settings in a small behavior object.

## Keep prediction in the models

In a structured IP testbench, functional and behavior models are the only
owners of design-specific predictions. Other layers know the interface and
the purpose of a scenario, but do not implement a second version of the
algorithm or state machine.

| Decision | Owner |
| --- | --- |
| Calculate a transformed value, including rounding and saturation | Functional model |
| Apply a register change, retain history, or decide the effect of reset | Behavior model |
| Decide whether an input produces an exact result, a shape-only result, or no output | Behavior model |
| Decode an observation, call the model, and encode its prediction | Scoreboard adapter |
| Compare expected and actual output, detect missing or extra results | Scoreboard |
| Connect components and manage their lifetime | Environment |
| Select inputs and perform a scenario | Test |

A stateless design can use a pure function without a behavior-model class.
Keep that function separate from scenarios in a reusable testbench; the small
adder tutorial combines them only to introduce the first simulation.

The behavior model can retain domain values and return result records. It
should not drive signals, access DUT handles, wait for clocks, or implement
wire encoding. Reuse the functional model for arithmetic instead of copying
the calculation into state-transition code.

## Keep the arithmetic explicit

This standalone example calculates in a wider temporary type before clipping.
That avoids overflow in the intermediate NumPy multiplication.

```python
import numpy as np


def scale_samples(frame, gain, offset, maximum):
    values = np.asarray(frame, dtype=np.int64)
    return np.clip(values * gain + offset, 0, maximum)
```

Document limits on the intermediate width too: `int64` is suitable only when
the supported input and coefficient ranges fit. For fixed-point calculations,
use [numeric formats](../how-to/numeric-formats.md) and state the rounding
and overflow rules.

Core arithmetic models should take arrays, numbers, or small local dataclasses.
They do not need packet objects, DUT handles, cocotb, or pyuvm. A layout
conversion model may reasonably accept a local immutable layout object.

## Give state an owner

A behavior model might expose these ordinary methods:

| Method | Event represented |
| --- | --- |
| `process_register_write(address, value)` | An accepted control write. |
| `process_frame(frame)` | A new accepted frame needing prediction. |
| `set_coefficients(address, values)` | A test installed external memory contents. |
| `complete_update(values)` | A checked command result becomes active. |
| `reset()` | Reset changes transient state and register defaults. |

These names are project conventions, not a generic library interface.
Keep different events separate when their semantics differ.

For structured projects, a constructor such as `Model(cfg, layout)` makes
independent configuration and derived formats visible. It is a convention:
there is no shared behavior-model superclass enforcing it.

## Update from accepted events

If a control write stalls, the DUT has not yet accepted the new value.
An input-side monitor should notify the model when acceptance occurs.
Updating the model when a test merely requests the write can make predictions
use a mode that the hardware has not entered.

When streams and registers can change together, define when configuration is
sampled: at the first beat, at a frame boundary, or another documented event.
Choose transactions and monitor ordering that preserve that rule.
Give each accepted event one route to the model: updating it both from the
driver and the monitor applies the operation twice.

Configuration changes also need a history rule. For example, when a moving
average shrinks from four frames to one, the contract must say whether to
retain the newest frame or restart accumulation. If history is retained,
select the newest entries before the next prediction and remove excess
entries. Dividing the old four-frame sum by the new size is not a one-frame
average. When the window grows, define how outputs are checked until enough
history exists.

<!-- DIAGRAM: state-ownership — accepted control writes and data events enter
one behavior model; arithmetic is a separate box; reset and retained RAM differ. -->

## Adapt models to VIP verification

VIP behavior models commonly predict decoded CONTROL, USER, and VIDEO values:

| Method | Input | Returned `VIPResult.expected` for an output |
| --- | --- | --- |
| `process_control_packet(size)` | Input `FrameSize`. | Predicted output `FrameSize`. |
| `process_user_packet(payload)` | Input symbols. | Predicted output symbols. |
| `process_video_packet(value)` | Frame array or payload symbols. | Predicted output frame or symbols. |

The custom scoreboard decodes before calling the model and encodes the result
afterward. The model remembers any geometry it needs; the codec itself is
stateless. Models for other interfaces can use a different local result type.

The result policy states whether an output is exact, only its shape is known,
or it should be dropped. Supply an explicit encodable output value for exact
and shape predictions. A shape prediction can use a zero array with the
expected output geometry and a valid output dtype.

See [prediction policies and comparison modes](vip-verification.md#prediction-policy-versus-comparison-mode)
for how this becomes a check.

### Malformed input and partial predictions

A scoreboard may detect that a VIDEO payload has a different length from its
CONTROL geometry. That observation does not determine the DUT's response.
Forward the payload symbols or a domain-level description of the mismatch to
the behavior model; do not force an invalid payload into a frame array first.

The model decides whether the contract requires preserved values, a particular
output length, a dropped packet, or a reported error. The scoreboard then
encodes and checks that prediction. A model method such as
`process_malformed_video_packet(payload)` is one possible project convention,
not a required library API.

Use `SHAPE` only when the contract specifies output structure but leaves values
unspecified. Use `DROP` only when no output is required; check this policy
before encoding an expected output. Numeric tolerances need a documented
rounding or approximation bound. None of these choices should be introduced
merely to make a failing exact comparison pass.

## Reset and retained state

Write down the reset contract for each state group.

| State | Typical reset decision to verify |
| --- | --- |
| Control registers | Restore documented defaults. |
| Pending predictions | Discard work cancelled by reset. |
| Frame history | Clear or restart the warm-up interval. |
| External memory | Retain contents unless the interface contract says otherwise. |
| A failure already observed | Preserve it; reset must not hide an error. |

When a test installs a coefficient array directly into a memory BFM, update
the model through the same environment helper. When hardware calculates a new
array, predict it first, check the actual completion and memory result, then
commit the checked state.

## Check the models independently

Use hand-calculated examples, boundary values, mathematical properties, and
short sequences of state transitions. The expected answer in a model check
must not come from the same function being checked. Include reset, mode
changes, history resizing, and malformed-input policies where applicable.

Models should follow the [observable contract](test-design.md#keep-the-reference-independent),
not reproduce the DUT's internal pipeline. A model and RTL that share the same
implementation mistake can agree while both violate the requirement.

Next: [observe and check transactions](checking.md).
