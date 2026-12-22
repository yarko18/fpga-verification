# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

import hashlib
import shutil
import subprocess
import tempfile
import xml.etree.ElementTree as ET
from contextlib import nullcontext
from pathlib import Path

from fpga_verification.altera.quartus._simulation_fixes import (
    prepare_simulation_models,
)
from fpga_verification.altera.quartus._toolchain import detect_quartus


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
    """Read nested simulation manifests, selecting Mentor HDL for Questa.

    Quartus labels Mentor models as ``modelsim``. Apply the selection before
    following child manifests as well as when collecting individual HDL files.
    Other backends retain the source-selection behavior from version 1.6.1.
    """
    sources = []
    visited = set()

    def read_package(path):
        path = Path(path).resolve()
        if path in visited:
            return
        visited.add(path)
        for entry in ET.parse(path).getroot().findall("file"):
            if (
                simulator in {"questa", "modelsim"}
                and entry.get("simulator", "") not in {"", "modelsim", "questa"}
            ):
                continue
            source = (path.parent / entry.attrib["path"]).resolve()
            if source.suffix.lower() == ".spd":
                read_package(source)
            elif source.suffix.lower() in {".v", ".sv"}:
                sources.append(source)

    read_package(spd_path)
    return list(dict.fromkeys(sources))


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
    project_root, sources, output_dir, quartus, log_path=None, append_log=False,
):
    if not sources:
        return None

    ipx_path = Path(output_dir) / "components.ipx"
    source_directory = ",".join(
        str(_resolve_path(project_root, source_dir))
        for source_dir in sources
    )

    _run_command(
        [
            quartus.tool("ip-make-ipx"),
            "--thorough-descent",
            f"--source-directory={source_directory}",
            f"--output={ipx_path}",
        ],
        cwd=project_root,
        log_path=log_path,
        append_log=append_log,
        env=quartus.environment(),
    )

    return ipx_path


def _catalog_components(ipx_path, visited=None):
    """Read flat Standard catalogues and the linked catalogues produced by Pro."""
    ipx_path = Path(ipx_path).resolve()
    visited = set() if visited is None else visited
    if ipx_path in visited:
        return
    visited.add(ipx_path)

    for entry in ET.parse(ipx_path).getroot():
        if entry.tag == "component":
            source = (ipx_path.parent / entry.attrib["file"]).resolve()
            yield entry, source
        elif entry.tag == "path":
            referenced = ipx_path.parent / entry.attrib["path"]
            yield from _catalog_components(referenced, visited)


def _component_catalog(component_file, ipx_path, output_dir):
    """Resolve Tcl module identity through Quartus, not by parsing Tcl source."""
    for entry, source in _catalog_components(ipx_path):
        if source == component_file.resolve():
            entry.set("file", str(source))
            library = ET.Element("library")
            library.append(entry)
            catalog = output_dir / "component.ipx"
            ET.ElementTree(library).write(catalog, encoding="utf-8", xml_declaration=True)
            return entry.attrib["name"], catalog
    raise ValueError(f"Quartus did not find a component definition for {component_file}")


def _generate_pro_component(
    quartus, component_file, ipx_path, output_dir, hdl_toplevel,
    component_parameters, project_directory, part, search_paths, log_path,
):
    component_name, component_catalog = _component_catalog(
        component_file, ipx_path, output_dir,
    )
    search_path = ",".join(str(path) for path in (component_catalog, *search_paths)) + ",$"
    common_args = [f"--search-path={search_path}"]
    if part is not None:
        common_args.append(f"--part={part}")

    _run_command(
        [
            quartus.tool("ip-deploy"),
            f"--component-name={component_name}",
            f"--output-name={hdl_toplevel}",
            f"--instance-name={hdl_toplevel}",
            f"--output-directory={output_dir}",
            *common_args,
            *(f"--component-parameter={name}={value}"
              for name, value in component_parameters.items()),
        ],
        cwd=project_directory,
        log_path=log_path,
        append_log=True,
        env=quartus.environment(),
    )
    variation = output_dir / f"{hdl_toplevel}.ip"
    if not variation.is_file():
        raise FileNotFoundError(f"Quartus Pro did not create the IP variation: {variation}")
    _run_command(
        [
            quartus.tool("qsys-generate"),
            str(variation),
            "--simulation=VERILOG",
            "--parallel=off",
            *common_args,
        ],
        cwd=project_directory,
        log_path=log_path,
        append_log=True,
        env=quartus.environment(),
    )
    # Pro chooses the simulation directory relative to the variation file.
    packages = list(output_dir.rglob(f"{hdl_toplevel}.spd"))
    if len(packages) != 1:
        raise RuntimeError(
            f"Expected one simulation package for {hdl_toplevel} in {output_dir}; "
            f"found {len(packages)}. See the IP generation log."
        )
    return packages[0]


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
    the selected generator as a search path. Standard/Lite use ``ip-generate``;
    Pro uses ``ip-deploy`` followed by ``qsys-generate``.
    Verilator's ``PARAMNODEFAULT`` warning is disabled automatically for
    generated Intel IP; caller-provided ``build_args`` are appended.
    Simulator-specific model fixes are enabled by default; disable them with
    ``apply_simulation_fixes=False``. Installed Quartus files remain unchanged.
    """
    project_root = Path(project_root).resolve()
    artifacts_root = project_root if artifacts_root is None else Path(artifacts_root)
    artifacts_root = artifacts_root.resolve()
    artifacts_root.mkdir(parents=True, exist_ok=True)
    component_file = _resolve_path(project_root, component_file).resolve()
    if project_directory is None:
        project_directory = project_root
    else:
        project_directory = _resolve_path(project_root, project_directory).resolve()

    quartus = detect_quartus()
    is_pro = quartus.edition == "Pro"
    if is_pro and component_file.suffix.lower() != ".tcl":
        raise ValueError("Quartus Pro component generation requires a component _hw.tcl file")
    generation_tools = ("ip-deploy", "qsys-generate") if is_pro else ("ip-generate",)
    for tool in generation_tools:
        quartus.tool(tool)
    tool_info = (
        f"Quartus {quartus.edition} {quartus.version} | {quartus.root} | "
        + " -> ".join(generation_tools)
    )
    print(tool_info, flush=True)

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
            ip_generate_log.parent.mkdir(parents=True, exist_ok=True)
            ip_generate_log.write_text(tool_info + "\n", encoding="utf-8")
            log_has_content = True

        resolved_ip_search_paths = [
            _resolve_path(project_root, path).resolve()
            for path in ip_search_paths
        ]

        if make_ipx or is_pro:
            index_sources = []
            if make_ipx:
                index_sources = list(sources if ipx_source_dirs is None else ipx_source_dirs)
            if is_pro:
                # ip-deploy needs the declared component NAME, which can differ
                # from its filename. Quartus evaluates Tcl when building this index.
                index_sources.append(component_file.parent)
            index_sources = list(dict.fromkeys(
                _resolve_path(project_root, path).resolve() for path in index_sources
            ))
            ipx_path = _make_ipx(
                project_root,
                index_sources,
                output_dir,
                quartus,
                log_path=ip_generate_log,
                append_log=log_has_content,
            )
            log_has_content = ipx_path is not None or log_has_content
            if ipx_path is not None and make_ipx:
                resolved_ip_search_paths.insert(0, ipx_path)

        if is_pro:
            spd_path = _generate_pro_component(
                quartus, component_file, ipx_path, output_dir, hdl_toplevel,
                component_parameters, project_directory, part,
                resolved_ip_search_paths, ip_generate_log,
            )
        else:
            command = [
                quartus.tool("ip-generate"),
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
                env=quartus.environment(),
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
            _quartus_sim_sources(quartus.root, quartus_model_files),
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
