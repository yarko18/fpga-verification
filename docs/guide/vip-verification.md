<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# VIP verification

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
creates three instances:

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
scoreboard for the concrete IP.

### Timing randomisation, logging and cleanup

`randomize=True` applies pause generators to the active source and to the
active sink's `ready` path. Enable it after directed tests pass, and retain the
random seed in failure output. It can be changed at run time:

```python
self.data_agent.set_randomize(True)
self.data_agent.set_packet_logging(True)
```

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

## Packet expectations and check modes

`PacketExpectation` contains an expected VIP packet and its comparison
contract. `CheckMode` selects how much content is checked.

| Check mode | Control packet | User packet | Video packet |
| --- | --- | --- | --- |
| `EXACT` | geometry and interlaced/progressive state | user type and full payload | decoded frame content |
| `SHAPE` | same checks as `EXACT` | user type and payload length | payload length |

The expected and observed packet types must also be identical. For an exact
video check, `tolerance` sets the allowed sample difference. It does not change
control, user, or shape-only checks.

`SHAPE` is useful when output data is not defined but the DUT must still
produce a packet with the correct type and size. It is an active check, not a
skipped comparison.

## Behavior-model packet interface

VIP IP models use `process_control_packet()`, `process_user_packet()` and
`process_video_packet()`. The custom scoreboard calls these methods directly
from `process_input_packet()`; separate per-packet scoreboard wrappers are not
needed. See [Modelling DUT behavior](modeling.md) for ownership of state,
geometry and functional calculations.

## User packet policy

`process_user_packet()` returns an expected `VIPUserPacket`, or `None` when the
input packet is discarded. Returning the input packet expresses passthrough;
returning a newly constructed packet expresses a payload transformation.
The behavior model makes this decision from the IP configuration and state.

`BaseVIPScoreboard` does not apply its `UserPacketPolicy` attribute automatically.
The packet-model interface does not use that attribute to make IP decisions.

## Video packet policy

`process_video_packet()` returns one `VideoPacketResult` for each input VIDEO
packet. For packet-based models, the result has the following contract:

| Policy | Model result | Custom scoreboard action |
| --- | --- | --- |
| `EXACT` | expected `VIPVideoPacket`; optional tolerance | add an exact expectation |
| `SHAPE` | `VIPVideoPacket` with the expected output payload length | add a shape expectation |
| `DROP` | no expected packet and zero tolerance | add no expectation |

The generic `VideoPacketResult` container accepts arbitrary expected values,
and permits omitted SHAPE data. The shared VIP IP convention is stricter:
EXACT and SHAPE always contain an explicit expected `VIPVideoPacket`, so the
scoreboard never has to infer IP-specific output geometry or payload length.

`VideoPacketResult` is the boundary between the behavior model and the custom
scoreboard. `BaseVIPScoreboard` consumes `PacketExpectation`, not model results.
The dispatch is the same for frame-processing and symbol-conversion IPs:

```python
def process_input_packet(self, packet):
    check = CheckMode.EXACT
    reason = ""
    tolerance = 0

    if isinstance(packet, VIPControlPacket):
        expected = self.behavior_model.process_control_packet(packet)
    elif isinstance(packet, VIPUserPacket):
        expected = self.behavior_model.process_user_packet(packet)
        if expected is None:
            return
    elif isinstance(packet, VIPVideoPacket):
        result = self.behavior_model.process_video_packet(packet)
        if not isinstance(result, VideoPacketResult):
            raise TypeError("process_video_packet() must return VideoPacketResult")
        if result.policy is VideoPacketPolicy.DROP:
            return
        if not isinstance(result.expected, VIPVideoPacket):
            raise TypeError("VIDEO prediction must contain a VIPVideoPacket")
        expected = result.expected
        check = CheckMode(result.policy.value)
        reason = result.reason
        tolerance = result.tolerance
    else:
        raise AssertionError(f"Unsupported input packet type: {packet.packet_type}")

    self.add_expectation(
        PacketExpectation(
            expected,
            check=check,
            reason=reason,
            tolerance=tolerance,
        )
    )
```

`process_control_packet()` records input geometry in the model and returns the
expected output CONTROL packet, including its geometry and interlacing. The
scoreboard queues that prediction directly.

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

A non-VIP `FrameSource` publishes `FrameTransaction` before it drives the
physical conduit. This ordering lets the scoreboard create an expectation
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
