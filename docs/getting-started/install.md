<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# Installation

`fpga-verification` supports Python 3.10 through 3.13.

## Create a Python environment

The commands in this book use Bash on Linux or a similar shell. From a working
directory, create and activate a virtual environment:

```bash
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

On Windows, activate with `.venv\Scripts\Activate.ps1` in PowerShell and set
simulator selection with `$env:SIM = "questa"` instead of Bash's `SIM=questa`.
Use a simulator and compiler installation appropriate to that platform.

## Choose a package source

| Goal | Installation |
| --- | --- |
| Use the library in your own project | `python -m pip install fpga-verification` |
| Follow this book's repository examples | Clone the repository and install it editable as shown below. |
| Collect functional coverage | Install the `functional-coverage` extra with Python 3.11 or newer. |

To follow the examples:

```bash
git clone https://github.com/yarko18/fpga-verification.git
cd fpga-verification
python -m pip install -e .
```

If you already have a checkout, use it instead of cloning again. Keep the
checkout and documentation version together: example files are in the source
repository, not a separate command installed by the package.

The package installs data helpers, cocotb, pyuvm components, runners, and
hardware-access utilities together. Installing pyuvm does not require you
to use it in a test. HDL simulators are installed separately.

For coverage, run from the repository root:

```bash
python -m pip install -e ".[functional-coverage]"
```

## Check the environment

```bash
python -c "import fpga_verification; print(fpga_verification.__file__)"
verilator --version
```

For Questa, check `vsim -version` instead. A Python import succeeding does
not prove that the simulator or native compiler is available.

Continue with [your first simulation](quickstart.md). The tables below
separate requirements for core simulation from optional integrations.

## Develop the library

From a repository checkout:

```bash
python -m pip install -e ".[docs]"
python -m pytest -q
./docs/mkdoc.sh build
```

The documentation command builds the site with MkDocs strict mode using
Python 3.11 or newer. Set `FPGA_DOCS_PYTHON` to override the default `python3.12`:

```bash
FPGA_DOCS_PYTHON=python3 ./docs/mkdoc.sh build
```

## Requirements

### Normal installation

| Requirement | Used for |
| --- | --- |
| Python 3.10--3.13 and `pip` | All installations |
| `verilator`, `perl`, `make`, and a C++20 compiler in `PATH` | Verilator simulations (the default) |
| `vsim`, `vlog`, and `vlib` in `PATH` | Questa simulations |
| `vcom` in `PATH` | Questa simulations containing VHDL |

`pip` installs all Python runtime dependencies declared in `pyproject.toml`:
NumPy, cocotb, cocotbext-avalon, pyuvm, pytest, tabulate, tqdm, and VUnit. No additional
Python packages are required for normal use.

Verilator needs no fpga-verification environment variables. To select Questa,
set `SIM=questa`. Simulator licence variables, when required, are specific to
the local Questa installation.

### Optional Intel/Altera tools

Quartus is not required for pure RTL without Intel primitives.

| Feature | Requirement |
| --- | --- |
| Compile Intel simulation models | Locate Quartus `eda/sim_lib` using the runner's `quartus_sim_lib` argument, `QUARTUS_SIM_LIB`, `QUARTUS_ROOTDIR`, or `quartus_sh`/`ip-generate` in `PATH` |
| Generate a component with Quartus Standard/Lite | `quartus_sh`, `ip-generate`, and `ip-make-ipx` from the selected installation |
| Generate a component with Quartus Pro | `quartus_sh`, `ip-make-ipx`, `ip-deploy`, and `qsys-generate` from the selected installation |
| Use hardware-in-the-loop helpers | `system-console` in `PATH` |

`QUARTUS_SIM_LIB` must point directly to `eda/sim_lib`.
`QUARTUS_ROOTDIR` must point to the installation's **`quartus` directory**.
For `run_component_test()`, it selects the entire tool installation. If unset,
the runner looks for `quartus_sh` on `PATH`, then `ip-generate` or
`qsys-generate`. It reads `quartus_sh --version` and automatically chooses the
generation flow for that edition. The edition, version, and installation path
appear in the console and `logs/ip_generate.log`.

Component generation uses tools and simulation models from that one installation.
It does not fall back to another Quartus version when a tool is missing.
`QUARTUS_SIM_LIB` remains an independent model override for `run_rtl_test()`.

Use the Standard environment for IP developed for Standard and the Pro
environment for IP developed for Pro. Automatic tool selection does not
convert a component between editions.

#### Linux: Standard and Pro in `.bashrc`

Adjust these example paths to your installations. Keep one block enabled:

```bash
# Quartus Standard (default)
export QUARTUS_ROOTDIR="$HOME/intelFPGA/23.1std/quartus"
export QSYS_ROOTDIR="$QUARTUS_ROOTDIR/sopc_builder/bin"
export QUARTUS_SIM_LIB="$QUARTUS_ROOTDIR/eda/sim_lib"
export PATH="$QSYS_ROOTDIR:$QUARTUS_ROOTDIR/bin:$PATH"

# Quartus Pro (alternative: comment out the Standard block first)
# export QUARTUS_ROOTDIR="$HOME/altera_pro/26.3.1/quartus"
# export QSYS_ROOTDIR="$HOME/altera_pro/26.3.1/qsys/bin"
# export QUARTUS_SIM_LIB="$QUARTUS_ROOTDIR/eda/sim_lib"
# export PATH="$QSYS_ROOTDIR:$QUARTUS_ROOTDIR/bin:$PATH"
```

Older Pro installations may keep Platform Designer tools in
`$QUARTUS_ROOTDIR/sopc_builder/bin`; use that as `QSYS_ROOTDIR` for those layouts.
The runner discovers either layout. Pro does not need `vds/bin/ip-generate`.

Open a new terminal after switching blocks, then check:

```bash
quartus_sh --version
```

Keep Questa paths and licence settings separate: selecting a Quartus edition
does not select the HDL simulator. Component device-family restrictions still
apply; use `part` when a specific supported device is needed.

### Development-only tools

| Task | Additional requirements |
| --- | --- |
| Build documentation | `pip install -e ".[docs]"`; `drawio` in `PATH` for Draw.io diagrams; `xvfb-run` on headless Linux |
| Use `docs/mkdoc.sh` | Bash; `FPGA_DOCS_PYTHON` is optional and overrides its default Python command |
| Build a binary wheel manually | `build`, setuptools, wheel, Cython, and a native C/C++ compiler |
| Use `tools/build_binary_wheel.ps1` | PowerShell; the script sets `FPGA_VERIFICATION_BINARY` itself |

Bash and PowerShell are helper-script requirements, not package runtime
requirements. Windows `taskkill`, used to stop matrix workers, is part of
Windows and requires no separate installation.
