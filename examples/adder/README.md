<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Registered adder

The smallest possible testbench: a plain RTL adder, one ordinary cocotb test
driving the DUT ports directly, and the library runner that builds and runs
everything. No configuration objects, presets or matrix here - start with
this example to see what `run_rtl_test` does before anything else is added.

```bash
cd examples/adder/simulation
SIM=verilator python run_test.py
```

Use `SIM=questa` for Questa and `-g` for debug mode.
