<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# FPGA Verification

Reusable Python verification tools currently focused on Altera FPGAs, with
particular emphasis on video processing and verification of Intel/Altera video
processing IP using Avalon-ST Video interfaces. The library provides frame
generation, packet codecs, stream agents, and ordered output checking. It
simplifies simulation of components created for Platform Designer, from
component generation and simulation-library preparation to running cocotb
tests. It also supports plain RTL simulation, pyuvm components, DMA modeling,
performance measurements, and Quartus System Console access for
hardware-in-the-loop verification.

Hardware-in-the-loop support is under active development; its API and
workflows may change in future releases.

[Documentation](https://yarko18.github.io/fpga-verification/) ·
[PyPI](https://pypi.org/project/fpga-verification/) ·
[Start with the adder](examples/adder) ·
[Changelog](CHANGELOG.md)

## Install

Python 3.10 - 3.13 is supported.

```bash
python -m pip install fpga-verification
```

Read the installed distribution version without duplicating it in application
code:

```python
import fpga_verification

print(fpga_verification.__version__)
```

For local library development, install a checkout from the repository root in
editable mode:

```bash
python -m pip install -e ".[docs]"
```

## What is included

- Avalon-ST and Avalon-MM cocotb helpers;
- Altera Avalon-ST Video packets, codecs, agents, and scoreboards;
- runners for plain RTL and generated Altera components;
- an Altera streaming DMA model and sparse byte memory;
- packet latency and throughput analysis;
- optional cocotb functional-coverage integration and guidance;
- persistent Quartus System Console access for hardware tests;
- video frame and raw numeric data helpers.

Altera-specific functionality has one public root:

```python
from fpga_verification.altera.video import VideoFormat, VIPFrameCodec
from fpga_verification.altera.video.uvm import VIPAgent
from fpga_verification.altera.dma import IntelDMABFM
from fpga_verification.altera.quartus import resolve_quartus_sim_lib
```

Simulation runners have one public root:

```python
from fpga_verification.sim.runners import run_component_test, run_rtl_test
```

## Runner conventions

Each `run_test.py` should use its own directory as the project root, so build
trees, logs and generated files remain beside the test that owns them:

```python
from pathlib import Path

from fpga_verification.sim.runners import run_rtl_test


PROJECT_ROOT = Path(__file__).resolve().parent

run_rtl_test(
    project_root=PROJECT_ROOT,
    sources=("../../rtl",),
    python_paths=(".",),
    hdl_toplevel="dut",
    test_module="test",
)
```

RTL and Intel component runners use `sources` for their source input. Cocotb
tests restore the resolved HDL/test configuration with `load_test_config()`,
and ordinary runs can select project-local parameter presets with
`--param-preset`. See
[Simulation runners](docs/how-to/runners.md) for the complete contracts.
Parameterized component regressions can declare test-local matrix axes and run
them with `python run_test.py --matrix`; see
[Parameter matrix simulations](docs/concepts/config-and-matrix.md).

Start with the [book](docs/index.md) and its
[first simulation](docs/getting-started/quickstart.md). The
[tutorial](docs/tutorial/index.md) follows `examples/` from a plain adder
through parameters, matrix tests, coverage, vendor IP, component generation,
and a pyuvm VIP testbench, without requiring UVM experience. Later chapters explain
module connections, reference models, pyuvm, coverage, performance, and
interface integrations.
The [example guide](docs/examples/index.md) maps those chapters to runnable
projects shipped in this repository.

## Build the documentation locally

```bash
./docs/mkdoc.sh setup
./docs/mkdoc.sh serve
./docs/mkdoc.sh build
```

## License

Project Use may begin immediately but requires a private Notice of Use within
30 days. See the [notice instructions and template](NOTICE-OF-USE.md). Personal
Use does not require notice. The complete terms in `LICENSE` control.
