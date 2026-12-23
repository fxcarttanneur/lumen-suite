# CLAUDE.md — Project Guidelines for `lumen-suite`

## 1. Purpose & Architectural Boundaries
- **Umbrella Meta-Package Only:** `lumen-suite` is a lightweight orchestrator, unified CLI (`lumen`), and release bundler for four independent repositories owned by `fxcarttanneur`:
  1. `Lumen-17` — IFRS 17 GL expense attribution & two-stage step-down (`B65–B66`)
  2. `Lumen-CSM` — Life insurance GMM CSM projection & unlocking
  3. `Lumen-PC-Bridge` — Gross P&C Local GAAP (Swiss CO/FINMA) ↔ IFRS 17 Combined Ratio walk
  4. `Lumen-RI` — P&C Reinsurance Held (`IFRS 17.60–70A`) & Gross-to-Net close bridge
- **Editions:** `lumen-suite` and `Lumen-17` are free and public. `Lumen-CSM`, `Lumen-AoM`, `Lumen-Life-Bridge`, `Lumen-PC-Bridge`, `Lumen-RI` and `Lumen-PAA` are commercial, in private repositories (`tier=COMMERCIAL` in `registry.py`). This repository, its CI logs, artifacts and releases are public: never add a commercial module to `dependencies`, link to a sales page, print its output in CI, or bundle it into a release.
- **Zero Code Duplication:** Do **not** copy actuarial formulas, datasets, or valuation engines from the four upstream repos into `lumen-suite`. Instead, install Lumen-17 via the Git dependency in `pyproject.toml`, detect the commercial modules when installed, and invoke their public entry points cleanly.
- **Strict Domain Separation:** Never mix Life GMM logic (`Lumen-CSM`) with P&C PAA/LIC logic (`Lumen-PC-Bridge`, `Lumen-RI`, `Lumen-PAA`).

## 2. Repository Structure to Generate
```text
lumen-suite/
├── .github/workflows/
│   ├── ci.yml                     # Smoke-tests CLI orchestration across all 4 modules
│   └── bundle_release.yml         # Clones Lumen-17 only, renders its docs, and builds the public community .zip
├── src/lumen_suite/
│   ├── __init__.py
│   ├── registry.py                # Metadata, GitHub URLs, Zenodo DOIs & module entry points
│   ├── cli.py                     # Unified `lumen` CLI (run, status, bundle-docs, verify)
│   └── orchestrator.py            # Sequential runner + master close summary report
├── tests/
│   └── test_cli.py                # Pytest suite verifying CLI commands, registry integrity & error handling
├── CLAUDE.md
├── pyproject.toml
└── README.md
```

## 3. Technical & CLI Specifications
- **Stack:** Python 3.11+, standard library (`argparse`, `subprocess`, `importlib.metadata`, `zipfile`, `json`, `pathlib`) for zero extra overhead, plus `pytest` for dev testing.
- **Graceful Optional Handling:** If a user installs `lumen-suite` with `--no-deps` or only has a subset of the four packages installed locally, `lumen status` and `lumen run <module>` must report clear, actionable installation instructions rather than raw tracebacks.
- **Required CLI Commands (`lumen`):**
  - `lumen status` — Lists all 4 modules, installed versions, domain scope, and edition.
  - `lumen run life-expenses` — Executes `Lumen-17` pipeline.
  - `lumen run life-csm` — Executes `Lumen-CSM` pipeline.
  - `lumen run pc-gross` — Executes `Lumen-PC-Bridge` pipeline.
  - `lumen run pc-net` — Executes `Lumen-RI` pipeline.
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
