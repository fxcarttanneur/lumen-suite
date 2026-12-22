# lumen-suite

One command line, one close run and one release archive for the six Lumen actuarial close modules. The suite and its modules were called Prism until December 2026. The command is now `lumen` instead of `prism`.

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25489089.svg)](https://doi.org/10.5281/zenodo.25489089) Releases of lumen-suite are archived on Zenodo; cite all versions with [10.5281/zenodo.25489089](https://doi.org/10.5281/zenodo.25489089).

`lumen-suite` is an umbrella package. It holds no actuarial formulas, datasets or valuation engines
of its own: it installs the six upstream repositories as dependencies, calls their public entry
points in sequence, and writes a single close summary for the group. The suite itself uses only the
Python standard library.

| CLI key | Repository | Domain | Scope | Standard | Zenodo DOI |
|---|---|---|---|---|---|
| `life-expenses` | [Lumen-17](https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses) | Life | GL expense attribution and two-stage step-down | IFRS 17.B65-B66 | [10.5281/zenodo.25092978](https://doi.org/10.5281/zenodo.25092978) |
| `life-csm` | [Lumen-CSM](https://github.com/fxcarttanneur/lumen-csm-ifrs17-reconciler) | Life | CSM roll-forward (GMM and VFA) and FIS Prophet to SAP FPSL tie-out | IFRS 17.38-46, B96-B119 | [10.5281/zenodo.25410862](https://doi.org/10.5281/zenodo.25410862) |
| `life-aom` | [Lumen-AoM](https://github.com/fxcarttanneur/lumen-aom) | Life | Analysis of movement of the LRC (BEL, RA, CSM, loss component) and CFO variance commentary, GMM and VFA | IFRS 17.40-52, 101-104, B96-B119 | [10.5281/zenodo.25489079](https://doi.org/10.5281/zenodo.25489079) |
| `life-bridge` | [Lumen-Life-Bridge](https://github.com/fxcarttanneur/lumen-life-bridge) | Life | Swiss statutory (CO/FINMA) to IFRS 17 equity and profit bridge, GMM and VFA | IFRS 17.33-47, 88, B119; CO, AVO-FINMA | [10.5281/zenodo.25533879](https://doi.org/10.5281/zenodo.25533879) |
| `pc-gross` | [Lumen-PC-Bridge](https://github.com/fxcarttanneur/Lumen-PC-Bridge) | P&C | Gross Swiss Local GAAP (CO/FINMA) to IFRS 17 PAA combined ratio walk | IFRS 17.53-59, LIC | [10.5281/zenodo.25380818](https://doi.org/10.5281/zenodo.25380818) |
| `pc-net` | [Lumen-RI](https://github.com/fxcarttanneur/Lumen-RI) | P&C | Reinsurance held and gross-to-net close bridge | IFRS 17.60-70A | [10.5281/zenodo.25393819](https://doi.org/10.5281/zenodo.25393819) |

Life logic (Lumen-CSM, Lumen-AoM, Lumen-Life-Bridge) and P&C PAA/LIC logic (Lumen-PC-Bridge, Lumen-RI) stay in separate
packages. The registry enforces this: a package can belong to one domain only, and a module's
pipeline may only call into its own package.

## What it changes in the close

For a composite insurer running all six modules, the modules' own documentation gives these figures ([details and sources](docs/close-kpis.md)):

| KPI | Today | With Lumen | Kind |
| :-- | :-- | :-- | :-- |
| Life CFO sign-off | WD13 | WD7, **6 working days earlier** | estimate |
| Analyst hours per quarterly CSM close | 54 h | 7 h, **-87%** (188 h a year per entity) | estimate |
| Life AoM waterfall assembly | 4.5 working days | under 2 hours | estimate |
| P&C Combined Ratio walk and ceded close | 3 to 5 days, then 2 to 3 more | inside one close run, towards a **3-day P&C close** | target |
| Machine time, all six modules | | **seconds** per close on the synthetic books | measured |

Estimates and targets describe a typical manual close; no real close was observed to produce them. Machine times are measured.

## Install

Python 3.11 or later.

**Everything** (the CLI plus all six modules, pulled from GitHub):

```bash
git clone https://github.com/fxcarttanneur/lumen-suite.git
cd lumen-suite
pip install -e ".[dev]"
```

**The CLI alone**, for example when you already have some modules checked out locally:

```bash
pip install -e ".[dev]" --no-deps
pip install pytest          # --no-deps skips the dev extra's pytest too
lumen status                # shows which modules are missing and the exact command to add each
```

**One module at a time:**

```bash
pip install "lumen-ri @ git+https://github.com/fxcarttanneur/Lumen-RI.git"
```

To have `lumen run --verify` run a module's own pytest control gates, install that module from a
local checkout with `pip install -e path/to/Lumen-RI`. The suite finds the checkout's `tests/`
folder through the package's install record.

> On Windows with the Microsoft Store Python, `pip` puts `lumen.exe` in a user Scripts folder that
> is often not on `PATH`. If `lumen` is not found, use `python -m lumen_suite` instead, or add the
> folder that `pip` names in its warning to your `PATH`.

## Commands

```text
lumen status [--json]
lumen run {life-expenses,life-csm,life-aom,life-bridge,pc-gross,pc-net,all} [--verify] [--workdir DIR] [--summary FILE] [--strict]
lumen verify [--strict]
lumen bundle-docs --sources DIR [--rendered DIR] [--out DIR] [--version X.Y.Z]
lumen --version
```

`python -m lumen_suite ...` is the same command.

### `lumen status`

Lists the six modules with installed version, domain, scope, accounting references and DOI. Missing
modules are listed with the `pip install` line that adds them. It never fails because a module is
absent. `--json` prints the same as machine-readable JSON.

```text
MODULE          REPOSITORY        VERSION         DOMAIN DOI
--------------------------------------------------------------------------------
life-expenses   Lumen-17          not installed   Life   10.5281/zenodo.25092978
life-csm        Lumen-CSM         not installed   Life   10.5281/zenodo.25410862
life-aom        Lumen-AoM         not installed   Life   10.5281/zenodo.25489079
life-bridge     Lumen-Life-Bridge not installed   Life   10.5281/zenodo.25533879
pc-gross        Lumen-PC-Bridge   0.1.0           P&C    10.5281/zenodo.25380818
pc-net          Lumen-RI          0.1.0           P&C    10.5281/zenodo.25393819

2 of 6 modules installed. To add the missing ones:
  pip install "lumen17 @ git+https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git"
  pip install "lumen-csm @ git+https://github.com/fxcarttanneur/lumen-csm-ifrs17-reconciler.git"
  pip install "lumen-aom @ git+https://github.com/fxcarttanneur/lumen-aom.git"
  pip install "lumen-life-bridge @ git+https://github.com/fxcarttanneur/lumen-life-bridge.git"
```

### `lumen run <module>`

Runs one module's pipeline. Each step is a separate `python -m` process calling the upstream
package's own entry point, so modules never share state:

| Key | Steps |
|---|---|
| `life-expenses` | `lumen17.data_generator --year 2026 --seed 17 --out <data>`, then `lumen17.pipeline --data <data> --year 2026 --out <outputs>` (12 monthly close packs) |
| `life-csm` | `lumen_csm.data_generator --year 2026 --seed 17 --out <data>`, then `lumen_csm.pipeline --data <data> --year 2026 --out <outputs>` (four quarterly Audit Packs, CTRL-01..12) |
| `life-aom` | `lumen_aom.data_generator --seed 17 --out <data>`, then `lumen_aom.pipeline --data <data> --year 2026 --out <outputs>` (four quarterly Audit Packs, AOM-01..10) |
| `life-bridge` | `lumen_life_bridge.data_generator --seed 17 --out <data>`, then `lumen_life_bridge.pipeline --data <data> --year 2026 --out <outputs>` (four quarterly Audit Packs, BRG-01..10) |
| `pc-gross` | `lumen_pc.data_generator --out <data>`, then `lumen_pc.bridge_reconciler --data <data> --out <outputs>` (CTL-01..08, audit pack) |
| `pc-net` | `lumen_ri.data_generator --data-dir <data>`, then `lumen_ri.ri_bridge --data-dir <data> --out-dir <outputs>` (CTL-01..08, audit pack) |

Inputs and outputs go to `<workdir>/<key>/data` and `<workdir>/<key>/outputs` (default work
directory `lumen_runs/`), never into the installed packages. If the module is not installed, the
command says so, prints the install line and exits with code 2.

### `lumen run all --verify`

Runs every installed module in the order above, skipping the missing ones with an install hint.
With `--verify`, after a module's pipeline passes, its pytest control gates run from its source
checkout; a module installed from a wheel has no tests on disk, so its pipeline's built-in controls
are the gate. The run writes `suite_close_summary.json`:

```json
{
  "suite": "lumen-suite",
  "suite_version": "0.3.0",
  "generated_at": "2026-12-18T18:30:00+00:00",
  "verify": true,
  "overall_status": "passed",
  "counts": {"passed": 2, "failed": 0, "skipped": 2},
  "modules": [
    {"key": "pc-net", "name": "Lumen-RI", "domain": "P&C", "status": "passed", "version": "0.1.0",
     "doi": "10.5281/zenodo.25393819", "workdir": "...", "steps": [...], "verify": {...}, "seconds": 14.2}
  ]
}
```

Each step records its command, exit code, duration and the last lines of its output. `--strict`
turns skipped modules into a failure, which is what a full production close should use.

### `lumen verify`

Checks the registry (unique keys and packages, valid DOIs, one domain per package, pipelines that
stay inside their own package) and that every installed module's entry points can be imported.
`--strict` also fails when a module is not installed.

### `lumen bundle-docs`

Packages cloned module repositories into `lumen-suite-vX.Y.Z-complete.zip`: per module its README,
licence, citation file, `pyproject.toml`, `src/`, `docs/`, `notebooks/`, `lite/` (JupyterLite),
`data/`, `tests/`, `governance/` and `scripts/`, plus any compiled white papers from `--rendered`
under `white-papers/<repo>/`. Git metadata, caches and build folders are left out. A
`MANIFEST.json` in the zip lists each module's DOI, file count and whether it was bundled or missing.

```bash
mkdir sources
git clone https://github.com/fxcarttanneur/Lumen-RI.git sources/Lumen-RI
lumen bundle-docs --sources sources --out dist --version 0.3.0
```

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. Modules that are not installed are skipped, not failed (unless `--strict`). |
| 1 | A pipeline step, a control gate or a check failed. |
| 2 | Usage error, or the module you asked to run is not installed. |

## Continuous integration

`.github/workflows/ci.yml` has two jobs:

- **CLI only** installs the suite with `--no-deps` on Linux, Windows and macOS for Python 3.11 to
  3.13, then runs `lumen --help`, `lumen status`, `lumen verify` and `pytest`. This proves the
  no-modules path works everywhere.
- **Orchestration across all modules** clones each module repository, installs it editable and runs
  `lumen run all --verify`, uploading the close summary and audit packs as an artifact. A repository
  that cannot be cloned is reported as a warning and skipped.

## Release bundle

`.github/workflows/bundle_release.yml` runs on a `v*` tag or by hand. It clones the six
repositories (Lumen-17 lives at `lumen-17-ifrs17-expenses`, Lumen-CSM at `lumen-csm-ifrs17-reconciler`, Lumen-AoM at `lumen-aom`, Lumen-Life-Bridge at `lumen-life-bridge`), renders Quarto documents and each module's `docs/white-paper.md` and chapter set with
Pandoc (HTML and DOCX), builds the zip with `lumen bundle-docs`, and attaches
`lumen-suite-vX.Y.Z-complete.zip` to the GitHub Release. Turn on the Zenodo GitHub integration for
this repository and every release is archived with its own DOI.

If any module repository is private, add a read-only token as the repository secret
`LUMEN_REPOS_TOKEN`; both workflows use it for cloning when present.

## Development

```bash
pip install -e ".[dev]" --no-deps
lumen --help
lumen status
pytest -v
```

The tests never run the real upstream pipelines. A throwaway package stands in for a module, so the
suite passes the same way with zero, some or all six modules installed. They cover the registry,
every CLI command, missing-module handling, a mixed pass/fail/skip run with its summary JSON, the
pytest gate runner and the release zip.

Layout:

```text
src/lumen_suite/
  registry.py      module metadata, GitHub URLs, DOIs, entry points, integrity checks
  orchestrator.py  sequential runner, summary JSON, release bundler
  cli.py           the `lumen` command
tests/test_cli.py
```

To add or change a module, edit `MODULES` in `registry.py`. `lumen verify` and the tests check the
result.

## Licence

MIT. Each upstream module carries its own licence and citation file.
