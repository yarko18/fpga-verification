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
| [stream_fifo_component](https://github.com/yarko18/fpga-verification/tree/main/examples/stream_fifo_component) | Platform Designer generation of the same FIFO. | `run_component_test()` | [Quartus generation tools](../getting-started/install.md#optional-intelaltera-tools). |
| [endianity_swap](https://github.com/yarko18/fpga-verification/tree/main/examples/endianity_swap) | pyuvm, VIP agent, models, and scoreboard. | `run_component_test()` | Quartus generation tools; pyuvm is included in the library dependencies. |
| [intel_vip_frame_buffer](https://github.com/yarko18/fpga-verification/tree/main/examples/intel_vip_frame_buffer) | Installed vendor VIP, Avalon-MM control and memory BFMs, independent clocks. | `run_component_test()` | Quartus legacy VIP catalogue and Questa. |
| [intel_vvp_tpg](https://github.com/yarko18/fpga-verification/tree/main/examples/intel_vvp_tpg) | Installed VVP TPG and an always-ready AXI-Stream sink; no VVP decoding. | `run_component_test()` | Quartus Pro with Agilex 3 support and compatible Questa. |

The first five projects support Questa and Verilator. The first four use direct
cocotb tests; the remaining projects use pyuvm. The examples require no external
component repository. `intel_vip_frame_buffer` uses the Quartus Standard VIP
catalogue; `intel_vvp_tpg` uses the Quartus Pro VVP catalogue. Both select Questa.

The VVP smoke test receives raw AXI-Stream frames ending at `TLAST`, without
interpreting VVP packets or checking pixels. It generates the vendor `_hw.tcl`
directly: no `.qsys` project or automatic Intel testbench is needed, although
the Pro runner uses `qsys-generate` internally. See the example's README for
the installation and launch commands.

## Run an example

From the repository root, choose a project's `simulation` directory:

```bash
cd examples/adder/simulation
SIM=verilator python run_test.py --seed 12345
```

Use `SIM=questa` for Questa (required for both installed vendor examples).
Run `python run_test.py --help` for filtering,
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
| `intel_vvp_tpg` | [Generated components](../how-to/runners.md#generated-component), [Quartus setup](../getting-started/install.md#optional-intelaltera-tools). |
