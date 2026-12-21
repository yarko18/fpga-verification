# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Generate Intel Frame Buffer II and run its cocotb smoke test."""

import os
import shutil
from pathlib import Path

from fpga_verification.sim.runners import run_component_test

from config import PARAMETER_PRESETS


PROJECT_ROOT = Path(__file__).resolve().parent


def main():
    os.environ.setdefault("SIM", "questa")
    if os.environ["SIM"] != "questa":
        raise SystemExit("This smoke test uses Intel's Questa models; run with SIM=questa.")

    ip_generate = shutil.which("ip-generate")
    if ip_generate is None:
        raise SystemExit("Add Quartus sopc_builder/bin to PATH (ip-generate is required).")

    quartus_root = Path(ip_generate).resolve().parents[2]
    component_dir = (
        quartus_root.parent
        / "ip/altera/vip/ip_library/full_ip/alt_vip_cl_vfb"
    )

    run_component_test(
        project_root=PROJECT_ROOT,
        component_file=component_dir / "alt_vip_cl_vfb_hw.tcl",
        sources=(component_dir,),
        project_directory="..",
        hdl_toplevel="vfb_component",
        test_module="simulation.test",
        python_paths=("..",),
        parameter_presets=PARAMETER_PRESETS,
        # This IP and its dependencies are already in the Quartus catalogue.
        make_ipx=False,
        retain_generated=True,
        enable_questa_acc=True,
        # Batch mode avoids the interactive Tcl server in restricted shells.
        test_args=("-batch",) if os.environ.get("QUESTA_BATCH") == "1" else (),
    )


if __name__ == "__main__":
    main()
