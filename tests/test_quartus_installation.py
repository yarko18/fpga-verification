# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Installation selection must never silently mix Standard and Pro."""

from unittest.mock import patch

import pytest

from fpga_verification.altera.quartus import resolve_quartus_root
from fpga_verification.altera.quartus import _installation


def make_tool(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    path.chmod(0o755)
    return path


def test_explicit_root_takes_priority(tmp_path, monkeypatch):
    root = tmp_path / "pro" / "quartus"
    make_tool(root / "bin" / "quartus_sh")
    monkeypatch.setenv("QUARTUS_ROOTDIR", str(root))
    with patch.object(_installation.shutil, "which") as which:
        assert resolve_quartus_root() == root
    which.assert_not_called()


def test_invalid_explicit_root_does_not_fall_back(tmp_path, monkeypatch):
    monkeypatch.setenv("QUARTUS_ROOTDIR", str(tmp_path / "missing"))
    with patch.object(_installation.shutil, "which") as which:
        with pytest.raises(FileNotFoundError, match="Invalid QUARTUS_ROOTDIR"):
            resolve_quartus_root()
    which.assert_not_called()


@pytest.mark.parametrize("tool,relative_path", [
    ("ip-generate", "quartus/sopc_builder/bin/ip-generate"),
    ("qsys-generate", "qsys/bin/qsys-generate"),
])
def test_standard_and_pro_tools_locate_their_installation(
    tmp_path, monkeypatch, tool, relative_path,
):
    monkeypatch.delenv("QUARTUS_ROOTDIR", raising=False)
    root = tmp_path / "quartus"
    make_tool(root / "bin" / "quartus_sh")
    executable = make_tool(tmp_path / relative_path)
    monkeypatch.setattr(
        _installation.shutil, "which",
        lambda name: str(executable) if name == tool else None,
    )
    assert resolve_quartus_root() == root


def test_missing_installation_reports_setup(monkeypatch):
    monkeypatch.delenv("QUARTUS_ROOTDIR", raising=False)
    monkeypatch.setattr(_installation.shutil, "which", lambda name: None)
    with pytest.raises(FileNotFoundError, match="Set QUARTUS_ROOTDIR"):
        resolve_quartus_root()
