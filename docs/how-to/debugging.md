<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Find and reproduce failures

First determine which stage failed. A Python import error, an HDL compilation
error, a timeout, and an output mismatch require different investigations.

## Keep a reproducible command

Save the simulator, selected test, parameter configuration, and random seed.
For the parameterized adder, run this from
`examples/adder_coverage/simulation/`:

```bash
python run_test.py --test test_random --param-preset 4bit_adder --seed 12345
```

Use names actually declared by your project. For matrix failures, inspect
`logs/matrix-results.json` and the retained build and log under
`logs/matrix_failures/<config-id>/`. The ID identifies the resolved
configuration; it is not automatically a named preset.

Reproduce the selected configuration through a matching preset or rerun the
matrix with the relevant test filter and seed.

## Locate the failing stage

| Symptom | Check first |
| --- | --- |
| Python cannot import the package | The active interpreter and its installed environment. |
| Python cannot import the test module | `python_paths`, module name, and package `__init__.py` files. |
| Simulator executable is missing | Simulator installation and `PATH`. |
| HDL does not compile | First compiler error, source list, top-level name, and parameter values. |
| Configuration cannot load | Runner-provided configuration and the expected dataclass schema. |
| No output arrives | Clock, reset polarity, handshake, and outstanding expected work. |
| Values are consistently shifted | Sampling phase, pipeline latency, and transaction association. |
| Values differ only near limits | Signedness, word width, rounding, saturation, and overflow. |
| Only a full suite fails | Background tasks, shared state, reset, and teardown between tests. |
| Coverage fails after tests pass | Missing bins, declared thresholds, and whether the full suite ran. |

Read the first meaningful error. A later exception may simply report that a
build or child process already failed.

## Inspect signals when timing matters

`python run_test.py -g` enables simulator debug behavior. Verilator writes
trace data such as `dump.vcd` in the simulation's build area; Questa opens
its GUI. For a non-GUI Questa run with signal visibility, use `QUESTA_ACC=1`.

Follow one transaction from source to output. Mark the cycles on which it is
accepted, the reset interval, and the cycle on which the checker observes it.
Do not compare a driven input and a delayed output merely because they appear
on the same waveform row.

## Make failures describe the transaction

An assertion should include the configuration, transaction index, expected
value, and observed value. Add mode or address when it changes the prediction.
A useful message often removes the need to inspect every waveform.

Keep timeouts finite and explain what was awaited. Distinguish “the driver
finished queueing” from “the last output was checked.”

## Reduce the failing case

Select one test. Shorten its input sequence. Disable unrelated random pauses
while keeping the seed. Once the smallest failure is understood, restore the
larger scenario to verify the fix.

Continue with [testbench architecture](../concepts/architecture.md) to make
these boundaries easier to inspect in larger projects.
