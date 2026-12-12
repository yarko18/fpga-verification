<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Functional coverage

Functional coverage records which meaningful scenarios a simulation observed.
It complements assertions and scoreboards: a scoreboard says whether an
observed result is correct, while coverage says whether the intended input,
state and interaction classes occurred at all.

## Read a coverage model

| Term | Meaning | Example |
| --- | --- | --- |
| Coverpoint | One observed property. | Operand sign. |
| Bin | A category counted by that coverpoint. | Positive or negative. |
| Cross | Combinations of several coverpoints. | All four pairs of operand signs. |
| Sampling event | When an observation is counted. | An accepted and checked addition. |
| Closure requirement | A declared threshold for the completed suite. | Every required sign pair was observed. |

A 100% report means the declared weighted goals reached their hit thresholds
and coverage checks passed. It does not prove that the
bins describe every important requirement, or that the results were correct.
Keep assertions alongside coverage.

Define the sampling event for each bin. An accepted-input bin can be sampled
by an input monitor; a successful-processing bin needs a checked result.
Queuing stimulus alone proves neither. Keep functional, parameter and HDL
code coverage distinct when reporting them. Explain unreachable bins from
the contract instead of deleting unhit bins to improve the percentage.

<!-- DIAGRAM: coverage-fanout — one accepted transaction feeds correctness,
coverage, and timing consumers; each answers a different question. -->

## Enable collection

The optional
[`cocotb-coverage`](https://github.com/mciepluc/cocotb-coverage) integration is
available on Python 3.11 and newer:

```bash
python -m pip install "fpga-verification[functional-coverage]"
```

Version 2.0 is used because it supports cocotb 2.x. It can define coverpoints
and crosses, report hit bins, export XML or YAML, and merge exported runs.

Enable coverage declared by a testbench through its normal runner:

```bash
python run_test.py --coverage
```

Coverage can be collected across a parameter matrix as well:

```bash
python run_test.py --matrix --coverage --test CombinedPacketTest -j max
```

Each matrix worker writes an isolated XML database. The parent runner preserves
those databases under `logs/coverage/matrix/`, merges them into
`logs/functional_coverage.xml`, and enforces declared requirements after an
unfiltered full run. A run using `--test` still writes and merges its report but
does not enforce suite-level closure thresholds; this lets an individual test
report its contribution without failing because other tests' bins are absent.
`--matrix` may be combined with `--coverage`; it cannot be combined with
`--param-preset`, because a matrix already owns the resolved configuration of
every child process.

Without the flag, the optional library is not imported and the same cocotb
tests run only their correctness checks.

## Open the report

After `--coverage`, open `logs/functional_coverage.html` in a browser. The
runner prints its path. It works offline without a server or extra plotting
packages. The page includes the coverage tree, a search field, an uncovered-only
filter, bin hits and thresholds, and configuration comparisons for matrix runs.

To rebuild HTML from an existing XML without rerunning simulation:

```bash
fpga-coverage-report logs/functional_coverage.xml
```

The equivalent source-install command is
`python -m fpga_verification.sim.coverage_report logs/functional_coverage.xml`.
Use `-o report.html` to choose another output. New merged reports remember their
matrix manifest in the adjacent JSON metadata. For an older report, supply it:

```bash
fpga-coverage-report logs/functional_coverage.xml \
    --matrix-results logs/matrix-results.json
```

Only configurations listed in that manifest are considered; unrelated XML files
in the directory are ignored. New manifests record artifact checksums to detect
files replaced by later runs. Keep the XML, its JSON metadata and matrix
artifacts together when regenerating a comparison. The finished HTML is a single
portable file.

| Report value | How to read it |
| --- | --- |
| Hits | Observations at the declared sampling event, not necessarily distinct tests. |
| Hit threshold | How many observations a bin needs before it is covered. |
| Weighted coverage | Earned coverage points divided by possible coverage points; weights can differ between coverpoints. |
| Covered bins | Actual bin count, shown separately from weighted points and coverage checks. |
| All tests skipped | No coverage measurement for this configuration, not 0%. |
| Missing XML | An expected artifact is unavailable, not a measured coverage result. |
| Zero coverage | An existing report has goals but none earned coverage points. |

One configuration normally exercises one value of each build parameter and a
subset of scenarios. Its percentage can therefore be lower than the merged
percentage without indicating a test failure. A minimum of `0%` reports progress
without requiring closure. A skipped or failed matrix with no merge still gets
an HTML status page, without presenting old data as current coverage.

## What is measured at each level

| Level | Collector and sampling event | What it establishes |
| --- | --- | --- |
| Build parameters | `ParameterCoverage.write(cfg)` during test setup | Individual values were exercised; explicitly declared combination bins cover combinations. |
| Bus cycles | `AvalonSTCycleCoverage.monitor()` at clock edges outside reset | Raw pin states and enabled timing measurements occurred. |
| Packets | `VIPPacketCoverage.write(packet)` from input/output monitor analysis ports | Packet categories and types were observed on each side. |
| Functional scenarios | IP-specific coverpoints after a successful comparison or scoreboard drain | The named checks completed successfully. |
| Regression suite | Runner merges compatible per-configuration databases | Union of the collected goals across executed configurations. |

Packet coverage does not itself compare payloads. Parameter-value coverage does
not automatically cover every parameter combination. Functional coverage also
does not measure executed HDL lines, branches or signal toggles; `--coverage`
does not enable simulator code coverage.

Reusable collectors describe their hit units. Describe custom coverpoints too:

```python
CoverPoint(
    root.item(
        "checked_scenario",
        unit="completed scenario checks",
        description="Sampled after the scoreboard drains successfully.",
    ),
    bins=["directed", "reset", "backpressure"],
)
```

Descriptions are retained in XML and the adjacent metadata. Older or custom
coverpoints without a declaration show `samples (unit not declared)` rather
than an inferred unit. One test can sample a scenario several times.

## Where coverage belongs

Do not put DUT-specific bins in a generic BFM or protocol agent. A BFM owns bus
timing and a monitor owns accepted transactions; neither knows which values or
crosses are important for a particular IP.

For a structured pyuvm testbench, keep the component-specific wrapper beside the
testbench, normally in `simulation/<name>/coverage.py`. Instantiate it in the
environment and connect it to the same monitor analysis ports used by
scoreboards and metrics:

```text
monitor ── accepted transaction ──┬──> scoreboard
                                  ├──> coverage collector
                                  └──> performance metrics
```

This keeps sampling aligned with actual protocol acceptance. Reusable
protocol-only coverage may be packaged as an optional subscriber, but the
environment still chooses whether to connect it. Scenario coverage that
combines configuration, control state, input and output usually belongs to the
component-specific collector.

The reusable structure has four distinct responsibilities:

1. `fpga_verification.sim.analysis.Subscriber` describes the plain-Python
   `write(item)` contract used by coverage collectors; it does not depend on
   pyuvm.
2. `CoverageGroup`, `CoverageScope`, and `FunctionalCoverageSession` provide
   sampling namespaces and one simulation-wide lifecycle on top of
   `cocotb-coverage`.
3. Protocol packages can provide reusable collectors such as
   `protocols.avalon_st.AvalonSTCycleCoverage` and
   `altera.video.VIPPacketCoverage`.
4. An IP coverage wrapper exposes domain methods such as `sample_input()` and
   `sample_output()`. Classic cocotb tests call them directly; a pyuvm
   environment connects native analysis ports to those same methods through
   `fpga_verification.sim.analysis.pyuvm.AnalysisImp`.

The same coverage model can therefore be driven by either test style, while
only the UVM environment needs a pyuvm adapter. The coverpoint implementation
is from `cocotb-coverage`; the lifecycle is supplied by `fpga-verification`.

## Parameter coverage

`ParameterCoverage` reuses the domains already declared for matrix planning:

```python
from fpga_verification.sim import CoverageScope, ParameterCoverage


# cfg must declare matrix domains for operation, width, and lanes.
scope = CoverageScope("top.component.parameters")
parameters = ParameterCoverage(
    scope,
    cfg,
    names=("operation", "width", "lanes"),
    crosses={"configuration": ("operation", "width", "lanes")},
    ignore_illegal=True,
)
parameters.write(cfg)
```

With `ignore_illegal=True`, the cross calls the same `ComponentConfig`
constructor used by the matrix planner and excludes combinations rejected by
`__post_init__`. A random matrix therefore reports `selected/legal`, rather
than dividing by an impossible Cartesian product. A model can nominate the
configuration cross through `report_bins`; after merge the runner prints a
compact table containing only bins with non-zero hits. The XML remains the
authoritative complete database and includes both hit and missing bins.

For a direct cocotb test, a decorated ordinary Python sampling function is
enough:

```python
from cocotb_coverage.coverage import CoverCross, CoverPoint


@CoverPoint("top.adder.a_negative", xf=lambda a, b: a < 0,
            bins=[False, True])
@CoverPoint("top.adder.b_negative", xf=lambda a, b: b < 0,
            bins=[False, True])
@CoverCross("top.adder.sign_cross",
            items=["top.adder.a_negative", "top.adder.b_negative"])
def sample_adder(a, b):
    pass
```

Call the function only at the chosen sampling event, after the transaction was
accepted or the registered result became observable.

## Avalon-ST cycle and packet coverage

`AvalonSTCycleCoverage` is a sidecar observer. It samples the raw `ready` and
`valid` pins on rising clock edges and does not change the source, sink, or
monitor BFM. Its timing measurements have different meanings:

| Coverpoint | When it is available | Meaning of one hit |
| --- | --- | --- |
| `cycle_state` | All supported profiles | One cycle's raw `ready`/`valid` combination. |
| `backpressure_cycles` | RL=0 with `include_backpressure=True` (default) | One accepted beat, classified by its preceding wait with `valid=1`. Bins: 0, 1, 2–3, 4–7, 8+ cycles. |
| `ready_low_cycles` | With `include_ready_low=True` | One completed interval with raw `ready=0`, regardless of `valid`. Bins: 1, 2–3, 4–7, 8+ cycles. |

For `ready_latency=1`, a source must deassert `valid` when the previous cycle's
`ready` does not permit a transfer. Waiting inside that source is not observable
as a held valid beat, so `backpressure_cycles` is omitted for RL=1. Use
`ready_low_cycles` to measure receiver pauses instead. `valid_only` is a raw
pin state and can be a valid RL=1 transfer authorized by the preceding ready.

Ready-low intervals do not prove that data was pending at the source. Measuring
that waiting time requires an additional source-side observation. Reset and
monitor shutdown discard unfinished intervals; a completed interval is sampled
once when ready returns high. Custom `ready_low_bins` must cover positive lengths
contiguously from 1, with an open-ended last bin. A protocol checker must still
detect violations; coverage is not an assertion.

```python
import cocotb
from cocotbext.avalon import AvalonSTBus
from fpga_verification.protocols.avalon_st import AvalonSTCycleCoverage
from fpga_verification.sim.coverage import (
    CoverageScope,
    get_functional_coverage_session,
)

input_bus = AvalonSTBus.from_prefix(dut, "din")
session = get_functional_coverage_session("top")
cycle_coverage = (
    None
    if session is None
    else session.model(
        "input_stream",
        lambda: AvalonSTCycleCoverage(
            CoverageScope("top.input_stream"),
            ready_latency=0,
            include_ready_low=True,
        ),
    )
)
cycle_monitor = (
    None
    if cycle_coverage is None
    else cocotb.start_soon(
        cycle_coverage.monitor(input_bus, dut.clk, reset=dut.reset)
    )
)
# Cancel cycle_monitor in this test's finally block when it is not None.
```

Obtain the model through `FunctionalCoverageSession.model()` as shown so all
tests in the simulator process contribute to one set of bins. Each test starts
and cancels its own bus observer; the runner checks the suite's requirements
only for an unfiltered run.

Cancel `cycle_monitor` during test teardown. Reset cycles are excluded and
clear a pending wait. If an interface omits `ready` or `valid`, the observer
treats the missing signal as asserted and excludes unreachable cycle states;
both timing coverpoints are omitted when `ready` is absent. For a present signal
that is tied off by a particular IP, pass only the applicable
`expected_states`, `backpressure_bins` and `include_ready_low`.

For example, to close only the states reachable when `ready` is tied high, use
`expected_states=("ready_only", "ready_valid")` and
`backpressure_bins={"none": (0, None)}`.
Set `include_backpressure=False` to omit the RL=0 beat-wait measurement.
Leave `include_ready_low=False` (default) when receiver pause durations are not
part of the coverage goals. For RL=1 streams with stalls, enable it explicitly.
Old XML cannot be converted into these new duration bins: the cycle history is
not present in aggregate hit counters, so recollect coverage for new measurements.

`VIPPacketCoverage` records both broad categories (`video`, `control`, `user`,
`ancillary`) and exact packet types. The exact user bins are `user1` through
`user8`, matching the packet types represented by `VIPPacketType`. Pass
`expected_types` when a specific interface profile supports only a subset; when
omitted, exact types are derived from `expected_kinds`.

Cycle coverage and packet coverage answer different questions. The former
samples every clock; the latter should be connected to accepted, decoded packet
observations. Keep field ranges, control/video relationships, and component-specific
requirements in the project coverage model, where the supported feature profile
is known.

## Reports and requirements

The coverage model exports an XML report and a small JSON policy file. A model
may set independent requirements for its layers: for example, require 100% of
the expected protocol packet kinds while keeping a random parameter cross
informational. In a normal run the runner checks the final process-wide report;
in a matrix run it checks the merged report. This avoids failing early jobs for
coverage that is intended to accumulate across configurations.

Coverage is intentionally an optional dependency, so users that only need
runners and BFMs do not import it. `--coverage` validates Python 3.11+ and the
`fpga-verification[functional-coverage]` extra before simulation.

See the
[registered-adder demo](https://github.com/yarko18/fpga-verification/tree/main/examples/adder_full)
for a complete small run that reaches and checks a declared coverage target.
