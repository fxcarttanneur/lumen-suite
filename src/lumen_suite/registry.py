"""The modules that the suite can run.

The free edition holds Lumen-17. An installed extension package can add modules through the
``lumen_suite.modules`` entry point group: the entry point names a tuple of ``Module`` objects.
Nothing here computes anything actuarial. Each module's pipeline is a list of ``python -m`` calls
into the upstream package's own public entry points. ``{data}`` and ``{out}`` in step arguments are
replaced by the orchestrator with per-module folders inside the run's work directory.
"""

from __future__ import annotations

import re
from importlib.metadata import entry_points

from lumen_suite.module import (  # noqa: F401  (re-exported)
    COMMERCIAL, DOMAINS, GITHUB_BASE, GITHUB_OWNER, GROUP, LIFE, OPEN, PC, TIERS, Close, Module, Step,
)

EXTENSION_GROUP = "lumen_suite.modules"

CORE_MODULES: tuple[Module, ...] = (
    Module(
        key="life-expenses",
        name="Lumen-17",
        distribution="lumen17",
        import_name="lumen17",
        domain=LIFE,
        scope="IFRS 17 GL expense attribution and two-stage step-down",
        standard="IFRS 17.B65-B66",
        doi="10.5281/zenodo.25092978",
        pipeline=(
            Step("synthetic data", "lumen17.data_generator", ("--year", "2026", "--seed", "17", "--out", "{data}")),
            Step("monthly close FY2026", "lumen17.pipeline", ("--data", "{data}", "--year", "2026", "--out", "{out}")),
        ),
        repo="lumen-17-ifrs17-expenses",
        close=(
            Close(r"\d{4}-\d{2}", "2026-07",
                  (Step("monthly close", "lumen17.pipeline", ("--data", "{data}", "--month", "{period}", "--out", "{out}")),)),
            Close(r"\d{4}", "2026",
                  (Step("twelve monthly closes", "lumen17.pipeline", ("--data", "{data}", "--year", "{period}", "--out", "{out}")),)),
        ),
        controls="*/controls.json",
        totals=("gl_total", "bucket_totals", "n_postings", "n_exceptions", "exceptions_amount"),
    ),
)


def load_extensions() -> tuple[tuple[Module, ...], tuple[str, ...]]:
    """Modules added by installed extension packages, and a message for each one that cannot be loaded."""
    modules: list[Module] = []
    errors: list[str] = []
    for ep in sorted(entry_points(group=EXTENSION_GROUP), key=lambda e: e.name):
        try:
            added = tuple(ep.load())
            if not all(isinstance(m, Module) for m in added):
                raise TypeError("it does not provide Module objects")
        except Exception as exc:  # a broken extension must not stop the free edition
            errors.append(f"extension {ep.name!r} could not be loaded: {exc}")
        else:
            modules.extend(added)
    return tuple(modules), tuple(errors)


_EXTRA, EXTENSION_ERRORS = load_extensions()
MODULES: tuple[Module, ...] = CORE_MODULES + _EXTRA

RUN_ORDER: tuple[str, ...] = tuple(m.key for m in MODULES)


def get(key: str) -> Module:
    for m in MODULES:
        if m.key == key:
            return m
    raise KeyError(f"unknown module {key!r}; choose one of: {', '.join(RUN_ORDER)}")


def integrity_errors(modules: tuple[Module, ...] = MODULES) -> list[str]:
    """Structural checks on the registry. An empty list means the registry is sound."""
    errors: list[str] = []
    for attr in ("key", "name", "distribution", "import_name"):
        values = [getattr(m, attr) for m in modules]
        dupes = sorted({v for v in values if values.count(v) > 1})
        if dupes:
            errors.append(f"duplicate {attr}: {', '.join(dupes)}")
    for m in modules:
        if m.domain not in DOMAINS:
            errors.append(f"{m.key}: domain {m.domain!r} is not one of {DOMAINS}")
        if m.tier not in TIERS:
            errors.append(f"{m.key}: tier {m.tier!r} is not one of {TIERS}")
        if not m.pipeline:
            errors.append(f"{m.key}: pipeline has no steps")
        for step in (*m.pipeline, *(s for c in m.close for s in c.steps)):
            top = step.module.split(".")[0]
            if top != m.import_name:
                errors.append(f"{m.key}: step {step.module!r} calls outside its own package {m.import_name!r}")
        if m.doi is not None and not re.fullmatch(r"10\.\d{4,9}/\S+", m.doi):
            errors.append(f"{m.key}: DOI {m.doi!r} is malformed")
    # Domain separation: Life GMM and P&C PAA/LIC modules never share a package.
    # A group module sits above both, so it may not share a package with either.
    packages = {d: {m.import_name for m in modules if m.domain == d} for d in DOMAINS}
    shared = (packages[LIFE] & packages[PC]) | (packages[GROUP] & (packages[LIFE] | packages[PC]))
    if shared:
        errors.append(f"package(s) registered in more than one domain: {', '.join(sorted(shared))}")
    return errors
