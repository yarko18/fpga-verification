# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Offline reports preserve coverage semantics and matrix artifact identity."""

import json

import pytest

from fpga_verification.sim.coverage_report import write_coverage_html


_XML = '''<top abs_name="top" size="6" coverage="3" cover_percentage="50">
  <device abs_name="top.device" size="6" coverage="3" cover_percentage="50">
    <data abs_name="top.device.data" size="6" coverage="3" cover_percentage="50"
          weight="3" at_least="2" kind="CoverPoint" unit="packets"
          description="Accepted &lt;data&gt; &amp; checked payloads.">
      <bin0 bin="&lt;script&gt;bad()&lt;/script&gt;" hits="1"/>
      <bin1 bin="complete" hits="2"/>
    </data>
  </device>
</top>'''


def _report(path, content=_XML):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content)
    return path


def test_weighted_report(tmp_path):
    """Two bins with weight three are not six bins; hit thresholds matter."""
    xml = _report(tmp_path / "coverage.xml")
    html = write_coverage_html(xml).read_text()
    assert "3 / 6" in html
    assert "1 / 2" in html
    assert "packets" in html
    assert "Accepted &lt;data&gt; &amp; checked payloads." in html
    assert "<script>bad()</script>" not in html
    assert 'src="https://' not in html
    assert 'href="https://' not in html


def test_matrix_states_and_unrelated_artifacts(tmp_path):
    """SKIP, missing artifacts and measured zero coverage remain distinct."""
    xml = _report(tmp_path / "coverage.xml")
    directory = tmp_path / "coverage" / "matrix"
    _report(directory / "aaaa.xml")
    _report(directory / "bbbb.xml", _XML.replace('coverage="3"', 'coverage="0"').replace('hits="2"', 'hits="0"'))
    _report(directory / "dddd.xml")  # stale XML for a skipped configuration
    _report(directory / "ffff.xml")  # not in this run at all
    entries = [
        {"id": "aaaa", "status": "PASS", "coverage": "coverage/matrix/aaaa.xml"},
        {"id": "bbbb", "status": "PASS", "coverage": "coverage/matrix/bbbb.xml"},
        {"id": "cccc", "status": "PASS", "coverage": "coverage/matrix/cccc.xml"},
        {"id": "dddd", "status": "SKIP", "coverage": "coverage/matrix/dddd.xml"},
    ]
    manifest = tmp_path / "matrix-results.json"
    manifest.write_text(json.dumps(entries))
    html = write_coverage_html(xml, matrix_results=manifest).read_text()
    assert "Zero coverage" in html
    assert "Missing XML" in html
    assert "All tests skipped" in html
    assert "ffff" not in html
    assert "Legacy manifest" not in html


def test_replaced_artifacts(tmp_path):
    """A configuration ID alone cannot authorize an XML from a later run."""
    xml = _report(tmp_path / "coverage.xml")
    child = _report(tmp_path / "child.xml")
    manifest = tmp_path / "matrix-results.json"
    manifest.write_text(json.dumps([{
        "id": "aaaa", "status": "PASS", "coverage": child.name,
        "coverage_sha256": "0" * 64,
    }]))
    html = write_coverage_html(xml, matrix_results=manifest).read_text()
    assert "XML differs from the recorded run" in html
    xml.with_suffix(".json").write_text(json.dumps({
        "matrix_results": manifest.name, "matrix_results_sha256": "0" * 64,
    }))
    html = write_coverage_html(xml).read_text()
    assert "Configuration comparison omitted" in html


def test_no_measurement(tmp_path):
    """An all-skipped matrix has statuses, not a fictional 0% result."""
    manifest = tmp_path / "matrix-results.json"
    manifest.write_text(json.dumps([{"id": "aaaa", "status": "SKIP", "coverage": None}]))
    output = write_coverage_html(None, tmp_path / "report.html", matrix_results=manifest)
    html = output.read_text()
    assert "No merged coverage measurement" in html
    assert "All tests skipped" in html
    assert "Zero coverage" not in html


def test_covercheck_outcomes(tmp_path):
    """A FAIL hit invalidates a check; it is not a covered success bin."""
    xml = _report(tmp_path / "coverage.xml", '''
      <top abs_name="top" size="5" coverage="0" cover_percentage="0">
        <check abs_name="top.check" size="5" coverage="0" cover_percentage="0"
               kind="CoverCheck" weight="5" at_least="2" unit="checks">
          <bin0 bin="PASS" hits="3"/><bin1 bin="FAIL" hits="1"/>
        </check>
      </top>''')
    html = write_coverage_html(xml).read_text()
    assert "Check failed or PASS threshold not reached" in html
    assert "any failure invalidates this check" in html
    assert "0 / 0" in html  # no ordinary bins


def test_unknown_units_and_output_path(tmp_path):
    """Legacy XML has explicit unknown units and cannot be overwritten by HTML."""
    xml = _report(tmp_path / "coverage.xml", _XML.replace(' unit="packets"', ''))
    assert "unit not declared" in write_coverage_html(xml).read_text()
    with pytest.raises(ValueError, match="overwrite"):
        write_coverage_html(xml, xml)
    assert xml.read_text().startswith("<top")
