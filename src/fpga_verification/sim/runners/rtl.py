# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-2.1

import json
import os
from pathlib import Path

from .._matrix_execution import (
    MATRIX_TEST_MODULE_ENV,
    MATRIX_TESTS_ENV,
    _read_results,
    matrix_artifact_root,
    resolve_matrix_config,
    run_matrix,
)
from .._matrix_planning import MatrixStatus
from ..coverage import (
    FUNCTIONAL_COVERAGE_DEFER_ENV,
    finalize_functional_coverage,
    functional_coverage_enabled,
    functional_coverage_environment,
)
from ._common import (
    DEFAULT_SIMULATOR,
    _parse_run_args,
    _test_filter_from_patterns,
    apply_random_seed,
    prepare_test_run,
    report_random_seed,
    resolve_parameter_config,
    resolve_path,
    resolve_test_config,
)
from ._source_order import order_sources


_RTL_SUFFIXES = {".v", ".sv"}


def _check_results(results_xml):
    from cocotb_tools.runner import get_results

    num_tests, num_failed = get_results(results_xml)
    if num_tests == 0:
        raise SystemExit(
            "No cocotb tests were run. Check the --test pattern or use --help "
            "to see the available runner options."
        )
    if num_failed:
        raise SystemExit(f"Cocotb failed {num_failed} of {num_tests} tests")


def _expand_sources(project_root, entries):
    sources = []
    seen = set()
    contains_directory = False

    for entry in entries:
        entry = resolve_path(project_root, entry)
        if not entry.exists():
            raise FileNotFoundError(f"RTL source path does not exist: {entry}")

        if entry.is_dir():
            contains_directory = True
            discovered = sorted(
                source
                for source in entry.rglob("*")
                if source.is_file() and source.suffix.lower() in _RTL_SUFFIXES
            )
        elif entry.is_file() and entry.suffix.lower() in _RTL_SUFFIXES:
            discovered = (entry,)
        else:
            raise ValueError(f"RTL source must be a .v/.sv file or directory: {entry}")

        for source in discovered:
            key = source.resolve()
            if key not in seen:
                seen.add(key)
                sources.append(source)

    return sources, contains_directory


def discover_sources(project_root, sources):
    sources, _ = _expand_sources(project_root, sources)
    return sources


def prepare_sources(
    project_root,
    *,
    sources,
    includes=(),
    defines=None,
):
    """Expand mixed source paths and order directory-based source sets."""
    expanded, contains_directory = _expand_sources(project_root, sources)

    # Preserve the historical meaning of an explicit file-only list: its order
    # is authoritative. Directory discovery needs dependency ordering because
    # lexical filesystem order is not a valid SystemVerilog compilation order.
    if contains_directory:
        return order_sources(
            expanded,
            include_dirs=includes,
            defines=defines,
        )
    return expanded


def _rtl_test_cocotb(
    project_root,
    hdl_toplevel,
    test_module,
    sources=("src",),
    intel_libraries=(),
    quartus_sim_lib=None,
    apply_simulation_fixes=True,
    parameters=None,
    includes=(),
    defines=None,
    debug=False,
    compile_log=None,
    build_args=None,
    test_args=None,
    extra_env=None,
    build_dir=None,
    artifacts_root=None,
    test_filter=None,
):
    """Compile RTL with optional prepared Intel models and run cocotb."""
    from cocotb_tools.runner import get_runner

    project_root = Path(project_root)
    artifacts_root = (
        project_root if artifacts_root is None else Path(artifacts_root)
    )
    sim = os.getenv("SIM", DEFAULT_SIMULATOR)

    if build_dir is None:
        build_dir = artifacts_root / f"sim_build_{sim}"
    else:
        build_dir = Path(build_dir)

    includes = [resolve_path(project_root, path) for path in includes]
    sources = prepare_sources(
        project_root,
        sources=sources,
        includes=includes,
        defines=defines,
    )
    vendor_sources = []
    if intel_libraries:
        from fpga_verification.altera.quartus.simulation import (
            prepare_intel_libraries,
        )

        vendor_sources = prepare_intel_libraries(
            intel_libraries,
            project_root=project_root,
            quartus_sim_lib=quartus_sim_lib,
            simulator=sim,
            output_dir=artifacts_root / "logs" / "simulation_models",
            apply_simulation_fixes=apply_simulation_fixes,
        )
    sources = vendor_sources + sources

    runner = get_runner(sim)

    default_build_args = []

    if sim == "verilator":
        default_build_args += [
            "-Wno-fatal",
            "--timescale", "1ns/1ps",
            "-CFLAGS", "-std=c++20",
        ]

    if sim == "questa":
        default_build_args += [
            "-timescale", "1ns/1ps",
        ]

    build_args = default_build_args + list(build_args or ())

    if parameters is None:
        parameters = {}
    parameters = {
        name: int(value) if isinstance(value, bool) else value
        for name, value in parameters.items()
    }

    build_kwargs = {}
    if compile_log is not None:
        compile_log = Path(compile_log)
        compile_log.parent.mkdir(parents=True, exist_ok=True)
        print(f"{sim} compile log: {compile_log}", flush=True)
        build_kwargs["log_file"] = compile_log
    else:
        print("RTL sources:")
        for s in sources:
            print("  ", s)

    runner.build(
        sources=sources,
        hdl_toplevel=hdl_toplevel,
        build_dir=build_dir,
        always=True,
        waves=debug,
        build_args=build_args,
        parameters=parameters,
        includes=includes,
        defines=dict(defines or {}),
        **build_kwargs,
    )

    default_test_args = []

    if sim == "questa":
        enable_acc = debug or os.getenv("QUESTA_ACC", "0").lower() in {
            "1",
            "true",
            "yes",
            "on",
        }
        if enable_acc:
            default_test_args += ["-voptargs=+acc"]
        else:
            default_test_args += ["-no_autoacc"]

    if debug and sim == "questa":
        default_test_args += ["-do", "wave.do"]

    test_args = default_test_args + list(test_args or ())
    extra_env = dict(extra_env or {})
    matrix_tests = os.environ.get(MATRIX_TESTS_ENV)
    if matrix_tests is not None:
        extra_env[MATRIX_TEST_MODULE_ENV] = test_module
        extra_env[MATRIX_TESTS_ENV] = matrix_tests
        # Neutralize selectors supplied through extra_env as well.
        extra_env["COCOTB_TEST_FILTER"] = ""
        extra_env["COCOTB_TESTCASE"] = ""
        test_module = "fpga_verification.sim._matrix_tests"
        test_filter = None

    results_xml = runner.test(
        hdl_toplevel=hdl_toplevel,
        test_module=test_module,
        hdl_toplevel_lang="verilog",
        build_dir=build_dir,
        gui=debug if sim == "questa" else False,
        waves=debug,
        test_args=test_args,
        extra_env=extra_env,
        test_filter=test_filter,
    )
    report_random_seed(results_xml)
    _check_results(results_xml)
    if matrix_tests is not None:
        results = _read_results(Path(results_xml), json.loads(matrix_tests))
        if results and all(result.status is MatrixStatus.SKIP for result in results):
            # No test environment was built, so no coverage report is expected.
            return
    finalize_functional_coverage(extra_env, html=matrix_tests is None)


def _run_rtl_matrix(
    *,
    project_root,
    config,
    test_module,
    python_paths,
    run_args,
    debug,
    enable_questa_acc,
):
    if debug is True or run_args.debug:
        raise ValueError("GUI/debug mode cannot be combined with --matrix")
    functional_coverage_environment(run_args.coverage)
    prepare_test_run(
        project_root=project_root,
        python_paths=python_paths,
        debug=False,
        argv=(),
        clean_build=False,
        enable_questa_acc=enable_questa_acc,
    )
    return run_matrix(
        project_root=project_root,
        baseline=config,
        test_module=test_module,
        test_patterns=run_args.test_patterns,
        plan_only=run_args.plan,
        jobs=run_args.jobs,
        functional_coverage=run_args.coverage,
    )


def run_rtl_test(
    *,
    project_root,
    hdl_toplevel,
    test_module,
    sources,
    python_paths,
    config=None,
    parameter_presets=None,
    parameters=None,
    extra_env=None,
    intel_libraries=(),
    quartus_sim_lib=None,
    apply_simulation_fixes=True,
    debug=None,
    argv=None,
    clean_build=True,
    enable_questa_acc=False,
    artifacts_root=None,
    **kwargs,
):
    """Run RTL with optional prepared Intel simulation libraries.

    ``sources`` and ``python_paths`` are required: they describe the
    caller's repository layout, and this runner has no layout assumptions
    of its own.
    """
    project_root = Path(project_root)
    run_args = _parse_run_args(argv)
    apply_random_seed(run_args.seed, quiet=run_args.plan)
    config = resolve_parameter_config(
        config,
        parameter_presets,
        run_args.param_preset,
    )
    if run_args.matrix:
        return _run_rtl_matrix(
            project_root=project_root,
            config=config,
            test_module=test_module,
            python_paths=python_paths,
            run_args=run_args,
            debug=debug,
            enable_questa_acc=enable_questa_acc,
        )

    config = resolve_matrix_config(config)
    artifacts_root = (
        matrix_artifact_root(project_root)
        if artifacts_root is None
        else Path(artifacts_root)
    )
    resolved_debug = run_args.debug if debug is None else debug
    debug, sim = prepare_test_run(
        project_root=project_root,
        artifacts_root=artifacts_root,
        python_paths=python_paths,
        debug=resolved_debug,
        argv=(),
        clean_build=clean_build,
        enable_questa_acc=enable_questa_acc,
    )

    parameters, extra_env = resolve_test_config(
        config,
        parameters=parameters,
        extra_env=extra_env,
    )
    coverage_enabled = run_args.coverage or functional_coverage_enabled()
    extra_env = functional_coverage_environment(
        coverage_enabled,
        extra_env,
        artifacts_root=artifacts_root,
        defer=(
            bool(run_args.test_patterns)
            or os.environ.get(FUNCTIONAL_COVERAGE_DEFER_ENV) == "1"
        ),
    )

    return _rtl_test_cocotb(
        project_root=project_root,
        hdl_toplevel=hdl_toplevel,
        test_module=test_module,
        sources=sources,
        intel_libraries=intel_libraries,
        quartus_sim_lib=quartus_sim_lib,
        apply_simulation_fixes=apply_simulation_fixes,
        debug=debug,
        compile_log=artifacts_root / "logs" / f"{sim}_compile.log",
        parameters=parameters,
        extra_env=extra_env,
        test_filter=_test_filter_from_patterns(run_args.test_patterns),
        artifacts_root=artifacts_root,
        **kwargs,
    )
