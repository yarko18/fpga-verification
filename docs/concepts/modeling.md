<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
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
| Convert VIDEO payload symbols to pixels and back using a codec | Behavior model |
| Dispatch an observed packet and wrap the model's prediction as a packet | Scoreboard adapter |
| Compare expected and actual output, detect missing or extra results | Scoreboard |
| Connect components and manage their lifetime | Environment |
| Select inputs and perform a scenario | Test |

A stateless design can use a pure function without a behavior-model class.
Keep that function separate from scenarios in a reusable testbench; the small
adder tutorial combines them only to introduce the first simulation.

The behavior model can retain domain values and return result records. It
should not drive signals, access DUT handles, wait for clocks, or implement
wire encoding. It can use the library's stateless `VideoPayloadCodec` to
convert payload symbols to image data and back. Packet headers and bus timing
remain outside the model. Reuse the functional model for arithmetic instead
of copying the calculation into state-transition code.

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

For VIP IPs, see [VIP IP behavior](vip-ip-behavior.md) for the common
GO/STATUS processing flow and the division between behavior and register
models. A register model can own register storage and access rules while the
behavior model coordinates processing and updates status.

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
| `process_video_packet(payload)` | Payload symbols, including incomplete frames. | Predicted output symbols. |

The custom scoreboard dispatches packets and wraps the returned values as
expected packets. The behavior model owns geometry, payload conversion, and
the decision to process or discard VIDEO. Use one `process_video_packet()`
entry point for both valid and malformed payloads. Models for other interfaces
can use a different local result type.

The result policy states whether an output is exact, only its shape is known,
or it should be dropped. Supply an explicit encodable output value for exact
and shape predictions. For VIDEO, a shape prediction can use a list of zeros
with the expected output symbol count.

See [prediction policies and comparison modes](vip-verification.md#prediction-policy-versus-comparison-mode)
for how this becomes a check.

### From symbols to pixels

Transport layout should not leak into image arithmetic. Inside the behavior
model, `VideoPayloadCodec.symbols_to_frame(payload, size)` groups channels into
pixels using the input format. RGB becomes `(height, width, 3)`, with each pixel
containing `(r, g, b)`; monochrome uses `(height, width)`. Three pixels per beat
still become three consecutive pixels, not one compound pixel. Sequential
color planes are reordered by the codec as well.

After functional processing, use the output codec's `frame_to_symbols()` with
the predicted output size. Input and output formats and sizes may differ.
Do not replace these conversions with a plain reshape: the transport order
depends on the video format.

<!-- DIAGRAM: video-model-boundary — scoreboard passes payload symbols to the
behavior model; a length decision precedes the input codec, functional model,
and output codec; missing CONTROL and malformed length bypass image processing. -->

### Malformed input and partial predictions

For a frame processor that needs CONTROL geometry, use this contract:

| Input event | Prediction | Frame-derived state |
| --- | --- | --- |
| VIDEO before CONTROL, including after reset | `DROP`: no output packet expected. | Unchanged. |
| VIDEO length differs from CONTROL | `SHAPE`: output length is checked, pixel values are unspecified. | Unchanged. |
| Complete VIDEO matching CONTROL | Process the frame; normally `EXACT`, or a documented `SHAPE` phase such as warm-up. | Update only after accepting the complete valid frame. |

These are explicit design requirements for the reference model, not automatic
rules imposed by the VIP library. The scoreboard must report a DUT that violates
them; do not weaken the prediction to match a failing implementation.

The behavior model checks length **before** decoding an image. For a processor
that preserves malformed payload length, return:

```python
return VIPResult.shape(
    list(payload),
    reason="input VIDEO length differs from CONTROL geometry",
)
```

The list specifies the expected symbol count, not expected pixel values. Even
an incomplete RGB pixel can be represented without decoding or losing symbols.
No separate public `process_malformed_video_packet()` method is needed.

A symbol converter must predict the **converted** output length instead.
Complete an unfinished final input beat or packing group with zeros as needed
to produce the final output beat, then return `SHAPE`. Apply this padding once
in the conversion code. Padding is not permission to extend a frame-preserving
processor's malformed output.

Do not commit statistics, coefficients, or history from a partial or malformed
frame. This state can affect subsequent packets of any type, not only VIDEO.
For algorithms using previous frames, predict the current frame with the old
history and commit its statistics afterward. A reset during input discards the
unfinished frame. Monitor events must preserve this completion boundary.

Check recovery by following malformed VIDEO with valid traffic. Wrong output
length and missing output are different failures; later packets must still be
checked normally. Returning `SHAPE` does not permit the DUT to hang.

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
