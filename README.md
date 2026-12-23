# lumen-suite

One command line, one close run and one release archive for the Lumen actuarial close modules.

> **Part of the Lumen series.** The series is made of nine separate IFRS 17 case studies on synthetic data. All of them are listed on the [Lumen home page](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs).

`lumen-suite` is an umbrella package. It holds no actuarial formulas, datasets or valuation engines
of its own: it finds the modules you have installed, calls their public entry points in sequence,
and writes a single close summary for the group. The suite itself uses only the
Python standard library.

![Terminal recording of lumen run life-expenses: twelve monthly closes on synthetic data, then the files of one Audit Pack](docs/assets/lumen-run.gif)

*`lumen run life-expenses` on the synthetic insurer, in real time. Long lines are cut with "…". `needs_review` is expected: the data contains vague postings and out-of-date studies that a person has to clear.*

## Editions

**Community (free, MIT).** This repository and Lumen-17. Together they run a full IFRS 17 expense
close from the command line on synthetic data.

**Commercial.** Lumen Suite Pro is a separate private package that adds eight commercial modules to the
same `lumen` command, for one close across life and P&C. It is not part of this repository. The
[documentation](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs) describes each module.

Module and suite versions released under the MIT licence before these changes keep that licence.

| CLI key | Module | Domain | Scope | Standard |
|---|---|---|---|---|
| `life-expenses` | [Lumen-17](https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses) | Life | GL expense attribution and two-stage step-down | IFRS 17.B65-B66 |

## Install

Python 3.11 or later.

**The Community edition** (the CLI plus Lumen-17):

```bash
pip install "lumen-suite @ git+https://github.com/fxcarttanneur/lumen-suite.git"
lumen run life-expenses
```

**The CLI alone**, or to work on the suite itself:

```bash
git clone https://github.com/fxcarttanneur/lumen-suite.git
cd lumen-suite
pip install -e ".[dev]" --no-deps
pip install pytest          # --no-deps skips the dev extra's pytest too
lumen status                # shows whether Lumen-17 is installed and how to get it
```

To have `lumen run --verify` run a module's own pytest control gates, install that module from a
local checkout with `pip install -e path/to/Lumen-17`. The suite finds the checkout's `tests/`
folder through the package's install record.

> On Windows with the Microsoft Store Python, `pip` puts `lumen.exe` in a user Scripts folder that
> is often not on `PATH`. If `lumen` is not found, use `python -m lumen_suite` instead, or add the
> folder that `pip` names in its warning to your `PATH`.

## Commands

```text
lumen status [--json]
lumen run {life-expenses,all} [--verify] [--workdir DIR] [--summary FILE] [--strict]
lumen verify [--strict]
lumen bundle-docs --sources DIR [--rendered DIR] [--out DIR] [--version X.Y.Z]
lumen --version
```

`python -m lumen_suite ...` is the same command.

### `lumen status`

Lists the modules with installed version, domain, edition, scope and accounting references. A missing
module is listed with the `pip install` line that adds it. The command never fails because a module is
absent. `--json` prints the same as machine-readable JSON.

### `lumen run <module>`

Runs one module's pipeline. Each step is a separate `python -m` process calling the upstream
package's own entry point, so modules never share state:

| Key | Steps |
|---|---|
| `life-expenses` | `lumen17.data_generator --year 2026 --seed 17 --out <data>`, then `lumen17.pipeline --data <data> --year 2026 --out <outputs>` (12 monthly close packs) |

Inputs and outputs go to `<workdir>/<key>/data` and `<workdir>/<key>/outputs` (default work
directory `lumen_runs/`), never into the installed packages. If the module is not installed, the
command says so, prints how to get it and exits with code 2.

### `lumen run all --verify`

Runs every installed module in order, skipping the missing ones with a note on how to get them.
With `--verify`, after a module's pipeline passes, its pytest control gates run from its source
checkout; a module installed from a wheel has no tests on disk, so its pipeline's built-in controls
are the gate. The run writes `suite_close_summary.json`:

```json
{
  "suite": "lumen-suite",
  "suite_version": "0.5.0",
  "generated_at": "2026-12-18T18:30:00+00:00",
  "verify": true,
  "overall_status": "passed",
  "counts": {"passed": 1, "failed": 0, "skipped": 0},
  "modules": [
    {"key": "life-expenses", "name": "Lumen-17", "domain": "Life", "status": "passed", "version": "...",
     "doi": "...", "workdir": "...", "steps": [...], "verify": {...}, "seconds": 4.0}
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

Packages cloned module repositories into `lumen-suite-vX.Y.Z-community.zip`: per module its README,
licence, `pyproject.toml`, source code, `docs/`, `notebooks/`, `lite/` (JupyterLite),
`data/`, `tests/`, `governance/` and `scripts/`, plus any compiled white papers from `--rendered`
under `white-papers/<module>/`. Git metadata, caches and build folders are left out. A
`MANIFEST.json` in the zip lists each module's DOI, file count and status.

```bash
mkdir sources
git clone https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git sources/Lumen-17
lumen bundle-docs --sources sources --out dist --version 0.5.0
```

## Make it your own

`lumen run` closes the synthetic insurer, to show the whole chain and to test an installation. To close
your own ledger, you fill in a data folder and run the module itself. In Lumen-17, you set your cost
centres, products, currency and thresholds in files and describe your own extracts once, without
touching the code. Chapter 7, "Make it your own", of the
[Lumen-17 documentation](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-17) takes you through it.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success. Modules that are not installed are skipped, not failed (unless `--strict`). |
| 1 | A pipeline step, a control gate or a check failed. |
| 2 | Usage error, or the module you asked to run is not installed. |

## Continuous integration

`.github/workflows/ci.yml` has two jobs:

- **CLI only** installs the suite with `--no-deps` on Linux and Windows for Python 3.11 to
  3.13, then runs `lumen --help`, `lumen status`, `lumen verify` and `pytest`. This proves the
  no-modules path works everywhere.
- **Community edition** clones Lumen-17, runs `lumen run life-expenses --verify` and uploads the close
  summary and audit packs as an artifact.

`.github/workflows/macos.yml` runs the **CLI only** checks on macOS every Monday, or by hand.

## Release bundle

`.github/workflows/bundle_release.yml` runs on a `v*` tag or by hand. It clones Lumen-17, renders its
documentation with Pandoc, builds the zip with `lumen bundle-docs`, and attaches
`lumen-suite-vX.Y.Z-community.zip` to the GitHub Release. It never clones a commercial
module, because release files are public.

## Development

```bash
pip install -e ".[dev]" --no-deps
lumen --help
lumen status
pytest -v
```

The tests never run the real upstream pipelines. A throwaway package stands in for a module, so the
suite passes the same way with or without Lumen-17 installed. They cover the registry, extensions,
every CLI command, missing-module handling, a mixed pass/fail/skip run with its summary JSON, the
pytest gate runner and the release zip.

Layout:

```text
src/lumen_suite/
  module.py        the description of one module and its pipeline steps
  registry.py      the modules of the free edition, extensions, integrity checks
  orchestrator.py  sequential runner, summary JSON, release bundler
  cli.py           the `lumen` command
tests/test_cli.py
```

To change a module of the free edition, edit `CORE_MODULES` in `registry.py`. `lumen verify` and the
tests check the result.

A separate package can add modules without a change here. It provides a tuple of
`lumen_suite.module.Module` objects under the `lumen_suite.modules` entry point group:

```toml
[project.entry-points."lumen_suite.modules"]
my-modules = "my_package.modules:MODULES"
```

## Licence

MIT for this repository. Lumen-17 is also MIT. Lumen Suite Pro and the commercial modules
have their own licence.

To cite lumen-suite, use [10.5281/zenodo.25489089](https://doi.org/10.5281/zenodo.25489089).
