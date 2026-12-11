<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Ordered VIP verification

Read [transaction checking](checking.md), [the pyuvm introduction](pyuvm.md),
and [video packet encoding](../how-to/altera-video.md) first. Here VIP refers
to the supported Avalon-ST Video packet protocol. The examples describe
generic component behavior and need no external component repository.

The behavior model predicts what the DUT should do. VIP verification turns
that prediction into an ordered contract for the output stream.

```text
VIPSequence -> source driver -> DUT -> sink monitor
                    |                    |
             source monitor             |
                    +----> custom scoreboard
                                |
                         behavior model
                                |
                    ordered expectation queue
```

`VIPSequence` sends `VIPItem` objects through an active `VIPAgent`. The source
and sink monitors publish decoded packets through pyuvm analysis ports. The
custom scoreboard consumes them and adds `PacketExpectation` objects to
`BaseVIPScoreboard`.

## `VIPAgent`: drive, observe, publish

`VIPAgent` is the pyuvm component around one Altera Avalon-ST Video path. It
creates the protocol-specific objects from buses and formats; it does not
predict DUT behavior. Give it at least one of `source_bus` or `sink_bus`.

| Bus supplied | Always created | Created in active mode |
| --- | --- | --- |
| `source_bus` | `source_monitor` | Avalon-ST source, `VIPDriver`, `sequencer` |
| `sink_bus` | `sink_monitor` | Sink monitor drives `ready` |

An active agent (`UVM_ACTIVE`, the default) can send a `VIPSequence` through
`source_bus` and provides backpressure on `sink_bus`. A passive agent
(`UVM_PASSIVE`) only reconstructs and publishes traffic already driven by the
DUT or another testbench component. It creates no source driver or sequencer
and never drives `ready`.

This construction fragment assumes `parent` is an environment, `dut` is its
HDL handle, and `layout` provides the two interface formats.

```python
from pyuvm import uvm_active_passive_enum
from cocotbext.avalon import AvalonSTBus
from fpga_verification.altera.video.uvm import VIPAgent


active_agent = VIPAgent(
    "data_agent",
    parent,
    clock=dut.clk,
    reset=dut.reset,
    source_bus=AvalonSTBus.from_prefix(dut, "din"),
    sink_bus=AvalonSTBus.from_prefix(dut, "dout"),
    source_fmt=layout.input_format,
    sink_fmt=layout.output_format,
    reset_active_level=True,
    ready_latency=0,
    ready_allowance=None,
    idle_value=0,
    randomize=False,
    packet_logging=True,
)

passive_tap = VIPAgent(
    "output_tap",
    parent,
    clock=dut.clk,
    reset=dut.reset,
    sink_bus=AvalonSTBus.from_prefix(dut, "dout"),
    sink_fmt=layout.output_format,
    is_active=uvm_active_passive_enum.UVM_PASSIVE,
)
```

`source_fmt` is required with `source_bus`; `sink_fmt` is required with
`sink_bus`. When both stream formats are identical, `sink_fmt` defaults to
`source_fmt`.

### Send packet objects through the sequencer

`VIPItem` contains exactly one complete VIP packet. `VIPSequence.from_packets()`
converts an ordered packet list into items; the active agent's `VIPDriver`
serialises each packet to an `AvalonSTFrame`.

```python
from fpga_verification.altera.video.uvm import VIPSequence

packets = [
    input_codec.control_packet(frame_size),
    input_codec.frame_to_video_packet(frame, frame_size),
]
sequence = VIPSequence.from_packets(packets, name="input_frame")
await sequence.start(active_agent.sequencer)
```

The sequence snippet belongs inside a coroutine and assumes the codec,
frame, and size have already been created.

Keep control, user and video packets as separate sequence items. Packet
boundaries then remain visible to the driver, source monitor and scoreboard.
A passive agent has no sequencer; attempting to use one is a testbench
configuration error.

### Analysis ports and `AnalysisImp`

Both monitor accessors return ordinary pyuvm analysis ports:

- `source_analysis_port` publishes decoded packets accepted at `source_bus`;
- `sink_analysis_port` publishes decoded packets accepted at `sink_bus`.

Accessing a port whose corresponding bus was not supplied raises a `RuntimeError`.
Connect ports in the environment's `connect_phase()` to exports owned by the
scoreboard.

![](../media/vip-verification.drawio::Page-1)


```python
def connect_phase(self):
    if self.scoreboard.data_in_export is not None:
        self.data_agent.source_analysis_port.connect(
            self.scoreboard.data_in_export,
        )
    self.data_agent.sink_analysis_port.connect(
        self.scoreboard.data_out_export,
    )
    self.control_agent.analysis_port.connect(
        self.scoreboard.control_export,
    )
```

`fpga_verification.sim.analysis.pyuvm.AnalysisImp` adapts
`uvm_analysis_port.write(item)` to a Python callback. `BaseVIPScoreboard`
provides an output export and a control export, plus an input export
when `source_fmt` is supplied:

```text
source_analysis_port.write(packet)
  -> data_in_export.write(packet)
  -> _process_input_packet(packet)
  -> process_input_packet(packet)*
  -> add_expectation(...)

sink_analysis_port.write(packet)
  -> data_out_export.write(packet)
  -> _process_output_packet(packet)
  -> compare packet with expected_queue[0]

control_agent.analysis_port.write(transaction)
  -> control_export.write(transaction)
  -> _process_control_transaction(transaction)
  -> process_control_transaction(transaction)*
  -> behavior_model.process_register_write(...)
```

The underscored callbacks are library wrappers: they ignore traffic while reset
is active, capture exceptions as sticky scoreboard failures, and then invoke
the corresponding public hook. The `*` hooks are implemented by the custom
scoreboard for the concrete design.

### Timing randomisation, logging and cleanup

`randomize=True` applies pause generators to the active source and to the
active sink's `ready` path. Enable it after directed tests pass, and retain the
random seed in failure output. It can be changed at run time:

```python
self.data_agent.set_randomize(True)
self.data_agent.set_packet_logging(True)
```

Pass `rng=make_rng()` to `VIPAgent` to use an explicit generator for source and
sink pauses and random source idle values. `randomize` remains a boolean switch.
Without `rng`, the agent keeps using Python's global RNG, seeded by cocotb.
See [random inputs](test-design.md#directed-and-random-inputs) for shared and
separate streams.

`set_packet_logging(enable, level=None)` affects packet summaries from the
driver and monitors. `cancel_bfms()` stops the source and monitor background
tasks. `clear_bfms()` clears queued source data and monitor protocol state; it
is useful only as controlled environment cleanup, not as a replacement for
reset. The environment calls `cancel_bfms()` from `stop_tasks()` in a `finally`
block.

## The ordered output contract

`BaseVIPScoreboard` owns a FIFO expectation queue. Every observed output packet
must match the first item in this queue. Packet order and packet type are
always checked. An output packet is an error when the queue is empty.

The base class is a protocol engine, not a DUT predictor. A subclass implements
three hooks:

- `process_input_packet(packet)` maps one input packet to zero or more output
  expectations;
- `process_control_transaction(transaction)` updates DUT state from observed
  control traffic;
- `on_reset()` resets custom protocol context and the behavior model.

The subclass calls `add_expectation()` for every packet that the DUT should
produce. If an input packet should produce no output, it adds nothing.

## Prediction policy versus comparison mode

These enums describe two different stages of verification. Their shared
`EXACT` and `SHAPE` names express the same strength of checking, but the
objects carrying them have different jobs.

| Question | `VIPInputPacketPolicy` | `VIPCheckMode` |
| --- | --- | --- |
| What decision does it represent? | What an input should cause at the output. | How an expected output is compared with an observation. |
| Where is it stored? | `VIPResult.policy`. | `PacketExpectation.check`. |
| Who normally chooses it? | Your behavior model. | Your scoreboard adapter, usually by translating the model policy. |
| Available values | `EXACT`, `SHAPE`, `DROP`. | `EXACT`, `SHAPE`. |
| Does it carry wire data? | `VIPResult.expected` carries a decoded value, such as a frame or symbols. | `PacketExpectation.packet` carries an encoded expected packet. |
| Can it mean no output? | Yes: `DROP` adds no expectation. | No: a comparison mode applies to a packet that must exist. |

```text
accepted input
    |
behavior model -> VIPResult(policy, expected value, reason, tolerance)
    |
custom scoreboard
    +-- DROP ---------------------> no expectation
    |
    +-- EXACT / SHAPE -> encode expected value
                            |
                       _add_prediction()
                            |
             PacketExpectation(packet, check=EXACT / SHAPE)
                            |
                 FIFO comparison with observed output
```

<!-- DIAGRAM: policy-to-check — show DROP leaving before encoding and the other
two branches creating PacketExpectation objects with their corresponding modes. -->

### The translation

| Model result | Expected output | Queue action | Output check |
| --- | --- | --- | --- |
| `VIPResult.exact(value)` | One predictable packet. | Encode value; append expectation. | `VIPCheckMode.EXACT`. |
| `VIPResult.shape(value, reason=...)` | One packet with known structure but undefined data values. | Encode a valid carrier of the expected length; append expectation. | `VIPCheckMode.SHAPE`. |
| `VIPResult.drop(reason=...)` | No packet for this input. | Append nothing. | None. |

`BaseVIPScoreboard._add_prediction(expected_packet, result)` performs the
policy-to-mode translation. It returns immediately for DROP; otherwise it
creates a `PacketExpectation` and calls `add_expectation()`.
It does not encode the model's value for you.

Check DROP **before encoding** in your adapter. A dropped result has no
expected value, so trying to encode it as a frame would fail before
`_add_prediction()` could discard it.

DROP does not turn off observation. Any packet still produced by the DUT must
match the next queued expectation; an output with an empty queue is an error.
As with other ordered value checkers, identical adjacent packets can limit
which input an erroneous output can be attributed to.

### Examples of each policy

```python
import numpy as np

from fpga_verification.altera.video.uvm import (
    VIPCheckMode,
    VIPInputPacketPolicy,
    VIPResult,
)

exact = VIPResult.exact(np.array([[10, 20]], dtype=np.uint8))
warm_up = VIPResult.shape(
    np.zeros((1, 2), dtype=np.uint8),
    reason="history is not ready",
)
discard = VIPResult.drop(reason="output disabled for this operation")

assert exact.policy is VIPInputPacketPolicy.EXACT
assert warm_up.policy is VIPInputPacketPolicy.SHAPE
assert discard.expected is None
assert VIPCheckMode(exact.policy.value) is VIPCheckMode.EXACT
```

`VIPResult.shape()` currently permits an omitted value at construction.
The value-to-packet workflow in this book requires a carrier: provide the
output shape and encodable sample values explicitly. Otherwise the codec
cannot construct the expected output. Do not silently substitute the input
when a transform changes output width, geometry, or payload length.

### What the comparison actually checks

Packet class and FIFO order are checked in both modes.

| Packet | EXACT | SHAPE |
| --- | --- | --- |
| CONTROL | Width, height, and interlaced/progressive state. | Same checks as EXACT. |
| USER | User type and every payload symbol. | User type and payload length. |
| ANCILLARY | Every payload symbol. | Payload length. |
| VIDEO | Decode both frames using the observed output CONTROL geometry; compare sample values. | Payload length only. |

For CONTROL, the current checker compares `is_interlaced`, not every bit of
the interlacing field. Add a project-specific check if field identity matters.
For VIDEO SHAPE, the comparison does not independently decode or validate
frame geometry; predict and check the corresponding CONTROL packet too.

`tolerance` permits a bounded sample difference in an EXACT VIDEO check.
It does not relax type, order, CONTROL, USER, ANCILLARY, or SHAPE checks.
An exact result can therefore allow numeric error while retaining its exact
packet and geometry contract.

## Behavior-model boundary

Models usually expose one method per supported input kind:

| Method | Input value | Non-DROP expected value |
| --- | --- | --- |
| `process_control_packet(size)` | `FrameSize`. | Predicted output `FrameSize`. |
| `process_user_packet(payload)` | Symbols. | Predicted output symbols. |
| `process_video_packet(value)` | A frame array **or** symbols, according to the model contract. | Output frame **or** output symbols. |

The behavior model owns the latest input geometry and design state.
A custom scoreboard owns codec calls, expected output protocol context,
and dispatch. Register writes and reset are separate model events.
No behavior-model superclass is required.

### Frame-processing adapter

The following example assumes a model with `last_input_size`, the three
prediction methods above, `process_register_write()`, and `reset()`.
It supports CONTROL, USER, and VIDEO input. It deliberately rejects a VIDEO
whose length contradicts input geometry before attempting array decoding.

```python
from fpga_verification.altera.video import (
    VIPControlPacket, VIPUserPacket, VIPVideoPacket,
)
from fpga_verification.altera.video.uvm import (
    BaseVIPScoreboard, VIPInputPacketPolicy,
)
from fpga_verification.video import FrameSize


class FrameScoreboard(BaseVIPScoreboard):
    def __init__(
        self, name, parent, source_fmt, sink_fmt, behavior_model,
        *, clock, reset, reset_active_level=True,
    ):
        super().__init__(
            name, parent, source_fmt, sink_fmt,
            clock=clock, reset=reset,
            reset_active_level=reset_active_level,
            quiet_cycles=2,
        )
        self.behavior_model = behavior_model
        self.predicted_output_size = None

    def process_input_packet(self, packet):
        if isinstance(packet, VIPControlPacket):
            result = self.behavior_model.process_control_packet(
                FrameSize(packet.width, packet.height)
            )
            if result.policy is VIPInputPacketPolicy.DROP:
                return
            self.predicted_output_size = result.expected
            expected = self.vip_output_codec.control_packet(
                result.expected, interlacing=packet.interlacing,
            )
        elif isinstance(packet, VIPUserPacket):
            result = self.behavior_model.process_user_packet(packet.payload)
            if result.policy is VIPInputPacketPolicy.DROP:
                return
            expected = VIPUserPacket(packet.user_type, result.expected)
        elif isinstance(packet, VIPVideoPacket):
            size = self.behavior_model.last_input_size
            assert size is not None, "input VIDEO arrived before CONTROL"
            required = self.vip_input_codec.fmt.frame_symbol_count(size)
            assert len(packet.payload) == required, (
                f"expected {required} input symbols, got {len(packet.payload)}"
            )
            frame = self.vip_input_codec.video_packet_to_frame(packet, size)
            result = self.behavior_model.process_video_packet(frame)
            if result.policy is VIPInputPacketPolicy.DROP:
                return
            assert self.predicted_output_size is not None, (
                "no predicted output CONTROL geometry"
            )
            expected = self.vip_output_codec.frame_to_video_packet(
                result.expected, self.predicted_output_size,
            )
        else:
            raise AssertionError(f"unsupported input packet: {type(packet)}")
        self._add_prediction(expected, result)

    def process_control_transaction(self, transaction):
        if transaction.kind == "write":
            self.behavior_model.process_register_write(
                transaction.address, transaction.data,
            )

    def on_reset(self):
        self.predicted_output_size = None
        self.behavior_model.reset()
```

Input and predicted output geometry are separate: a resize operation must
encode the output with its predicted size. The base scoreboard separately
tracks **observed** output geometry for comparisons. This prevents a model's
input size from silently being reused for a different output shape.

This adapter preserves input interlacing and user type. A design that changes
either needs an explicit model result and adapter for that behavior.

### Symbol-processing adapter

A symbol converter must often inspect payloads that cannot be decoded into
a complete frame. Replace the VIDEO branch with a payload-level call:

```python
# Inside process_input_packet(), for a VIPVideoPacket:
result = self.behavior_model.process_video_packet(packet.payload)
if result.policy is not VIPInputPacketPolicy.DROP:
    self._add_prediction(VIPVideoPacket(result.expected), result)
```

The model can validate length against its stored input geometry, calculate
converted symbols, and return either EXACT or SHAPE with the **converted**
output length. Grouping and splitting do not necessarily preserve length.

Malformed-input recovery is a contract decision. If the DUT intentionally
emits an incomplete payload, a frame decoder is the wrong boundary for that
case. Use a payload-level prediction or an explicit malformed-input handler;
do not weaken all valid-frame checks to accommodate it.

## Connect monitors to the scoreboard

Connect the source monitor, sink monitor, and optional control monitor in the
environment's `connect_phase()`:

```python
def connect_phase(self):
    self.data_agent.source_analysis_port.connect(
        self.scoreboard.data_in_export
    )
    self.data_agent.sink_analysis_port.connect(
        self.scoreboard.data_out_export
    )
    self.control_agent.analysis_port.connect(
        self.scoreboard.control_export
    )
```

The scoreboard needs `source_fmt` to decode input video and `sink_fmt` to
decode output video. `sink_fmt` is always required. For an output-only VIP
path, omit `source_fmt` and add a dedicated analysis export for the physical
source transaction.

The `FrameSource` protocol requires a project-specific source to publish `FrameTransaction` before driving its
physical conduit. The library supplies this interface contract, not a
concrete driver for every physical source. This ordering lets the scoreboard create an expectation
before the DUT can produce output.

## Reset, completion, and failures

When reset is asserted, the base scoreboard:

1. stops accepting input and output packets;
2. clears pending expectations and output geometry;
3. starts a new protocol epoch;
4. calls `on_reset()`.

The custom hook should clear input geometry and reset the behavior model. A
mismatch found before reset remains sticky, so reset cannot hide a failed
check.

When no reset signal is supplied, automatic reset watching is disabled. A
project must then manage its lifecycle explicitly. In the usual signal-driven
setup, let the base class observe reset assertion and release.

Use `wait_frame_checked()` when a test must wait for one more successfully
checked video packet. Use `drain()` at the end of a stimulus group or test.
`drain()` waits until the expectation queue is empty, raises a stored failure,
and can then observe a quiet clock window. Any packet received during that
quiet window is unexpected.

One independent VIP output path should have one `BaseVIPScoreboard`. This keeps
packet order, geometry, failures, and frame counters isolated.

Use the environment lifecycle from [Project style](testbench-style.md):
construct components in `build_phase()`, connect analysis ports in
`connect_phase()`, and stop every background task in a `finally` block.
