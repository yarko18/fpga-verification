<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Parameterized adder: configuration, matrix, coverage

The same registered adder as the `adder` example, but with a `DATA_WIDTH`
parameter. The tests grow in the same small steps - one port, the other
port, both ports, overflow, reset - with directed values chosen for the
default 8-bit configuration. The first width-aware step is
`test_overflow`: it reads `DATA_WIDTH` through the typed `TestConfig` and
walks up to the sign bit; `test_random` then carries the whole parameter
domain (2 through 15 bits) through the matrix.

On top of that the example shows the three capabilities the plain adder
leaves out:

- **Typed HDL parameters and presets** - `config.py` declares
  `DATA_WIDTH` as an `hdl_parameter` with its matrix domain and named
  presets (`--param-preset 4bit_adder` builds a 4-bit adder).
- **Matrix tests** - `test_random` declares `@parameter_matrix` over
  `data_width`; `--matrix` reruns it for every width.
- **Functional coverage** - `coverage.py` declares the operand-sign cross
  with `CoverageScope` and `CoverageGroup`; a `--coverage` run samples it
  from `test_random` and writes the runner-managed `logs/functional_coverage.xml`. Four directed sign
  combinations guarantee a full cross before the random tail.

Randomness comes from `cocotb.RANDOM_SEED`: `--seed N` fixes a run and the
auto-generated seed of an unseeded run is reported with a rerun hint.

```bash
cd examples/adder_coverage/simulation
SIM=verilator python run_test.py
python run_test.py --param-preset 4bit_adder --test test_random
python run_test.py --matrix
```

For a coverage run, install the optional dependency and use Python 3.11 or
newer. Install from the repository root, then return to the simulation
directory:

```bash
cd ../../..
python -m pip install -e ".[functional-coverage]"
cd examples/adder_coverage/simulation
python run_test.py --coverage
python run_test.py --matrix --coverage
```

Use `SIM=questa` for Questa and `-g` for debug mode.
