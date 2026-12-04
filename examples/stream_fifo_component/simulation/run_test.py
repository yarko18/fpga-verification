# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

from pathlib import Path

from fpga_verification.sim.runners import run_component_test

from config import PARAMETER_PRESETS


PROJECT_ROOT = Path(__file__).resolve().parent


def main():
    run_component_test(
        project_root=PROJECT_ROOT,
        component_file="../src/stream_fifo_hw.tcl",
        sources=("../src",),
        project_directory="..",
        hdl_toplevel="stream_fifo_component",
        test_module="simulation.test",
        parameter_presets=PARAMETER_PRESETS,
        python_paths=("..",),
    )


if __name__ == "__main__":
    main()
