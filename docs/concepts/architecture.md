<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# How the modules connect

The library separates the description of data, the transport of that data,
the prediction of results, and the execution of a simulation. This chapter
maps those responsibilities to Python modules.

A **module** is an importable Python file; a **package** groups modules.
A testbench **component** is an object performing a job during a test. These
are different views: one package may provide several components.

## The complete workflow

```text
HOST PROCESS
  run_test.py -> configuration / optional matrix -> simulation runner
                                                    |
                                             compile and launch
                                                    |
SIMULATOR PROCESS                                   v
  test -> environment -> driver -> DUT -> output monitor
                           |                  |
                      input monitor           |
                           |                  |
                           v                  v
                     reference model ---> scoreboard
                           |
                  pure calculation helpers

  monitors also publish to coverage and performance collectors
```

<!-- DIAGRAM: library-flow — distinguish host and simulator processes; label
configuration transport, stimulus flow, observed traffic, and prediction flow. -->

The arrows describe information flow, not inheritance. The environment
constructs and connects the objects. The test asks the environment to perform
a scenario. Neither a source driver nor a monitor predicts the design's result.

## Core packages

All names in this table are under `fpga_verification`.

| Package or module | Main responsibility | How it connects |
| --- | --- | --- |
| `formats.integer`, `formats.fixed_point` | Finite-width unsigned and fixed-point values. | Used by models and data codecs to agree on representation. |
| `video.core` | `FrameSize` and array comparison. | Shared by data generators, codecs, models, and checkers. |
| `sim.config` | Typed configuration, HDL parameter metadata, JSON transport. | Runner resolves it; simulator test restores it with `load_test_config()`. |
| `sim.matrix` | Per-test configuration domains and selection strategies. | Runners use declarations to plan separate configurations. |
| `sim.runners` | Public RTL and generated-component entry points. | Compiles/generates HDL, launches cocotb, and collects results. |
| `sim.analysis` | Plain `Subscriber.write(item)` contract. | Lets ordinary Python consumers receive observed transactions. |
| `sim.analysis.pyuvm` | `AnalysisImp` callback adapter. | Connects a pyuvm analysis port to a Python method. |
| `sim.coverage` | Coverage scopes, groups, sessions, and parameter coverage. | Consumers sample observations; runner manages reports and merging. |
| `sim.stream_metrics` | Packet and sequence timing calculations. | Consumes accepted-transfer counts and monitor timestamps. |
| `sim.agents.frame_source` | `FrameSource` protocol and `FrameTransaction` record. | Defines a source contract for a project-specific physical interface. |
| `sim.models` | Namespace reserved for model utilities. | Does not supply a universal DUT behavior model; models live in the test project. |

Internal `sim._matrix_*` modules implement planning, worker execution,
process cleanup, and reporting behind the public matrix workflow. Import the
public API rather than coupling a testbench to those files.
The `sim.bfms` and top-level `hil` packages are namespace locations;
the concrete interface implementations described below live elsewhere.

## Interface and tool integrations

An integration connects the core workflow to a particular wire format or tool.
The public names retain their actual package paths.

| Package or module | Supplies | Uses / connects to |
| --- | --- | --- |
| External `cocotbext.avalon` | Bus bundles, stream sources/sinks/monitors, memory-mapped BFMs. | DUT signals and cocotb timing; installed as a dependency. |
| `protocols.avalon_st.coverage` | Accepted-transfer and ready/valid cycle coverage. | A bus observer plus `sim.coverage`; independent of application meaning. |
| `altera.avalon.uvm` | Register-bus monitor and agent. | External BFMs, pyuvm analysis ports, and the model's register-write handler. |
| `altera.video.format` | `VideoFormat`, `ImageGenerator`, `VideoPayloadCodec`. | Numeric formats, frame geometry, and Avalon symbol layout. |
| `altera.video.packets` | VIP packet objects and wire encoding. | Lists of symbols; no running simulator required. |
| `altera.video.codec` | `VIPFrameCodec`. | Joins frame arrays, payload format, and packet objects. |
| `altera.video.checker` | `VIPProtocolChecker`. | Tracks CONTROL geometry and validates stream history. |
| `altera.video.coverage` | `VIPPacketCoverage`. | Samples decoded packets into coverage groups. |
| `altera.video.uvm.agent` | VIP items, sequences, driver, monitors, and agent. | Packet codecs, external stream BFMs, and analysis ports. |
| `altera.video.uvm.scoreboard` | Ordered expectations, prediction result types, comparison, and completion. | Custom prediction adapter, output codec, and observed packets. |
| `altera.dma.bfm` | Sparse byte memory, descriptors, command monitor, and DMA model. | External stream BFMs and a shared memory image. |
| `altera.quartus.component` | Component generation and generated source preparation. | Called by the generated-component runner. |
| `altera.quartus.simulation` | Vendor simulation-model discovery and preparation. | Supplies simulation libraries to the runners. |
| `altera.quartus._simulation_fixes` | Compatibility fixes on copied simulation models. | Internal preparation step; installed tool files remain untouched. |
| `altera.quartus.hil` | Persistent System Console session and Tcl resources. | Transfers data to hardware for checks using the same reference models. |

The separation is about responsibilities, not a promise that every data module
has no third-party imports. For example, `VideoFormat` uses the external
Avalon format type but can be used without starting a simulator.

## Configuration and project files

The library modules support a small set of files in your own testbench.
These names are conventions; their connections matter more than the filenames.

| Connection | Information passed | Purpose |
| --- | --- | --- |
| `config.py` → `run_test.py` | Default configuration or preset factories. | Select independent build and test inputs. |
| Runner → HDL build | Fields marked as HDL parameters. | Elaborate the chosen hardware configuration. |
| Runner → simulator test | Serialized complete configuration. | Restore the same choices with `load_test_config()`. |
| Test → environment | DUT handle and resolved configuration. | Assemble the matching testbench. |
| Configuration → `layout.py` | Independent widths, geometry limits, and mode choices. | Derive formats and ratios once. |
| Environment → behavior model | Configuration and derived layout. | Predict using the same interpretation as the DUT. |
| Environment → agents and scoreboard | Buses, clocks, reset, formats, and model instance. | Connect transport, observation, and checking. |
| Monitors → coverage and metrics | Accepted transactions and timestamps. | Measure what actually occurred. |

Do not import the environment into the functional model. The environment is
the assembly point; lower-level calculations should remain usable on their own.

## A video transaction through the modules

| Step | Producer → consumer | Value passed |
| --- | --- | --- |
| 1 | Generator → `VIPFrameCodec` | Array and explicit `FrameSize`. |
| 2 | Codec → `VIPSequence` | Ordered packet objects. |
| 3 | Sequence → agent driver → stream source | Encoded physical stream symbols. |
| 4 | Input monitor → custom scoreboard | Packet accepted by the DUT. |
| 5 | Custom scoreboard → behavior model | Payload symbols or CONTROL geometry. |
| 6 | Behavior model → functional model | Decoded pixels/frame and arithmetic parameters, or symbols for a converter. |
| 7 | Behavior model → custom scoreboard | `VIPResult`: output policy and expected value. |
| 8 | Custom scoreboard → base scoreboard | Encoded `PacketExpectation`, unless policy is DROP. |
| 9 | Output monitor → base scoreboard | Observed packet compared with the queue head. |

Steps 5–8 are the boundary between reusable protocol code and your design's
contract. The library cannot infer a design's arithmetic or register semantics.
See [VIP verification](vip-verification.md) for the concrete connection code.

## Ownership in a project

| Object | Owns | Keep elsewhere |
| --- | --- | --- |
| Functional model | Pure calculation and conversion. | Clocks, register timing, and analysis ports. |
| Behavior model | Modes, geometry, payload codec calls, frame history, and reset semantics. | Packet headers, bus timing, and signal handles. |
| Custom scoreboard | Packet dispatch and input-to-expectation mapping. | Application arithmetic and malformed-input policy. |
| Comparison engine | Expected queue, comparisons, failures, and completion. | Design-specific prediction. |
| Environment | Construction, connections, clocks, and task cleanup. | Expected-result algorithms. |
| Test | Scenario, configuration choice, and observable assertions. | Duplicated bus setup. |

Small tests can combine several rows in one function, as the tutorial does.
Split them when the boundary makes reuse, testing, or debugging easier.

Next: [reference models and state](modeling.md).
