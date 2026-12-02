<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Parameterized adder: configuration, matrix, coverage

The same registered adder as the `adder` example, but with a `DATA_WIDTH`
parameter. The tests grow in the same small steps - one port, the other
port, both ports, overflow, reset - and every directed value is chosen to
stay valid for the whole parameter domain (4, 8 and 16 bits). The first
width-aware step is `test_overflow`: it reads `DATA_WIDTH` through the typed
`TestConfig` and walks up to the sign bit.

On top of that the example shows the three capabilities the plain adder
leaves out:

- **Typed HDL parameters and presets** - `config.py` declares
  `DATA_WIDTH` as an `hdl_parameter` with its matrix domain and named
  presets (`--param-preset small` builds a 4-bit adder).
- **Matrix tests** - `test_random` declares `@parameter_matrix` over
  `data_width`; `--matrix` reruns it for every width.
- **Functional coverage** - `coverage.py` declares the operand-sign cross
  with `CoverageScope` and `CoverageGroup`; a `--coverage` run samples it
  from `test_random` and writes `adder_coverage.xml`. Four directed sign
  combinations guarantee a full cross before the random tail.

Randomness comes from `cocotb.RANDOM_SEED`: `--seed N` fixes a run and the
auto-generated seed of an unseeded run is reported with a rerun hint.

```bash
cd examples/adder_coverage/simulation
SIM=verilator python run_test.py
python run_test.py --param-preset small
python run_test.py --matrix
```

For a coverage run, install the optional dependency and use Python 3.11 or
newer:

```bash
python -m pip install -e ".[functional-coverage]"
python run_test.py --coverage
python run_test.py --matrix --coverage
```

Use `SIM=questa` for Questa and `-g` for debug mode.
