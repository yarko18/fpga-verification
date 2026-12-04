<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Stream FIFO with a vendor primitive

A plain RTL streaming wrapper around an Intel `scfifo` primitive from the
`altera_mf` library. The tests grow in small steps, sharing the `TestFifo`
setup helper:

1. one write and one read return the same word;
2. filling the FIFO until `din_ready` drops, then draining it in order;
3. a full FIFO refuses one more word - the pending write waits;
4. a full FIFO accepts one read and one write in the same window and ends up
   full again;
5. random words with pauses on both sides for `100 * FIFO_DEPTH` words.

The example also shows how the runner links vendor simulation libraries
automatically and how a typed `TestConfig` carries the HDL parameters.

```bash
cd examples/stream_fifo/simulation
SIM=verilator python run_test.py
```

Pick one named single-run configuration:

```bash
python run_test.py --param-preset custom1
```

Use `SIM=questa` for Questa and `-g` for debug mode.

For the same RTL and tests packaged with a Platform Designer component
description and `run_component_test()`, continue with the separate
[stream_fifo_component](../stream_fifo_component) example.
