<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# An introduction to pyuvm

pyuvm organizes a cocotb testbench into named components with a shared
lifecycle. You can use the library's runners, configuration, numeric helpers,
and coverage from ordinary cocotb tests without adopting this structure.

Use components when several tests need the same buses, monitors, models, and
connections. You do not need to learn SystemVerilog macros or reproduce a
large UVM methodology before using them.

## Translate the vocabulary

| Term | Plain-language meaning | Typical job |
| --- | --- | --- |
| Test | One scenario and its completion rules. | Reset, send traffic, wait for checks. |
| Environment | The assembled testbench. | Construct and connect reusable parts. |
| Agent | A group for one interface. | Bundle a driver, monitor, and optional sequencer. |
| Driver | Converts requested transactions into bus activity. | Call a BFM to transmit data. |
| Monitor | Converts accepted bus activity into transactions. | Publish received values. |
| Sequence | A scenario producing transaction requests. | Send a list of packets. |
| Sequencer | Mediates sequence requests for a driver. | Supply the driver's next item. |
| Scoreboard | Checks observed results. | Compare with predictions in order. |
| Analysis port | Broadcast connection for observations. | Deliver one transaction to several consumers. |
| Analysis export | Receiving endpoint of that connection. | Invoke a collector or checker. |

The environment is a container, not a second model of the DUT.

## The component lifecycle

| Phase | What to do | Timing |
| --- | --- | --- |
| `build_phase()` | Create child components and their local objects. | Ordinary synchronous Python. |
| `connect_phase()` | Connect already-created analysis ports and exports. | Ordinary synchronous Python. |
| `run_phase()` | Drive and observe simulation activity. | Coroutine; can await clock events. |
| `check_phase()` | Verify final conditions and report retained failures. | Ordinary synchronous Python after runtime. |

A driver, monitor, and test can run concurrently. Construction should not depend
on a clock having advanced.

<!-- DIAGRAM: pyuvm-lifecycle — build then connect then concurrent run tasks
then final checks; show the test objection spanning active simulation work. -->

## Why tests raise objections

An **objection** tells pyuvm that work is still in progress. Raising one keeps
the run phase alive; dropping it allows the phase to finish when no objections
remain. It does not check correctness by itself.

The following lifecycle fragment assumes `self.env` was constructed during
build and provides `reset()`, `drain()`, and `stop_tasks()`. `body()` is
your scenario coroutine.

```python
async def run_phase(self):
    self.raise_objection()
    try:
        await self.env.reset()
        await self.body()
        await self.env.drain()
    finally:
        try:
            self.env.stop_tasks()
        finally:
            self.drop_objection()
```

Drain expected output before dropping the objection. A test that finishes when
input is queued may end before the DUT produces a result.

## Connect a Python collector

This fragment defines an environment that receives observations from a monitor.
Give the monitor a reference to `observed` so it can call
`observed.write(transaction)`, or connect its own port to the same export. Here the standalone port makes the adapter visible.

```python
from pyuvm import uvm_analysis_port, uvm_env

from fpga_verification.sim.analysis.pyuvm import AnalysisImp


class Collector:
    def __init__(self):
        self.items = []

    def write(self, item):
        self.items.append(item)


class ObservationEnv(uvm_env):
    def build_phase(self):
        self.collector = Collector()
        self.observed = uvm_analysis_port("observed", self)
        self.collect_export = AnalysisImp(
            "collect_export", self, self.collector.write,
        )

    def connect_phase(self):
        self.observed.connect(self.collect_export)
```

The collector is ordinary Python. Only the environment and adapter need to
know about pyuvm. Use this same boundary for coverage and reference checks.

## Active and passive agents

An active agent may drive source traffic or receiver readiness. A passive agent
observes traffic driven elsewhere. Choose one owner for every driven signal;
two active receivers driving the same `ready` signal are a testbench error.

The [VIP chapter](vip-verification.md) shows a concrete agent, sequence, and
scoreboard assembled with these concepts.

Next: [project files and lifecycle](testbench-style.md).
