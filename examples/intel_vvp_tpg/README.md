# Intel VVP Test Pattern Generator

Minimal Quartus Pro example with a `cocotbext-axi` sink. The TPG generates
120 × 80 RGB video without a control port. The sink keeps `tready=1` after
reset and receives two AXI-Stream frames delimited by `TLAST`.
These are transport frames, not necessarily complete video frames.
The test does not decode VVP metadata or check image contents.

From the repository root, with `fpga-verification` already installed:

```bash
python -m pip install -r examples/intel_vvp_tpg/requirements.txt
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
Generation, compilation and simulation have not yet been validated for this example.
