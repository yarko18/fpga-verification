<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Run and understand a simulation

This chapter runs the smallest repository example: a registered adder. It uses
plain cocotb, so there are no agents, class hierarchies, or protocol codecs to
learn first.

## Before you start

Follow [installation](install.md), including installing an HDL simulator.
The commands below assume a repository checkout and an activated Python
environment with `fpga-verification` installed. Run the first command from
the repository root.

```bash
cd examples/adder/simulation
SIM=verilator python run_test.py
```

For Questa, use `SIM=questa` in place of `SIM=verilator`. Shell examples in
this book use Bash syntax.

The first run compiles the HDL and simulator executable. The output then
lists the discovered cocotb tests and their PASS or FAIL results. A successful
run ends with all selected tests passing and a zero exit status.

## Follow the files

| File, relative to `examples/adder/` | What it does |
| --- | --- |
| `src/adder.sv` | Implements the registered arithmetic and reset. |
| `simulation/run_test.py` | Chooses HDL sources, top-level module, and Python test module. |
| `simulation/test.py` | Starts a clock, drives operands, and checks results. |

The complete runner is small:

```python
--8<-- "examples/adder/simulation/run_test.py"
```

`project_root` anchors relative paths. `sources` tells the simulator which
HDL to compile. `python_paths` makes the test module importable. The
`hdl_toplevel` name must match the HDL module, while `test_module` names
Python code without the `.py` suffix.

## Run one scenario

From the same simulation directory:

```bash
python run_test.py --test test_random --seed 12345
```

The example's random test uses `cocotb.RANDOM_SEED`. Saving the seed lets you
replay its operand sequence. `--test` selects a test by name; it also accepts
glob patterns. See `python run_test.py --help` for the runner's options.

Read `test_random` in `test.py`: it drives operands after a falling edge,
waits for the rising edge and `ReadOnly()`, then checks both the finite-width
sum and signed overflow. It cancels the clock task in a `finally` block.

## Make the check fail deliberately

In a disposable copy of the example, change one expected result and rerun
only that test. Confirm that the assertion fails and that the report names
the failing test. Restore the expected result before continuing. This small
experiment confirms that the test actually checks the behavior you care about.

To inspect waves, run `python run_test.py -g`. Verilator enables tracing;
Questa opens an interactive session. For import, build, and timeout problems,
see [failure diagnosis](../how-to/debugging.md).

Next: [walk through the existing parameterized adder](../tutorial/index.md)
to see how configuration, coverage, and a matrix extend this first example.
