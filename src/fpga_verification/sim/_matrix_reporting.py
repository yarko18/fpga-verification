# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Terminal and JSON reporting for matrix simulations."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

from ._matrix_planning import MatrixJob, MatrixPlan, MatrixStatus
from ._random_seed import read_results_random_seed


class ProgressReporter:
    """Track completed configurations and individual simulator test runs."""

    def __init__(self, plan: MatrixPlan):
        self.plan = plan
        self.completed_configs = 0
        self.completed_runs = 0

    def report(self, job: MatrixJob) -> None:
        self.completed_configs += 1
        self.completed_runs += len(job.tests)
        counts = Counter(result.status for result in job.results)
        print(
            f"[completed configs {self.completed_configs}/{len(self.plan.jobs)} | "
            f"test runs {self.completed_runs}/{self.plan.test_executions}] "
            f"{job.config_id} | job={job.status} | tests: "
            f"{_format_counts(counts)} | {job.wall_time_s:.2f}s",
            flush=True,
        )


def print_plan(plan: MatrixPlan) -> None:
    """Print the number of candidate, legal, selected, and grouped runs."""
    print("Matrix plan", flush=True)
    print(f"  test scenarios:       {len(plan.tests)} discovered", flush=True)
    print(f"  candidate test runs:  {plan.candidates}", flush=True)
    print(f"  legal test runs:      {plan.legal}", flush=True)
    print(f"  planned test runs:    {plan.selected}", flush=True)
    print(f"  build configurations: {len(plan.jobs)}", flush=True)
    print("  Counts include tests that may be skipped in simulation.", flush=True)


def _format_counts(counts: Counter[MatrixStatus]) -> str:
    return (
        f"PASS={counts[MatrixStatus.PASS]} FAIL={counts[MatrixStatus.FAIL]} "
        f"ERROR={counts[MatrixStatus.ERROR]} SKIP={counts[MatrixStatus.SKIP]}"
    )


@dataclass
class _TestTotals:
    counts: Counter[MatrixStatus] = field(default_factory=Counter)
    real_time_s: float = 0.0
    sim_time_ns: float = 0.0


def _result_summary(plan: MatrixPlan) -> dict[str, _TestTotals]:
    totals: defaultdict[str, _TestTotals] = defaultdict(_TestTotals)
    for job in plan.jobs:
        for result in job.results:
            current = totals[result.fullname]
            current.counts[result.status] += 1
            current.real_time_s += result.real_time_s
            current.sim_time_ns += result.sim_time_ns
    return dict(totals)


def print_summary(
    plan: MatrixPlan,
    elapsed: float,
    *,
    project_root: Path | None = None,
    simulator: str = "verilator",
) -> None:
    """Print aggregated test results and details for failed configurations."""
    totals = _result_summary(plan)
    names = [test.fullname for test in plan.tests]
    name_width = max([len("TEST SCENARIO")] + [len(name) for name in names])
    header = (
        f"** {'TEST SCENARIO':<{name_width}}  PASS  FAIL  ERROR  SKIP   RUNS  "
        f"SIM TIME (ns)  REAL TIME (s) **"
    )
    separator = "*" * len(header)
    print("Test results by scenario (counts are test runs)")
    print(separator)
    print(header)
    print(separator)
    for name in names:
        current = totals.get(name, _TestTotals())
        counts = current.counts
        total = sum(counts.values())
        print(
            f"** {name:<{name_width}}  {counts[MatrixStatus.PASS]:>4}  "
            f"{counts[MatrixStatus.FAIL]:>4}  {counts[MatrixStatus.ERROR]:>5}  "
            f"{counts[MatrixStatus.SKIP]:>4}  {total:>5}  "
            f"{current.sim_time_ns:>13.2f}  {current.real_time_s:>13.2f} **"
        )
    print(separator)
    run_counts = Counter(result.status for job in plan.jobs for result in job.results)
    config_counts = Counter(job.status for job in plan.jobs)
    completed_configs = (
        config_counts[MatrixStatus.PASS] + config_counts[MatrixStatus.FAIL]
    )
    print(f"Test runs: {sum(run_counts.values())} total | {_format_counts(run_counts)}")
    print(
        f"Build configurations: {len(plan.jobs)} total | "
        f"{completed_configs} completed with tests | "
        f"{config_counts[MatrixStatus.SKIP]} all tests skipped | "
        f"{config_counts[MatrixStatus.ERROR]} with errors"
    )
    print(f"Wall time: {elapsed:.2f}s")

    failed = [
        job
        for job in plan.jobs
        if job.status not in {MatrixStatus.PASS, MatrixStatus.SKIP}
    ]
    if failed:
        print("\nFailed matrix configurations:")
        for job in failed:
            failed_tests = ", ".join(
                result.fullname
                for result in job.results
                if result.status in {MatrixStatus.FAIL, MatrixStatus.ERROR}
            )
            print(f"  {job.config_id}: {failed_tests or ', '.join(job.tests)}")
            for name, value in job.config.to_runtime_dict().items():
                print(f"    {name}={value}")
            if job.log_path:
                print(f"    log: {job.log_path}")
            if project_root is not None and job.log_path:
                results_xml = (
                    Path(project_root)
                    / Path(job.log_path).parent
                    / f"sim_build_{simulator}"
                    / "results.xml"
                )
                seed = read_results_random_seed(results_xml)
                if seed is not None:
                    print(f"    random seed: {seed} (rerun with: --seed {seed})")


def write_results(
    project_root: Path, plan: MatrixPlan, *, functional_coverage: bool = False,
) -> Path:
    """Write the compact, ordered matrix result manifest."""
    configurations = [
        {
            "id": job.config_id,
            "status": job.status.value,
            "log": job.log_path,
            "sim_time_ns": sum(result.sim_time_ns for result in job.results),
            "real_time_s": sum(result.real_time_s for result in job.results),
            "config": job.config.to_runtime_dict(),
        }
        for job in plan.jobs
    ]

    if functional_coverage:
        import hashlib

        for job, result in zip(plan.jobs, configurations):
            config = result.pop("config")
            result["tests"] = [
                {"name": item.fullname, "status": item.status.value}
                for item in job.results
            ]
            report = Path("coverage") / "matrix" / f"{job.config_id}.xml"
            source = project_root / "logs" / report
            present = job.status is MatrixStatus.PASS and source.is_file()
            result["coverage"] = report.as_posix() if present else None
            result["coverage_sha256"] = (
                hashlib.sha256(source.read_bytes()).hexdigest() if present else None
            )
            result["config"] = config

    path = project_root / "logs" / "matrix-results.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(configurations, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )
    return path
