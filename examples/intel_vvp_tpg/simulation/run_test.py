# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Generate the installed VVP TPG and connect a Python AXI-Stream sink."""

import os
from pathlib import Path

from fpga_verification.sim.runners import run_component_test

from config import PARAMETER_PRESETS


PROJECT_ROOT = Path(__file__).resolve().parent


def main():
    os.environ.setdefault("SIM", "questa")
    if os.environ["SIM"] != "questa":
        raise SystemExit("This example uses Intel's Questa models; run with SIM=questa.")

    quartus_root = os.environ.get("QUARTUS_ROOTDIR")
    if not quartus_root:
        raise SystemExit("Set QUARTUS_ROOTDIR to your Quartus Pro quartus directory.")

    component_dir = (
        Path(quartus_root).expanduser().resolve().parent
        / "ip/altera/mtm/cores/vvp/test_pattern_gen/intel_vvp_tpg"
    )
    component_file = component_dir / "intel_vvp_tpg_hw.tcl"
    if not component_file.is_file():
        raise SystemExit(f"VVP Test Pattern Generator was not found: {component_file}")

    sources = (component_dir,)

    run_component_test(
        project_root=PROJECT_ROOT,
        component_file=component_file,
        sources=sources,
        project_directory="..",
        hdl_toplevel="vvp_tpg_component",
        test_module="simulation.test",
        python_paths=("..",),
        parameter_presets=PARAMETER_PRESETS,
        part="A3CU100BB23CE6S",
        make_ipx=False,
        retain_generated=True,
        enable_questa_acc=True,
        test_args=("-batch",) if os.environ.get("QUESTA_BATCH") == "1" else (),
    )


if __name__ == "__main__":
    main()
