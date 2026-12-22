<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# Changelog

## 2.0.3 - 22/12/2026

- Fix Intel `scfifo` show-ahead simulation stalling after reset in Verilator.

## 2.0.2 - 22/12/2026

- Support Avalon-MM fixed read/write wait times in the control agent and
  monitor; require `cocotbext-avalon>=0.2.1`.

## 2.0.1 - 22/12/2026

- Add `Quartus Pro` support.
- Add Quartus Pro component generation with `ip-deploy` and `qsys-generate`,
  including linked IP catalogues, and document separate Standard/Pro environments.
- Centralize Quartus installation lookup and simplify the VIP and VVP examples:
  use temporary generated files and the normal Questa launch mode.
- Add a Quartus Pro VVP TPG smoke-test example with a Python AXI-Stream sink,
  without VVP packet decoding.
- Detect the selected Quartus version and edition automatically, keeping
  generation tools and simulation models within one installation.
- Carry the 1.6.1 Questa source-selection fix into the Pro flow, including
  nested simulation manifests, and document installed VIP/VVP components.
- Update licence to FPGA Verification Commercial Reciprocity License 2.1.
- Allow a free 14-day commercial evaluation, including existing projects and
  evaluation-only CI/CD; further commercial use requires prior written agreement.
- Remove China from the restricted territories and allow ordinary upstream
  procurement; retain the prohibition on indirect exports and re-exports to
  restricted territories.
- Allow AI-assisted source analysis and RAG; permit AI training only on Public
  API usage materials, not internal implementation.

## 1.6.2 - 21/12/2026

- Add installed vendor `Frame Buffer` VIP example

## 1.6.1 - 19/12/2026

- Parse simulation sources from modelsim setup file. This allows to simulate
quartus build-in IPs like VIP suite

## 1.6.0 - 17/12/2026

- Corrected Avalon-ST streaming coverage for ready latency and backpressure,
  and added optional receiver-pause coverage.
- Added standalone HTML coverage reports with `--coverage` and the
  `fpga-coverage-report` command, including matrix configuration comparisons.
- Clarified coverage counter units, bin weights and thresholds, and skipped
  or missing reports. Matrix coverage uses reports from the current run only.
- Documented VIDEO model boundaries, malformed-packet handling, and common
  VIP IP behavior with a diagram and collapsible FSM pseudocode.

## 1.5.0 - 11/12/2026

- Added `make_rng()` to create reproducible random generators from the current
  cocotb test seed. Updated examples and documentation to use it.
- Added explicit RNG injection for image generation, fixed-point randomization,
  and VIP agents, allowing stimulus and random pauses to share a seeded generator.
- Fixed VIP logging so packets aborted by reset are no longer reported as sent.
- Updated the Avalon BFM dependency to `cocotbext-avalon>=0.2.0,<0.3.0`.

## 1.4.1 - 11/12/2026

- Clarified matrix reports: distinguish test scenarios, planned test runs, and
  build configurations. Report test outcomes separately from jobs completed
  with tests, jobs with all tests skipped, and jobs with errors. Document the
  full planning and execution sequence with a worked example.
- Fixed matrix selection forcing cocotb and pyuvm tests with `skip=True` to
  execute. Matrix jobs now preserve simulator-resolved skip conditions, even
  with `--test`; jobs containing only skipped tests need no coverage report.
- Fixed matrix test discovery after cocotb initializes its regression manager,
  which changes the module name of the registered test type.

## 1.4.0 - 04/12/2026

- Removed the vendor-specific default paths from `run_component_test`:
  `sources`, `project_directory` and `python_paths` are now required, so the
  runner carries no repository-layout assumptions and every caller states its
  own paths explicitly.
- Removed the default paths from `run_rtl_test` as well: `sources` and
  `python_paths` are now required keyword-only arguments.
- Documented what the runner path arguments consume: `sources` feeds the
  simulator and the IP catalogue, `python_paths` the Python imports,
  `project_directory` the generator workspace.
- Added `--seed SEED` to the simulation runners: it fixes
  `COCOTB_RANDOM_SEED` for the run and every matrix worker, announces the
  seed before the run, reports auto-generated seeds from `results.xml` with
  a rerun hint, and failed matrix configurations list the seed of their run.
- Renamed `VideoPacketResult` to `VIPResult`, `VideoPacketPolicy` to
  `VIPInputPacketPolicy` and `CheckMode` to `VIPCheckMode`: the result object
  now serves every VIP packet kind, not just VIDEO, and the check contract
  carries its VIP domain prefix.
- Removed the unused `UserPacketPolicy` enum: USER packet handling is an
  IP-specific behavior-model decision expressed through `VIPResult`.
- Documented the functional-model boundary: core operations named after the
  operation, an optional `fpga_verification.formats` import for shared numeric
  classes, and geometry/USER metadata owned by the behavior model.
- Documented the behavior-model construction contract: every model takes
  `(cfg, layout)` — transported parameters and the resolved view.
- Removed the `BaseVIPScoreboard.user_packet_policy` attribute; USER packet
  policy decisions belong to the behavior model.
- Added `BaseVIPScoreboard._add_prediction()` to queue one `VIPResult` as an
  ordered `PacketExpectation`.
- Standardized VIP modeling guidance around CONTROL/USER/VIDEO packet methods,
  explicit packet predictions, and scoreboard dispatch without IP calculations.


## 1.3.0 - 26/11/2026

- Exposed the installed distribution version as `fpga_verification.__version__`.
- Allowed repeatable `--test` selection in ordinary and matrix runs.
- Added `--param-preset` for named single-run configurations.
- Added an optional `cocotb-coverage` 2.0 extra and functional-coverage design
  guidance.
- Added a standalone registered-adder functional-coverage example.
- Added unified `--coverage` runner mode and reworked the adder example into
  manual and random tests sharing a typed configuration.
- Added layered plain-Python analysis subscribers, reusable parameter and
  Avalon-ST Video packet coverage, per-layer requirements, and runner-owned
  XML/JSON coverage reports.
- Added `--matrix --coverage`: worker reports are preserved and merged before
  threshold checks, with optional hit-bin tables for random parameter crosses.
- Fixed functional-coverage tests for base installations without the optional
  dependency and enabled the extra in CI package verification.
- Fixed `--test` forwarding from the component runner to its RTL backend.
- Optimized `ParameterCoverage` configuration crosses by constructing retained
  tuple bins directly instead of removing illegal bins from a full `CoverCross`.
  Preserved the public API and configuration validation through `__post_init__`.
- Replaced `CONFIG_CASE_ENV` / `resolve_config_case()` and
  `FPGA_VERIFICATION_CONFIG_CASE` selection with `parameter_presets` and
  `--param-preset`, without compatibility aliases.
- Removed runner `test_module_env` overrides; `test_module` is fixed by the
  runner entry point and individual tests are selected with `--test`.
- Removed the `JtagSession` compatibility alias; use `IntelSystemConsoleSession`.
- Removed CLI tolerance for pytest flags and Python file paths. Runners now
  reject all unknown arguments; programmatic callers can pass `argv=()`.
- Fixed Cython compilation of Avalon-ST cycle coverage by using lists for
  conditional ready/valid domains of different lengths.
- Fixed wheel builds on untagged `main` commits after skipped release validation,
  while still requiring successful library tests and respecting cancellation.
- Clarified CI job names for library tests, wheel builds, and publication.

## 1.2.1 - 13/11/2026

- Added `-j/--jobs N|max` multithread matrix execution with isolated `MatrixJob` workers
- Refactored parameter-matrix planning, child-process execution, and reporting
  into separate layers. Matrix jobs are now plain data objects and the
  internal pytest orchestration was removed.
- Added focused matrix tests for discovery, XML result parsing, interruption,
  artifact retention, and terminal/JSON reporting.

## 1.2.0 - 10/11/2026

- Consolidated the public simulation API under `fpga_verification.sim.runners`:
  `run_rtl_test()` now prepares optional Intel libraries itself and
  `run_component_test()` owns component generation. Removed the duplicate
  Quartus RTL runner, low-level public runner functions, and the unused
  pre-generated Platform Designer runner.
- Renamed `load_runtime_config()` to `load_test_config()`.
- Replaced `source_dirs` with `sources` in RTL and Altera component runners.
  The old argument is no longer accepted.
- Added shared host-side named configuration selection through
  `CONFIG_CASE_ENV` and `resolve_config_case()`.
- Intel component simulations now add Verilator's `-Wno-PARAMNODEFAULT` automatically
- Added parameter-matrix planning for cocotb and pyuvm component tests. Matrix
  domains are optional `hdl_parameter()`/`matrix_parameter()`.
  Use `--matrix` flag to run matrix tests.
- Added explicit `exhaustive()` and `balance()` matrix strategies. 
- Matrix manifests and preserved failed jobs are stored under `logs/` beside
  the other persistent simulation diagnostics.
- Fixed Cython compilation of the matrix summary for binary wheel builds.
- Fixed Windows matrix failure-log paths and restricted pytest discovery to
  `test_*.py`, so standalone `run_test.py` scripts are not collected by CI.
- Split each standalone stream-pipeline example into independent CONTROL, USER,
  and VIDEO tests with its own local base-class constructor and lifecycle.

## 1.1.1 - 12/10/2026

- Changed the project license for version 1.1.1 to the FPGA Verification
  Commercial Reciprocity License 1.0. Releases through 1.1.0 remain under
  their original licenses.
- Added dependency-ordered RTL source discovery. `run_rtl_test()` now accepts
  mixed `.v`/`.sv` files and recursively scanned directories in `sources`.
- Added a one-line project and author banner to runner logs.

## 1.1.0 - 09/10/2026

- Moved Altera-specific APIs under `fpga_verification.altera`, including
  Avalon-ST Video, Avalon-MM UVM components, DMA models, Quartus runners,
  Platform Designer, and System Console support.
- Split vendor-independent `FrameSize` and `compare_frames` from the Altera
  video format and payload codecs.
- Separated the vendor-independent RTL runner from the Quartus RTL wrapper;
  Quartus library selection now comes from `fpga_verification.altera.quartus`.
- Updated the stream-pipeline examples, documentation, and tests for the new
  public import structure.

## 1.0.6 - 09/10/2026

- Added recursive multi-directory RTL source discovery for relative and
  absolute paths.
- Added simulator-independent Intel library selection to the plain RTL runner,
  including Quartus model discovery and copied Verilator compatibility fixes.
- Added resolved `ComponentConfig` support to `run_rtl_test()` and an Intel
  `scfifo` example without requiring a component description or Platform
  Designer generation.
- Added Verilog-compatible encoding of boolean HDL parameters.
- Reworked the stream-pipeline example into two standalone cocotb testbenches
  around one parameterized RTL source: plain RTL and Intel `scfifo`.
- Added Linux and Windows wheel builds, including Python 3.12 artifacts for the
  `develop` branch and all supported Python versions for tagged releases.

## 1.0.5 - 24/09/2026

- Reorganized the documentation into getting-started material, guides, API
  reference, case studies, and a complete stream-pipeline tutorial.
- Added dedicated API documentation for Avalon-ST, Avalon-MM, and Intel DMA
  BFMs, including descriptors, address regions, and sparse memory behavior.
- Added guidance for verification contracts, DUT behavior models, testbench
  structure, agents, scoreboards, and simulation runners.
- Replaced the notebook examples with a runnable stream-pipeline RTL and pyuvm
  example, including model tests.
- Added dark and light themes, WaveDrom diagrams, inline Draw.io page export,
  and CI support for generated Draw.io SVG assets.

## 1.0.4 - 15/09/2026

- Create standard `VideoPacketPolicy` for intel video packets:
  - Use `EXACT` to compare frame shape and data,.
  - Use `SHAPE` to compare only output frame shape.
  - Use `DROP` if frame shouldn't exists on the output.

## 1.0.3 - 15/09/2026

- Added an optional default frame size to `ImageGenerator`.
- Expanded the simulation runner documentation and corrected the `run_rtl_test()` example.

## 1.0.2 - 11/09/2026

- Added the MkDocs Material documentation site, structured guides, and local
  documentation build helpers.
- Added automated documentation publication and restricted that workflow to
  relevant main-branch and pull-request changes.
- Replaced the former long-form README with a concise project entry point.

## 1.0.1 - 10/09/2026

- Preserved non-UTF-8 bytes while applying simulator-model source fixes.
- Pinned the tested cocotb and pyuvm versions and allowed the installed
  cocotbext-avalon package to provide its own compatible release.
- Restricted release CI to tags and added concurrency cancellation for
  superseded runs.
