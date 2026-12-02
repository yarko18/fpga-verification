<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Stream FIFO with a vendor primitive

A plain RTL streaming wrapper around an Intel `scfifo` primitive from the
`altera_mf` library. The example shows how the runner links vendor simulation
libraries automatically, how a typed `TestConfig` carries HDL parameters, and
how the Avalon-ST source BFM applies backpressure against the DUT.

```bash
cd examples/stream_fifo/simulation
SIM=verilator python run_test.py
```

Pick one named single-run configuration:

```bash
python run_test.py --param-preset custom1
```

Use `SIM=questa` for Questa and `-g` for debug mode.
