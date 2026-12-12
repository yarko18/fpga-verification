# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Portable, offline HTML reports for functional coverage XML and matrix results."""

from __future__ import annotations

import argparse
from dataclasses import dataclass
import hashlib
from html import escape
import json
from pathlib import Path
import xml.etree.ElementTree as ET


def _text(value) -> str:
    return escape(str(value), quote=True)


def _totals(element: ET.Element) -> tuple[int, int]:
    if "size" in element.attrib:
        return int(element.get("coverage", "0")), int(element.attrib["size"])
    totals = [_totals(child) for child in element if "hits" not in child.attrib]
    return sum(value[0] for value in totals), sum(value[1] for value in totals)


def _percentage(element: ET.Element) -> str:
    covered, total = _totals(element)
    return f"{100 * covered / total:.1f}%" if total else "N/A"


def _bins(element: ET.Element) -> list[ET.Element]:
    return [child for child in element if "hits" in child.attrib]


def _name(element: ET.Element) -> str:
    return element.get("abs_name", element.tag)


def recalculate_totals(element: ET.Element) -> None:
    """Recompute known primitives and parent scores from merged bin hits.

    CoverCheck FAIL observations invalidate the check, unlike ordinary bins.
    Legacy leaves without a declared kind retain their exported totals.
    """
    children = [child for child in element if "hits" not in child.attrib]
    for child in children:
        recalculate_totals(child)
    kind = element.get("kind")
    bins = _bins(element)
    if kind in {"CoverPoint", "CoverCross", "CoverCheck"}:
        weight = int(element.get("weight", "1"))
        threshold = int(element.get("at_least", "1"))
        if kind == "CoverCheck":
            hits = {child.get("bin"): int(child.attrib["hits"]) for child in bins}
            size = weight
            covered = weight if hits.get("PASS", 0) >= threshold and hits.get("FAIL", 0) == 0 else 0
        else:
            size = weight * len(bins)
            covered = weight * sum(int(child.attrib["hits"]) >= threshold for child in bins)
    elif bins or not children:
        return
    else:
        covered, size = 0, 0
    for child in children:
        child_covered, child_size = _totals(child)
        covered += child_covered
        size += child_size
    element.set("coverage", str(covered))
    element.set("size", str(size))
    element.set("cover_percentage", str(round(100 * covered / size, 2) if size else 0))


def _json(path: Path) -> dict:
    if not path.is_file():
        return {}
    result = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(result, dict):
        raise ValueError(f"Expected a coverage metadata object in {path}")
    return result


@dataclass
class CoverageDocument:
    path: Path
    root: ET.Element
    policy: dict

    @classmethod
    def read(cls, path: str | Path) -> CoverageDocument:
        path = Path(path).resolve()
        policy = _json(path.with_suffix(".json"))
        root = ET.parse(path).getroot()
        for element in root.iter():
            details = policy.get("points", {}).get(_name(element), {})
            for key in ("unit", "description", "kind"):
                if key in details:
                    element.set(key, str(details[key]))
        recalculate_totals(root)
        return cls(path, root, policy)

    @property
    def points(self) -> dict[str, ET.Element]:
        return {_name(element): element for element in self.root.iter() if _bins(element)}


def _table(headers, rows) -> str:
    header = "".join(f"<th>{_text(value)}</th>" for value in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{_text(value)}</td>" for value in row) + "</tr>"
        for row in rows
    )
    return f'<div class="scroll"><table><thead><tr>{header}</tr></thead><tbody>{body}</tbody></table></div>'


def _is_check(point: ET.Element) -> bool:
    if "kind" in point.attrib:
        return point.get("kind") == "CoverCheck"
    # Older cocotb-coverage XML omits the primitive type. A check has two
    # outcomes but only one weighted goal, unlike a two-bin CoverPoint.
    return (
        {child.get("bin") for child in _bins(point)} == {"PASS", "FAIL"}
        and int(point.get("size", "0")) == int(point.get("weight", "1"))
        and int(point.get("weight", "1")) > 0
    )


def _bin_rows(point: ET.Element):
    threshold = int(point.get("at_least", "1"))
    for child in _bins(point):
        label = child.get("bin", child.tag)
        hits = int(child.attrib["hits"])
        if _is_check(point) and label == "FAIL":
            required = "0 (any failure invalidates this check)"
            status = "Failed" if hits else "No failures observed"
        else:
            required = str(threshold)
            status = "Covered" if hits >= threshold else "Uncovered"
        yield label, hits, required, status


def _uncovered_rows(document: CoverageDocument):
    for name, point in document.points.items():
        if _is_check(point):
            if _totals(point)[0] < _totals(point)[1]:
                yield name, "Check failed or PASS threshold not reached", "", ""
            continue
        for label, hits, required, status in _bin_rows(point):
            if status == "Uncovered":
                yield name, label, hits, required


def _tree(element: ET.Element, *, depth: int = 0) -> str:
    if "hits" in element.attrib:
        return ""
    covered, total = _totals(element)
    missing = covered < total
    opened = " open" if depth < 2 or missing else ""
    state = "missing" if missing else "covered"
    label = _name(element)
    parts = [
        f'<details class="node {state}" data-name="{_text(label.lower())}"{opened}>',
        f'<summary>{_text(element.tag)} <span>{_percentage(element)} · '
        f'{covered}/{total} weighted points</span></summary>',
    ]
    if _bins(element):
        unit = element.get("unit", "samples (unit not declared)")
        description = element.get("description", "No sampling description declared.")
        parts.append(f'<p class="muted">{_text(label)}</p>')
        parts.append(f'<p>Hits count <strong>{_text(unit)}</strong>. {_text(description)}</p>')
        parts.append(
            f'<p class="muted">Weight: {_text(element.get("weight", "1"))}. '
            f'Hit threshold: {_text(element.get("at_least", "1"))}. '
            'Repeated hits do not mean distinct tests.</p>'
        )
        if _is_check(element):
            parts.append('<p>A check is covered only when its PASS threshold is met and FAIL has no hits.</p>')
        parts.append(_table(("Bin / outcome", "Hits", "Required hits", "Status"), _bin_rows(element)))
    else:
        parts.extend(_tree(child, depth=depth + 1) for child in element)
    parts.append("</details>")
    return "".join(parts)


def _matrix_entries(path: Path) -> list[dict]:
    entries = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(entries, list) or any(not isinstance(row, dict) for row in entries):
        raise ValueError(f"Expected a matrix result list in {path}")
    return entries


def _configuration_document(entry: dict, directory: Path):
    status = entry.get("status", "UNKNOWN")
    if status == "SKIP":
        return "All tests skipped", None
    if status != "PASS":
        return f"No successful coverage report ({status})", None
    if "coverage" in entry:
        filename = entry["coverage"]
        if not filename:
            return "No coverage XML recorded", None
        path = directory / filename
    else:
        # Legacy manifests have no artifact paths. Only consider IDs listed in
        # the supplied manifest; never glob a directory containing old reports.
        config_id = str(entry.get("id", ""))
        if not config_id or any(char not in "0123456789abcdef" for char in config_id):
            return "Invalid configuration ID", None
        path = directory / "coverage" / "matrix" / f"{config_id}.xml"
    if not path.is_file():
        return "Missing XML", None
    digest = entry.get("coverage_sha256")
    if digest and hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        return "XML differs from the recorded run", None
    try:
        document = CoverageDocument.read(path)
    except (OSError, ValueError, ET.ParseError) as error:
        return f"Unreadable XML: {error}", None
    covered, total = _totals(document.root)
    if not total:
        return "No declared coverage goals", document
    return ("Zero coverage" if covered == 0 else "Coverage collected"), document


def _matrix_section(path: Path, document: CoverageDocument | None) -> str:
    if not path.is_file():
        return '<h2>Matrix configurations</h2><p class="warning">Matrix results file is missing.</p>'
    if document is not None:
        expected = document.policy.get("matrix_results_sha256")
        if expected and hashlib.sha256(path.read_bytes()).hexdigest() != expected:
            return ('<h2>Matrix configurations</h2><p class="warning">The matrix manifest '
                    'differs from the one used to merge this XML. Configuration comparison omitted.</p>')
    entries = _matrix_entries(path)
    loaded = [_configuration_document(entry, path.parent) for entry in entries]
    keys = list(dict.fromkeys(key for entry in entries for key in entry.get("config", {})))
    rows = []
    for entry, (state, item) in zip(entries, loaded):
        test_counts = {}
        for test in entry.get("tests", ()):
            status = test.get("status", "UNKNOWN")
            test_counts[status] = test_counts.get(status, 0) + 1
        counts = ", ".join(f"{key}={value}" for key, value in test_counts.items()) or "Not recorded"
        rows.append((
            entry.get("id", ""), entry.get("status", ""), counts, state,
            _percentage(item.root) if item else "—",
            *(entry.get("config", {}).get(key, "") for key in keys),
        ))
    parts = [
        '<h2>Matrix configurations</h2><p>Each XML accumulates the tests executed in '
        'one build configuration. A skipped configuration has no coverage measurement.</p>',
        '<p>A single build usually observes only one value of each build parameter '
        'and runs a subset of scenarios. A lower percentage here is expected; '
        'the merged report measures the declared goals across the suite.</p>',
        _table(("ID", "Job status", "Test runs", "Coverage state", "Coverage", *keys), rows),
    ]
    if any("coverage" not in entry for entry in entries):
        parts.append('<p class="warning">Legacy manifest: report freshness cannot be verified. '
                     'Only listed PASS configurations are included.</p>')
    names = list(dict.fromkeys(
        [*(document.points if document else ()),
         *(name for _, item in loaded if item for name in item.points)]
    ))
    if names:
        parts.append('<h3>Coverpoints by configuration</h3><div class="scroll"><table><thead><tr><th>Coverpoint</th>')
        parts.extend(f'<th>{_text(entry.get("id", ""))}</th>' for entry in entries)
        parts.append('</tr></thead><tbody>')
        for name in names:
            parts.append(f'<tr><th>{_text(name)}</th>')
            for state, item in loaded:
                point = item.points.get(name) if item else None
                if point is None:
                    reason = "Not declared in this report" if item else state
                    parts.append(f'<td class="absent" title="{_text(reason)}">—</td>')
                else:
                    covered, total = _totals(point)
                    if not total:
                        parts.append('<td class="absent" title="No weighted goals">N/A</td>')
                        continue
                    percent = 100 * covered / total
                    parts.append(
                        f'<td style="background:hsl({percent * 1.2:.1f} 65% 90%)" '
                        f'title="{covered}/{total} weighted points">{_percentage(point)}</td>'
                    )
            parts.append('</tr>')
        parts.append('</tbody></table></div>')
    return "".join(parts)


_STYLE = """
*{box-sizing:border-box}body{font:15px system-ui,sans-serif;max-width:1300px;margin:32px auto;padding:0 20px;color:#182230;background:#f7f8fa}
h1{margin-bottom:8px}h2{margin-top:32px}.muted{color:#596579}.warning{border-left:4px solid #ba7300;padding:12px;background:#fff3d6}
.cards{display:flex;flex-wrap:wrap;gap:14px;margin:20px 0}.card{background:white;border:1px solid #dfe4eb;border-radius:8px;padding:18px;flex:1;min-width:190px}.card strong{display:block;font-size:26px}
table{width:100%;border-collapse:collapse;background:white;font-size:14px}td,th{padding:9px 12px;border:1px solid #e4e8ee;text-align:left}th{background:#edf1f5}
.scroll{overflow-x:auto;margin:12px 0}.scroll td{white-space:nowrap}details{margin:8px 0;padding:12px;background:white;border:1px solid #dfe4eb;border-radius:8px}details details{margin-left:14px}
summary{cursor:pointer;overflow-wrap:anywhere;font-weight:600}summary span{font-weight:400;color:#596579;margin-left:12px}.absent{color:#777;background:#eee}
.controls{position:sticky;top:0;padding:12px;background:#edf1f5;display:flex;flex-wrap:wrap;gap:12px;z-index:1}input[type=search]{padding:7px;min-width:260px}button{padding:7px;cursor:pointer}[hidden]{display:none!important}
"""
_SCRIPT = """
const search=document.querySelector('#search');const missing=document.querySelector('#missing');
function filter(){document.querySelectorAll('#tree .node').forEach(n=>{const match=n.dataset.name.includes(search.value.toLowerCase());const child=Array.from(n.querySelectorAll('.node')).some(c=>c.dataset.name.includes(search.value.toLowerCase())&&(!missing.checked||c.classList.contains('missing')));n.hidden=!(match||child)||(missing.checked&&!n.classList.contains('missing'));if(search.value&&!n.hidden)n.open=true;});}
if(search){search.addEventListener('input',filter);missing.addEventListener('change',filter);document.querySelector('#expand').addEventListener('click',()=>document.querySelectorAll('#tree details').forEach(n=>n.open=true));document.querySelector('#collapse').addEventListener('click',()=>document.querySelectorAll('#tree details').forEach(n=>n.open=false));}
"""


def write_coverage_html(
    report: str | Path | None,
    output: str | Path | None = None,
    *,
    matrix_results: str | Path | None = None,
) -> Path:
    """Render XML without importing cocotb, running simulations, or fetching assets.

    A missing ``report`` is supported for a matrix with no successful coverage
    jobs. Pass its manifest and an output path to show statuses without inventing
    a zero-coverage measurement. Old XML without units is labelled as such.
    """
    document = CoverageDocument.read(report) if report is not None else None
    if output is None:
        if document is None:
            raise ValueError("An output path is required without a coverage XML")
        output = document.path.with_suffix(".html")
    output = Path(output).resolve()
    if matrix_results is None and document is not None:
        relative = document.policy.get("matrix_results")
        if relative:
            matrix_results = document.path.parent / relative
    inputs = set()
    if document is not None:
        inputs.update((document.path, document.path.with_suffix(".json")))
    if matrix_results is not None:
        inputs.add(Path(matrix_results).resolve())
    if output in inputs:
        raise ValueError("HTML output must not overwrite a coverage input")
    parts = ['<h1>Functional coverage</h1>',
             '<p>Coverage measures the goals declared by the testbench. It is not '
             'RTL code coverage or a percentage of all possible IP functionality.</p>']
    if document is None:
        parts.append('<p class="warning">No merged coverage measurement is available for this run.</p>')
    else:
        covered, total = _totals(document.root)
        points = list(document.points.values())
        ordinary = [point for point in points if not _is_check(point)]
        bin_count = sum(len(_bins(point)) for point in ordinary)
        covered_bins = sum(row[3] == "Covered" for point in ordinary for row in _bin_rows(point))
        checks = [point for point in points if _is_check(point)]
        parts.append(f'<p class="muted">{_text(document.path.name)}</p><div class="cards">')
        for label, value in (
            ("Weighted coverage", _percentage(document.root)),
            ("Weighted points", f"{covered} / {total}"),
            ("Covered bins (excluding checks)", f"{covered_bins} / {bin_count}"),
            ("Coverage checks", str(len(checks))),
        ):
            parts.append(f'<div class="card">{_text(label)}<strong>{_text(value)}</strong></div>')
        parts.append('</div><p>Each covered bin contributes its coverpoint weight after '
                     'reaching the hit threshold. Check outcomes follow their own PASS/FAIL rule.</p>')
        requirements = document.policy.get("requirements", {})
        if requirements:
            parts.append('<h2>Declared minimum coverage</h2>')
            parts.append(_table(("Scope", "Minimum"), ((name, f"{value}%") for name, value in requirements.items())))
            parts.append('<p>A minimum of 0% does not require coverage closure. '
                         'This page displays the declared policy; it does not change run results.</p>')
        parts.append('<h2>Uncovered goals</h2>')
        missing_rows = list(_uncovered_rows(document))
        parts.append(_table(("Coverpoint", "Bin / reason", "Hits", "Required"), missing_rows)
                     if missing_rows else '<p>All declared goals are covered.</p>')
    if matrix_results is not None:
        parts.append(_matrix_section(Path(matrix_results).resolve(), document))
    if document is not None:
        parts.extend((
            '<h2>Coverage tree</h2><div class="controls"><input id="search" type="search" '
            'aria-label="Search coverpoints" placeholder="Search coverpoints">'
            '<label><input id="missing" type="checkbox"> Uncovered only</label>'
            '<button id="expand">Expand all</button><button id="collapse">Collapse all</button></div>',
            '<div id="tree">', _tree(document.root), '</div>',
        ))
    html = ('<!doctype html><html lang="en"><head><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1">'
            '<title>Functional coverage report</title><style>' + _STYLE
            + '</style></head><body>' + ''.join(parts) + '<script>' + _SCRIPT
            + '</script></body></html>')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(html, encoding="utf-8")
    return output


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("xml", type=Path, help="Functional coverage XML")
    parser.add_argument("-o", "--output", type=Path, help="HTML path; defaults to the XML basename")
    parser.add_argument("--matrix-results", type=Path, help="Result manifest for this run; never scans XML directories")
    args = parser.parse_args(argv)
    try:
        output = write_coverage_html(args.xml, args.output, matrix_results=args.matrix_results)
    except (OSError, ValueError, ET.ParseError) as error:
        parser.error(str(error))
    print(f"Functional coverage HTML: {output}")


if __name__ == "__main__":
    main()
