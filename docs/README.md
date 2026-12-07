<!--
Copyright 2026 Yaroslav Mariukha
SPDX-License-Identifier: LicenseRef-FPGA-Verification-Commercial-Reciprocity-1.0
-->

# Working on the book

The published documentation is organized as a learning path: first simulation,
a progression through repository examples, architecture, broader verification, interface
integrations, and generic case studies. API pages provide lookup material after the concepts.

Edit [navigation.md](navigation.md) to change the reading order. Keep the first
chapters usable without prior SystemVerilog UVM knowledge. Introduce jargon
through the responsibility it names, then link to the glossary.

## Build and preview

From the repository root:

```bash
./docs/mkdoc.sh setup
./docs/mkdoc.sh serve
./docs/mkdoc.sh build
```

The build uses MkDocs strict mode and defaults to Python 3.12. Set
`FPGA_DOCS_PYTHON` to choose another interpreter (Python 3.11 or newer), for example:

```bash
FPGA_DOCS_PYTHON=python3 ./docs/mkdoc.sh build
```

CI builds and publishes documentation on pushes to `main` that change the
docs, API sources, examples, changelog, package metadata, or documentation
configuration. Release tags such as `v1.4.0` also build and publish, regardless
of changed paths. Pull requests build without publishing. To rebuild an
existing branch or tag, use **Actions → Documentation → Run workflow**.

In repository **Settings → Environments → github-pages → Deployment branches
and tags**, allow the `main` branch and add a **Tag** rule for `v*`. Branch and
tag rules are separate: allowing `main` alone blocks release deployments even
when the documentation build succeeds. After updating the rule, rerun the
failed Documentation workflow. Later documentation pushes to `main` continue
to update the site after a release.

Every page shows the package version from `pyproject.toml` and the build ref:
`v1.4.0` for that release tag, `v1.4.0 (main)` for the branch, or
`v1.4.0 (local)` for a local build. A release tag must match the package version.
The repository link does not fetch the latest GitHub Release as a version label.
Each deployment replaces the current site; historical versions are not archived.

A strict build checks rendering and links; it does not execute Python
examples or prove their behavior.

## Keep examples reviewable

- Base tutorials on the existing `examples/` projects and identify their files.
- Follow the progression: `adder`, `adder_full`, `stream_fifo`,
  `stream_fifo_component`, then `endianity_swap`.
- Prefer short responsibility tables; link to deeper explanations instead of
  describing every line of a source file.
- State the assumed surrounding objects for fragments.
- Include repository code through source snippets; avoid a second implementation
  with different test names, presets, or configuration domains.
- Validate standalone arithmetic examples with ordinary Python.
- Validate tutorial commands against the referenced repository example.
- Keep external component project names and dependencies out of the book.

The documentation describes library interfaces and generic contracts. It does
not document protocols belonging only to another project's verification tree.

## Add Draw.io figures

The prose includes hidden `DIAGRAM:` comments with stable figure IDs and
short briefs. [diagram-plan.md](diagram-plan.md) collects the locations and
what each figure should teach. These authoring files are excluded from the site.

Create the illustration yourself in Draw.io, save the source under an adjacent
`media/` directory, and replace the corresponding comment with a reference:

```markdown
![Expected results queue up in input order.](media/checking.drawio::Expectation queue)
```

The hook accepts a Draw.io page name or a one-based selector such as `Page-1`.
It exports the selected page to SVG during the build. Referenced diagrams
require `drawio` on PATH and, on headless Linux, `xvfb-run`.

Keep the table or explanatory prose useful without the figure. Use captions
and meaningful alternative text. Label arrows with the value or event they
carry; distinguish configuration, stimulus, observation, and prediction.

Existing Draw.io sources are retained for you to reuse or revise.
