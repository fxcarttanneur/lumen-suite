"""Sequential runner for the Lumen modules and writer of the master close summary.

Every step runs in a child process (``python -m ...``) so that one module's failure, imports or
global state can never leak into another's. Each module gets its own folder under the work
directory: ``<workdir>/<key>/data`` for inputs and ``<workdir>/<key>/outputs`` for results.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import time
import zipfile
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Callable, Iterable

from lumen_suite import __version__
from lumen_suite.controls import covers, find_packs
from lumen_suite.registry import MODULES, Module, Step

SUMMARY_FILENAME = "suite_close_summary.json"

PASSED = "passed"
FAILED = "failed"
SKIPPED = "skipped"

SYNTHETIC = "synthetic"
OWN = "own"
TIMED_OUT = -1  # return code of a step that ran out of time
MARKER = ".lumen-synthetic.json"  # hashes of the synthetic files, so that a later run knows its own
_OS_FILES = {".DS_Store", "Thumbs.db", "desktop.ini", MARKER}

Echo = Callable[[str], None]


@dataclass
class StepResult:
    label: str
    command: list[str]
    returncode: int
    seconds: float
    output_tail: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0


@dataclass
class ModuleResult:
    key: str
    name: str
    domain: str
    status: str
    version: str | None = None
    doi: str | None = None
    workdir: str | None = None
    message: str = ""
    steps: list[StepResult] = field(default_factory=list)
    verify: StepResult | None = None
    seconds: float = 0.0
    data: str = SYNTHETIC
    period: str | None = None


class InputError(ValueError):
    """The folders or the period cannot be used. Nothing was run."""


def _hashes(folder: Path) -> dict[str, str]:
    files = sorted(p for p in folder.rglob("*") if p.is_file() and p.name not in _OS_FILES)
    result = {}
    for p in files:
        with p.open("rb") as fh:
            result[p.relative_to(folder).as_posix()] = hashlib.file_digest(fh, "sha256").hexdigest()
    return result


def _foreign_files(data: Path) -> list[str]:
    """Files in a synthetic data folder that the last synthetic run did not leave there as they are."""
    now = _hashes(data)
    try:
        known = json.loads((data / MARKER).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        known = {}
    return [name for name, sha in now.items() if known.get(name) != sha]


def _is_synthetic(data: Path) -> bool:
    return (data / MARKER).is_file() and not _foreign_files(data)


def data_label(out: Path) -> str:
    """Whether the results in ``out`` come from synthetic data or the user's own, or "unknown"."""
    if (out.parent / "data" / MARKER).is_file():
        return SYNTHETIC
    try:
        labels = {m["data"] for m in json.loads((out / SUMMARY_FILENAME).read_text(encoding="utf-8"))["modules"]}
    except (OSError, ValueError, KeyError, TypeError):
        return "unknown"
    return labels.pop() if len(labels) == 1 else "unknown"


def _child_env() -> dict[str, str]:
    env = dict(os.environ)
    env.setdefault("PYTHONIOENCODING", "utf-8")
    env.setdefault("MPLBACKEND", "Agg")  # never open plot windows from a batch run
    return env


def _run(label: str, argv: list[str], cwd: Path, echo: Echo, tail_lines: int = 20,
         timeout: float | None = None) -> StepResult:
    cmd = [sys.executable, *argv]
    echo(f"  -> {label}: python {' '.join(argv)}")
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            cmd, cwd=cwd, env=_child_env(), stdin=subprocess.DEVNULL, capture_output=True, text=True,
            encoding="utf-8", errors="replace", timeout=timeout,
        )
    except subprocess.TimeoutExpired:  # the child has been stopped
        message = f"stopped after {timeout:g} seconds"
        echo(f"     {message}")
        return StepResult(label, cmd, TIMED_OUT, round(time.perf_counter() - start, 3), message)
    seconds = time.perf_counter() - start
    combined = (proc.stdout or "") + (proc.stderr or "")
    lines = combined.rstrip().splitlines()
    for line in lines:
        echo(f"     {line}")
    return StepResult(label, cmd, proc.returncode, round(seconds, 3), "\n".join(lines[-tail_lines:]))


def _verify(module: Module, cwd: Path, echo: Echo) -> StepResult | None:
    """Run the module's pytest control gates from its source checkout, when there is one."""
    root = module.source_checkout()
    tests = root / "tests" if root else None
    if tests is None or not tests.is_dir():
        echo(f"  -> control gates: no source checkout with tests/ for {module.name}; "
             "the pipeline's built-in controls are the gate")
        return None
    return _run("pytest control gates", ["-m", "pytest", "-q", str(tests), "-p", "no:cacheprovider"], root, echo)


def _run_steps(steps: Iterable[Step], result: ModuleResult, data: Path, out: Path, cwd: Path, echo: Echo,
               period: str = "", timeout: float | None = None) -> None:
    result.status = PASSED
    for step in steps:
        sr = _run(step.label, step.argv(data, out, period), cwd, echo, timeout=timeout)
        result.steps.append(sr)
        if not sr.ok:
            result.status = FAILED
            result.message = (f"step '{step.label}' " + (sr.output_tail if sr.returncode == TIMED_OUT
                                                         else f"exited with code {sr.returncode}"))
            break


def close_own_data(module: Module, data: Path | str, period: str, out: Path | str, echo: Echo = print,
                   timeout: float | None = None) -> ModuleResult:
    """Close ``period`` from a data folder that the user filled in. No synthetic data is generated.

    Raises ``InputError`` before anything runs or is written when the request is not safe: folders
    that overlap, a period of the wrong form, or a period that already has results in ``out``.
    """
    data, out = Path(data).resolve(), Path(out).resolve()
    if not module.close:
        raise InputError(f"{module.name} cannot be run on your own data from this command yet")
    match = next((c for c in module.close if re.fullmatch(c.period, period, re.ASCII)), None)
    if match is None:
        raise InputError(f"period {period!r} is not valid for {module.name}. Examples: "
                         + ", ".join(c.example for c in module.close))
    if not data.is_dir():
        raise InputError(f"data folder {data} does not exist")
    if out.exists() and not out.is_dir():
        raise InputError(f"{out} is not a folder")
    if data == out or data in out.parents or out in data.parents:
        raise InputError("the data folder and the output folder must be separate, and neither inside the other")
    if (out.parent / "data" / MARKER).is_file():
        raise InputError(f"{out} belongs to a synthetic run. Choose another output folder")
    results = find_packs(module, out)
    if results and match.fresh:
        raise InputError(f"{out} already holds results, and {module.name} writes several periods at once. "
                         "Results are never overwritten: choose an empty --out")
    closed = [name or "a close" for name, _ in results if not name or covers(period, name)]
    if closed:
        raise InputError(f"{out} already holds results for {', '.join(closed)}. Results are never overwritten: "
                         "choose another --out, or move the old results away")

    result = ModuleResult(module.key, module.name, module.domain, FAILED, module.installed_version(), module.doi,
                          workdir=str(out), data=SYNTHETIC if _is_synthetic(data) else OWN, period=period)
    out.mkdir(parents=True, exist_ok=True)
    echo(f"[{module.key}] {module.name} {result.version} on {data}, period {period}")
    start = time.perf_counter()
    before = _hashes(data)
    _run_steps(match.steps, result, data, out, out, echo, period, timeout)
    if _hashes(data) != before:
        result.status = FAILED
        result.message = "the data folder changed during the run, so the results cannot be relied on"
    result.seconds = round(time.perf_counter() - start, 3)
    echo(f"[{module.key}] {result.status.upper()}" + (f": {result.message}" if result.message else ""))
    return result


def run_module(module: Module, workdir: Path, verify: bool = False, echo: Echo = print,
               timeout: float | None = None) -> ModuleResult:
    version = module.installed_version()
    result = ModuleResult(module.key, module.name, module.domain, SKIPPED, version, module.doi)
    if version is None:
        result.message = f"{module.name} is not installed. {module.install_hint}"
        echo(f"[{module.key}] skipped: {result.message}")
        return result

    mdir = (workdir / module.key).resolve()
    data, out = mdir / "data", mdir / "outputs"
    data.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    result.workdir = str(mdir)

    foreign = _foreign_files(data)
    if foreign:
        result.status = FAILED
        shown = ", ".join(foreign[:3]) + (", ..." if len(foreign) > 3 else "")
        result.message = (f"{data} holds files that the last synthetic run did not write ({shown}), and this run "
                          "could overwrite them. Choose another --workdir, or delete the folder if you do not "
                          "need it. To close your own data, use --data, --period and --out")
        echo(f"[{module.key}] FAILED: {result.message}")
        return result

    echo(f"[{module.key}] {module.name} {version} ({module.domain}: {module.scope})")
    start = time.perf_counter()
    try:
        _run_steps(module.pipeline, result, data, out, mdir, echo, timeout=timeout)
    finally:
        (data / MARKER).write_text(json.dumps(_hashes(data), indent=2), encoding="utf-8")
    if verify and result.status == PASSED:
        result.verify = _verify(module, mdir, echo)
        if result.verify is not None and not result.verify.ok:
            result.status = FAILED
            result.message = f"pytest control gates exited with code {result.verify.returncode}"
    result.seconds = round(time.perf_counter() - start, 3)
    echo(f"[{module.key}] {result.status.upper()}" + (f": {result.message}" if result.message else ""))
    return result


def build_summary(results: Iterable[ModuleResult], verify: bool, workdir: Path) -> dict:
    results = list(results)
    counts = {s: sum(r.status == s for r in results) for s in (PASSED, FAILED, SKIPPED)}
    if counts[FAILED]:
        overall = FAILED
    elif counts[PASSED]:
        overall = PASSED
    else:
        overall = SKIPPED
    return {
        "suite": "lumen-suite",
        "suite_version": __version__,
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "workdir": str(workdir.resolve()),
        "verify": verify,
        "overall_status": overall,
        "counts": counts,
        "modules": [asdict(r) for r in results],
    }


def run_suite(
    modules: Iterable[Module] = MODULES,
    workdir: Path | str = "lumen_runs",
    verify: bool = False,
    summary_path: Path | str | None = None,
    echo: Echo = print,
) -> dict:
    """Run every installed module in order, skip the missing ones, and write the summary JSON."""
    workdir = Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    results = [run_module(m, workdir, verify=verify, echo=echo) for m in modules]
    return write_summary(results, verify, workdir, summary_path)


def write_summary(results: Iterable[ModuleResult], verify: bool, workdir: Path,
                  summary_path: Path | str | None = None) -> dict:
    summary = build_summary(results, verify, workdir)
    path = Path(summary_path) if summary_path else workdir / SUMMARY_FILENAME
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(summary, indent=2), encoding="utf-8")
    summary["summary_path"] = str(path.resolve())
    return summary


# --- release bundle -------------------------------------------------------------------------------

BUNDLE_DIRS = ("src", "docs", "notebooks", "lite", "data", "tests", "governance", "scripts")
BUNDLE_FILES = ("README.md", "LICENSE", "pyproject.toml", "CLAUDE.md")
_SKIP_PARTS = {".git", "__pycache__", ".pytest_cache", ".ipynb_checkpoints", ".venv", "node_modules"}


def _bundle_entries(repo: Path, package: str) -> Iterable[Path]:
    """Files to package. ``package`` is the module's import package, for repositories without ``src/``."""
    for name in BUNDLE_FILES:
        if (repo / name).is_file():
            yield repo / name
    for d in (package, *BUNDLE_DIRS):
        base = repo / d
        if not base.is_dir():
            continue
        for p in sorted(base.rglob("*")):
            parts = p.relative_to(repo).parts
            if not p.is_file() or _SKIP_PARTS & set(parts) or any(x.endswith(".egg-info") for x in parts):
                continue
            yield p


def bundle(
    sources: Path | str,
    out_dir: Path | str = "dist",
    version: str | None = None,
    rendered: Path | str | None = None,
    modules: Iterable[Module] = MODULES,
    echo: Echo = print,
    include_commercial: bool = False,
) -> tuple[Path, dict]:
    """Package the cloned module repositories into ``lumen-suite-vX.Y.Z-community.zip``.

    Commercial modules are left out even when a checkout is present, because the zip is attached to
    a public release. ``include_commercial`` packages them too, as ``...-complete.zip``, for private use.

    ``sources`` holds one checkout per module, named after the repository (``Lumen-RI`` ...).
    ``rendered`` optionally holds compiled white papers, laid out as ``<repo name>/<file>``.
    Missing checkouts are recorded in the manifest, not fatal.
    """
    sources, out_dir = Path(sources), Path(out_dir)
    version = (version or __version__).lstrip("v")
    root = f"lumen-suite-v{version}"
    out_dir.mkdir(parents=True, exist_ok=True)
    edition = "complete" if include_commercial else "community"
    zpath = out_dir / f"{root}-{edition}.zip"
    manifest: dict = {"suite_version": version, "edition": edition, "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                      "modules": []}
    with zipfile.ZipFile(zpath, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for m in modules:
            entry = {"key": m.key, "name": m.name, "tier": m.tier,
                     "repository": None if m.is_commercial else m.repo_url, "doi": m.doi, "files": 0,
                     "white_papers": []}
            if m.is_commercial and not include_commercial:
                entry["status"] = "commercial"
                echo(f"[bundle] {m.name}: commercial module, left out")
                manifest["modules"].append(entry)
                continue
            repo = _find_checkout(sources, m)
            if repo is None:
                entry["status"] = "missing"
                echo(f"[bundle] {m.name}: no checkout under {sources}, skipped")
                manifest["modules"].append(entry)
                continue
            for f in _bundle_entries(repo, m.import_name):
                zf.write(f, f"{root}/{m.name}/{f.relative_to(repo).as_posix()}")
                entry["files"] += 1
            if rendered:
                rdir = Path(rendered) / m.name
                if rdir.is_dir():
                    for f in sorted(p for p in rdir.rglob("*") if p.is_file()):
                        arc = f"{root}/white-papers/{m.name}/{f.relative_to(rdir).as_posix()}"
                        zf.write(f, arc)
                        entry["white_papers"].append(arc)
            entry["status"] = "bundled"
            echo(f"[bundle] {m.name}: {entry['files']} files, {len(entry['white_papers'])} white paper file(s)")
            manifest["modules"].append(entry)
        zf.writestr(f"{root}/MANIFEST.json", json.dumps(manifest, indent=2))
    return zpath, manifest


def _find_checkout(sources: Path, module: Module) -> Path | None:
    if not sources.is_dir():
        return None
    wanted = {module.name.lower(), module.repo_slug.lower()}
    for child in sources.iterdir():
        if child.is_dir() and child.name.lower().replace("_", "-") in wanted:
            return child
    return None
