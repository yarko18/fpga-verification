<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Repository example guide

Read the projects in this order. The [tutorial](../tutorial/index.md)
explains their files, connections, and commands. Each project also has its
own README.

| Project | What it adds | Runner | Extra requirements |
| --- | --- | --- | --- |
| [adder](https://github.com/yarko18/fpga-verification/tree/main/examples/adder) | Plain RTL, clock/reset, arithmetic assertions. | `run_rtl_test()` | HDL simulator. |
| [adder_full](https://github.com/yarko18/fpga-verification/tree/main/examples/adder_full) | Parameters, presets, matrix tests, functional coverage. | `run_rtl_test()` | `functional-coverage` extra for coverage runs. |
| [stream_fifo](https://github.com/yarko18/fpga-verification/tree/main/examples/stream_fifo) | Vendor FIFO, ordering, and backpressure. | `run_rtl_test()` | Quartus simulation models. |
| [stream_fifo_component](https://github.com/yarko18/fpga-verification/tree/main/examples/stream_fifo_component) | Platform Designer generation of the same FIFO. | `run_component_test()` | Quartus `ip-make-ipx` and `ip-generate`. |
| [endianity_swap](https://github.com/yarko18/fpga-verification/tree/main/examples/endianity_swap) | pyuvm, VIP agent, models, and scoreboard. | `run_component_test()` | Quartus generation tools; pyuvm is included in the library dependencies. |
| [intel_vip_frame_buffer](https://github.com/yarko18/fpga-verification/tree/main/examples/intel_vip_frame_buffer) | Installed vendor VIP, Avalon-MM control and memory BFMs, independent clocks. | `run_component_test()` | Quartus legacy VIP catalogue and Questa. |

All projects support Questa; the first five also support Verilator. The first
four use direct cocotb tests; `endianity_swap` and `intel_vip_frame_buffer`
organize their tests with pyuvm. No external component repository is required;
the Frame Buffer II example generates its IP from the Quartus installation.

## Run an example

From the repository root, choose a project's `simulation` directory:

```bash
cd examples/adder/simulation
SIM=verilator python run_test.py --seed 12345
```

Use `SIM=questa` for Questa (required for `intel_vip_frame_buffer`). Run `python run_test.py --help` for filtering,
presets, matrix, coverage, and debug options. Available presets and matrix
domains are declared by each example.

## Find the next topic

| Example | Related chapters |
| --- | --- |
| `adder` | [First simulation](../getting-started/quickstart.md), [runners](../how-to/runners.md). |
| `adder_full` | [Configuration and matrices](../concepts/config-and-matrix.md), [coverage](../concepts/coverage.md). |
| `stream_fifo` | [Vendor models](../how-to/runners.md#quartus-libraries-without-component-generation), [accepted transfers](../concepts/checking.md). |
| `stream_fifo_component` | [Generated components](../how-to/runners.md#generated-component). |
| `endianity_swap` | [pyuvm](../concepts/pyuvm.md), [VIP checking](../concepts/vip-verification.md), [testbench architecture](../concepts/architecture.md). |
| `intel_vip_frame_buffer` | [Registers, memory, and DMA](../how-to/control-and-memory.md), [generated components](../how-to/runners.md#generated-component). |
