<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# From RTL to video verification

The projects in `examples/` build up the workflow one step at a time.
Open their files alongside this chapter. Start with a small RTL testbench;
add configuration, vendor models, and structured packet checking as you go.

| Example | What it adds | Runner |
| --- | --- | --- |
| [adder](#1-adder-plain-rtl) | Clock, reset, stimulus, and assertions. | `run_rtl_test()` |
| [adder_full](#2-adder_full-parameters-matrix-and-coverage) | Parameters, matrix tests, and functional coverage. | `run_rtl_test()` |
| [stream_fifo](#3-stream_fifo-vendor-ip) | Vendor IP models and streaming transfers. | `run_rtl_test()` |
| [stream_fifo_component](#4-stream_fifo_component-platform-designer) | Platform Designer component generation. | `run_component_test()` |
| [endianity_swap](#5-endianity_swap-pyuvm-and-vip) | pyuvm, a VIP agent, models, and a scoreboard. | `run_component_test()` |

Follow [installation](../getting-started/install.md) first. Each command block
below starts at the **repository root**. Use `SIM=verilator` or `SIM=questa`
to choose the simulator; Verilator is the default.

## 1. adder: plain RTL

The first project is an eight-bit registered adder. On a rising clock edge,
it adds `a` and `b` and reports signed overflow. Active-low reset clears the
outputs. Python drives inputs and checks the results with cocotb.

| File in `examples/adder/` | Responsibility |
| --- | --- |
| [src/adder.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/adder/src/adder.sv) | HDL: Implementation of an eight-bit adder with overflow detection. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder/simulation/run_test.py) | Python: Project setup and runner. |
| [simulation/test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder/simulation/test.py) | Python: Clock, reset, directed and random arithmetic tests. |

The complete runner is:

```python
--8<-- "examples/adder/simulation/run_test.py"
```

`run_rtl_test()` compiles `sources`, selects the HDL `hdl_toplevel`, and
loads the Python `test_module`. Paths are relative to `project_root`;
`python_paths` makes the test module importable.

```bash
cd examples/adder/simulation

# run all tests
python run_test.py

# run only test_random
python run_test.py --test test_random

# run only test_random with 12345 seed
python run_test.py --test test_random --seed 12345
```

Read `test_random`: drive inputs on the falling edge,
wait for the rising edge and `ReadOnly()`, then compare the settled outputs.
An assertion failure makes the test fail.

See the [quickstart](../getting-started/quickstart.md) for the first-run details.

## 2. adder_full: parameters, matrix, and coverage

`adder_full` extends the same adder with a `DATA_WIDTH` parameter.
The testbench now explores several widths and records which operand-sign
combinations it checked.

| File in `examples/adder_full/` | Responsibility |
| --- | --- |
| [src/adder.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_full/src/adder.sv) | HDL: Implementation of an N-bit adder with overflow detection. |
| [simulation/config.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_full/simulation/config.py) | Python: DUT HDL parameters, matrix domain, and named presets. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_full/simulation/run_test.py) | Python: Project setup and runner. |
| [simulation/test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_full/simulation/test.py) | Python: Cocotb tests and coverage sampling. |
| [simulation/coverage.py](https://github.com/yarko18/fpga-verification/blob/main/examples/adder_full/simulation/coverage.py) | Python: Coverage setup, coverpoints, and their cross. |

The shared configuration is:

```python
--8<-- "examples/adder_full/simulation/config.py"
```

The runner receives `parameter_presets=PARAMETER_PRESETS`. It sends the
selected width to HDL and to Python, where `load_test_config(TestConfig)`
restores it for the tests.

| Feature | What it does here |
| --- | --- |
| Parameter | `data_width` sets HDL `DATA_WIDTH`; the default is 8 bits. |
| Preset | `4bit_adder` selects one four-bit run. |
| Matrix | Repeats `test_random` for widths 2–15, declared by `@parameter_matrix`. |
| Assertions | Check the sum and signed overflow on each operation. |
| Coverage | Records positive/negative operand pairs: `++`, `+-`, `-+`, `--`. |

Matrix tests choose **which configurations to run**. Functional coverage
records **which situations occurred inside those runs**. Four directed
operand pairs cover the sign combinations; random operands add variety.

```bash
python -m pip install -e ".[functional-coverage]"
cd examples/adder_full/simulation
python run_test.py --test test_random --param-preset 4bit_adder --seed 12345
python run_test.py --matrix --plan
python run_test.py --matrix --coverage --seed 12345
```

The plan contains 14 configurations and 19 test runs: the random test at
all 14 widths, plus five directed tests at the default width. `--plan`
does not start a simulator. `--coverage` enables collection and report checks;
assertions also run without it. Coverage requires Python 3.11 or newer.

<!-- DIAGRAM: adder-timing — illustrate adder_full test_random:
falling-edge input writes → rising-edge sampling → ReadOnly comparison →
coverage sampling. Above the timing strip, show the host matrix repeating
this test with a different DATA_WIDTH. -->

Continue with [parameter matrices](../concepts/config-and-matrix.md) and
[functional coverage](../concepts/coverage.md) for the full configuration
and reporting options.

## 3. stream_fifo: vendor IP

`stream_fifo` wraps an Altera `scfifo` primitive with ready/valid interfaces.
A word transfers when both signals are high at the clock edge. The tests
check ordering, full/empty behavior, and pauses on either side.

![](../media/tutorial.drawio::Page-1)

| File in `examples/stream_fifo/` | Responsibility |
| --- | --- |
| [src/stream_fifo.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo/src/stream_fifo.sv) | HDL: Ready/valid streaming wrapper. |
| [src/fifo.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo/src/fifo.sv) | HDL: Vendor FIFO primitive and its parameters. |
| [simulation/config.py](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo/simulation/config.py) | Python: FIFO depth, width, and presets. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo/simulation/run_test.py) | Python: RTL runner and vendor library selection. |
| [simulation/test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo/simulation/test.py) | Python: Five FIFO tests and their shared setup helper. |

The runner still uses `run_rtl_test()`. Its new argument,
`intel_libraries=("altera_mf",)`, supplies the primitive's simulation model
from Quartus. See [model discovery](../how-to/runners.md#quartus-libraries-without-component-generation)
if the installation is not found automatically.

```bash
cd examples/stream_fifo/simulation
SIM=verilator python run_test.py --seed 12345
SIM=questa python run_test.py --seed 12345
```

Both commands run the same RTL and cocotb tests.

| Stage | Verilator | Questa |
| --- | --- | --- |
| Vendor models | Applies registered compatibility patches to local model copies. | Uses the original vendor models. |
| Build and run | Compiles HDL into a C++ simulation executable. | Compiles HDL and starts `vsim`. |
| Debug (`-g`) | Records a waveform trace. | Opens the simulator GUI. |

This FIFO uses unencrypted models. For designs with compatible encrypted
HDL, use Questa; Verilator patches address model compatibility, not encryption.

## 4. stream_fifo_component: Platform Designer

This separate project is a copy of `stream_fifo`. It adds a component
description and switches to `run_component_test()`. The RTL, configuration,
and five cocotb tests are the same, so this step focuses on generation.

![](../media/tutorial.drawio::Page-2)

| File in `examples/stream_fifo_component/` | Responsibility |
| --- | --- |
| [src/stream_fifo_hw.tcl](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo_component/src/stream_fifo_hw.tcl) | Tcl: Platform Designer parameters, interfaces, and HDL file sets. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/stream_fifo_component/simulation/run_test.py) | Python: Component generation and simulation runner. |
| `src/*.sv`, `simulation/config.py`, `simulation/test.py` | Copies of the preceding example's RTL, configuration, and tests. |

```python
--8<-- "examples/stream_fifo_component/simulation/run_test.py"
```

| Argument | Purpose |
| --- | --- |
| `component_file` | Component description to generate. |
| `hdl_toplevel` | Generated wrapper name, `stream_fifo_component`, distinct from the original `stream_fifo` module. |
| `sources` | Source tree for component discovery and original HDL files. |
| `project_directory` | Project context passed to Quartus generation. |
| `parameter_presets` | Shared parameters for generation and Python tests. |

Select a Quartus installation using the
[environment setup](../getting-started/install.md#linux-standard-and-pro-in-bashrc).
The runner chooses Standard/Lite or Pro generation automatically. Then run:

```bash
cd examples/stream_fifo_component/simulation
SIM=verilator python run_test.py --seed 12345
SIM=questa python run_test.py --param-preset custom1 --seed 12345
```

The runner generates the component's simulation files, adds Quartus models,
and launches the selected simulator. The same model-patching step applies
when using Verilator. Generation details are in `logs/ip_generate.log`.

<!-- DIAGRAM: fifo-component-flow — stream_fifo_hw.tcl + configuration +
source tree → catalogue → Standard/Lite ip-generate or Pro ip-deploy +
qsys-generate → simulation HDL → model preparation
and simulator branches from fifo-simulator-paths. Show cocotb tests joining
at simulation, not at generation. -->

See [generated components](../how-to/runners.md#generated-component) for
retaining generated files and selecting extra libraries.

## 5. endianity_swap: pyuvm and VIP

The final example reverses symbols within each VIDEO payload beat and
preserves CONTROL and USER packets. It adds pyuvm, which organizes the
Python testbench into components with build, connection, and run phases.
No SystemVerilog UVM background is required. Like the preceding example,
it uses `run_component_test()` and needs Quartus generation tools on `PATH`.

![](../media/tutorial.drawio::Page-3)


| File in `examples/endianity_swap/` | Responsibility |
| --- | --- |
| [src/endianity_swap.sv](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/src/endianity_swap.sv) | HDL: Streaming symbol transformation. |
| [src/endianity_swap_hw.tcl](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/src/endianity_swap_hw.tcl) | Tcl: Parameters, clock/reset, packet-based Avalon-ST interfaces, and HDL file sets. |
| [simulation/config.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/config.py), [layout.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/layout.py) | Python: Parameters and input/output video formats. |
| [simulation/functional_model.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/functional_model.py) | Python: Expected symbol transformation. |
| [simulation/behavior_model.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/behavior_model.py) | Python: Packet predictions and input policies. |
| [simulation/scoreboard.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/scoreboard.py) | Python: Ordered packet checking using `BaseVIPScoreboard`. |
| [simulation/env.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/env.py) | Python: Clock, reset, `VIPAgent`, and scoreboard connections. |
| [simulation/test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/test.py) | Python: Packet scenarios and parameter matrices. |
| [simulation/run_test.py](https://github.com/yarko18/fpga-verification/blob/main/examples/endianity_swap/simulation/run_test.py) | Python: Component generation, simulation runner, and presets. |

Read `env.py` to see the connections: `VIPAgent` drives the DUT input and
collects its output. Observed input packets reach the scoreboard through
`source_analysis_port`; output packets arrive through `sink_analysis_port`.
The scoreboard asks the behavior model for predictions and compares outputs
against them in order.

<!-- DIAGRAM: endianity-testbench — test → VIPAgent source → DUT → VIPAgent
sink. Source observations → scoreboard input → behavior/functional models →
expected queue; sink observations → scoreboard output → comparison. Enclose
the agent and scoreboard in TestEnv; put run_component_test and Quartus
generation outside the simulator. -->

```bash
cd examples/endianity_swap/simulation
python run_test.py --test PacketFlowTest --seed 12345
python run_test.py --matrix --plan
```

The standalone Tcl file packages the RTL without any external Tcl helpers.
The runner generates `endianity_swap_component`, a wrapper around the original
`endianity_swap` module. pyuvm organizes the tests inside the simulation.
Continue with
[testbench architecture](../concepts/architecture.md),
[pyuvm](../concepts/pyuvm.md), and
[VIP checking](../concepts/vip-verification.md) to understand each component.
