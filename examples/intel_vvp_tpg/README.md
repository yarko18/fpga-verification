# Intel VVP Test Pattern Generator

Minimal Quartus Pro example with a `cocotbext-axi` sink. The TPG generates
120 × 80 RGB video without a control port. The sink keeps `tready=1` after
reset and receives two AXI-Stream frames delimited by `TLAST`.
These are transport frames, not necessarily complete video frames.
The test does not decode VVP metadata or check image contents.

From the repository root, with `fpga-verification` already installed:

```bash
export QUARTUS_ROOTDIR="$HOME/altera_pro/26.3.1/quartus"
cd examples/intel_vvp_tpg/simulation
SIM=questa python run_test.py
```

Questa must be on `PATH` and support the selected Quartus simulation models.
The example selects Agilex 3 part `A3CU100BB23CE6S`; its device support must
be installed. Change `part` in `run_test.py` for another supported device.

`run_component_test()` generates the installed vendor `_hw.tcl` through
`ip-deploy` and `qsys-generate`. No `.qsys` project or Intel-generated testbench
is needed. `simulation/env.py` connects the Python sink directly to the IP.
The library selects Quartus from `QUARTUS_ROOTDIR`, or from tools on `PATH`.
Generated HDL is temporary (`retain_generated=False`); enable retention in
`run_test.py` when you need to inspect it.
