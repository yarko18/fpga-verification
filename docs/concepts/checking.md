<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Observe and check transactions

A **monitor** turns signal activity into accepted transactions. A **scoreboard**
compares those observations with expected results. Neither term requires a
particular class hierarchy.

The tutorial checks immediately because one output corresponds to one known
clock edge. A design with variable latency needs a different association rule.

## Separate requests from observations

| Event | What it proves |
| --- | --- |
| Test creates a value | Stimulus was selected. |
| Driver queues a request | The testbench intends to send it. |
| Input monitor observes acceptance | The DUT received it. |
| Output monitor observes acceptance | A result was transferred. |
| Scoreboard compares the result | The selected output contract was satisfied. |

A bus functional model (**BFM**) implements signal-level behavior. A source
BFM drives data, a sink BFM accepts it, and a passive monitor observes traffic
without becoming another sender or receiver.

## Ordered checking

When outputs must preserve input order, use a first-in, first-out queue of
expectations. A minimal local helper looks like this:

```python
from collections import deque


class OrderedChecks:
    def __init__(self):
        self.pending = deque()
        self.checked = 0

    def expect(self, value):
        self.pending.append(value)

    def observe(self, value):
        assert self.pending, f"unexpected output: {value!r}"
        expected = self.pending[0]
        assert value == expected, (
            f"output {self.checked}: expected {expected!r}, got {value!r}"
        )
        self.pending.popleft()
        self.checked += 1

    def finish(self):
        assert not self.pending, f"{len(self.pending)} outputs missing"


checks = OrderedChecks()
checks.expect(12)
checks.expect(34)
checks.observe(12)
checks.observe(34)
checks.finish()
```

This is teaching code, not a library class. A production checker also needs
timeout handling, reset rules, failure propagation, and diagnostic context.
For VIP streams the library provides those facilities in
[BaseVIPScoreboard](vip-verification.md).

<!-- DIAGRAM: expectation-queue — input observations append predictions;
output observations compare and remove the head; empty output and leftover
expectation paths lead to distinct failures. -->

## Match the ordering contract

| DUT behavior | Association rule |
| --- | --- |
| One result per input, ordered | FIFO of expected results. |
| Some inputs produce no output | Add expectations only for outputs that should exist. |
| One input produces several outputs | Append every predicted output in order. |
| Outputs may reorder | Match using an identifier defined by the protocol. |
| Several independent output paths | Usually one checker per path, plus checks for cross-path relationships. |

A FIFO checker is wrong for a design that is allowed to reorder. Conversely,
searching the entire queue for a matching value can hide an illegal reorder
in a design that promises order.

## Publish observations to several consumers

A monitor can send the same immutable transaction to a checker, coverage
collector, and metrics collector. In ordinary Python, this can be several
`write(item)` calls. In pyuvm, analysis ports provide the connections.

`fpga_verification.sim.analysis.Subscriber` describes the plain-Python
`write(item)` interface. `AnalysisImp` adapts a callback to a pyuvm export.
An analysis write is synchronous: consumers should not wait for clocks or
modify a transaction shared with other consumers.

## Handle reset and completion

During reset, follow the DUT's acceptance rules and discard only work the
contract cancels. Clear protocol context such as active frame geometry where
appropriate. Keep already-recorded failures visible.

At the end, wait for the queue to drain with a finite timeout. Then observe
a quiet window if extra output is forbidden. Size that window from the
design's latency contract; a short window cannot prove indefinite silence.

## Check the checker

Feed synthetic observations to the checker to verify that it rejects a wrong
value, an unexpected output, a missing result at completion, and illegal
reordering. These checks do not require changing DUT RTL. For a model adapter,
also check that it respects the model's output policy rather than silently
substituting its own prediction.

Errors raised by monitor and other background tasks must reach the owning
test. A log message alone does not fail a simulation. Preserve the first
failure through reset and cleanup, and make unfinished expectations visible
when the test ends.

Next: [an introduction to pyuvm](pyuvm.md).
