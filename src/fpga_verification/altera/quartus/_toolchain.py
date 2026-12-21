# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Select one Quartus installation for component generation."""

import os
import re
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path


def _executable(directory, name):
    for suffix in ("", ".exe", ".bat"):
        candidate = directory / (name + suffix)
        if candidate.is_file() and os.access(candidate, os.X_OK):
            return candidate
    return None


def _installation_root(executable):
    for parent in Path(executable).resolve().parents:
        for root in (parent, parent / "quartus"):
            if _executable(root / "bin", "quartus_sh") is not None:
                return root
    raise FileNotFoundError(f"Cannot locate the Quartus installation containing {executable}")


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
    configured = os.environ.get("QUARTUS_ROOTDIR")
    if configured:
        root = Path(configured).expanduser().resolve()
    else:
        executable = None
        for name in ("quartus_sh", "ip-generate", "qsys-generate"):
            executable = shutil.which(name)
            if executable is not None:
                break
        if executable is None:
            raise FileNotFoundError(
                "Quartus is not available. Set QUARTUS_ROOTDIR to the quartus "
                "directory or put quartus_sh on PATH."
            )
        root = _installation_root(executable)

    shell = _executable(root / "bin", "quartus_sh")
    if shell is None:
        raise FileNotFoundError(f"quartus_sh is missing from {root / 'bin'}")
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
