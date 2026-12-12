# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import json
import threading
from dataclasses import dataclass
from pathlib import Path

import pytest

from fpga_verification.sim import ComponentConfig, hdl_parameter
from fpga_verification.sim._matrix_execution import (
    MATRIX_ARTIFACT_ROOT_ENV,
    MATRIX_CONFIG_ENV,
    MATRIX_TESTS_ENV,
    ExecutionContext,
    _child_environment,
    _read_results,
    _run_jobs,
    execute_job,
    matrix_artifact_root,
    resolve_matrix_config,
    run_matrix,
)
from fpga_verification.sim.coverage import (
    FUNCTIONAL_COVERAGE_DEFER_ENV,
    FUNCTIONAL_COVERAGE_ENV,
    FUNCTIONAL_COVERAGE_FILE_ENV,
)
from fpga_verification.sim._matrix_processes import ProcessRegistry
from fpga_verification.sim._matrix_planning import (
    MatrixJob,
    MatrixPlan,
    MatrixStatus,
    MatrixTest,
    MatrixTestResult,
)


@dataclass(frozen=True)
class _Config(ComponentConfig):
    width: int = hdl_parameter(8, name="WIDTH")


def _context(tmp_path):
    script = tmp_path / "run_test.py"
    script.write_text("# fake runner\n", encoding="utf-8")
    return ExecutionContext(tmp_path, script, "verilator")


class _FakeProcess:
    pid = 12345

    def __init__(self, returncode=0):
        self._planned_returncode = returncode
        self.returncode = None

    def poll(self):
        return self.returncode

    def wait(self, timeout=None):
        self.returncode = self._planned_returncode
        return self.returncode

    def terminate(self):
        self.returncode = -15

    def kill(self):
        self.returncode = -9


def _pass_job(job):
    job.status = MatrixStatus.PASS
    job.results = [
        MatrixTestResult(name, MatrixStatus.PASS)
        for name in job.tests
    ]


def _plan(job_count):
    jobs = tuple(
        MatrixJob(
            _Config(width=index + 1),
            [f"matrix_tests.test_{index}"],
            f"{index:08d}",
        )
        for index in range(job_count)
    )
    return MatrixPlan(
        jobs=jobs,
        tests=tuple(MatrixTest(job.tests[0]) for job in jobs),
        candidates=job_count,
        legal=job_count,
        selected=job_count,
    )


def test_matrix_selection_does_not_force_skipped_tests(monkeypatch, tmp_path):
    """Carry exact names without inheriting cocotb's forced-test selectors."""
    names = ["vip.test_pyuvm.ControlPacketTest", "vip.test_pyuvm.UserPacketTest"]
    job = MatrixJob(_Config(), names, "12345678")
    monkeypatch.setenv("COCOTB_TEST_FILTER", ".*")
    monkeypatch.setenv("COCOTB_TESTCASE", "PerformanceTest")

    environment = _child_environment(job, tmp_path)

    assert json.loads(environment[MATRIX_TESTS_ENV]) == names
    assert "COCOTB_TEST_FILTER" not in environment
    assert "COCOTB_TESTCASE" not in environment


def test_matrix_child_override_is_strictly_restored():
    selected = _Config(width=16)
    restored = resolve_matrix_config(
        _Config(),
        {MATRIX_CONFIG_ENV: json.dumps(selected.to_runtime_dict())},
    )

    assert restored == selected


def test_matrix_artifact_root_defaults_to_project_and_accepts_child_override():
    assert matrix_artifact_root("project", {}) == matrix_artifact_root("project")
    assert matrix_artifact_root(
        "project",
        {MATRIX_ARTIFACT_ROOT_ENV: "work/config"},
    ).as_posix() == "work/config"


def test_xml_results_restore_full_names_and_missing_tests_are_errors(tmp_path):
    results = tmp_path / "results.xml"
    results.write_text(
        """<testsuites><testsuite>"""
        """<testcase classname="vip" name="pass_test" time="0.1" />"""
        """<testcase classname="vip" name="skip_test"><skipped /></testcase>"""
        """</testsuite></testsuites>""",
        encoding="utf-8",
    )

    parsed = _read_results(
        results,
        ["vip.pass_test", "vip.skip_test", "vip.missing_test"],
    )

    assert [result.status for result in parsed] == [
        MatrixStatus.PASS,
        MatrixStatus.SKIP,
        MatrixStatus.ERROR,
    ]


def test_successful_matrix_job_discards_log_and_build(monkeypatch, tmp_path):
    job = MatrixJob(_Config(), ["matrix_tests.test_smoke"], "12345678")

    def fake_subprocess_popen(command, *, env, **kwargs):
        assert "PYTEST_CURRENT_TEST" not in env
        assert env["COCOTB_ANSI_OUTPUT"] == "0"
        assert json.loads(env[MATRIX_TESTS_ENV]) == job.tests
        assert "COCOTB_TEST_FILTER" not in env
        assert "COCOTB_TESTCASE" not in env
        artifact_root = Path(env[MATRIX_ARTIFACT_ROOT_ENV])
        build_dir = artifact_root / "sim_build_verilator"
        build_dir.mkdir(parents=True)
        (build_dir / "results.xml").write_text(
            """<testsuites><testsuite><testcase name="test_smoke" """
            """classname="matrix_tests" time="0.1" sim_time_ns="10" """
            """ratio_time="100" /></testsuite></testsuites>""",
            encoding="utf-8",
        )
        return _FakeProcess(returncode=0)

    monkeypatch.setenv("PYTEST_CURRENT_TEST", "parent.py::test_job (call)")
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.subprocess.Popen",
        fake_subprocess_popen,
    )
    execute_job(job, _context(tmp_path))

    assert job.status is MatrixStatus.PASS
    assert job.log_path is None
    assert not (tmp_path / ".matrix_work").exists()


def test_coverage_matrix_job_preserves_report_before_discard(monkeypatch, tmp_path):
    job = MatrixJob(_Config(), ["matrix_tests.test_smoke"], "12345678")

    def fake_subprocess_popen(command, *, env, **kwargs):
        assert env[FUNCTIONAL_COVERAGE_ENV] == "1"
        assert env[FUNCTIONAL_COVERAGE_DEFER_ENV] == "1"
        report = Path(env[FUNCTIONAL_COVERAGE_FILE_ENV])
        report.parent.mkdir(parents=True)
        report.write_text('<top abs_name="top" cover_percentage="100"/>')
        report.with_suffix(".json").write_text(
            '{"requirements": {"top": 100}}\n'
        )
        build_dir = Path(env[MATRIX_ARTIFACT_ROOT_ENV]) / "sim_build_verilator"
        build_dir.mkdir(parents=True)
        (build_dir / "results.xml").write_text(
            '<testsuites><testsuite><testcase name="test_smoke" '
            'classname="matrix_tests" /></testsuite></testsuites>'
        )
        return _FakeProcess(returncode=0)

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.subprocess.Popen",
        fake_subprocess_popen,
    )
    context = ExecutionContext(
        tmp_path,
        _context(tmp_path).script,
        "verilator",
        functional_coverage=True,
    )

    execute_job(job, context)

    report = tmp_path / "logs/coverage/matrix/12345678.xml"
    assert job.status is MatrixStatus.PASS
    assert report.is_file()
    assert report.with_suffix(".json").is_file()
    assert not (tmp_path / ".matrix_work").exists()


def test_skipped_matrix_job_needs_no_coverage(monkeypatch, tmp_path):
    """Keep SKIP when every case is skipped and no coverage collector ran."""
    job = MatrixJob(_Config(), ["matrix_tests.disabled"], "12345678")

    def fake_subprocess_popen(command, *, env, **kwargs):
        build_dir = Path(env[MATRIX_ARTIFACT_ROOT_ENV]) / "sim_build_verilator"
        build_dir.mkdir(parents=True)
        (build_dir / "results.xml").write_text(
            '<testsuites><testsuite><testcase name="disabled" '
            'classname="matrix_tests"><skipped /></testcase>'
            '</testsuite></testsuites>',
            encoding="utf-8",
        )
        return _FakeProcess(returncode=0)

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.subprocess.Popen",
        fake_subprocess_popen,
    )
    context = ExecutionContext(
        tmp_path, _context(tmp_path).script, "verilator", functional_coverage=True,
    )

    execute_job(job, context)

    assert job.status is MatrixStatus.SKIP
    assert job.error is None
    assert not (tmp_path / ".matrix_work").exists()


@pytest.mark.parametrize("all_skipped", [False, True])
def test_matrix_coverage_excludes_skipped_jobs(monkeypatch, tmp_path, all_skipped):
    """Merge only executed jobs; a fully skipped matrix needs no report."""
    plan = _plan(2)
    for job in plan.jobs:
        _pass_job(job)
    skipped = plan.jobs if all_skipped else plan.jobs[:1]
    for job in skipped:
        job.status = MatrixStatus.SKIP
        job.results = [MatrixTestResult(job.tests[0], MatrixStatus.SKIP)]
    calls = []
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.plan_test_module",
        lambda *args: plan,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution._run_jobs",
        lambda *args, **kwargs: False,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.merge_functional_coverage",
        lambda files, *args, **kwargs: calls.append(files),
    )

    run_matrix(
        project_root=tmp_path,
        baseline=_Config(),
        test_module="matrix_tests",
        script=_context(tmp_path).script,
        functional_coverage=True,
    )

    if all_skipped:
        assert calls == []
    else:
        assert calls == [[tmp_path / "logs/coverage/matrix/00000001.xml"]]


def test_failed_matrix_job_preserves_log_and_config_build(monkeypatch, tmp_path):
    job = MatrixJob(_Config(), ["matrix_tests.test_smoke"], "12345678")
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.subprocess.Popen",
        lambda *args, **kwargs: _FakeProcess(returncode=2),
    )

    execute_job(job, _context(tmp_path))

    failure = tmp_path / "logs" / "matrix_failures" / job.config_id
    assert job.status is MatrixStatus.ERROR
    assert job.log_path == "logs/matrix_failures/12345678/simulation.log"
    assert (failure / "simulation.log").is_file()


def test_worker_pool_runs_matrix_jobs_concurrently(monkeypatch, tmp_path):
    plan = _plan(3)
    barrier = threading.Barrier(2)
    lock = threading.Lock()
    active = 0
    maximum_active = 0

    def fake_execute(job, context):
        nonlocal active, maximum_active
        with lock:
            active += 1
            maximum_active = max(maximum_active, active)
        try:
            if job in plan.jobs[:2]:
                barrier.wait(timeout=1.0)
            _pass_job(job)
        finally:
            with lock:
                active -= 1

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.execute_job",
        fake_execute,
    )

    assert not _run_jobs(plan, _context(tmp_path), jobs=2)
    assert maximum_active == 2
    assert all(job.status is MatrixStatus.PASS for job in plan.jobs)


def test_worker_pool_reports_effective_worker_count(monkeypatch, tmp_path, capsys):
    plan = _plan(2)

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.execute_job",
        lambda job, context: _pass_job(job),
    )

    assert not _run_jobs(plan, _context(tmp_path), jobs=8)
    assert "Matrix execution\n  workers:         2\n" in capsys.readouterr().out


def test_worker_failure_does_not_stop_remaining_jobs(monkeypatch, tmp_path):
    plan = _plan(3)
    completed = []

    def fake_execute(job, context):
        completed.append(job.config_id)
        if job is plan.jobs[0]:
            raise RuntimeError("worker failure")
        _pass_job(job)

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.execute_job",
        fake_execute,
    )

    assert not _run_jobs(plan, _context(tmp_path), jobs=2)
    assert set(completed) == {job.config_id for job in plan.jobs}
    assert plan.jobs[0].status is MatrixStatus.ERROR
    assert all(job.status is MatrixStatus.PASS for job in plan.jobs[1:])


def test_progress_follows_worker_completion_order(monkeypatch, tmp_path):
    plan = _plan(3)
    reported = []

    def fake_execute(job, context):
        _pass_job(job)

    def reverse_completion_order(futures):
        return iter(reversed(tuple(futures)))

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.execute_job",
        fake_execute,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.as_completed",
        reverse_completion_order,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.ProgressReporter.report",
        lambda self, job: reported.append(job.config_id),
    )

    assert not _run_jobs(plan, _context(tmp_path), jobs=2)
    assert reported == [job.config_id for job in reversed(plan.jobs)]


def test_ctrl_c_stops_processes_and_marks_pending_jobs_as_errors(
    monkeypatch,
    tmp_path,
):
    plan = _plan(3)
    context = _context(tmp_path)
    released = threading.Event()
    terminate_calls = []
    original_terminate_all = context.processes.terminate_all

    def fake_execute(job, current_context):
        released.wait(timeout=1.0)

    def terminate_all():
        terminate_calls.append(True)
        original_terminate_all()
        released.set()

    def interrupt_completion(futures):
        raise KeyboardInterrupt
        yield

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.execute_job",
        fake_execute,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.as_completed",
        interrupt_completion,
    )
    monkeypatch.setattr(context.processes, "terminate_all", terminate_all)

    assert _run_jobs(plan, context, jobs=2)
    assert terminate_calls == [True]
    assert all(job.status is MatrixStatus.ERROR for job in plan.jobs)


def test_process_registry_stops_current_and_late_processes(monkeypatch):
    registry = ProcessRegistry()
    first = object()
    second = object()
    late = object()
    terminated = []

    monkeypatch.setattr(
        "fpga_verification.sim._matrix_processes._terminate_processes",
        lambda processes: terminated.append(processes),
    )

    registry.register(first)
    registry.register(second)
    registry.terminate_all()
    registry.register(late)

    assert set(terminated[0]) == {first, second}
    assert terminated[1] == (late,)


def test_skipped_matrix_removes_previous_measurement(monkeypatch, tmp_path):
    """An all-skipped rerun cannot leave a previous merged XML looking current."""
    plan = _plan(1)
    job = plan.jobs[0]
    job.status = MatrixStatus.SKIP
    job.results = [MatrixTestResult(job.tests[0], MatrixStatus.SKIP)]
    merged = tmp_path / "logs/functional_coverage.xml"
    merged.parent.mkdir(parents=True)
    merged.write_text('<top size="1" coverage="1"/>')
    child = tmp_path / "logs/coverage/matrix" / f"{job.config_id}.xml"
    child.parent.mkdir(parents=True)
    child.write_text(merged.read_text())
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution.plan_test_module",
        lambda *args: plan,
    )
    monkeypatch.setattr(
        "fpga_verification.sim._matrix_execution._run_jobs",
        lambda *args, **kwargs: False,
    )
    run_matrix(
        project_root=tmp_path, baseline=_Config(), test_module="matrix_tests",
        script=_context(tmp_path).script, functional_coverage=True,
    )
    assert not merged.exists()
    assert not child.exists()
    assert "All tests skipped" in merged.with_suffix(".html").read_text()
