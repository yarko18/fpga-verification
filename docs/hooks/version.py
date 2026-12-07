# Copyright 2026 Yaroslav Mariukha
# SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0

"""Label documentation with the version and ref used to build it."""

import os
from pathlib import Path
import tomllib

from mkdocs.exceptions import ConfigurationError


def on_config(config):
    root = Path(config.config_file_path).resolve().parent
    with (root / "pyproject.toml").open("rb") as file:
        version = tomllib.load(file)["project"]["version"]

    tag = f"v{version}"
    ref = os.environ.get("GITHUB_REF_NAME", "local")
    if os.environ.get("GITHUB_REF_TYPE") == "tag":
        if ref != tag:
            raise ConfigurationError(
                f"Documentation tag {ref!r} does not match package version {tag!r}"
            )
        label = tag
    else:
        label = f"{tag} ({ref})"

    config.extra["documentation_version"] = label
    return config
