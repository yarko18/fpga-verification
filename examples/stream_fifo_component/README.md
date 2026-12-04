<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Stream FIFO as a Platform Designer component

A standalone copy of [stream_fifo](../stream_fifo) that demonstrates
`run_component_test()`. The RTL, parameter presets, and five cocotb tests
are identical to the original example.

| File | Responsibility |
| --- | --- |
| `src/stream_fifo_hw.tcl` | Component parameters, clock/reset, Avalon-ST interfaces, synthesis and simulation file sets. |
| `src/stream_fifo.sv`, `src/fifo.sv` | Streaming wrapper and Altera `scfifo` primitive. |
| `simulation/run_test.py` | Generate the component, prepare vendor models, and run simulation. |
| `simulation/config.py` | FIFO width/depth and named presets. |
| `simulation/test.py` | Ordering, full/empty behavior, backpressure, and random traffic. |

Install the library and put Quartus `ip-make-ipx` and `ip-generate` on `PATH`.
From the repository root:

```bash
cd examples/stream_fifo_component/simulation
SIM=verilator python run_test.py --seed 12345
SIM=questa python run_test.py --param-preset custom1 --seed 12345
```

The default is 16 words of 16 bits; `custom1` uses 256 words of 64 bits.
Parameters are passed to component generation and to the Python tests.
The generated top level is `stream_fifo_component`; it wraps the original
`stream_fifo` module with the selected parameters.
Both simulators use the same tests. For Verilator, the runner applies
compatibility patches to local copies of the Quartus models.

Generation output is logged in `simulation/logs/ip_generate.log`.
Use `-g` for waveform tracing with Verilator or the Questa GUI.
The original `stream_fifo` project uses `run_rtl_test()` and needs no
component-generation step.
