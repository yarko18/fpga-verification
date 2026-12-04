<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Understand an existing testbench

This tutorial walks through `examples/adder_coverage`, a complete testbench
already included in the repository. Open its files alongside this chapter
and run the commands in that directory.

The [quickstart](../getting-started/quickstart.md) uses `examples/adder` to
introduce a plain cocotb test and the simulation runner. This example adds
shared configuration, parameter presets, a matrix, and functional coverage
to the same small arithmetic problem. Those features are easier to inspect
here before applying them to streaming and video designs.

Use an activated Python environment with the library and an HDL simulator
installed. No Quartus installation or pyuvm knowledge is needed for this
example. Coverage requires the optional extra and Python 3.11 or newer.

## 1. Find the existing files

From the repository root:

```bash
cd examples/adder_coverage/simulation
SIM=verilator python run_test.py --seed 12345
```

This runs the six tests with the default eight-bit configuration.
Use `SIM=questa` to select Questa instead. Commands below run from the same
simulation directory unless stated otherwise.

```text
examples/adder_coverage/
  src/
    adder.sv
  simulation/
    __init__.py
    config.py
    coverage.py
    run_test.py
    test.py
```

| File | Responsibility |
| --- | --- |
| [src/adder.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_coverage/src/adder.sv) | HDL: Implementation of N-bit adder with overflow detection. |
| [simulation/config.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_coverage/simulation/config.py) | Python: DUT HDL parameters, matrix domain, and named presets. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_coverage/simulation/run_test.py) | Python: Project setup and runner. |
| [simulation/test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_coverage/simulation/test.py) | Python: Cocotb tests and coverage sampling. |
| [simulation/coverage.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_coverage/simulation/coverage.py) | Python: Coverage setup, coverpoints and their cross. |

The source blocks below are included directly from these repository files.
The arithmetic prediction is short enough to live inside `test.py`;
this example does not need a separate model or environment class.

## 2. Read the hardware contract

Open `src/adder.sv`. On every rising edge outside reset, the DUT samples
`a` and `b`, then computes their `sum` and a signed-`overflow` flag.
The active-low reset clears both outputs. A width must be at least 2 bits.

The stored sum has `DATA_WIDTH` bits. Signed overflow means that two operands
of the same sign produced a result of the opposite sign. It differs from an
unsigned carry.

| Eight-bit operands | Stored sum | Signed overflow |
| --- | --- | --- |
| 3 and 4 | 7 | No. |
| 127 and 1 | 128, representing −128 | Yes. |
| 255, representing −1, and 1 | 0 | No. |

These observations are the contract the Python tests check.

## 3. Follow the configuration into HDL and Python

The complete `simulation/config.py` is:

```python
--8<-- "examples/adder_coverage/simulation/config.py"
```

| Declaration | Meaning |
| --- | --- |
| `ComponentConfig` | Shared configuration that the runner transports to the simulator test. |
| `hdl_parameter(8, name="DATA_WIDTH", ...)` | Default Python value and the corresponding HDL parameter name. |
| `values=range(2, 16)` | Matrix domain: widths 2 through 15, inclusive. |
| `__post_init__()` | Validation used when constructing a resolved configuration. |
| `PARAMETER_PRESETS` | Named choices for ordinary single-configuration runs. |

A default value, a preset, and a matrix domain serve different purposes.
Defining the domain does not make an ordinary run explore every width.

The test restores the runner's configuration with
`load_test_config(TestConfig)`. It should not construct a fresh default
configuration: that would disagree with HDL when a different preset is selected.

## 4. Read the runner as the project description

The complete `simulation/run_test.py` is:

```python
--8<-- "examples/adder_coverage/simulation/run_test.py"
```

| Argument | What it connects |
| --- | --- |
| `project_root=PROJECT_ROOT` | Relative paths to this simulation directory. |
| `sources=("../src",)` | The HDL compiler to the example's RTL. |
| `hdl_toplevel="adder"` | The simulator to the top-level HDL module. |
| `test_module="simulation.test"` | cocotb to the Python tests. |
| `python_paths=("..",)` | Python imports to the directory containing the `simulation` package. |
| `parameter_presets=PARAMETER_PRESETS` | The selected configuration to both HDL and Python. |

Unlike the plain adder's single test module, this example uses a Python package:
`test.py` imports `.config` and `.coverage`. That explains the combination
of `test_module="simulation.test"` and `python_paths=("..",)`.

The runner prepares and launches the simulation. The test module supplies
stimulus and checks.

## 5. Follow the tests from simple to general

Open `simulation/test.py` and read the functions in file order.

| Test | What to inspect |
| --- | --- |
| `test_portA` | Drive one operand while the other is zero. |
| `test_portB` | Check the other operand independently. |
| `test_portsAB` | Check both operands together. |
| `test_overflow` | Derive the signed limit from the resolved width. |
| `test_reset` | Check output clearing after arithmetic activity. |
| `test_random` | Combine width-aware inputs, reproducible randomness, assertions, matrix metadata, and optional coverage. |

The early directed examples use fixed small operands. Only `test_random`
is decorated to explore the full width domain; the other tests run once at
the default configuration during a matrix invocation.

Read `test_random` in this order:

| Step | Code to locate | Purpose |
| --- | --- | --- |
| Resolve values | `load_test_config()`, `mask`, `sign_bit` | Match the elaborated HDL width. |
| Choose randomness | `Random(cocotb.RANDOM_SEED)` | Reproduce stimulus with the runner's seed. |
| Initialize | Clock creation and active-low reset | Put the DUT into a known state. |
| Choose operands | Four directed pairs, then twenty random pairs | Exercise every operand-sign pair before adding variety. |
| Drive | `await FallingEdge(dut.clk)` | Change inputs before the sampling edge. |
| Observe | `RisingEdge()`, then `ReadOnly()` | Read settled registered outputs. |
| Predict and compare | `expected_sum`, `expected_overflow`, assertions | Check the arithmetic contract. |
| Sample coverage | `coverage.write(...)` | Count the checked operation when coverage is enabled. |
| Clean up | `clock_task.cancel()` in `finally` | Stop the clock even after an assertion fails. |

<!-- DIAGRAM: adder-timing — illustrate test_random from
examples/adder_coverage/simulation/test.py: falling-edge input writes,
rising-edge sampling, ReadOnly comparison, and subsequent coverage sampling. -->

This DUT has no handshake: every rising edge outside reset samples inputs.
A streaming test instead needs to identify
[accepted transfers](../concepts/checking.md).

Run the same test at a different width:

```bash
python run_test.py --test test_random --param-preset 4bit_adder --seed 12345
```

The preset changes both HDL and Python to four bits. The seed repeats the
random choices for that configuration; changing width changes the operand range.

## 6. See what coverage measures

Open `simulation/coverage.py`:

```python
--8<-- "examples/adder_coverage/simulation/coverage.py"
```

`AdderOperation` records the operands and width. `OperandSignCoverage`
classifies each operand by its sign bit and crosses the two classifications.

| Bin pair | Directed input in `test_random` |
| --- | --- |
| Positive, positive | `(1, 1)` |
| Positive, negative | `(1, mask)` |
| Negative, positive | `(mask, 1)` |
| Negative, negative | `(mask, mask)` |

The all-ones word `mask` represents −1 at the selected width.
These four directed operations guarantee all four sign combinations are
sampled if their checks pass. This does not cover every arithmetic boundary
or every operand pair.

To install the coverage extra, return from the simulation directory to the
repository root, install it, and return:

```bash
cd ../../..
python -m pip install -e ".[functional-coverage]"
cd examples/adder_coverage/simulation
python run_test.py --coverage --seed 12345
```

Without `--coverage`, the same assertions run and coverage collection is
disabled. With it, `test_random` samples checked additions and calls
`report_functional_coverage()`. The runner then checks the report.

The runner-managed output is `logs/functional_coverage.xml`. Although the
test passes an `adder_coverage.xml` fallback filename, the runner's configured
report path takes precedence. A filtered `--test` run still reports coverage
but defers suite-level thresholds.

See [functional coverage](../concepts/coverage.md) for sessions, protocol
observers, parameter coverage, and merged requirements.

## 7. Let the matrix repeat the existing test

From the same simulation directory:

```bash
python run_test.py --matrix --plan
python run_test.py --matrix --coverage --seed 12345
```

The plan currently contains **14 configurations and 19 test runs**:
`test_random` runs at each width from 2 to 15, while the other five tests run
once at the default width of 8. All six tests at width 8 share one build.

The decorator on `test_random` supplies the varying field and the
`exhaustive()` strategy. The runner performs planning before simulation;
the test function still executes normally inside each selected configuration.

Do not combine `--matrix` with `--param-preset`. One selects multiple
configurations; the other selects a single named configuration.
See [parameter matrices](../concepts/config-and-matrix.md) for larger domains,
legality rules, parallel jobs, and failure artifacts.

## 8. Continue with the next repository examples

| Next example | What to learn next |
| --- | --- |
| `examples/stream_fifo` | Accepted transfers, queue ordering, backpressure, and vendor simulation libraries. |
| `examples/endianity_swap` | A video testbench with separate models, agents, a scoreboard, and pyuvm lifecycle. |

The [example guide](../examples/index.md) gives their commands and prerequisites.
The next chapter, [choose useful tests](../concepts/test-design.md), explains
how to turn a design's contract into scenarios like the ones you just read.
