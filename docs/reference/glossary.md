<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Glossary

| Term | Meaning in this book |
| --- | --- |
| Acceptance | The protocol event at which the receiver takes ownership of a transfer. |
| Agent | Components grouped around an interface, often a driver and monitor. |
| Analysis port | A synchronous broadcast of observed transactions to connected consumers. |
| Backpressure | A receiver delaying acceptance, commonly through a readiness signal. |
| Beat | One physical transfer accepted on an interface. |
| BFM | Bus functional model: Python code implementing signal-level interface behavior. |
| Behavior model | A reference object that remembers state and predicts visible results. |
| Codec | Conversion between a logical value and its wire representation. |
| Configuration | Resolved input choices shared by HDL build and Python test. |
| Coverage bin | One named scenario or value class whose occurrence is counted. |
| Coverage cross | Combinations of bins from several coverage points. |
| DUT | Device under test: the HDL design or hardware being checked. |
| Elaboration | Resolving HDL hierarchy and parameters before simulation runs. |
| Environment | The object that assembles and connects the testbench. |
| Expectation | One predicted output plus its comparison rules. |
| Functional model | A calculation over values, independent of bus timing. |
| HDL parameter | A build-time design choice, unlike a runtime register value. |
| HIL | Hardware-in-the-loop: run stimulus and checks against physical hardware. |
| Layout | Formats and dimensions derived from independent configuration. |
| Matrix | A planned set of configurations and their selected tests. |
| Monitor | An observer that converts accepted signal activity to transactions. |
| Objection | A pyuvm mechanism keeping the run phase alive while work remains. |
| Packet | A logical group of stream data with protocol-defined boundaries. |
| Policy | A model's decision about whether an input produces an output and how predictable it is. |
| Preset | A named configuration for a single run. |
| Scoreboard | Code that associates and compares observed results with expectations. |
| Seed | An initial value controlling reproducible pseudo-random choices. |
| Sequence | A producer of requested transactions for a driver. |
| Symbol | One logical element packed into a physical transfer. |
| Transaction | A Python description of a meaningful interface event. |
| UVM / pyuvm | A component-and-phase organization for verification; pyuvm provides it in Python. |
| VIP | In the video chapters, the supported Avalon-ST Video packet protocol and its verification components. |
