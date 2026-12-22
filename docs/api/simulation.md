<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# Simulation API

## Configuration

::: fpga_verification.sim.config
    options:
      show_root_heading: true
      members_order: source
      filters:
        - "!^_"

## Random generators

Create generators during test setup and pass them to classes that generate
random stimulus. See [random inputs](../concepts/test-design.md#directed-and-random-inputs)
for examples and the distinction between Python and NumPy generators.

::: fpga_verification.sim.random
    options:
      show_root_heading: true
      members:
        - make_rng

## Parameter matrix

::: fpga_verification.sim.matrix
    options:
      show_root_heading: true
      members_order: source
      members:
        - parameter_matrix
        - exhaustive
        - balance
        - random_subset

## Functional coverage

::: fpga_verification.sim.coverage
    options:
      show_root_heading: true
      members_order: source
      members:
        - CoverageScope
        - CoverageGroup
        - ParameterCoverage
        - FunctionalCoverageSession
        - functional_coverage_enabled
        - get_functional_coverage_session
        - report_functional_coverage

The runner creates offline HTML alongside XML. See
[reading reports](../concepts/coverage.md#open-the-report) for units, weights,
thresholds and matrix status meanings. `CoverageScope.item()` accepts optional
`unit` and `description` arguments for custom coverpoints.

::: fpga_verification.sim.coverage_report
    options:
      show_root_heading: true
      members:
        - write_coverage_html

## Agents

::: fpga_verification.sim.agents
    options:
      show_root_heading: true
      members_order: source

## Analysis

::: fpga_verification.sim.analysis
    options:
      show_root_heading: true
      members_order: source
      members:
        - Subscriber

::: fpga_verification.sim.analysis.pyuvm
    options:
      show_root_heading: true
      members_order: source
      members:
        - AnalysisImp

## Altera Avalon components

::: fpga_verification.altera.avalon
    options:
      show_root_heading: true
      members_order: source

## Altera Video UVM components

`VIPInputPacketPolicy` belongs to model predictions; `VIPCheckMode` belongs
to queued output comparisons. See the [side-by-side explanation](../concepts/vip-verification.md#prediction-policy-versus-comparison-mode)
before selecting one.

::: fpga_verification.altera.video.uvm
    options:
      show_root_heading: true
      members_order: source

## Performance metrics

::: fpga_verification.sim.stream_metrics
    options:
      show_root_heading: true
      members_order: source
      filters:
        - "!^_"
