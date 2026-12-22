# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

import json
from dataclasses import dataclass

import pytest

from fpga_verification.sim import ComponentConfig, hdl_parameter
from fpga_verification.sim._matrix_planning import (
    MatrixStatus,
    MatrixTest,
    MatrixTestResult,
    build_matrix_plan,
)
from fpga_verification.sim._matrix_reporting import (
    ProgressReporter,
    print_summary,
    write_results,
)


@dataclass(frozen=True)
class _Config(ComponentConfig):
    width: int = hdl_parameter(8, name="WIDTH")


def _failed_plan():
    plan = build_matrix_plan(_Config(), [MatrixTest("matrix_tests.test_smoke")])
    job = plan.jobs[0]
    job.status = MatrixStatus.FAIL
    job.log_path = "logs/matrix_failures/12345678/simulation.log"
    job.results = [
        MatrixTestResult(
            "matrix_tests.test_smoke",
            MatrixStatus.FAIL,
            real_time_s=0.5,
            sim_time_ns=30.0,
        )
    ]
    return plan


def test_matrix_results_are_compact_and_keep_config_as_the_last_field(tmp_path):
    plan = _failed_plan()
    job = plan.jobs[0]

    result = json.loads(write_results(tmp_path, plan).read_text(encoding="utf-8"))

    assert result == [
        {
            "id": job.config_id,
            "status": "FAIL",
            "log": "logs/matrix_failures/12345678/simulation.log",
            "sim_time_ns": 30.0,
            "real_time_s": 0.5,
            "config": {"width": 8},
        }
    ]
    assert list(result[0]) == [
        "id",
        "status",
        "log",
        "sim_time_ns",
        "real_time_s",
        "config",
    ]


def test_summary_reports_test_totals_and_failed_configuration(capsys):
    plan = _failed_plan()

    print_summary(plan, elapsed=1.25)

    output = capsys.readouterr().out
    assert "matrix_tests.test_smoke" in output
    assert "Test runs: 1 total | PASS=0 FAIL=1 ERROR=0 SKIP=0" in output
    assert (
        "Build configurations: 1 total | 1 completed with tests | "
        "0 all tests skipped | 0 with errors"
    ) in output
    assert f"{plan.jobs[0].config_id}: matrix_tests.test_smoke" in output
    assert "width=8" in output


@pytest.mark.parametrize("simulator", ["verilator", "questa"])
def test_summary_reports_the_random_seed_of_a_failed_configuration(
    tmp_path, capsys, simulator
):
    plan = _failed_plan()
    failure_dir = tmp_path / "logs" / "matrix_failures" / "12345678"
    build_dir = failure_dir / f"sim_build_{simulator}"
    build_dir.mkdir(parents=True)
    (build_dir / "results.xml").write_text(
        '<?xml version="1.0"?>\n'
        "<testsuites>\n"
        '  <testsuite name="all">\n'
        '    <property name="random_seed" value="1796220867" />\n'
        "  </testsuite>\n"
        "</testsuites>\n",
        encoding="utf-8",
    )

    print_summary(
        plan,
        elapsed=1.25,
        project_root=tmp_path,
        simulator=simulator,
    )

    output = capsys.readouterr().out
    assert (
        "    random seed: 1796220867 (rerun with: --seed 1796220867)" in output
    )


def test_summary_without_project_root_keeps_the_old_failure_output(capsys):
    plan = _failed_plan()

    print_summary(plan, elapsed=1.25)

    output = capsys.readouterr().out
    assert "random seed" not in output


def test_progress_reports_completed_configs_and_runs(capsys):
    plan = _failed_plan()
    job = plan.jobs[0]
    job.wall_time_s = 0.25

    ProgressReporter(plan).report(job)

    assert capsys.readouterr().out == (
        f"[completed configs 1/1 | test runs 1/1] {job.config_id} | job=FAIL | "
        "tests: PASS=0 FAIL=1 ERROR=0 SKIP=0 | 0.25s\n"
    )


@pytest.mark.parametrize(
    "job_status, test_status, expected_counts, expected_configs",
    [
        (
            MatrixStatus.PASS, MatrixStatus.PASS,
            "PASS=1 FAIL=0 ERROR=0 SKIP=1",
            "1 completed with tests | 0 all tests skipped | 0 with errors",
        ),
        (
            MatrixStatus.FAIL, MatrixStatus.FAIL,
            "PASS=0 FAIL=1 ERROR=0 SKIP=1",
            "1 completed with tests | 0 all tests skipped | 0 with errors",
        ),
        (
            MatrixStatus.SKIP, MatrixStatus.SKIP,
            "PASS=0 FAIL=0 ERROR=0 SKIP=2",
            "0 completed with tests | 1 all tests skipped | 0 with errors",
        ),
        (
            MatrixStatus.ERROR, MatrixStatus.PASS,
            "PASS=1 FAIL=0 ERROR=0 SKIP=1",
            "0 completed with tests | 0 all tests skipped | 1 with errors",
        ),
    ],
)
def test_summary_separates_runs_from_configs(
    capsys, job_status, test_status, expected_counts, expected_configs,
):
    """Keep test outcomes separate from job completion, skips, and later errors."""
    plan = build_matrix_plan(
        _Config(),
        [MatrixTest("matrix_tests.active"), MatrixTest("matrix_tests.disabled")],
    )
    job = plan.jobs[0]
    job.status = job_status
    job.results = [
        MatrixTestResult("matrix_tests.active", test_status),
        MatrixTestResult("matrix_tests.disabled", MatrixStatus.SKIP),
    ]

    print_summary(plan, elapsed=1.25)
    ProgressReporter(plan).report(job)

    output = capsys.readouterr().out
    assert f"Test runs: 2 total | {expected_counts}" in output
    assert f"Build configurations: 1 total | {expected_configs}" in output
    assert f"{job.config_id} | job={job_status} | tests: {expected_counts}" in output


def test_coverage_manifest_records_current_artifacts(tmp_path):
    """Manifest records test outcomes and XML identity only for successful jobs."""
    import hashlib

    plan = _failed_plan()
    job = plan.jobs[0]
    job.status = MatrixStatus.PASS
    job.results[0].status = MatrixStatus.PASS
    report = tmp_path / "logs/coverage/matrix" / f"{job.config_id}.xml"
    report.parent.mkdir(parents=True)
    report.write_text('<top size="0" coverage="0"/>')
    result = json.loads(write_results(tmp_path, plan, functional_coverage=True).read_text())[0]
    assert result["coverage"] == f"coverage/matrix/{job.config_id}.xml"
    assert result["coverage_sha256"] == hashlib.sha256(report.read_bytes()).hexdigest()
    assert result["tests"] == [{"name": job.tests[0], "status": "PASS"}]
    assert list(result)[-1] == "config"
    job.status = MatrixStatus.SKIP
    result = json.loads(write_results(tmp_path, plan, functional_coverage=True).read_text())[0]
    assert result["coverage"] is None
    assert result["coverage_sha256"] is None
