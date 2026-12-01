<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Modelling DUT behavior

Prediction has three distinct concerns:

```text
protocol objects -> custom scoreboard -> behavior model -> functional model
```

The split is useful when each boundary can be explained and tested
independently. Do not create wrapper classes merely to satisfy a diagram.

## Functional model: values in, values out

A functional model accepts arrays, integers or small dataclasses and returns new
values. It has no clocks, resets, register timing, packet order or analysis
ports. It is a standalone core implementation: import it in a notebook, hand it
to someone who knows the algorithm but not the verification architecture, and
test it with plain Python.

Methods are named after core operations (`resize()`,
`process_video_frame()`, `process_offset_update()`), never after packet kinds.
The only optional `fpga_verification` import is `fpga_verification.formats`,
so every model works with the same numeric classes (for example `QFormat`)
and shares their rounding and overflow semantics. `FrameSize`, `VideoFormat`,
VIP packets, codecs, `cocotb` and `pyuvm` do not appear in a functional model.
The behavior model owns register copies and geometry: it derives the output
geometry from its configuration itself, and if a USER payload feeds the core
math it remembers the last one and passes it with the frame. Symbol and
protocol adapters are a separate category: their models may accept local
layout objects, and this core rule does not apply to them.

```python
class TransformFunctionalModel:
    def __init__(self, maximum):
        self.maximum = maximum

    def process_frame(self, frame, coefficient_0, coefficient_1):
        value = frame * coefficient_0 + coefficient_1
        return value.clip(0, self.maximum)
```

Use ordinary Python tests for boundaries, rounding, saturation and randomized
input. If a calculation returns several diagnostic values, return a dataclass
instead of placing them in hidden mutable state.

## Behavior model: packet predictions and component state

For a VIP IP, predict every packet kind explicitly through one method per
kind. There is no behavior-model base class: a model that passes CONTROL
packets through unchanged still writes the method out.

| Method | Input value | Result |
| --- | --- | --- |
| `process_control_packet()` | input `FrameSize` | `VIPResult` with the output geometry |
| `process_user_packet()` | input payload symbols | `VIPResult` with the output payload |
| `process_video_packet()` | decoded frame or payload symbols | `VIPResult` |

The methods are named after the packet kind and take the decoded value of
that packet, not the packet object. The custom scoreboard owns
`VIPFrameCodec`, decodes the observed packet, calls the model and encodes the
predicted value back into an output packet. The behavior model owns the
latest input CONTROL geometry, accepted register writes, operating mode,
frame history and reset state. The functional model stays independent of
packets and UVM.

Every behavior model takes `(cfg, layout)`: `cfg` is the test configuration
holding the values transported to the DUT, `layout` the resolved view derived
from it. A model reads transported parameters through `cfg` and derived
formats and geometry through `layout`; a shared base class formalizes this
construction contract while every prediction method stays written out
per component.

For example, a frame-processing model handles VIDEO as follows:

```python
def process_video_packet(self, frame_in):
    if self.last_input_size is None:
        raise AssertionError("Input VIDEO packet arrived before CONTROL packet")

    expected_frame = self.functional_model.process_frame(
        frame_in, self.coefficient_0, self.coefficient_1,
    )
    return VIPResult.exact(expected_frame)
```

A symbol-conversion model receives the payload itself as its input value, so
it can still compare the payload length with the last CONTROL geometry. A
model that changes geometry encodes its result with the predicted output size,
and its `process_control_packet()` predicts that same geometry.

Keep register writes, memory updates and completion events as separate explicit
methods: they have different semantics from stream packets.

## Custom scoreboard: dispatch and expectations

The custom scoreboard's single `process_input_packet()` dispatches to the
three behavior-model methods, decodes the observed packet into the model's
input value, encodes the predicted value into an output packet and submits it
to `BaseVIPScoreboard` through `_add_prediction()`. Policy, reason and
tolerance come from `VIPResult`; DROP adds no expectation.

The scoreboard forwards accepted register writes to `process_register_write()`
and reset to `reset()`. It does not calculate pixel values, transform USER
payloads, choose input geometry or predict output content. The base scoreboard
retains observed output geometry for comparisons and owns the expectation queue.

## Explicit output policy

For every predicted packet, use:

- `VIPResult.exact(expected_value, tolerance=...)` when content is
  predictable;
- `VIPResult.shape(expected_value, reason=...)` when only output type and
  the observable geometry are predictable;
- `VIPResult.drop(reason=...)` when no packet should be produced.

EXACT and SHAPE carry an explicit expected value. In a SHAPE prediction the
payload values are irrelevant, but the carrier must be encodable in the
output format and its length must match the expected output: a frame-based
model can use a zero frame of the expected geometry. For PACK/UNPACK
conversions the length is the converted one, not necessarily the input length.
The scoreboard must not substitute the input packet for an omitted prediction.

Warm-up periods, disabled modes and malformed-input recovery are behavior-model
decisions. They do not require IP-specific branches in the scoreboard.

## Reset and external state

Decide which state resets and which survives. External memory can retain
coefficient arrays while registers and pending history return to defaults. The
behavior model, memory BFM and scoreboard protocol context do not necessarily
share one reset policy.

When a test writes model-visible data directly into a memory BFM, update the
prediction state through the same environment helper. Otherwise the DUT and
model can consume different coefficient sets.

## Test the boundaries

1. Test functional calculations without a simulator.
2. Test behavior modes, register writes, history and reset as ordinary Python.
3. Test scoreboard packet dispatch and expectation creation.
4. Use RTL simulation for handshake, timing and integration.

The [stateful transform](../case-studies/stateful-transform.md) and
[memory-backed component](../case-studies/memory-backed-component.md) show how
these rules scale to larger testbenches.
