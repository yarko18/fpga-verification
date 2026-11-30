<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Altera Avalon-ST Video Protocol

Reference documentation: [Video and Image Processing Suite](https://docs.altera.com/r/docs/683416/22.1/video-and-image-processing-suite-user-guide/about-the-video-and-image-processing-suite)

```python
from fpga_verification.altera.video import (
    VIPFrameCodec,
    VIPControlPacket,
)
from fpga_verification.altera.video import FrameSize, ImageGenerator, VideoFormat

fmt = VideoFormat(
    bits_per_color=10,
    pixels_in_parallel=2,
)
size = FrameSize(width=640, height=480)
frame = ImageGenerator(fmt, rng=1).random(size)
codec = VIPFrameCodec(fmt)

packet_symbols = codec.frame_to_packet_symbols(frame, size)
decoded = codec.packet_symbols_to_frame(packet_symbols, size)
```

Every encoded packet starts with a complete identifier beat. Unused symbols
in that identifier beat are zero. Control packets are padded to complete beats
because the control payload has a fixed nine-symbol format. Video and user
packets do not add payload padding to `to_symbols()`; a final partial wire beat
is represented by Avalon-ST `empty` when driven through the bus helpers.

Altera VIP video payload is a continuous raster stream. It is not padded at the
end of every row. For a frame of size `width × height` with `planes` color
planes, the valid video payload contains exactly `width * height * planes`
symbols.

Pixel decoding always uses the explicit `FrameSize`; it never derives geometry
from the control packet. Control validation is a separate operation:

```python
codec.validate_control_packet(control_packet, size)
```

The codec is stateless. User, control, and video packet adapters do not retain
packet history and do not run an internal state machine.


## pyuvm agent

The simulation extra provides a source/sink agent with the same topology as
a conventional streaming data agent:

```python
from fpga_verification.altera.video.uvm import VIPAgent, VIPSequence

vip_agent = VIPAgent(
    "vip_agent",
    parent=self,
    clock=clock,
    reset=reset_n,
    reset_active_level=False,
    source_bus=din_bus,
    sink_bus=dout_bus,
    source_fmt=fmt,
    sink_fmt=fmt,
)

packets = codec.frame_to_packets(frame, size)
sequence = VIPSequence.from_packets(packets, name="input_frame")
await sequence.start(vip_agent.sequencer)
```

`VIPMonitor` converts each observed Avalon-ST packet to a `VIPPacket`, checks
the packet stream, and publishes it through its analysis port. The source and
sink monitors keep independent protocol-checker state.

`VIPAgent` creates these monitors automatically for the buses provided to the
constructor:

- `source_bus` creates `source_monitor`; in active mode the same bus is driven
  by the source driver and sequencer;
- `sink_bus` creates `sink_monitor`; in active mode it also drives ready and
  can randomize backpressure;
- both monitors publish decoded packets through `analysis_port`;
- `packet_logging=True` enables summaries such as
  `nuc_component.dout: got vip video packet (2048 symbols)`.

The monitor enforces:

- at least one control packet must be observed before the first video packet;
- asserting reset clears the active control resolution, so the first video
  packet after reset requires a new control packet.

`VIPProtocolChecker` can also compare video payload length against the
resolution in the most recently observed control packet. In the current default
mode a mismatch is logged as a warning. Set
`checker.check_video_packet_size = True` to raise `VIPProtocolError` instead;
in that strict mode a frame-size change with a different wire payload length
requires a new control packet before the video packet.

The state belongs to `VIPProtocolChecker`, not to `VIPFrameCodec`. It can
also be used directly:

```python
from fpga_verification.altera.video import (
    VIPProtocolChecker,
)

checker = VIPProtocolChecker(fmt)
for packet in observed_packets:
    checker.observe(packet)
```

Altera VIP video packets carry samples but no width or height. Consequently,
two different geometries that produce exactly the same number of valid payload
symbols cannot be distinguished by a passive monitor. This includes equal-area
resolutions. Such a change can only be checked where the intended `FrameSize`
is available, while the passive agent strictly checks all changes observable on
the wire.


## Strict VIP scoreboard and custom behavior model

`BaseVIPScoreboard` is a protocol-level ordered engine. Component register
decoding, functional transforms, temporal state, and input-to-output mapping
belong in a behavior model with an explicit per-packet-kind prediction
interface. See the public
[modeling guide](https://yarko18.github.io/fpga-verification/guide/modeling/)
for the responsibility boundaries.

There is no behavior-model base class. Every model implements the three
prediction methods explicitly, even when a prediction is a trivial
passthrough. The methods are named after the packet kind and take the decoded
value of that packet; every one returns a `VIPResult`:

```python
class MyIPBehaviorModel:
    def process_control_packet(self, input_size):
        self.last_input_size = input_size
        return VIPResult.exact(input_size)  # passthrough, still explicit

    def process_user_packet(self, payload):
        return VIPResult.drop(reason="IP discards user packets")

    def process_video_packet(self, frame):
        expected = self.functional_model.process_frame(frame)
        return VIPResult.exact(expected, tolerance=1)

    def process_register_write(self, address, data):
        ...

    def reset(self):
        self.last_input_size = None
```

The custom scoreboard decodes observed packets, calls the model, encodes the
predicted value and queues the expectation through `_add_prediction()`:

```python
from fpga_verification.altera.video import (
    FrameSize,
    VIPControlPacket,
    VIPUserPacket,
    VIPVideoPacket,
)
from fpga_verification.altera.video.uvm import BaseVIPScoreboard


class MyIPScoreboard(BaseVIPScoreboard):
    def __init__(self, name, parent, source_fmt, sink_fmt, model, **kwargs):
        super().__init__(
            name, parent, source_fmt, sink_fmt, quiet_cycles=2, **kwargs
        )
        self.model = model

    def process_input_packet(self, packet):
        if isinstance(packet, VIPControlPacket):
            result = self.model.process_control_packet(
                FrameSize(packet.width, packet.height)
            )
            expected = self.vip_output_codec.control_packet(
                result.expected, interlacing=packet.interlacing
            )
        elif isinstance(packet, VIPUserPacket):
            result = self.model.process_user_packet(packet.payload)
            expected = VIPUserPacket(packet.user_type, result.expected)
        elif isinstance(packet, VIPVideoPacket):
            result = self.model.process_video_packet(
                self.vip_input_codec.video_packet_to_frame(
                    packet, self.model.last_input_size
                )
            )
            expected = self.vip_output_codec.frame_to_video_packet(
                result.expected, self.model.last_input_size
            )
        else:
            raise TypeError(f"Unsupported packet: {type(packet)!r}")
        self._add_prediction(expected, result)

    def process_control_transaction(self, transaction):
        if transaction.kind == "write":
            self.model.process_register_write(
                transaction.address,
                transaction.data,
            )

    def on_reset(self):
        self.model.reset()
```

Connect `data_in_export` to the monitored DUT input, `data_out_export` to the
monitored DUT output, and the generic `control_export` to control-bus analysis.
For output-only IPs, omit `source_fmt` and add a dedicated analysis export for
the physical source transaction. A `FrameSource` publishes `FrameTransaction`
before driving the conduit, ensuring expectations exist before output traffic.

Every observed output must consume the next expectation. `VIPCheckMode.EXACT`
compares the whole decoded packet/frame. `VIPCheckMode.SHAPE` still checks packet
type and observable geometry: control width/height/interlacing or video/user
payload length. Dropping a packet creates no expectation, so any corresponding
output is an error. Passthrough user packets require exact expectations;
transforming IPs create their transformed expectations explicitly.

`wait_frame_checked()` waits for a successfully checked video packet.
`drain(timeout, quiet_cycles=None)` waits for the expected queue to empty,
raises a stored failure, then observes the configured quiet clock window.
Reset assertion clears pending expectations and the current protocol epoch and
calls `on_reset()` for IP state. An already-recorded mismatch remains sticky.

Use one scoreboard per independent VIP output path so order, protocol state,
failures, and frame counters remain isolated.

### Packet Type Identifiers

| Type Identifier D0[3:0] | Description                              |
| ----------------------- | ---------------------------------------- |
| 0x0 (0)                 | Video data packet                        |
| 0x1–0x8 (1–8)           | User data packet                         |
| 0x9–0xC (9–12)          | Reserved                                 |
| 0xD (13)                | Clocked Video data ancillary user packet |
| 0xE (14)                | Reserved                                 |
| 0xF (15)                | Control packet                           |


### Interlaced Nibble of Control Packet

| Interlaced/Progressive | Interlacing[3:0] | Description                                                          |
| ---------------------- | ---------------- | -------------------------------------------------------------------- |
| Interlaced             | 0b1100             | Interlaced F1 field, paired with the following F0 field              |
| Interlaced             | 0b1101             | Interlaced F1 field, paired with the preceding F0 field              |
| Interlaced             | 0b111x             | Interlaced F1 field, pairing don’t care                              |
| Interlaced             | 0b1000             | Interlaced F0 field, paired with the preceding F1 field              |
| Interlaced             | 0b1001             | Interlaced F0 field, paired with the following F1 field              |
| Interlaced             | 0b101x             | Interlaced F0 field,pairing don’t care                               |
| Progressive            | 0b0x01             | Progressive 0 x 0 1 Progressive frame, deinterlaced from an f1 field |
| Progressive            | 0b0x00             | Progressive frame, deinterlaced from an f0 field                     |
| Progressive            | 0b0x1x             | Progressive frame                                                    |

## Python structure:

`VIPPacket`:
 - `VIPAncillaryPacket`
 - `VIPControlPacket`
 - `VIPVideoPacket`
 - `VIPUserPacket`

`VIPFrame`
 - control packet
 - optional user packets
 - video packet
