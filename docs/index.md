<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# A practical guide to FPGA Verification

AI systems may read, index and analyze public project materials for inference.
Training is limited to Public API Usage Materials and must exclude internal
implementation. See the [AI and text/data mining policy](ai-policy.md).

`fpga-verification` is a Python verification library currently focused on
Altera FPGAs, with particular emphasis on video processing IP using Avalon-ST Video interfaces,

Library provides:

- Quartus environment support
- Altera IPs simulatio and Avalon-ST/Avalon-MM BFMs.
- UVM style testbenches support
- Functional coverage and multidimensional reports
- Intel VIP/VVP video processing library support: UVM agents, scoreboard
- Video packet encoding/decoding, TPG generatots and helpers

`fpga-verification` library simplifies simulation of components created
for Platform Designer by automating component generation, preparation of
simulation sources and libraries, and execution of cocotb tests. It also
supports plain RTL testbenches without component generation.

This book starts with a small RTL module, then develops the same testing ideas
for streaming data, registers, memory, and larger testbenches. It assumes basic
Python and familiarity with clocks, reset, and HDL ports. You do not need
SystemVerilog UVM experience. Each new testbench term is introduced through
the job it performs.

Useful knowledge:

- [Video and Image Processing Suite (VIP)](https://www.macnica.com/content/dam/macnicagwi/americas/mai/public/en/images/pdfs/ug-vip-683416-726807.pdf)
<!-- - [Video and Vision Processing Suite (VVP)](https://docs.altera.com/r/docs/683329/26.1.1/video-and-vision-processing-suite-ip-user-guide/about-the-video-and-vision-processing-suite) -->
- [Intel Quartus and Platform Designer](https://faculty-web.msoe.edu/johnsontimoj/Common/FILES/ug-qpp-platform-designer.pdf)
- [Cocotb framework](https://www.cocotb.org/)
- [Avalon Interface Specifications](https://www.intel.com/content/www/us/en/content-details/655048/avalon-interface-specifications.html)

## What the library contributes

A simulator executes your RTL. **cocotb** lets Python drive and observe that
simulation. **fpga-verification** adds runners, shared configuration, parameter
matrices, coverage support, data helpers, and reusable verification components.
**pyuvm** is an optional way to organize a larger UVM testbench into components
with a common lifecycle.

![](./media/index.drawio::Page-1)

The core workflow starts with plain RTL. Interface-specific chapters explain
the available Avalon, video, and Quartus integrations when you need them.
Those integrations have their own protocol and tool requirements; they are
not prerequisites for learning the core workflow.

## Read from the beginning

1. [Understand what a test proves](concepts/big-picture.md).
2. [Install the tools](getting-started/install.md) and
   [run the first example](getting-started/quickstart.md).
3. [Follow the examples from RTL to video](tutorial/index.md): adder,
   parameters and coverage, vendor FIFO, component generation, and VIP checking.
4. Learn how to [separate responsibilities](concepts/architecture.md) as the
   design grows.
5. Add [parameter exploration](concepts/config-and-matrix.md),
   [coverage](concepts/coverage.md), and [performance checks](concepts/performance.md).

The tutorial explains the runnable projects in `examples/` and includes code
directly from their source files. Other chapters use smaller fragments and
state the surrounding objects they need. The [example guide](examples/index.md)
maps the repository projects to the topics they demonstrate.

## Find a particular answer

| Your question | Start with |
| --- | --- |
| How do I compile my sources and run Python tests? | [Simulation runners](how-to/runners.md) |
| How do I keep Python and HDL parameters consistent? | [Configuration](concepts/config-and-matrix.md) |
| What should a model calculate? | [Reference models](concepts/modeling.md) |
| How do I detect missing, extra, or reordered outputs? | [Transaction checking](concepts/checking.md) |
| What are agents, phases, and analysis ports? | [pyuvm introduction](concepts/pyuvm.md) |
| How do I debug a failing simulation? | [Failure diagnosis](how-to/debugging.md) |
| Which class or function should I call? | [API guide](api/index.md) |

The [glossary](reference/glossary.md) provides short definitions throughout
the book. The [case studies](case-studies/stateless-converter.md) discuss
generic design problems without depending on an external component project.

Source code and examples are in the
[project repository](https://github.com/yarko18/fpga-verification).
