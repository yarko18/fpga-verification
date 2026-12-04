<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Diagram plan for the book

These are authoring briefs, not missing-content notices for readers.
The text and tables remain readable before the figures are drawn.
Search for the ID in the target chapter to find the hidden placement marker.

| Figure ID | Chapter | What the image should explain |
| --- | --- | --- |
| tool-stack | index.md | Host runner, Python in simulation, HDL simulator, optional pyuvm. |
| verification-loop | concepts/big-picture.md | Accepted inputs feed both DUT and prediction; outputs meet at comparison. |
| adder-timing | tutorial/index.md | Existing `adder_full` random test: falling-edge stimulus, rising-edge sampling, ReadOnly checks, then coverage sampling. |
| fifo-simulator-paths | tutorial/index.md | Shared FIFO RTL and tests; Quartus model copies and patches for Verilator, original models for Questa. |
| fifo-component-flow | tutorial/index.md | Component Tcl, configuration, and sources feed generation before model preparation and simulation. |
| endianity-testbench | tutorial/index.md | VIPAgent source/sink connect the DUT to scoreboard observations, model predictions, and ordered checks. |
| library-flow | concepts/architecture.md | Module groups, host/simulator boundary, configuration transport, analysis fan-out. |
| state-ownership | concepts/modeling.md | Accepted register writes, current model state, pure calculation, and retained memory. |
| expectation-queue | concepts/checking.md | Queue insertion and removal, missing output, unexpected output. |
| pyuvm-lifecycle | concepts/pyuvm.md | Build, connect, concurrent run tasks, objections, final checks. |
| matrix-workflow | concepts/config-and-matrix.md | Domains → legality → strategy → configurations → grouped builds → results. |
| coverage-fanout | concepts/coverage.md | One observation feeds correctness, coverage, and performance. |
| policy-to-check | concepts/vip-verification.md | VIPResult policies: DROP adds nothing; EXACT/SHAPE create corresponding checks. |
| width-conversion | case-studies/stateless-converter.md | One logical payload with different physical beat counts and partial final beats. |
| frame-history | case-studies/stateful-transform.md | Previous frames, warm-up, current prediction, and history update order. |
| memory-update | case-studies/memory-backed-component.md | Predict, observe memory/status, compare, then commit active state. |
| performance-window | concepts/performance.md | SoP/EoP, inclusive transfer cycles, gaps, and separate input/output beat counts. |
| video-layers | how-to/altera-video.md | Arrays ↔ payload symbols ↔ VIP packets ↔ Avalon-ST transfers. |
| control-memory | how-to/control-and-memory.md | Control master, passive observer, DUT memory master, memory model, and prediction state. |

## Drawing conventions

Use consistent shapes for an active component, passive observer, data value,
and tool process. Distinguish the DUT visually from the testbench.
Use labelled arrows even when color conveys meaning.

Show only the modules relevant to the figure's question. The complete package
table belongs beside the architecture figure; it need not become one unreadable
diagram containing every class.

Use independent, generic component labels. No external project names or
project-specific protocol formats are needed.
