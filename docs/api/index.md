<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# API guide

Use the conceptual chapters to choose a responsibility, then use these pages
to find constructor arguments and method contracts.

## Choose a module

| Need | Reference | Read first |
| --- | --- | --- |
| Finite-width numbers and frame data | [Formats and video](formats-video.md) | [Numeric formats](../how-to/numeric-formats.md) |
| Typed configuration, matrix, coverage, analysis | [Simulation](simulation.md) | [Module connections](../concepts/architecture.md) |
| Packet encoding and protocol observation | [Protocols](protocols.md) | [Video encoding](../how-to/altera-video.md) |
| Ordered video predictions and checks | [Simulation](simulation.md#altera-video-uvm-components) | [Policy versus comparison mode](../concepts/vip-verification.md#prediction-policy-versus-comparison-mode) |
| Stream signals, sources, sinks, and monitors | [Avalon-ST BFM](bfms/avalon-st.md) | [Transaction checking](../concepts/checking.md) |
| Registers and memory-mapped interfaces | [Avalon-MM BFM](bfms/avalon-mm.md) | [Control and memory](../how-to/control-and-memory.md) |
| Memory storage and DMA commands | [DMA BFM](bfms/dma.md) | [Memory-backed processing](../case-studies/memory-backed-component.md) |
| Compile and launch simulations | [Runners](runners.md) | [Runner guide](../how-to/runners.md) |
| Communicate with hardware | [Hardware access](hil.md) | [Hardware-in-the-loop](../concepts/hil.md) |

## Package boundaries

The core configuration and runner entry points live under
`fpga_verification.sim`. Numeric helpers live under `formats`;
vendor-independent frame geometry and comparison live under `video`.

Avalon bus BFMs are supplied by the installed `cocotbext.avalon` dependency.
The library adds protocol adapters, pyuvm components, and tool integrations
under `protocols` and `altera`. Import paths identify the actual implementation;
using an integration does not make it a requirement for unrelated tests.

The [module connection map](../concepts/architecture.md) explains the
relationships in detail. Generic project models and environment helpers shown
in the book are local examples, not additional exported library classes.
