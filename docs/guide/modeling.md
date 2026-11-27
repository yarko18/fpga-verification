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
ports.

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

For a VIP IP, use one packet interface for all three packet kinds:

| Method | Input | Result |
| --- | --- | --- |
| `process_control_packet()` | `VIPControlPacket` | expected `VIPControlPacket` |
| `process_user_packet()` | `VIPUserPacket` | expected `VIPUserPacket`, or `None` for a drop |
| `process_video_packet()` | `VIPVideoPacket` | `VideoPacketResult` |

The behavior model owns the latest input CONTROL geometry, accepted register
writes, operating mode, frame history and reset state. It uses `VIPFrameCodec`
to translate between packets and functional-model frames. Symbol conversions
can operate directly on payloads instead; that choice stays inside the model.
The functional model remains independent of packet objects and UVM.

For example, a frame-processing model handles VIDEO as follows:

```python
def process_video_packet(self, packet):
    if self.last_input_size is None:
        raise AssertionError("Input VIDEO packet arrived before CONTROL packet")
    if not self._input_video_matches_control(packet):
        return VideoPacketResult.shape(packet, reason="malformed input video")

    frame = self.vip_input_codec.video_packet_to_frame(
        packet, self.last_input_size,
    )
    expected_frame = self.functional_model.process_frame(
        frame, self.coefficient_0, self.coefficient_1,
    )
    expected_packet = self.vip_output_codec.frame_to_video_packet(
        expected_frame, self.last_input_size,
    )
    return VideoPacketResult.exact(expected_packet)
```

Here `_input_video_matches_control()` is a private model helper comparing the
payload length with the last CONTROL geometry. A model that changes geometry
must encode its result with the predicted output size. Its
`process_control_packet()` must return that same geometry.

Keep register writes, memory updates and completion events as separate explicit
methods: they have different semantics from stream packets.

## Custom scoreboard: dispatch and expectations

The custom scoreboard's single `process_input_packet()` dispatches directly to
the three behavior-model methods. It wraps the returned packets in
`PacketExpectation` and submits them to `BaseVIPScoreboard` for ordered
comparison. VIDEO policy, reason and tolerance come from `VideoPacketResult`.
USER `None` and VIDEO `DROP` add no expectation.

The scoreboard forwards accepted register writes to `process_register_write()`
and reset to `reset()`. It does not calculate pixel values, transform USER
payloads, choose input geometry or infer output length. The base scoreboard
retains observed output geometry for comparisons and owns the expectation queue.

## Explicit output policy

For these packet-based behavior models, use:

- `VideoPacketResult.exact(expected_packet, tolerance=...)` when content is
  predictable;
- `VideoPacketResult.shape(expected_packet, reason=...)` when only output type
  and payload length are predictable;
- `VideoPacketResult.drop(reason=...)` when no packet should be produced.

EXACT and SHAPE carry an explicit `VIPVideoPacket`. In a SHAPE prediction its
payload values are irrelevant, but its length must match the expected output.
For PACK/UNPACK, this is the converted length, not necessarily the input length.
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
