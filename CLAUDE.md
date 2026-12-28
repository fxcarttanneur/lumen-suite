# CLAUDE.md — Project Guidelines for `lumen-suite`

## 1. Purpose & Architectural Boundaries
- **Free edition only:** `lumen-suite` is a lightweight orchestrator, unified CLI (`lumen`) and release bundler. This public repository runs `Lumen-17` (IFRS 17 GL expense attribution and two-stage step-down, `B65–B66`) and nothing else by itself.
- **Commercial part:** the private repository `lumen-suite-pro` registers the six commercial modules (`Lumen-CSM`, `Lumen-AoM`, `Lumen-Life-Bridge`, `Lumen-PC-Bridge`, `Lumen-RI`, `Lumen-PAA`) through the `lumen_suite.modules` entry point group. It also holds the CI across all modules and the close KPIs.
- **This repository, its CI logs, artifacts and releases are public:** never add a commercial module to `dependencies` or to `registry.py`, clone one in CI, link to a sales page, or bundle one into a release.
- **Zero Code Duplication:** do **not** copy actuarial formulas, datasets or valuation engines into `lumen-suite`. Install Lumen-17 through the Git dependency in `pyproject.toml` and call its public entry points. `scripts/build_mcpb.py` copies Lumen-17 into the release bundle when it is built, from the commit it names. That copy is never committed here.
- **Strict Domain Separation:** a package belongs to one domain: Life, P&C or Group. A Group module reads the results of the others and shares no package with them. `registry.integrity_errors` checks this for extensions too.

## 2. Repository Structure
```text
lumen-suite/
├── .github/workflows/
│   ├── ci.yml                     # CLI on Linux and Windows, and the free edition end to end
│   ├── macos.yml                  # CLI on macOS, weekly
│   └── bundle_release.yml         # Clones Lumen-17 only, renders its docs, and builds the public community .zip
├── src/lumen_suite/
│   ├── __init__.py
│   ├── module.py                  # Module and Step: metadata, URLs, install hints
│   ├── registry.py                # Modules of the free edition, extension loading, integrity checks
│   ├── cli.py                     # Unified `lumen` CLI (run, status, controls, mcp, bundle-docs, verify)
│   ├── controls.py                # Reads the control results of a close, computes nothing
│   ├── mcp_server.py              # `lumen mcp`: local server for AI assistants, optional `mcp` extra
│   └── orchestrator.py            # Sequential runner + master close summary report
├── tests/
│   ├── test_cli.py                # Pytest suite verifying CLI commands, registry integrity & error handling
│   ├── test_own_data.py           # Closing own data, protection of the data folder, control reader
│   ├── test_mcp_server.py         # The assistant server, also over the real protocol
│   └── smoke_bundle.py            # Starts the built bundle with uv, as an assistant app does
├── scripts/build_mcpb.py          # Builds the .mcpb bundle and its MCP Registry entry; also the Claude plugin's server
├── mcpb/                          # Manifest, registry entry, start file and locked packages of the bundle
├── docs/mcp-setup.md              # Set-up guide for `lumen mcp`
├── CLAUDE.md
├── pyproject.toml
└── README.md
```

## 3. Technical & CLI Specifications
- **Stack:** Python 3.11+, standard library (`argparse`, `subprocess`, `importlib.metadata`, `zipfile`, `json`, `pathlib`) for zero extra overhead, plus `pytest` for dev testing. The `mcp` package is an optional extra, imported by `mcp_server.py` only.
- **Graceful Optional Handling:** If a user installs `lumen-suite` with `--no-deps` or does not have Lumen-17 installed, `lumen status` and `lumen run <module>` must report clear, actionable installation instructions rather than raw tracebacks.
- **Required CLI Commands (`lumen`):**
  - `lumen status` — Lists the modules, installed versions, domain scope, and edition.
  - `lumen run life-expenses` — Executes `Lumen-17` pipeline.
  - `lumen run life-expenses --data DIR --period 2026-07 --out DIR` — Closes the user's own data. Never writes to the data folder.
  - `lumen controls life-expenses` — Shows the control results of a close.
  - `lumen mcp` — Serves an AI assistant on this computer. Free, no key. It returns control results and totals, never ledger lines, descriptions, vendors or program output, and it refuses a commercial module unless the extension's own `access` check allows it. Licence code never goes in this repository.
  - `lumen run all --verify` — Runs all installed pipelines in sequence, executes their `pytest` control gates, and writes a unified `suite_close_summary.json`.
- **GitHub Actions Release Bundler (`.github/workflows/bundle_release.yml`):**
  - Triggered on version tags (`v*`) or `workflow_dispatch`.
  - Clones `Lumen-17` only, compiles its Markdown/Quarto documentation via Pandoc, packages its source code, JupyterLite notebooks and compiled documentation into `lumen-suite-vX.Y.Z-community.zip`, and attaches it to a GitHub Release (ready for Zenodo archival).

## 4. Verification Commands
```bash
pip install -e ".[dev]" --no-deps
lumen --help
lumen status
pytest -v
```
