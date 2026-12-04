<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Repository example guide

The examples are small executable projects. Read them in the order below
to add one kind of complexity at a time. Paths are relative to the repository
root; run each command from its stated directory.

| Example | What it adds | Test style | Extra tools |
| --- | --- | --- | --- |
| `examples/adder` | Runner, clock, reset, arithmetic assertions. | Direct cocotb. | HDL simulator. |
| `examples/adder_coverage` | Shared configuration, presets, matrix, sign coverage. | Direct cocotb. | Optional coverage extra. |
| `examples/stream_fifo` | Queue behavior, backpressure, simultaneous operations. | Direct cocotb with a setup helper. | Vendor simulation models. |
| `examples/endianity_swap` | Models, agents, packet checking, and environment lifecycle. | pyuvm. | HDL simulator; plain RTL. |

These directory names refer only to examples shipped with this library.
The book does not depend on an external component project.

## First simulation

From the repository root:

```bash
cd examples/adder/simulation
python run_test.py
python run_test.py --test test_random --seed 12345
```

Read `run_test.py` before `test.py`. Identify which code chooses the sources
and which code checks behavior. Follow the [quickstart](../getting-started/quickstart.md)
for a guided walkthrough.

## Configuration and coverage

Install the optional coverage dependency from the **repository root** using
Python 3.11 or newer:

```bash
python -m pip install -e ".[functional-coverage]"
cd examples/adder_coverage/simulation
python run_test.py
python run_test.py --param-preset 4bit_adder --test test_random
python run_test.py --matrix --plan
python run_test.py --matrix --coverage
```

The example's early directed tests use values chosen for the default eight-bit
width. `test_random` is width-aware across the declared 2–15-bit matrix.
Select it when exploring a smaller preset without running those default-width
demonstrations.

Follow the [tutorial walkthrough](../tutorial/index.md) for a detailed reading
of this example. For a quick orientation, inspect:

| File | Question to answer |
| --- | --- |
| `config.py` | Which values go to HDL, and which widths are legal? |
| `test.py` | How does the test use the resolved width and random seed? |
| `coverage.py` | Which operand classes and crosses are sampled? |
| `run_test.py` | How are presets supplied to the common runner? |

The runner-managed report is under `logs/functional_coverage.xml`.
For a filtered run, coverage is still reported but suite-level closure is
deferred. See [coverage](../concepts/coverage.md).

## Queue behavior and backpressure

From the repository root:

```bash
cd examples/stream_fifo/simulation
python run_test.py
```

This example instantiates a vendor FIFO primitive. Configure its simulation
libraries as described in [the runner guide](../how-to/runners.md#quartus-libraries-without-component-generation).

Its five steps check one transfer, fill/drain order, a blocked write, a
simultaneous read/write interval, and randomized pauses. Identify the
difference between a requested write and an accepted write.

## A structured video-stream testbench

From the repository root:

```bash
cd examples/endianity_swap/simulation
python run_test.py --test PacketFlowTest
python run_test.py --matrix --plan
```

The DUT reverses valid symbols within each VIDEO payload beat while preserving
CONTROL and USER packets. It provides a small complete application of
[VIP verification](../concepts/vip-verification.md).

| File | Responsibility to inspect |
| --- | --- |
| `functional_model.py` | Pure symbol transformation. |
| `behavior_model.py` | Input geometry and explicit prediction policy. |
| `scoreboard.py` | Payload-level dispatch and ordered expectations. |
| `env.py` | Agent construction, connections, reset, and cleanup. |
| `test.py` | Scenarios, completion, and matrix declarations. |

This example uses symbols as the model boundary. The frame-processing adapter
in the VIP chapter is a separate pattern for models that calculate on arrays.
