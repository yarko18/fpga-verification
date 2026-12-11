<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Choose useful tests

A test should answer a specific question about the contract. Begin with a
short list of requirements, then choose inputs and observations that would
expose a violation of each one.

## Build confidence in layers

| Step | Question | Example |
| --- | --- | --- |
| Smoke | Can one operation complete correctly? | Add two small positive values. |
| Boundaries | What happens at legal limits? | Cross the signed maximum or fill a queue. |
| Ordering | Is every result associated with the correct input? | Send distinguishable values back-to-back. |
| Concurrency | Do independent activities interfere? | Read and write in the same interval. |
| Timing | Does waiting change correctness? | Pause a source or hold a receiver unready. |
| Reset | What is discarded, cleared, or retained? | Reset with an outstanding operation. |
| Random exploration | Which combinations did directed cases miss? | Seeded operands and handshake pauses. |

This progression also keeps failures understandable. A failed one-word transfer
is easier to diagnose than a failed long randomized stream.

## Write the observable contract

For each test, identify the starting state, accepted inputs, expected outputs,
and completion condition. Include a timeout when completion depends on the DUT.

For a FIFO, “write ten words” is only stimulus. A stronger contract is:
after ten accepted writes and ten accepted reads, the read sequence equals
the write sequence, no word is duplicated, and the queue becomes empty.

Do not infer acceptance from the fact that a driver queued a request.
Use the handshake or a monitor's accepted-transaction event.

## Keep the reference independent

The IP specification defines correct behavior. This book defines how to
organize its verification. Existing RTL and tests are evidence to review;
their current outputs are not an independent specification.

Reading RTL is useful for ports, parameters, source dependencies and failure
diagnosis. Expected arithmetic, allowed latency and error handling still need
a requirement. If a requirement is missing, record the assumption and resolve
it with the design owner before treating it as a pass/fail condition.

A functional test should remain valid for another implementation with the
same external contract. Use public interfaces for stimulus and checking.
Internal probes can help diagnose a failure, but must not supply expected
values or replace external checks. Keep implementation-specific checks
separate and label their scope.

| Tempting shortcut | What it can hide |
| --- | --- |
| Derive expected values from DUT output | The same incorrect result becomes its own reference. |
| Sort results before comparing an ordered stream | Illegal reordering. |
| Relax tolerances, choose a passing seed, or remove failing configurations | A reproducible contract violation. |
| Ignore exceptions, retry until success, or end before outputs drain | Errors, missing output, or incomplete work. |
| Replace exact checks with shape-only checks without a requirement | Corrupted output values. |

If the contract allows several results, check the allowed set or invariant.
If behavior is undefined, do not invent a mandatory result. Record known
defects explicitly; a skipped or expected-failure case is not verified behavior.
Keep a reproducer when reporting a DUT defect and review any DUT fix separately
from testbench cleanup.

## Directed and random inputs

Directed cases should cover boundaries that a random generator is unlikely
to hit: zero, maximum values, a full queue, a partial final transfer, and a
reset during active work.

Without `--seed`, cocotb chooses a seed for the run. To reproduce a failure,
pass the initial seed reported by the runner to `--seed NUMBER`. Inside each
test, cocotb derives a test-specific `cocotb.RANDOM_SEED` from that initial seed
and the full test name. Use it for additional generators; do not print the
test-specific value as a `--seed` replay command.

`make_rng()` creates a private Python `random.Random` using the current test's
seed, whether the initial seed was automatic or explicitly supplied:

```python
import cocotb

from fpga_verification.altera.video import ImageGenerator
from fpga_verification.sim import make_rng


# Inside test setup, with layout already resolved:
rng = make_rng()
generator = ImageGenerator(layout.input_format, rng=cocotb.RANDOM_SEED)
```

Create generators during test setup, not at module import time: matrix planning
imports tests outside a simulator. Without an explicit seed, `make_rng()` raises
an error outside simulation. Use `make_rng(123)` for standalone model checks or
deliberately fixed stimulus. The factory never reseeds Python's global RNG.

For a new class with random behavior, accept a generator from its caller. The
class then needs no cocotb import or knowledge of how seeds are chosen:

```python
from random import Random


class PacketLengths:
    def __init__(self, *, rng: Random):
        self.rng = rng

    def next_length(self):
        return self.rng.randint(1, 64)


# Inside the test's build_phase or setup:
lengths = PacketLengths(rng=make_rng())
```

Keep the generator on the object and reuse it. Recreating it for each random
choice restarts the sequence. Two calls to `make_rng()` in the same test start
identical sequences. To share a stream, pass the same generator to both objects.
For separate reproducible streams, create a root RNG once and derive child
seeds, for example `make_rng(root_rng.getrandbits(128))` for each object. Their
creation order then determines which child stream each receives.

Do not fall back to `secrets` or system entropy when `COCOTB_RANDOM_SEED` is
absent from the environment: cocotb has already selected the run's seed.
`random.Random()` and NumPy's `default_rng()` without a seed also create
independent randomness. `ImageGenerator` uses NumPy and needs an explicit
`rng=cocotb.RANDOM_SEED` when generating reproducible random frames; seeding
Python's global `random` alone does not seed it. Derive separate random streams
deterministically from the run seed when needed.

`make_rng()` returns a Python RNG, which cannot be passed to `ImageGenerator`.
For a class using NumPy, accept a `numpy.random.Generator` and construct it in
test setup with `np.random.default_rng(cocotb.RANDOM_SEED)`. `ImageGenerator`
accepts either such a NumPy generator or an integer seed. Legacy `np.random.*`
calls use another global generator and are not seeded automatically by cocotb.

Record the resolved configuration too. The same seed with a different width
or a changed stimulus algorithm need not produce the same transactions.

Random stimulus is useful only when the expected result remains independently
checkable. Randomizing both the reference state and the DUT state separately
can create unrelated scenarios.

## Completion is part of correctness

A test can miss an error by ending after the last input is sent. Wait for all
expected outputs, then observe a bounded quiet period if extra output is
forbidden. Missing output should fail through a timeout; extra output should
fail through an observation.

Reset needs an equally explicit rule: decide whether in-flight work is
cancelled or must complete, and whether external memory survives.
See [transaction checking](checking.md).

## Keep correctness and speed separate

First check values and ordering under varied timing. Then measure performance
with a defined offered load and receiver availability. A testbench that inserts
gaps can make a correct design appear slow.

## Review existing tests

Map each requirement to a scenario, an independent check, relevant configurations,
and its execution status. Distinguish a missing test from an implemented test
that has not run. When reviewing an existing scenario, ask whether wrong data,
missing output, duplicate output or illegal reordering could still pass.

Coverage shows which declared cases occurred, not whether the requirements
are complete. Use the [coverage chapter](coverage.md) to identify gaps and the
[checker review](checking.md#check-the-checker) to assess whether failures are detected.

Next: [find and reproduce failures](../how-to/debugging.md).
