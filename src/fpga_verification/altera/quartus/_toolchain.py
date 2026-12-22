# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Select one Quartus installation for component generation."""

import os
import re
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ._installation import _executable, resolve_quartus_root


@dataclass(frozen=True)
class QuartusInstallation:
    root: Path
    version: str
    edition: str

    @property
    def platform_designer_bin(self):
        pro_bin = self.root.parent / "qsys" / "bin"
        if self.edition == "Pro" and pro_bin.is_dir():
            return pro_bin
        return self.root / "sopc_builder" / "bin"

    def tool(self, name):
        directories = (
            self.platform_designer_bin,
            self.root / "sopc_builder" / "bin",
            self.root / "bin",
        )
        for directory in dict.fromkeys(directories):
            executable = _executable(directory, name)
            if executable is not None:
                return str(executable)
        raise FileNotFoundError(
            f"Quartus {self.edition} {self.version}: {name} is missing from "
            f"{self.root}. Tools from another installation will not be used."
        )

    def environment(self):
        env = os.environ.copy()
        env["QUARTUS_ROOTDIR"] = str(self.root)
        env["QSYS_ROOTDIR"] = str(self.platform_designer_bin)
        env["QUARTUS_SIM_LIB"] = str(self.root / "eda" / "sim_lib")
        env["PATH"] = os.pathsep.join((
            str(self.platform_designer_bin),
            str(self.root / "bin"),
            env.get("PATH", ""),
        ))
        return env


def detect_quartus():
    """Prefer QUARTUS_ROOTDIR, otherwise locate an installation through PATH."""
    root = resolve_quartus_root()
    shell = _executable(root / "bin", "quartus_sh")
    env = os.environ.copy()
    env["QUARTUS_ROOTDIR"] = str(root)
    result = subprocess.run(
        [str(shell), "--version"],
        env=env,
        check=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        timeout=30,
    )
    version = re.search(r"\bVersion\s+(\S+)", result.stdout, re.IGNORECASE)
    edition = re.search(r"\b(Pro|Standard|Lite)\s+Edition\b", result.stdout, re.IGNORECASE)
    if version is None or edition is None:
        raise RuntimeError(f"Cannot identify Quartus version and edition:\n{result.stdout}")
    return QuartusInstallation(root, version.group(1), edition.group(1).capitalize())
