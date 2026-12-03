<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# What verification does

A simulation produces values. A verification test decides whether those values
and their timing satisfy a design's contract. The design being tested is the
**device under test**, usually shortened to **DUT**.

For a registered adder, the contract might say: after a rising clock edge,
the output contains the sum of the two inputs, limited to the output width.
Reset clears the output. Signed overflow is reported separately.

That short description already suggests three questions: is the arithmetic
correct, does it appear at the right time, and does reset work?

## The four jobs in a test

| Job | Adder example |
| --- | --- |
| Arrange | Start a clock and apply reset. |
| Drive | Put two operands on the input ports. |
| Observe | Read the outputs after the sampling edge has settled. |
| Check | Compare the outputs with an independent Python calculation. |

Together, the Python code and its helpers form a **testbench**. A small
testbench can be one function. A large one performs the same four jobs using
separate objects.

```text
chosen inputs ─────> DUT ─────> observed output
      |                              |
      +──> reference calculation ──> comparison
```

<!-- DIAGRAM: verification-loop — show the same accepted input feeding the DUT
and reference model, with the two results meeting at a comparison. -->

## Simulation time and Python time

An ordinary Python function runs until it returns. A cocotb test can suspend
at `await RisingEdge(dut.clk)` while the simulator advances. Several such
coroutines can run together: one generates a clock, another drives inputs,
and another watches outputs.

An edge and the resulting output update are not the same simulator event.
After awaiting a rising edge, `await ReadOnly()` waits until values are stable
for observation in that time step. Drive new inputs in a writeable phase,
for example after the falling edge. The worked example uses this pattern.

## Values, transfers, and transactions

A value on a wire is not always an accepted input. On a ready/valid interface,
the receiver accepts a transfer only when the protocol's handshake condition
is met. A **transaction** is a Python description of a meaningful event, such
as one accepted word or one register write.

This distinction becomes essential under **backpressure**, when a receiver
asks a sender to wait. Predicting from requested traffic instead of accepted
traffic can make the reference model get ahead of the DUT.

## Three different kinds of evidence

An **assertion** checks a requirement. **Coverage** records which intended
scenarios occurred. A **performance measurement** quantifies time or rate.
They complement each other: a fast design can return incorrect values, and
a passing test can leave important conditions untested.

Start with directed inputs whose answers you can calculate by hand. Add
boundaries, reset, concurrent activity, and then reproducible random traffic.
The [test design chapter](test-design.md) develops this progression.

Next: [install the tools](../getting-started/install.md).
