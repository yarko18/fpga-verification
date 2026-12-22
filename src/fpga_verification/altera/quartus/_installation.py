# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Locate the selected Quartus installation without running its tools."""

import os
import shutil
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


def resolve_quartus_root():
    """Return the selected installation's ``quartus`` directory as a Path.

    Prefer ``QUARTUS_ROOTDIR``; otherwise locate Quartus through tools on
    ``PATH``. An invalid explicit setting raises an error instead of selecting
    another installation. No tools run and no environment variables change.
    Installed vendor IP is located below the returned path's parent / ``ip``.
    """
    configured = os.environ.get("QUARTUS_ROOTDIR")
    if configured:
        root = Path(configured).expanduser().resolve()
        if _executable(root / "bin", "quartus_sh") is None:
            raise FileNotFoundError(
                f"Invalid QUARTUS_ROOTDIR: quartus_sh is missing from {root / 'bin'}. "
                "Set QUARTUS_ROOTDIR to the selected installation's quartus directory."
            )
        return root

    for name in ("quartus_sh", "ip-generate", "qsys-generate"):
        executable = shutil.which(name)
        if executable is not None:
            return _installation_root(executable)

    raise FileNotFoundError(
        "Quartus is not available. Set QUARTUS_ROOTDIR to the selected "
        "installation's quartus directory or put Quartus tools on PATH."
    )
