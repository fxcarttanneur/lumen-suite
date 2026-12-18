# CLAUDE.md — Project Guidelines for `prism-suite`

## 1. Purpose & Architectural Boundaries
- **Umbrella Meta-Package Only:** `prism-suite` is a lightweight orchestrator, unified CLI (`prism`), and release bundler for four independent repositories owned by `fxcarttanneur`:
  1. `Prism-17` — IFRS 17 GL expense attribution & two-stage step-down (`B65–B66`)
  2. `Prism-CSM` — Life insurance GMM CSM projection & unlocking
  3. `Prism-PC-Bridge` — Gross P&C Local GAAP (Swiss CO/FINMA) ↔ IFRS 17 Combined Ratio walk
  4. `Prism-RI` — P&C Reinsurance Held (`IFRS 17.60–70A`) & Gross-to-Net close bridge
- **Zero Code Duplication:** Do **not** copy actuarial formulas, datasets, or valuation engines from the four upstream repos into `prism-suite`. Instead, install them via Git/PyPI dependencies in `pyproject.toml` and invoke their public entry points cleanly.
- **Strict Domain Separation:** Never mix Life GMM logic (`Prism-CSM`) with P&C PAA/LIC logic (`Prism-PC-Bridge`, `Prism-RI`).

## 2. Repository Structure to Generate
```text
prism-suite/
├── .github/workflows/
│   ├── ci.yml                     # Smoke-tests CLI orchestration across all 4 modules
│   └── bundle_release.yml         # Downloads all 4 repos, renders white papers, and builds a single .zip release
├── src/prism_suite/
│   ├── __init__.py
│   ├── registry.py                # Metadata, GitHub URLs, Zenodo DOIs & module entry points
│   ├── cli.py                     # Unified `prism` CLI (run, status, bundle-docs, verify)
│   └── orchestrator.py            # Sequential runner + master close summary report
├── tests/
│   └── test_cli.py                # Pytest suite verifying CLI commands, registry integrity & error handling
├── CLAUDE.md
├── pyproject.toml
└── README.md
```

## 3. Technical & CLI Specifications
- **Stack:** Python 3.11+, standard library (`argparse`, `subprocess`, `importlib.metadata`, `zipfile`, `json`, `pathlib`) for zero extra overhead, plus `pytest` for dev testing.
- **Graceful Optional Handling:** If a user installs `prism-suite` with `--no-deps` or only has a subset of the four packages installed locally, `prism status` and `prism run <module>` must report clear, actionable installation instructions rather than raw tracebacks.
- **Required CLI Commands (`prism`):**
  - `prism status` — Lists all 4 modules, installed versions, domain scope, and Zenodo DOIs.
  - `prism run life-expenses` — Executes `Prism-17` pipeline.
  - `prism run life-csm` — Executes `Prism-CSM` pipeline.
  - `prism run pc-gross` — Executes `Prism-PC-Bridge` pipeline.
  - `prism run pc-net` — Executes `Prism-RI` pipeline.
  - `prism run all --verify` — Runs all installed pipelines in sequence, executes their `pytest` control gates, and writes a unified `suite_close_summary.json`.
- **GitHub Actions Release Bundler (`.github/workflows/bundle_release.yml`):**
  - Triggered on version tags (`v*`) or `workflow_dispatch`.
  - Clones `Prism-17`, `Prism-CSM`, `Prism-PC-Bridge`, and `Prism-RI` from `https://github.com`, compiles available Markdown/Quarto documentation via Pandoc, packages all source code, JupyterLite notebooks, and compiled white papers into `prism-suite-vX.Y.Z-complete.zip`, and attaches it to a GitHub Release (ready for Zenodo archival).

## 4. Verification Commands
```bash
pip install -e ".[dev]" --no-deps
prism --help
prism status
pytest -v
```
