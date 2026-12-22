<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# Simulation runners

The runner is the boundary between a human command line and a cocotb testbench.
Keep it small: select the DUT, source tree, test module and configuration here;
keep stimulus, expected data and bus setup in the testbench package.

All runners select `verilator` unless `SIM` is set. Use `SIM=questa` for an
interactive debug session or a generated design that requires Questa libraries.

```text
run_test.py -> runner -> compile / generate -> cocotb test module -> pyuvm Env
```

## Choose the entry point

| Entry point | Use it for |
| --- | --- |
| `run_rtl_test()` | Verilog/SystemVerilog sources, with optional prepared Intel libraries. |
| `run_component_test()` | An Altera component description that must be generated first. |

For complete runnable projects, see [`examples/stream_fifo`](../tutorial/index.md#3-stream_fifo-vendor-ip)
for RTL with vendor models and [`examples/stream_fifo_component`](../tutorial/index.md#4-stream_fifo_component-platform-designer)
for the same FIFO packaged as a Platform Designer component.

Both functions are imported from `fpga_verification.sim.runners`. They prepare
paths and logs, accept `-g`, and provide `--help` for runner options. Unknown
runner arguments produce an error with a `--help` hint. When calling a runner
from Python, pass `argv=()` or an explicit list of runner arguments to avoid
reading the calling process's command line. Compilation and component-generation
helpers are internal implementation details.

In a `run_test.py`, use the directory containing that file as `PROJECT_ROOT`:

```python
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent
```

All relative source and component paths are resolved from this directory. Build
directories, generation output and logs consequently stay beside the test that
owns them.

The current API uses `sources` in both RTL and Intel component runners and
`load_test_config()` on the cocotb side. The former `source_dirs` and
`load_runtime_config()` names are not compatibility aliases; update callers
when moving to this version.

## What the path arguments are for

Both runners require explicit `project_root`, `sources` and `python_paths`;
the component runner also requires `project_directory`. Relative entries in
the other path arguments are resolved against `project_root`; absolute paths
are used unchanged. One physical directory can serve several roles.

| Argument | Consumed by | Describes | Stage |
| --- | --- | --- | --- |
| `project_root` | runner | base directory for relative paths; normally the folder containing `run_test.py`; default location for build artifacts and logs | planning, generation and simulation |
| `sources` | simulator, Quartus generation | RTL: `.v`/`.sv` files and recursively scanned directories; component flow: source-tree directories | build; in the component flow also the `ip-make-ipx` catalogue and matching generated HDL back to the original files |
| `python_paths` | Python imports | where the test code lives: prepended to the planning process `sys.path` and to the simulator's `PYTHONPATH`, so `TEST_MODULES` and their packages resolve | matrix planning and simulation start |
| `project_directory` | Quartus generation | project context: `--project-directory` for Standard/Lite, working directory for Pro tools; required by the public component runner | component generation only |

For `simulation/kernel/run_test.py` with `project_root` set to its own folder:

| `test_module` | `python_paths` | Python lookup |
| --- | --- | --- |
| `test` | `(".",)` | Load the standalone `kernel/test.py`. |
| `kernel.test` | `("..",)` | Find package `kernel` inside `simulation`. |
| `simulation.kernel.test` | `("../..",)` | Find package `simulation` inside the IP directory. |

Use a package-qualified module name when the test uses relative imports such
as `from .config import TestConfig`. Add shared Python directories only when
the test imports their packages; a shared HDL dependency belongs in `sources`.

`project_directory="."` selects the same directory as `project_root` for
Quartus. Use another value when generation needs a different project context.
It is not the generated HDL output directory: the runner sets that separately.

For example, the same `common` tree can appear in `sources` (its HDL is
compiled) and in `python_paths` (its Python is imported) - two roles for one
directory.

## Plain RTL

`run_rtl_test()` accepts `.v`/`.sv` files and directories together in
`sources`. Directories are scanned recursively. Relative paths are resolved
against `project_root`, absolute paths are used unchanged, and overlapping
entries are de-duplicated. When a directory is present, the resulting files are
ordered from their HDL dependencies rather than their filenames. An explicit
file-only list retains its declared order.

```python
import os
from pathlib import Path

from fpga_verification.sim.runners import run_rtl_test


def run_plain_rtl():
    os.environ["SIM"] = "verilator"
    run_rtl_test(
        project_root=Path(__file__).resolve().parent,
        hdl_toplevel="stream_component",
        test_module="stream.test_pyuvm",
        sources=("../../src/common", "../../src/stream_component.sv"),
        python_paths=("..",),
        parameters={"DATA_WIDTH": 32},
    )
```

A typical source layout is intentionally boring:

```text
project/
  src/
    stream_component.sv
    common/
  simulation/
    stream/
      run_test.py
      test_pyuvm.py
      env.py
```

For example, a project can combine shared recursive trees with one package
file without manually maintaining their compilation order:

```python
run_rtl_test(
    project_root=PROJECT_ROOT,
    sources=(
        "../../rtl/common",
        "../../rtl/packet_processing",
        "../../rtl/packet_types_pkg.sv",
    ),
    python_paths=("..",),
    hdl_toplevel="packet_processing",
    test_module="simulation.test",
)
```

### Quartus libraries without component generation

Plain RTL may instantiate Altera primitives directly. Give `run_rtl_test()`
simulator-independent library names and the runner compiles their models before
the project RTL:

```python
from fpga_verification.sim.runners import run_rtl_test


run_rtl_test(
    project_root=PROJECT_ROOT,
    sources=("../src",),
    python_paths=("..",),
    hdl_toplevel="stream_fifo",
    test_module="simulation.test",
    parameter_presets=PARAMETER_PRESETS,
    intel_libraries=("altera_mf",),
)
```

The supported logical names are `lpm`, `altera_mf`, `altera_lnsim`, and
`altera_primitives`. For example, `lpm` resolves to `220model.v`, while
`altera_mf` resolves to `altera_mf.v`. The public configuration therefore does
not contain Questa- or Verilator-specific library names.

The model directory is resolved in this order:

1. the `quartus_sim_lib` argument;
2. `QUARTUS_SIM_LIB`;
3. `QUARTUS_ROOTDIR/eda/sim_lib`;
4. the Quartus installation containing `quartus_sh` or `ip-generate` on `PATH`.

Keep machine-specific installation paths in the environment. For an explicit
host-side selection, pass a local value such as
`quartus_sim_lib="/opt/intelFPGA/quartus/eda/sim_lib"` rather than committing a
developer's path to a reusable runner. Simulator compatibility fixes are
applied to copied models; installed Quartus files are never modified.
For Verilator, this includes preserving invalid pipeline entries in Intel's
`scfifo` model: its original `X` markers otherwise become address zero and
can leave a show-ahead FIFO stuck at `empty=1` after the first write.

## Generated component

`run_component_test()` detects the selected Quartus edition and version, then
generates the component using that edition's tools:

| Edition | Generation flow |
| --- | --- |
| Standard / Lite | `ip-make-ipx` → `ip-generate` → simulation HDL |
| Pro | `ip-make-ipx` → `ip-deploy` → `.ip` variation → `qsys-generate` → simulation HDL |

Select the installation through `QUARTUS_ROOTDIR` or `PATH`; see the
[`.bashrc` example](../getting-started/install.md#linux-standard-and-pro-in-bashrc).
The Python runner call stays the same. In Pro, `component_file` must be a Tcl
component description. The runner obtains its declared component name from
the Quartus catalogue (including linked `.iipx` indexes in Pro), applies
`component_parameters`, and uses `hdl_toplevel`
as the variation name. It does not add another system wrapper.

For a plain RTL component, choose a variation name different from its RTL
module name, for example `hdl_toplevel="stream_fifo_component"` for the
`stream_fifo` module. Pro rejects an IP variation name that conflicts with
the underlying HDL module.

Both flows read the generated `.spd` manifest, join generated composition HDL
with source HDL, add models from the selected Quartus installation, then call
the internal RTL backend. The normal generated directory is temporary.
For Questa, the manifest reader selects common HDL and entries marked
`modelsim` or `questa`, including entries in nested manifests. This keeps
simulation-only Mentor models and excludes the variants for other simulators.
The runner reads the manifest directly; it does not execute `msim_setup.tcl`.

Its `sources` argument has the same public name as the RTL runner argument, but
component generation uses it as a set of source-tree directories for IP
catalogue generation and matching generated HDL back to the original files.
For Verilator, the component runner adds `-Wno-PARAMNODEFAULT` automatically;
explicit `build_args` are reserved for design-specific options.

```python
from pathlib import Path

from fpga_verification.sim.runners import run_component_test


def run_generated_component(generate_only=False):
    return run_component_test(
        project_root=Path(__file__).resolve().parent,
        component_file=Path("../../src/component_hw.tcl"),
        sources=[Path("../../src/hw")],
        project_directory="../../..",
        python_paths=("..",),
        hdl_toplevel="component",
        test_module="stream.test_pyuvm",
        component_parameters={"DATA_WIDTH": 32},
        generate_only=generate_only,
    )
```

For installed vendor components, obtain the selected Quartus directory from
the library instead of checking environment variables in each test:

```python
from fpga_verification.altera.quartus import resolve_quartus_root

quartus_root = resolve_quartus_root()
component_dir = quartus_root.parent / "ip/altera/vip/ip_library/full_ip/alt_vip_cl_vfb"
```

`resolve_quartus_root()` prefers `QUARTUS_ROOTDIR`, otherwise searches `PATH`.
It returns the `quartus` directory, validates the installation, and reports
missing setup centrally. An invalid explicit setting never falls back to
another installation. Importing the helper does not require Quartus; plain RTL
tests do not call it.

Use `generate_only=True` to retain and return the generated directory without
starting simulation. Use `retain_generated=True` after a normal run when a
failed generated tree needs investigation. Generated trees are build artifacts,
not source files: they depend on the selected tool version and simulator.

The generation flow is:

```text
sources
  -> ip-make-ipx --thorough-descent
  -> generated components catalogue
  -> Standard/Lite: ip-generate
     Pro: ip-deploy -> qsys-generate
  -> generated composition HDL + original source HDL
  -> internal RTL backend
```

Useful component options include `part`, `project_directory`,
`quartus_model_files`, `ip_search_paths` and `make_ipx`.

With `make_ipx=False`, dependency discovery relies on `ip_search_paths` and the
Quartus catalogue. Pro still creates a small index to identify the requested
Tcl component, so `ip-make-ipx` is required. Generation logs retain commands
from every stage. A Pro generation error does not trigger a retry with Standard.

The Pro flow uses Altera's documented
[`ip-deploy`](https://docs.altera.com/r/docs/683609/26.1/quartus-prime-pro-edition-user-guide-platform-designer/generate-an-ip-variation-file-with-ip-deploy)
and
[`qsys-generate`](https://docs.altera.com/r/docs/683609/26.3/quartus-prime-pro-edition-user-guide-platform-designer/qsys-generate-command-line-options)
interfaces. The component and its dependencies must support the selected
Quartus edition and target device; choosing Pro does not migrate vendor IP.

For a component created in the Pro Component Editor, include its RTL in a
`SIM_VERILOG` file set as well as `QUARTUS_SYNTH`. Start with
`generate_only=True` to inspect the generated HDL before adding simulation
tests. A successful generation of a simple RTL component does not validate
composition callbacks or vendor dependencies in other components.

### Installed VIP and VVP components

Quartus Pro includes two video IP families, relative to its installation root
(the parent of `QUARTUS_ROOTDIR`):

| Family | Component location |
| --- | --- |
| Video and Image Processing (VIP) | `ip/altera/vip` |
| Video and Vision Processing (VVP) | `ip/altera/mtm/cores/vvp` |

Pass the chosen component's `_hw.tcl` as `component_file`. Use `sources=()`
and `make_ipx=False` when there are no local HDL dependencies: the installed
Quartus catalogue provides the vendor dependencies, and Pro indexes the
requested component separately. Do not add the whole installation to `sources`.
Set `part` to a device supported by that IP; presence in the installation does
not mean support for every device family.

Use the Pro environment from [installation](../getting-started/install.md),
then run the testbench with Questa:

```bash
SIM=questa python run_test.py
```

For the VIP/VVP simulation workflow described here, the free
[Questa-Altera FPGA Starter Edition](https://www.altera.com/products/software-tools/quartus-prime/questa)
with its free license file is sufficient; a paid Questa license is not
required for the supported examples. This refers to simulation only, not to
Quartus Pro or IP licensing for production hardware. Encrypted Mentor
simulation models still require a compatible Questa installation. Selecting
Pro does not make these models usable with Verilator. `generate_only=True`
checks HDL generation and source collection; successful generation does not
establish that simulation passes.

The testbench must also match the IP's interfaces. For example, VVP components
with AXI streaming ports need matching BFMs; the Avalon-ST `VIPAgent` cannot
drive those ports directly.

## One configuration for HDL and cocotb

For a plain or generated DUT, use one resolved `ComponentConfig`. Fields marked
with `hdl_parameter()` are passed to RTL compilation or component generation;
the same resolved object is serialised into the cocotb environment. The
testbench restores it with `load_test_config()`.

```python
from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    data_width: int = hdl_parameter(32, name="DATA_WIDTH")
    queue_depth: int = hdl_parameter(8, name="QUEUE_DEPTH")
    case_note: str = "smoke"
```

```python
# Host side, in run_test.py
run_rtl_test(..., config=TestConfig())
run_component_test(..., config=TestConfig())

# Cocotb side, in test_pyuvm.py
cfg = load_test_config(TestConfig)
```

Do not also pass a conflicting `component_parameters` mapping. A missing,
stale or malformed runtime configuration is an error by design: creating a
new default config in cocotb would hide a mismatch with generated HDL. See
[Project style](../concepts/testbench-style.md) for the ownership rule.

Put reusable single-run configurations in a preset mapping:

```python
PARAMETER_PRESETS = {
    "default": TestConfig,
    "wide": lambda: TestConfig(data_width=64),
}
```

Pass the mapping to `parameter_presets=` instead of `config=`. A mapping must
contain `default`; its values may be ready configurations or zero-argument
factories. The runner evaluates only the selected factory.

An ordinary run uses `default`. Select another preset explicitly:

```bash
python run_test.py --param-preset wide
```

The runner names an explicitly selected preset and prints its resolved fields.
Fields passed to HDL are identified in a separate column:

```text
Selected parameter preset: wide
╭────────────────┬─────────┬─────────────────╮
│ Config field   │ Value   │ HDL parameter   │
├────────────────┼─────────┼─────────────────┤
│ data_width     │ 64      │ DATA_WIDTH      │
│ queue_depth    │ 8       │ QUEUE_DEPTH     │
│ case_note      │ "smoke" │ —               │
╰────────────────┴─────────┴─────────────────╯
```

Parameter presets are only for ordinary single-configuration runs.
`--param-preset` together with `--matrix` is an error. Use repeatable
`--matrix --test PATTERN` options to select particular cocotb or pyuvm tests
without changing the matrix baseline.

When the same tests must cover several elaborated parameter sets, use the
[parameter matrix guide](../concepts/config-and-matrix.md). Matrix domains are
optional metadata, relevance is declared beside each cocotb/pyuvm test, and
illegal `TestConfig` combinations are removed before a simulator starts.

## A human-readable `run_test.py`

The following template assumes a `simulation/stream/` Python package, a
local `config.py`, and a component description in `src/`. Adjust those names
to your own project.

A command-line runner should be readable without opening the environment. It
may contain documented simulator workarounds; it must not calculate expected
results or construct agents.

```python
from pathlib import Path

from fpga_verification.sim.runners import run_component_test

from .config import PARAMETER_PRESETS


if __name__ == "__main__":
    run_component_test(
        project_root=Path(__file__).resolve().parent,
        component_file="../../src/component_hw.tcl",
        sources=("../../src",),
        project_directory=".",
        python_paths=("..",),
        hdl_toplevel="component",
        test_module="stream.test_pyuvm",
        parameter_presets=PARAMETER_PRESETS,
        enable_questa_acc=True,
    )
```

Run it with:

```bash
SIM=verilator python -m simulation.stream.run_test
SIM=questa python -m simulation.stream.run_test -g
SIM=verilator python -m simulation.stream.run_test --test 'Video*'
```

## Debugging

`-g` enables debug mode in both script wrappers.

| Simulator | Debug result |
| --- | --- |
| Verilator | Enables tracing and creates `dump.vcd`; there is no GUI. |
| Questa | Starts the GUI, enables signal access, writes waves and runs `wave.do` when present. |

For Questa without the GUI, set `QUESTA_ACC=1` to retain signal visibility.
Compile and IP-generation output is written under the test's `logs/` directory.
