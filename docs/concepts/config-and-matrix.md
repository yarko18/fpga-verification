<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Parameter matrix simulations

A parameter matrix runs the same cocotb or pyuvm tests against several HDL
elaborations. It is useful when a component supports widths, channel counts,
algorithms or operating directions that are fixed at build time.

An HDL parameter is not a runtime input. Every unique configuration requires a
separate component generation and simulator build. The matrix runner therefore
plans configurations before starting a simulator, removes illegal candidates,
and groups tests that can share one build.

The ordinary single-configuration workflow remains the starting point. Add a
matrix after the DUT model and tests work for one configuration; matrix metadata
is optional and does not change a normal run.

Both `run_rtl_test()` and `run_component_test()` expose the same matrix
command-line mode.

## Tests, configurations, and runs

A test describes **what to check**. A configuration describes **which version
of the component to build**. A test run combines the two.

| Term | Meaning | Example |
| --- | --- | --- |
| Test scenario | One registered cocotb test or pyuvm test class. | Check data transfer under backpressure. |
| Build configuration | One complete resolved `TestConfig`, including HDL parameters and test settings. | Width 16, control interface enabled. |
| Test run | One scenario assigned to one configuration. | Check backpressure on that width-16 build. |
| Configuration job | Generate/build one configuration and process all tests assigned to it. | Build once, then run three scenarios. |
| Skip condition | Decide whether an assigned test should execute. | Skip register checks when the control interface is disabled. |

One scenario can run on several configurations. Several scenarios can share
one configuration job. The runner groups by the complete configuration, so
different test settings can also produce separate jobs even when the HDL
parameters match.

Three different decisions determine what runs:

| Decision | Where it is defined | What it does |
| --- | --- | --- |
| Is this configuration valid? | `TestConfig.__post_init__()` | Reject illegal parameter combinations before building. |
| Which valid configurations should this scenario cover? | `@parameter_matrix(vary=..., strategy=...)` | Expand the listed parameter domains, then select configurations. Other fields keep their baseline values. |
| Should this test execute on the selected configuration? | `@cocotb.test(skip=...)` or `@pyuvm.test(skip=...)` | Record `SKIP` instead of executing the test. Conditions can use the configuration loaded in the simulator. |

`exhaustive()` selects every legal combination. `balance()` selects a compact
set covering every reachable individual parameter value; it does not guarantee
coverage of every combination. Neither strategy removes a test because of its `skip`
condition. An illegal configuration is removed from the plan; a skipped test
remains in the results.

The sequence is:

```text
Discover scenarios
  -> expand each scenario's parameter domains
  -> remove illegal configurations
  -> select configurations using its strategy
  -> group tests with the same configuration and build once per group
  -> evaluate skip conditions in the simulator and run applicable tests
  -> collect results by scenario and across all test runs
```

<!-- DIAGRAM: matrix-test-runs — show two scenarios sharing one configuration
build and one scenario running on multiple builds. Place legality and strategy
before grouping/building; place skip evaluation inside each simulation. -->

### A small example

Suppose `width` has values 8 and 16, and `control_en` has values False and True.
That gives **2 × 2 = 4 configurations**. Three scenarios each request
`exhaustive()` over both parameters; all four combinations are legal.

| Scenario | Planned runs | PASS | SKIP | Reason |
| --- | ---: | ---: | ---: | --- |
| Data transfer | 4 | 4 | 0 | Applies to every configuration. |
| Register access | 4 | 2 | 2 | Skipped on the two configurations without control. |
| Disabled scenario | 4 | 0 | 4 | Declared with `skip=True`. |
| **Total** | **12** | **6** | **6** | |

There are **3 scenarios, 4 builds, and 12 planned test runs**. Only 6 test runs
execute. Every build executes at least the data-transfer scenario, so none
has all its tests skipped. Assuming the executed tests pass, the footer is:

```text
Test runs: 12 total | PASS=6 FAIL=0 ERROR=0 SKIP=6
Build configurations: 4 total | 4 completed with tests | 0 all tests skipped | 0 with errors
```

If only the register-access scenario were selected, two of the four builds
would have all their tests skipped. They may still take time to generate and
compile: runtime skip conditions are evaluated after the build.

## Keep three kinds of configuration distinct

| Kind | When it changes | Example | Where to keep it |
| --- | --- | --- | --- |
| HDL parameter | Before compilation/elaboration. | Data width or queue depth. | `hdl_parameter()` field. |
| Test configuration | Before a run. | A stimulus choice not sent to HDL. | Ordinary config field, or `matrix_parameter()` when it has a matrix domain. |
| Runtime state | During simulation. | A mode register. | DUT register and behavior model. |

A **preset** names one resolved configuration. A **matrix** chooses several
configurations and schedules tests for each. A matrix does not write runtime
registers for you.

The [repository walkthrough](../tutorial/index.md) follows the existing adder
example: one `data_width` field, named presets, and matrix widths 2 through 15.
The declarations later in this chapter illustrate a generic converter with several interacting dimensions;
copy the pattern, not its particular domain, into your own configuration.

<!-- DIAGRAM: matrix-workflow — parameter domains and legality produce selected
configurations; group tests per configuration, build once, then aggregate reports. -->

## Single and matrix runs

Keep the existing command for one resolved configuration:

```bash
python run_test.py
```

Request the declarations attached to the test module with:

```bash
python run_test.py --matrix
```

Matrix configurations run sequentially by default. Run several independent
HDL configurations at once with either spelling:

```bash
python run_test.py --matrix --jobs 4
python run_test.py --matrix -j 4
```

Use `max` to select the full number of CPUs available to the process:

```bash
python run_test.py --matrix --jobs max
python run_test.py --matrix -j max
```

A worker owns one complete `MatrixJob`: one unique HDL configuration, its
component generation and simulator build, and all cocotb or pyuvm tests grouped
under that configuration. Individual tests sharing a build are never split
between workers. A failed job does not stop the remaining jobs.

Before committing to a large number of HDL builds, inspect the plan:

```bash
python run_test.py --matrix --plan
```

The planner reports candidate runs, legal runs, runs selected by each test's
strategy, unique configurations after grouping, and the number of discovered
test cases. Planning imports Python test modules and constructs configuration
objects; it does not invoke component generation or a simulator.

The plan for the small example above reads:

```text
Matrix plan
  test scenarios:       3 discovered
  candidate test runs:  12
  legal test runs:      12
  planned test runs:    12
  build configurations: 4
  Counts include tests that may be skipped in simulation.
```

Candidate, legal, and planned counts are **test/configuration pairs**, summed
across scenarios. They are not counts of unique builds. Candidate runs are
counted before legality checks; legal runs before strategy selection; planned
runs after selection. Skip conditions are evaluated later in the simulator.
With `balance()`, the planned count can be smaller than the legal count.

Use a glob to select one or more simulator tests before planning:

```bash
python run_test.py --matrix --test 'Video*'
```

`--test` selects cocotb or pyuvm tests; repeat it to include several patterns.
The same option works without `--matrix` for one default or preset
configuration. Parameter presets serve the single-configuration workflow and
cannot be combined with `--matrix`:

```bash
python run_test.py --param-preset wide                 # allowed
python run_test.py --test 'Video*'                     # allowed
python run_test.py --matrix --test 'Video*'            # allowed
python run_test.py --matrix --param-preset wide        # rejected
```

Define matrix domains and attach `@parameter_matrix(...)` to tests instead of
using a preset as an implicit matrix baseline.

Matrix runs respect `skip=True` on both `@cocotb.test()` and `@pyuvm.test()`,
including conditions evaluated from the selected configuration inside the
simulator. `--matrix --test PATTERN` narrows the selection; it does not force
skipped tests to run. These cases remain visible as `SKIP` in the results.
The job may still build the DUT before discovering that all its tests are
skipped; such a job does not require a functional-coverage report.

To run a skipped case deliberately, use an ordinary run with `--test NAME`
and the appropriate parameter preset. Ordinary explicit selection retains
cocotb's forced-test behavior.

## Describe independent parameters

`ComponentConfig` remains the single resolved contract shared by HDL generation
and the testbench. A field marked with `hdl_parameter()` is passed to HDL and is
also present in the JSON configuration loaded by cocotb.

Add `values` only when matrix work begins:

```python
from dataclasses import dataclass

from fpga_verification.sim import ComponentConfig, hdl_parameter


@dataclass(frozen=True)
class TestConfig(ComponentConfig):
    operation: str = hdl_parameter(
        "UNPACK",
        name="OPERATION",
        values=("PACK", "UNPACK", "PAD", "UNPAD"),
    )
    native_bits_per_symbol: int = hdl_parameter(
        16,
        name="NATIVE_BITS_PER_SYMBOL",
        values=range(4, 33),
    )
    native_color_planes: int = hdl_parameter(
        1,
        name="NATIVE_COLOR_PLANES",
        values=range(1, 5),
    )
    uniform_bits_per_symbol: int = hdl_parameter(
        16,
        name="UNIFORM_BITS_PER_SYMBOL",
        values=range(4, 33),
    )
```

`values` is deliberately optional. A developer can write and debug ordinary
tests without defining a parameter domain. The planner requires a domain only
when a test lists that field in `vary`.

Use `matrix_parameter()` for an independent configuration choice needed by the
test and build setup but not passed directly to HDL:

```python
from fpga_verification.sim import matrix_parameter


# Inside a ComponentConfig dataclass:
operation: str = matrix_parameter(
    "PACK",
    values=("PACK", "UNPACK", "PAD", "UNPAD"),
)
```

Like any runtime config field, it is included in the JSON loaded by the test.
Unlike `hdl_parameter()`, it is absent from `to_parameters()`.

## Do not put derived HDL parameters in `TestConfig`

Configuration fields describe independent public choices. Do not add `MODE`,
`DIRECTION`, `FACTOR`, bus widths or similar values when they can be calculated
from other fields. Duplicating a derived value creates contradictory states and
turns invalid combinations into matrix dimensions.

If the top-level component calculates those values internally, no runner code
is needed. If a lower-level component exposes them as HDL parameters, calculate
them at the runner boundary:

```python
def derived_component_parameters(cfg):
    native_width = cfg.native_bits_per_symbol * cfg.native_color_planes
    return {
        "MODE": "PACK" if cfg.operation in {"PACK", "UNPACK"} else "PAD",
        "DIRECTION": (
            "NativeUniform"
            if cfg.operation in {"PACK", "PAD"}
            else "UniformNative"
        ),
        "FACTOR": (
            cfg.uniform_bits_per_symbol // native_width
            if cfg.operation in {"PACK", "UNPACK"}
            else 1
        ),
    }


run_component_test(
    ...,
    config=TestConfig(),
    derived_parameters=derived_component_parameters,
)
```

The callback receives the final matrix configuration, not the baseline object
created by `run_test.py`. Derived names may not override independent HDL
parameters.

## Define legality in `__post_init__`

One parameter domain usually contains values that are individually valid but
illegal together. Keep those rules with the configuration:

```python
def __post_init__(self):
    native_width = self.native_bits_per_symbol * self.native_color_planes

    if native_width > self.uniform_bits_per_symbol:
        raise ValueError("native pixel must fit inside one uniform beat")

    if self.operation in {"PACK", "UNPACK"}:
        if self.uniform_bits_per_symbol % native_width:
            raise ValueError("PACK/UNPACK require an integer factor")
        if self.uniform_bits_per_symbol // native_width not in {1, 2, 4}:
            raise ValueError("factor must be 1, 2, or 4")
```

The planner constructs every candidate needed by a strategy. A `ValueError`
raised by `__post_init__` marks that candidate as illegal and removes it before
execution. It is not a skipped or failed simulation. Other exceptions indicate
a programming error and stop planning.

This is the same validation used when loading the resolved JSON in cocotb, so
host generation and testbench behavior cannot silently disagree.

## Declare relevance next to each test

The test author knows which HDL parameters affect a behavior. Record that fact
beside the test rather than creating a global list of named cases.

For pyuvm:

```python
import pyuvm
from fpga_verification.sim import balance, parameter_matrix


@parameter_matrix(
    vary=(
        "operation",
        "native_bits_per_symbol",
        "native_color_planes",
        "uniform_bits_per_symbol",
    ),
    strategy=balance(),
)
@pyuvm.test()
class VideoPacketTest(pyuvm.uvm_test):
    ...
```

For a direct cocotb test the order is the same:

```python
@parameter_matrix(
    vary=("input_width", "output_width"),
    strategy=balance(),
)
@cocotb.test()
async def test_conversion(dut):
    ...
```

Fields omitted from `vary` keep their baseline values. A test without
`@parameter_matrix` runs once at the baseline during a matrix invocation. The
decorator is inert during `python run_test.py`.

## Choose an explicit strategy

The strategy is required whenever `vary` is non-empty. This prevents a new
range from accidentally turning a small test into thousands of builds.

`exhaustive()` selects every legal combination. It is the only strategy that
means “all combinations.”

`balance()` selects a compact legal set in which every reachable individual
value appears at least once. The baseline is included when it is legal. When
several candidates add the same number of uncovered values, the planner
prefers values that have occurred less often. This keeps small categorical
domains from collapsing onto their first value while preserving a compact
cover. It does not promise pairwise or higher-order interaction coverage.

`random_subset(count=N, seed=S)` selects at most `N` legal configurations.
The explicit seed in the test declaration makes the sample reproducible.
`logs/matrix-results.json` records the configurations that actually ran, not
the planning strategy or seed. Random selection provides no value or
interaction coverage guarantee, so use it as a bounded supplement rather than
as a replacement for `balance()`.

Always run `--plan` after changing domains, legality rules or strategy. There is
no silent maximum and no automatic downgrade from exhaustive to another rule.

### The same test with `balance()` and `exhaustive()`

Consider one data-transfer test with two matrix parameters:

| Parameter | Values, in declaration order | Baseline |
| --- | --- | --- |
| `width` | 8, 16, 32 | 8 |
| `control_en` | False, True | False |

The test declares `vary=("width", "control_en")`. All six combinations are
legal, and the test has no skip condition. Only the strategy changes:

```python
@parameter_matrix(vary=("width", "control_en"), strategy=balance())
```

or:

```python
@parameter_matrix(vary=("width", "control_en"), strategy=exhaustive())
```

For this baseline and domain order, the planner selects:

| Width | Control enabled | `balance()` | `exhaustive()` |
| ---: | --- | --- | --- |
| 8 | False | Selected | Selected |
| 8 | True | Not selected | Selected |
| 16 | False | Not selected | Selected |
| 16 | True | Selected | Selected |
| 32 | False | Selected | Selected |
| 32 | True | Not selected | Selected |
| **Planned test runs / builds** | | **3 / 3** | **6 / 6** |

`balance()` starts with the baseline `(8, False)`. It then chooses `(16, True)`
to cover two new values, followed by `(32, False)` to cover the remaining width.
Both control values and all three widths have now appeared, so selection stops.
The final control value is chosen by the tie-break rules described above.
Changing the baseline, domain order, or legality rules can change the selection.

`exhaustive()` checks both control settings at every width. For example, a bug
that occurs only at width 32 with control enabled is covered by this exhaustive
plan, but that combination is absent from the balanced plan. Detecting the bug
still depends on the test's stimulus and checks.

Both plans have **6 candidate and 6 legal test runs**. The planned count is
**3 for `balance()`** and **6 for `exhaustive()`**. Combinations not selected by
the strategy produce no test result; they are not reported as `SKIP`.

## Builds are grouped, not duplicated

The planner first expands each test independently. It then hashes the complete
resolved `TestConfig` and combines tests requesting the same configuration:

```text
configuration 7bc421a9
  ControlPacketTest
  UserPacketTest
  VideoPacketTest
```

That configuration is generated and compiled once. Only the listed tests are
registered for that simulation, preserving their skip conditions. The plan
therefore reports both `build configurations` and `planned test runs`.

## Progress, results and logs

Each progress line reports one completed configuration job:

```text
[completed configs 1/4 | test runs 3/12] 7bc421a9 | job=PASS | tests: PASS=1 FAIL=0 ERROR=0 SKIP=2 | 8.41s
```

Here one of four jobs has completed, accounting for three of twelve planned
runs: one passed and two were skipped. The bracketed counters are cumulative;
the result counts after `tests:` belong only to this job. Skipped and errored
runs advance the counters too. The short ID identifies the configuration in
`logs/matrix-results.json`.

`job=PASS` means at least one test passed, none failed or errored, and the job
completed successfully. `job=SKIP` means all assigned tests were skipped.
`job=FAIL` indicates test failures; `job=ERROR` indicates a job error such as a
build failure or missing simulator results. A job can also error after tests
passed, for example while saving coverage artifacts.

At the end, one table aggregates pass, fail, error and skip counts by test. Full
parameter values and the saved log path are printed only for failed
configurations.

| Result column | Meaning for one test run |
| --- | --- |
| `PASS` | The simulator reported the test as passed. |
| `FAIL` | The simulator reported the test as failed. |
| `ERROR` | The runner could not obtain a valid result for this run, for example because the build failed. |
| `SKIP` | The test was assigned to this configuration but skipped. |
| `RUNS` | Sum of all four result columns, including skips and errors. |

The footer's **Test runs** line is the overall test result. The separate
**Build configurations** line describes jobs:

| Configuration count | Meaning |
| --- | --- |
| `completed with tests` | Jobs with status `PASS` or `FAIL`: tests executed and results were collected. This does not mean every test passed; read the test results above. |
| `all tests skipped` | Jobs with status `SKIP`: no assigned test executed. |
| `with errors` | Jobs with status `ERROR`, including errors before or after test execution. Inspect the failure details and logs. |

These three counts add up to the number of build configurations. The table's
simulation and real times are summed per scenario across its runs. `Wall time`
is elapsed time for the whole matrix, including generation, compilation, and
simulation across parallel workers; it is not the sum of those table times.

Each job writes into a disposable `.matrix_work/<config-id>` directory.
Successful logs and builds are removed. A failed job is moved to
`logs/matrix_failures/<config-id>` with its simulator build and
`simulation.log`. The small `logs/matrix-results.json` manifest is always
retained. It contains one compact entry per configuration: ID, status, saved
log path, total simulation time, total test real time and the resolved
configuration values. Matrix logs are plain text without terminal color
control sequences.

The host process schedules matrix jobs through a thread pool. Threads only
manage independent external processes, so Python's GIL does not serialize HDL
generation or simulation. Progress rows appear in actual job completion order,
which may differ from plan order. Only the parent process writes the final
manifest after all workers finish.

Each simulation starts in a separate process group. On `Ctrl+C`, the parent
cancels jobs that have not started and terminates the complete process trees of
active Verilator, Questa or Quartus jobs. Interrupted configurations are
reported as errors rather than leaving active simulator processes behind.

`ParameterCoverage` can report exercised parameter values and legal crosses;
see [functional coverage](coverage.md#parameter-coverage). Selection driven by
missing coverage is a separate future capability. A matrix strategy describes
what was scheduled, not proof that every behavior or interaction was covered.
