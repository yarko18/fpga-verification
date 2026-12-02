<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Endianity swap

The reference example of the full VIP methodology on a plain RTL block.
CONTROL and USER packets pass through unchanged; the valid symbols of every
VIDEO payload beat are reversed.

The simulation package follows the same three-layer contract as the real IP
packages, in miniature:

- `functional_model.py` - one pure `swap_beat_symbols()` operation with no
  library imports; open it in a notebook and test it directly;
- `behavior_model.py` - takes `(cfg, layout)` and predicts every packet kind
  through `VIPResult`: CONTROL and USER pass through, VIDEO swaps the
  payload, an undersized VIDEO length becomes a shape prediction;
- `scoreboard.py` - the shared value-level dispatch queuing predictions
  through `BaseVIPScoreboard._add_prediction()`;
- `env.py` + `test.py` - a pyuvm environment with `VIPAgent` source and sink
  monitors feeding the scoreboard through analysis ports.

```bash
cd examples/endianity_swap/simulation
SIM=verilator python run_test.py
```

Select one test or a named single-run parameter preset:

```bash
SIM=verilator python run_test.py --test PacketFlowTest
SIM=verilator python run_test.py --param-preset custom1
```

Inspect or execute the declared matrix with:

```bash
SIM=verilator python run_test.py --matrix --plan
SIM=verilator python run_test.py --matrix
```

Use `SIM=questa` for Questa and `-g` for debug mode.
