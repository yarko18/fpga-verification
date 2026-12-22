# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import hashlib
import os
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from contextlib import nullcontext
from pathlib import Path

from fpga_verification.altera.quartus._simulation_fixes import (
    prepare_simulation_models,
)

from ._installation import _executable, resolve_quartus_root


def _resolve_path(project_root, path):
    path = Path(path)
    return path if path.is_absolute() else Path(project_root) / path


def _hash_file(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.digest()


def _original_source_index(project_root, sources):
    originals = {}

    for source_dir in sources:
        source_dir = _resolve_path(project_root, source_dir)
        for extension in ("*.v", "*.sv"):
            for source in sorted(source_dir.rglob(extension)):
                originals.setdefault(_hash_file(source), source)

    return originals


def _spd_hdl_sources(spd_path, simulator=None):
    """Keep common HDL and the Questa variant when Questa is selected.

    Quartus labels Mentor/Questa models as ``modelsim`` in SPD reports.
    Omitting ``simulator`` or selecting another backend preserves the
    historical source list.
    """
    simulation_dir = Path(spd_path).parent
    root = ET.parse(spd_path).getroot()
    return [
        simulation_dir / entry.attrib["path"]
        for entry in root.findall("file")
        if Path(entry.attrib["path"]).suffix.lower() in {".v", ".sv"}
        and (
            simulator not in {"questa", "modelsim"}
            or entry.get("simulator", "") in {"", "modelsim", "questa"}
        )
    ]


def _use_original_sources(project_root, sources, generated_sources):
    originals = _original_source_index(project_root, sources)
    sources = []
    retained_generated = []
    seen_sources = set()

    for generated in generated_sources:
        source = originals.get(_hash_file(generated), generated)
        if source != generated:
            generated.unlink()
        else:
            retained_generated.append(generated)

        key = source.resolve()
        if key not in seen_sources:
            seen_sources.add(key)
            sources.append(source)

    return sources, retained_generated


def _quartus_sim_sources(quartus_root, model_files):
    if not model_files:
        return []

    sim_lib = Path(quartus_root) / "eda" / "sim_lib"
    sources = [sim_lib / file_name for file_name in model_files]
    missing = [source for source in sources if not source.exists()]

    if missing:
        raise FileNotFoundError(f"Missing Quartus simulation model: {missing[0]}")

    return sources


def _remove_empty_directories(root):
    for directory in sorted(Path(root).rglob("*"), reverse=True):
        if directory.is_dir() and not any(directory.iterdir()):
            directory.rmdir()


def _clean_directory(path):
    path = Path(path)
    if path.exists():
        if path.is_dir():
            shutil.rmtree(path)
        else:
            path.unlink()
    path.mkdir(parents=True)


def _run_command(command, cwd, log_path=None, append_log=False, env=None):
    if log_path is None:
        subprocess.run(command, cwd=cwd, check=True, env=env)
        return

    log_path = Path(log_path)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    mode = "a" if append_log else "w"

    with log_path.open(mode, encoding="utf-8", errors="replace") as log:
        print("Command:", " ".join(str(item) for item in command), file=log)
        print(file=log)
        log.flush()
        try:
            subprocess.run(
                command,
                cwd=cwd,
                check=True,
                stdout=log,
                stderr=subprocess.STDOUT,
                text=True,
                env=env,
            )
        except subprocess.CalledProcessError:
            print(f"Command failed, see {log_path}", flush=True)
            raise


def _make_ipx(
    project_root, sources, output_dir, *, quartus_root, env,
    log_path=None, append_log=False,
):
    if not sources:
        return None

    ip_make_ipx = _executable(quartus_root / "sopc_builder" / "bin", "ip-make-ipx")
    if ip_make_ipx is None:
        raise FileNotFoundError(f"ip-make-ipx is missing from {quartus_root / 'sopc_builder/bin'}")

    ipx_path = Path(output_dir) / "components.ipx"
    source_directory = ",".join(
        str(_resolve_path(project_root, source_dir))
        for source_dir in sources
    )

    _run_command(
        [
            ip_make_ipx,
            "--thorough-descent",
            f"--source-directory={source_directory}",
            f"--output={ipx_path}",
        ],
        cwd=project_root,
        log_path=log_path,
        append_log=append_log,
        env=env,
    )

    return ipx_path


def prepare_component_simulation(
    project_root,
    component_file,
    hdl_toplevel,
    test_module,
    rtl_backend,
    simulator,
    sources=(),
    component_parameters=None,
    project_directory=None,
    part=None,
    quartus_model_files=("220model.v", "altera_mf.v"),
    debug=False,
    generate_only=False,
    ip_generate_log=None,
    compile_log=None,
    retain_generated=False,
    make_ipx=True,
    ipx_source_dirs=None,
    ip_search_paths=(),
    build_args=None,
    test_args=None,
    test_filter=None,
    extra_env=None,
    apply_simulation_fixes=True,
    artifacts_root=None,
):
    """Generate an Altera component composition and simulate original RTL.

    Generated HDL files that are byte-identical to source files in ``sources``
    are replaced by those source paths before invoking the internal RTL
    backend. Any
    remaining generated HDL implements Platform Designer composition wiring. By
    default it exists only for this call; with ``generate_only=True`` its
    directory is retained and returned for inspection. By default a temporary
    Platform Designer IP index is generated from ``sources`` and passed to
    ``ip-generate`` as a search path.
    Verilator's ``PARAMNODEFAULT`` warning is disabled automatically for
    generated Intel IP; caller-provided ``build_args`` are appended.
    Simulator-specific model fixes are enabled by default; disable them with
    ``apply_simulation_fixes=False``. Installed Quartus files remain unchanged.
    """
    project_root = Path(project_root)
    artifacts_root = project_root if artifacts_root is None else Path(artifacts_root)
    artifacts_root.mkdir(parents=True, exist_ok=True)
    component_file = _resolve_path(project_root, component_file)
    if project_directory is None:
        project_directory = project_root
    else:
        project_directory = _resolve_path(project_root, project_directory)

    quartus_root = resolve_quartus_root()
    designer_bin = quartus_root / "sopc_builder" / "bin"
    ip_generate = _executable(designer_bin, "ip-generate")
    if ip_generate is None:
        raise FileNotFoundError(
            f"ip-generate is missing from {designer_bin}. "
            "This runner requires Quartus Standard/Lite; tools from another "
            "installation will not be used."
        )
    env = os.environ.copy()
    env["QUARTUS_ROOTDIR"] = str(quartus_root)
    env["QSYS_ROOTDIR"] = str(designer_bin)
    env["QUARTUS_SIM_LIB"] = str(quartus_root / "eda" / "sim_lib")
    env["PATH"] = os.pathsep.join((
        str(designer_bin), str(quartus_root / "bin"), env.get("PATH", ""),
    ))

    if component_parameters is None:
        component_parameters = {}

    keep_generated = generate_only or retain_generated

    if keep_generated:
        fixed_output_dir = artifacts_root / f".ip_generate_{hdl_toplevel}"
        _clean_directory(fixed_output_dir)
        generation_context = nullcontext(fixed_output_dir)
    else:
        generation_context = tempfile.TemporaryDirectory(
            prefix=f".ip_generate_{hdl_toplevel}_",
            dir=artifacts_root,
        )

    with generation_context as temporary_dir:
        output_dir = Path(temporary_dir)
        spd_path = output_dir / f"{hdl_toplevel}.spd"
        (output_dir / "submodules").mkdir()

        log_has_content = False
        if ip_generate_log is not None:
            ip_generate_log = Path(ip_generate_log)
            print(f"IP generation log: {ip_generate_log}", flush=True)

        resolved_ip_search_paths = [
            _resolve_path(project_root, path)
            for path in ip_search_paths
        ]

        if make_ipx:
            ipx_path = _make_ipx(
                project_root,
                sources if ipx_source_dirs is None else ipx_source_dirs,
                output_dir,
                quartus_root=quartus_root,
                env=env,
                log_path=ip_generate_log,
                append_log=log_has_content,
            )
            log_has_content = ipx_path is not None or log_has_content
            if ipx_path is not None:
                resolved_ip_search_paths.insert(0, ipx_path)

        command = [
            ip_generate,
            f"--component-file={component_file}",
            f"--project-directory={project_directory}",
            f"--output-directory={output_dir}",
            "--file-set=SIM_VERILOG",
            f"--output-name={hdl_toplevel}",
            "--remove-qsys-generate-warning",
            f"--report-file=spd:{spd_path}",
        ]
        if part is not None:
            command.append(f"--part={part}")

        if resolved_ip_search_paths:
            search_path = ",".join(str(path) for path in resolved_ip_search_paths)
            command.append(f"--search-path={search_path},$")

        command.extend(
            f"--component-parameter={name}={value}"
            for name, value in component_parameters.items()
        )

        _run_command(
            command,
            cwd=project_root,
            log_path=ip_generate_log,
            append_log=log_has_content,
            env=env,
        )

        generated_sources = _spd_hdl_sources(spd_path, simulator=simulator)
        spd_path.unlink()
        sources, retained_generated = _use_original_sources(
            project_root,
            sources,
            generated_sources,
        )
        _remove_empty_directories(output_dir)
        model_sources = prepare_simulation_models(
            _quartus_sim_sources(quartus_root, quartus_model_files),
            simulator=simulator,
            output_dir=artifacts_root / "logs" / "simulation_models",
            enabled=apply_simulation_fixes,
        )
        sources = model_sources + sources

        lifecycle = "Retained" if keep_generated else "Temporary"
        generated_hdl_lines = [f"{lifecycle} generated composition HDL:"]
        generated_hdl_lines.extend(f"   {source}" for source in retained_generated)
        if keep_generated:
            generated_hdl_lines.append(f"Generated output directory: {output_dir}")

        if ip_generate_log is None:
            for line in generated_hdl_lines:
                print(line)
        else:
            with ip_generate_log.open(
                "a", encoding="utf-8", errors="replace"
            ) as log:
                print(file=log)
                for line in generated_hdl_lines:
                    print(line, file=log)

        if generate_only:
            print("Generated output directory:", output_dir, flush=True)
            return output_dir

        rtl_backend(
            project_root=project_root,
            hdl_toplevel=hdl_toplevel,
            test_module=test_module,
            sources=sources,
            debug=debug,
            compile_log=compile_log,
            build_args=build_args,
            test_args=test_args,
            test_filter=test_filter,
            extra_env=extra_env,
            build_dir=(
                artifacts_root
                / f"sim_build_{simulator}"
            ),
        )
