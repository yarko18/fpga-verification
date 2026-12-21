"""Simulator-specific HDL selection from Quartus simulation manifests."""

import pytest

from fpga_verification.altera.quartus.component import _spd_hdl_sources


@pytest.fixture
def spd(tmp_path):
    path = tmp_path / "component.spd"
    path.write_text('''<simPackage>
        <file path="common_pkg.sv" />
        <file path="mentor/core.sv" simulator="modelsim" />
        <file path="aldec/core.sv" simulator="riviera" />
        <file path="cadence/core.sv" simulator="ncsim" />
        <file path="synopsys/core.sv" simulator="vcs" />
        <file path="questa/helper.sv" simulator="questa" />
        <file path="plain.v" simulator="" />
        <file path="init.hex" />
        <file path="foreign.vhd" />
        <file path="wrapper.v" />
    </simPackage>''')
    return path


@pytest.mark.parametrize("simulator", ["questa", "modelsim"])
def test_questa_keeps_common_and_mentor_hdl_in_manifest_order(spd, simulator):
    assert _spd_hdl_sources(spd, simulator=simulator) == [
        spd.parent / name for name in (
            "common_pkg.sv", "mentor/core.sv", "questa/helper.sv", "plain.v", "wrapper.v"
        )
    ]


@pytest.mark.parametrize("simulator", [None, "verilator", "icarus"])
def test_existing_selection_is_unchanged_for_other_callers(spd, simulator):
    expected = [
        spd.parent / name for name in (
            "common_pkg.sv", "mentor/core.sv", "aldec/core.sv", "cadence/core.sv",
            "synopsys/core.sv", "questa/helper.sv", "plain.v", "wrapper.v",
        )
    ]
    assert _spd_hdl_sources(spd, simulator=simulator) == expected
    assert _spd_hdl_sources(spd) == expected


def test_questa_accepts_plain_component_manifest(tmp_path):
    spd = tmp_path / "plain.spd"
    spd.write_text('<simPackage><file path="endianity_swap.sv" /></simPackage>')
    assert _spd_hdl_sources(spd, simulator="questa") == [tmp_path / "endianity_swap.sv"]


def test_nested_pro_manifests_select_mentor_sources(tmp_path):
    """Filter child references and HDL variants before resolving their paths."""
    child = tmp_path / "child"
    child.mkdir()
    (child / "core.spd").write_text('''<simPackage>
        <file path="mentor/pkg.sv" simulator="modelsim" />
        <file path="cadence/pkg.sv" simulator="ncsim" />
        <file path="mentor/core.sv" simulator="modelsim" />
        <file path="../top.spd" />
    </simPackage>''')
    spd = tmp_path / "top.spd"
    spd.write_text('''<simPackage>
        <file path="absent.spd" simulator="vcs" />
        <file path="child/core.spd" simulator="modelsim" />
        <file path="child/core.spd" />
        <file path="child/mentor/pkg.sv" simulator="modelsim" />
        <file path="wrapper.v" />
    </simPackage>''')
    assert _spd_hdl_sources(spd, simulator="questa") == [
        child / "mentor/pkg.sv", child / "mentor/core.sv", tmp_path / "wrapper.v",
    ]
