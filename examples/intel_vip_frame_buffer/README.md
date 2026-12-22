<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1
-->

# Intel VIP Frame Buffer II

This example simulates the Frame Buffer II reader from the installed Quartus
Video and Image Processing Suite. No vendor RTL is included in the repository.
The library selects Quartus from `QUARTUS_ROOTDIR`, or from tools on `PATH`.
The example locates the catalogue component inside that installation:
`ip/altera/vip/ip_library/full_ip/alt_vip_cl_vfb/alt_vip_cl_vfb_hw.tcl`.

The pyuvm environment connects an Avalon-MM control master, a sparse byte
memory with an Avalon-MM memory BFM, and an Avalon-ST packet sink. The default
configuration uses independent 100 MHz control/video and 125 MHz memory
clocks and 32 × 32 frames with two parallel 8-bit color planes.

- `ClocksAndResetTest`: checks reset and idle interface behavior.
- `ControlGo`: programs the reader, enqueues the same frame twice, and compares
  both CONTROL and VIDEO packets against the expected frame from memory.

## Run

Install Quartus Standard with the legacy VIP IP and put the Questa executables
on `PATH`. Select Quartus with `QUARTUS_ROOTDIR` or put its tools on `PATH`.
This example currently supports Questa only.

```bash
cd examples/intel_vip_frame_buffer/simulation
SIM=questa python run_test.py --seed 12345
SIM=questa python run_test.py --test ControlGo --seed 12345
```

The image generator uses `make_rng()`, which derives its seed from
`cocotb.RANDOM_SEED` (set by the runner through `COCOTB_RANDOM_SEED`).

The runner uses `make_ipx=False` because the component is already in the
Quartus catalogue. Generated HDL is temporary (`retain_generated=False`).
Set `retain_generated=True` when you need to inspect the generated files.
