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

## Directed and random inputs

Directed cases should cover boundaries that a random generator is unlikely
to hit: zero, maximum values, a full queue, a partial final transfer, and a
reset during active work.

Use the runner's `--seed` option and derive generators from
`cocotb.RANDOM_SEED`. Record the resolved configuration too. The same seed
with a different width or a changed stimulus algorithm need not produce the
same transactions.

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

Next: [find and reproduce failures](../how-to/debugging.md).
