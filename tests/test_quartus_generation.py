# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

"""Quartus selection and generation contracts without installed vendor tools."""

import os
import subprocess
from pathlib import Path
from unittest.mock import Mock, patch
import xml.etree.ElementTree as ET

import pytest

from fpga_verification.altera.quartus import component
from fpga_verification.altera.quartus._toolchain import (
    QuartusInstallation,
    detect_quartus,
)


def make_tool(directory, name):
    path = directory / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.touch()
    path.chmod(0o755)
    return path


@pytest.mark.parametrize("version,edition", [
    ("23.1std.1", "Standard"),
    ("26.3.1", "Pro"),
    ("23.1std", "Lite"),
])
def test_detect_quartus_from_selected_root(tmp_path, version, edition):
    """The selected installation overrides unrelated tools on PATH."""
    root = tmp_path / "quartus"
    shell = make_tool(root / "bin", "quartus_sh")
    result = subprocess.CompletedProcess(
        [], 0, stdout=f"Quartus Prime Shell\nVersion {version} Build 84 SC {edition} Edition\n",
    )
    with (
        patch.dict(os.environ, {"QUARTUS_ROOTDIR": str(root)}, clear=True),
        patch("fpga_verification.altera.quartus._installation.shutil.which") as which,
        patch("fpga_verification.altera.quartus._toolchain.subprocess.run", return_value=result) as run,
    ):
        installation = detect_quartus()

    assert installation == QuartusInstallation(root, version, edition)
    assert run.call_args.args[0] == [str(shell), "--version"]
    which.assert_not_called()


def test_detect_quartus_from_split_pro_installation(tmp_path):
    """A qsys/bin executable resolves to the sibling quartus directory."""
    root = tmp_path / "quartus"
    make_tool(root / "bin", "quartus_sh")
    generator = make_tool(tmp_path / "qsys" / "bin", "qsys-generate")
    result = subprocess.CompletedProcess([], 0, stdout="Version 26.3.1 Pro Edition")
    with (
        patch.dict(os.environ, {}, clear=True),
        patch(
            "fpga_verification.altera.quartus._installation.shutil.which",
            side_effect=lambda name: str(generator) if name == "qsys-generate" else None,
        ),
        patch("fpga_verification.altera.quartus._toolchain.subprocess.run", return_value=result),
    ):
        installation = detect_quartus()
    assert installation.root == root
    assert installation.edition == "Pro"


def test_missing_selected_tool_does_not_fall_back_to_path(tmp_path):
    """Missing Pro tools must not silently select Standard executables."""
    root = tmp_path / "pro" / "quartus"
    other_tool = make_tool(tmp_path / "standard" / "bin", "ip-deploy")
    installation = QuartusInstallation(root, "26.3.1", "Pro")
    with patch.dict(os.environ, {"PATH": str(other_tool.parent)}):
        with pytest.raises(FileNotFoundError, match="another installation"):
            installation.tool("ip-deploy")


def test_unknown_quartus_edition_is_rejected(tmp_path):
    """An unrecognized version response cannot default to Standard generation."""
    root = tmp_path / "quartus"
    make_tool(root / "bin", "quartus_sh")
    with (
        patch.dict(os.environ, {"QUARTUS_ROOTDIR": str(root)}, clear=True),
        patch(
            "fpga_verification.altera.quartus._toolchain.subprocess.run",
            return_value=subprocess.CompletedProcess([], 0, stdout="Version 26.3.1"),
        ),
    ):
        with pytest.raises(RuntimeError, match="version and edition"):
            detect_quartus()


@pytest.mark.parametrize("edition", ["Standard", "Lite"])
def test_standard_generation_keeps_direct_component_flow(tmp_path, edition):
    """Standard/Lite still generate directly from Tcl with the requested options."""
    root = tmp_path / "tools" / "quartus"
    generator = make_tool(root / "sopc_builder" / "bin", "ip-generate")
    installation = QuartusInstallation(root, "23.1std.1", edition)
    backend = Mock()
    commands = []

    def run_command(command, **kwargs):
        commands.append(command)
        report = next(arg.removeprefix("--report-file=spd:") for arg in command
                      if arg.startswith("--report-file=spd:"))
        Path(report).write_text('<simPackage/>')
        assert kwargs["env"]["QUARTUS_ROOTDIR"] == str(root)

    with (
        patch.object(component, "detect_quartus", return_value=installation),
        patch.object(component, "_run_command", side_effect=run_command),
    ):
        output = component.prepare_component_simulation(
            project_root=tmp_path,
            component_file="example_hw.tcl",
            hdl_toplevel="dut",
            test_module="vip.test",
            rtl_backend=backend,
            simulator="verilator",
            component_parameters={"WIDTH": 32},
            quartus_model_files=(),
            make_ipx=False,
            generate_only=True,
        )

    assert len(commands) == 1
    assert commands[0][0] == str(generator)
    assert f"--component-file={tmp_path / 'example_hw.tcl'}" in commands[0]
    assert "--component-parameter=WIDTH=32" in commands[0]
    assert "--file-set=SIM_VERILOG" in commands[0]
    assert output.is_dir()
    backend.assert_not_called()


@pytest.mark.parametrize("make_ipx", [False, True])
def test_pro_generation_preserves_component_contract(tmp_path, make_ipx):
    """Pro uses the declared component name and retains DUT name and parameters."""
    root = tmp_path / "tools" / "quartus"
    tool_dir = tmp_path / "tools" / "qsys" / "bin"
    for name in ("ip-make-ipx", "ip-deploy", "qsys-generate"):
        make_tool(tool_dir, name)
    installation = QuartusInstallation(root, "26.3.1", "Pro")
    project = tmp_path / "project with spaces"
    project.mkdir()
    source_dir = project / "src"
    source_dir.mkdir()
    source_file = source_dir / "different_filename_hw.tcl"
    source_file.touch()
    rtl = source_dir / "core.sv"
    rtl.write_text("module core; endmodule\n")
    model_dir = root / "eda" / "sim_lib"
    model_dir.mkdir(parents=True)
    model_file = model_dir / "220model.v"
    model_file.write_text("module vendor_model; endmodule\n")
    search_path = project / "dependencies.ipx"
    log_path = project / "logs" / "ip_generate.log"
    backend = Mock()
    commands = []
    generated_dir = None

    def run_command(command, **kwargs):
        nonlocal generated_dir
        commands.append(command)
        assert kwargs["env"]["QUARTUS_ROOTDIR"] == str(root)
        tool = Path(command[0]).name
        if tool == "ip-make-ipx":
            catalog = Path(next(arg.split("=", 1)[1] for arg in command if arg.startswith("--output=")))
            generated_dir = catalog.parent
            library = ET.Element("library")
            ET.SubElement(library, "component", name="DeclaredComponent", file=str(source_file))
            ET.ElementTree(library).write(catalog.parent / "hw_components.iipx")
            catalog.write_text('<library><path path="hw_components.iipx"/></library>')
        elif tool == "ip-deploy":
            assert kwargs["cwd"] == project
            assert "--component-name=DeclaredComponent" in command
            assert "--output-name=dut" in command
            assert "--instance-name=dut" in command
            assert "--component-parameter=WIDTH=32" in command
            assert "--part=example-part" in command
            assert any(str(search_path) in arg for arg in command)
            (generated_dir / "dut.ip").touch()
        else:
            assert tool == "qsys-generate"
            assert "--simulation=VERILOG" in command
            assert "--part=example-part" in command
            sim_dir = generated_dir / "dut" / "sim"
            sim_dir.mkdir(parents=True)
            (sim_dir / "core.sv").write_bytes(rtl.read_bytes())
            (sim_dir / "dut.v").write_text("module dut; core core_inst(); endmodule\n")
            (sim_dir / "mentor_model.sv").write_text("module mentor_model; endmodule\n")
            (sim_dir / "dut.spd").write_text(
                '<simPackage><file path="core.sv"/>'
                '<file path="mentor_model.sv" simulator="modelsim"/>'
                '<file path="unused_model.sv" simulator="vcs"/>'
                '<file path="dut.v"/></simPackage>'
            )

    with (
        patch.object(component, "detect_quartus", return_value=installation),
        patch.object(component, "_run_command", side_effect=run_command),
    ):
        component.prepare_component_simulation(
            project_root=project,
            component_file=source_file,
            hdl_toplevel="dut",
            test_module="vip.test",
            rtl_backend=backend,
            simulator="questa",
            sources=[source_dir],
            component_parameters={"WIDTH": 32},
            project_directory=project,
            part="example-part",
            quartus_model_files=("220model.v",),
            make_ipx=make_ipx,
            ip_search_paths=[search_path],
            ip_generate_log=log_path,
            retain_generated=True,
            apply_simulation_fixes=False,
        )

    assert [Path(command[0]).name for command in commands] == [
        "ip-make-ipx", "ip-deploy", "qsys-generate",
    ]
    args = backend.call_args.kwargs
    assert args["hdl_toplevel"] == "dut"
    sim_dir = generated_dir / "dut" / "sim"
    assert args["sources"] == [
        model_file, rtl, sim_dir / "mentor_model.sv", sim_dir / "dut.v",
    ]
    assert not (generated_dir / "dut" / "sim" / "core.sv").exists()
    assert "Quartus Pro 26.3.1" in log_path.read_text()


def test_spd_references_use_their_own_directory(tmp_path):
    """Read only referenced files, in manifest order, without duplicate HDL."""
    child = tmp_path / "child"
    child.mkdir()
    (child / "child.spd").write_text('<simPackage><file path="core.sv"/></simPackage>')
    parent = tmp_path / "top.spd"
    parent.write_text(
        '<simPackage><file path="child/child.spd"/>'
        '<file path="child/core.sv"/><file path="top.sv"/></simPackage>'
    )
    assert component._spd_hdl_sources(parent) == [child / "core.sv", tmp_path / "top.sv"]


def test_component_catalog_matches_file_not_filename(tmp_path):
    """Only the explicitly requested Tcl component gets search precedence."""
    source = tmp_path / "module_hw.tcl"
    ipx = tmp_path / "components.ipx"
    ipx.write_text(
        '<library><component name="Wrong" file="other_hw.tcl"/>'
        '<component name="Right" file="module_hw.tcl"/></library>'
    )
    name, selected = component._component_catalog(source, ipx, tmp_path)
    assert name == "Right"
    entries = ET.parse(selected).getroot().findall("component")
    assert len(entries) == 1
    assert entries[0].attrib["file"] == str(source)


def test_component_catalog_follows_pro_indexes(tmp_path):
    """Resolve files relative to their own index and stop repeated/cyclic links."""
    source = tmp_path / "src" / "component_hw.tcl"
    nested = tmp_path / "catalogs"
    nested.mkdir()
    ipx = tmp_path / "components.ipx"
    ipx.write_text(
        '<library><path path="catalogs/hw_components.iipx"/>'
        '<path path="catalogs/hw_components.iipx"/></library>'
    )
    (nested / "hw_components.iipx").write_text(
        '<library><path path="../components.ipx"/>'
        '<component name="NativePro" file="../src/component_hw.tcl"/></library>'
    )
    name, selected = component._component_catalog(source, ipx, tmp_path)
    assert name == "NativePro"
    assert ET.parse(selected).getroot().find("component").attrib["file"] == str(source)
    assert len(list(component._catalog_components(ipx))) == 1
