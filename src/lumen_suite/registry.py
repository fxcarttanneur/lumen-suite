"""Static metadata for the seven Lumen modules: where they live, what they cover, how to run them.

Nothing here computes anything actuarial. Each module's pipeline is a list of ``python -m`` calls
into the upstream package's own public entry points. ``{data}`` and ``{out}`` in step arguments are
replaced by the orchestrator with per-module folders inside the run's work directory.
"""

from __future__ import annotations

import importlib.util
import json
import re
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from urllib.parse import unquote, urlparse

GITHUB_OWNER = "fxcarttanneur"
GITHUB_BASE = f"https://github.com/{GITHUB_OWNER}"

LIFE = "Life"
PC = "P&C"
DOMAINS = (LIFE, PC)

OPEN = "open"              # free, public repository
COMMERCIAL = "commercial"  # private repository, not part of the free edition
TIERS = (OPEN, COMMERCIAL)


@dataclass(frozen=True)
class Step:
    """One call to an upstream entry point: ``python -m <module> <args...>``."""

    label: str
    module: str
    args: tuple[str, ...] = ()

    def argv(self, data: Path, out: Path) -> list[str]:
        return ["-m", self.module, *(a.format(data=data, out=out) for a in self.args)]


@dataclass(frozen=True)
class Module:
    key: str                      # CLI name, e.g. "pc-net"
    name: str                     # product name, e.g. "Lumen-RI"
    distribution: str             # pip distribution name
    import_name: str              # top-level Python package
    domain: str                   # LIFE or PC, never both
    scope: str                    # one-line description of what the module closes
    standard: str                 # accounting references
    doi: str | None = None        # Zenodo concept DOI, None until archived
    pipeline: tuple[Step, ...] = field(default_factory=tuple)
    repo: str | None = None       # GitHub repository slug when it differs from the product name
    tier: str = OPEN              # OPEN or COMMERCIAL

    @property
    def repo_slug(self) -> str:
        return self.repo or self.name

    @property
    def repo_url(self) -> str:
        return f"{GITHUB_BASE}/{self.repo_slug}"

    @property
    def git_url(self) -> str:
        return f"git+{self.repo_url}.git"

    @property
    def doi_url(self) -> str | None:
        return f"https://doi.org/{self.doi}" if self.doi else None

    @property
    def is_commercial(self) -> bool:
        return self.tier == COMMERCIAL

    @property
    def install_hint(self) -> str:
        """How to get the module: a pip command when it is free, a plain notice when it is commercial.

        The notice carries no link: this repository and the commercial product are kept separate.
        """
        if not self.is_commercial:
            return f'pip install "{self.distribution} @ {self.git_url}"'
        return "Commercial module, not part of the free edition"

    def installed_version(self) -> str | None:
        """Version of the installed distribution, or None when it is missing or unimportable."""
        try:
            dist = distribution(self.distribution)
        except PackageNotFoundError:
            return None
        try:
            if importlib.util.find_spec(self.import_name) is None:
                return None
        except (ImportError, ValueError):
            return None
        return dist.version

    def is_installed(self) -> bool:
        return self.installed_version() is not None

    def source_checkout(self) -> Path | None:
        """Repository root when the module is installed from a local checkout (``pip install -e``).

        Read from the PEP 610 ``direct_url.json`` record. Its ``tests/`` folder holds the module's
        pytest control gates, which ``lumen run --verify`` executes.
        """
        try:
            text = distribution(self.distribution).read_text("direct_url.json")
        except PackageNotFoundError:
            return None
        if not text:
            return None
        try:
            url = json.loads(text).get("url", "")
        except json.JSONDecodeError:
            return None
        parsed = urlparse(url)
        if parsed.scheme != "file":
            return None
        path = unquote(parsed.path)
        if re.match(r"^/[A-Za-z]:", path):  # file:///C:/... on Windows
            path = path[1:]
        root = Path(path)
        return root if root.is_dir() else None


MODULES: tuple[Module, ...] = (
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
    ),
    Module(
        key="life-csm",
        name="Lumen-CSM",
        distribution="lumen-csm",
        import_name="lumen_csm",
        domain=LIFE,
        scope="Life CSM roll-forward (GMM and VFA) and FIS Prophet to SAP FPSL tie-out",
        standard="IFRS 17.38-46, B96-B119",
        doi="10.5281/zenodo.25410862",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic data", "lumen_csm.data_generator", ("--year", "2026", "--seed", "17", "--out", "{data}")),
            Step("quarterly CSM close FY2026", "lumen_csm.pipeline", ("--data", "{data}", "--year", "2026", "--out", "{out}")),
        ),
        repo="lumen-csm-ifrs17-reconciler",
    ),
    Module(
        key="life-aom",
        name="Lumen-AoM",
        distribution="lumen-aom",
        import_name="lumen_aom",
        domain=LIFE,
        scope="Life analysis of movement of the LRC (BEL, RA, CSM, LC) and CFO variance commentary",
        standard="IFRS 17.40-52, 101-104, B96-B119",
        doi="10.5281/zenodo.25489079",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic step runs", "lumen_aom.data_generator", ("--seed", "17", "--out", "{data}")),
            Step("quarterly AoM close FY2026", "lumen_aom.pipeline", ("--data", "{data}", "--year", "2026", "--out", "{out}")),
        ),
        repo="lumen-aom",
    ),
    Module(
        key="life-bridge",
        name="Lumen-Life-Bridge",
        distribution="lumen-life-bridge",
        import_name="lumen_life_bridge",
        domain=LIFE,
        scope="Life Swiss statutory (CO/FINMA) to IFRS 17 equity and profit bridge, GMM and VFA",
        standard="IFRS 17.33-47, 88, B119; CO, AVO-FINMA",
        doi="10.5281/zenodo.25533879",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic statutory extracts", "lumen_life_bridge.data_generator", ("--seed", "17", "--out", "{data}")),
            Step("dual-basis close FY2026", "lumen_life_bridge.pipeline", ("--data", "{data}", "--year", "2026", "--out", "{out}")),
        ),
        repo="lumen-life-bridge",
    ),
    Module(
        key="pc-gross",
        name="Lumen-PC-Bridge",
        distribution="lumen-pc-bridge",
        import_name="lumen_pc",
        domain=PC,
        scope="Gross P&C Swiss Local GAAP (CO/FINMA) to IFRS 17 PAA combined ratio walk",
        standard="IFRS 17.53-59 (PAA), LIC",
        doi="10.5281/zenodo.25380818",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic data", "lumen_pc.data_generator", ("--out", "{data}")),
            Step("dual-ledger close", "lumen_pc.bridge_reconciler", ("--data", "{data}", "--out", "{out}")),
        ),
    ),
    Module(
        key="pc-net",
        name="Lumen-RI",
        distribution="lumen-ri",
        import_name="lumen_ri",
        domain=PC,
        scope="P&C reinsurance held and gross-to-net close bridge",
        standard="IFRS 17.60-70A",
        doi="10.5281/zenodo.25393819",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic data", "lumen_ri.data_generator", ("--data-dir", "{data}")),
            Step("gross-to-net close", "lumen_ri.ri_bridge", ("--data-dir", "{data}", "--out-dir", "{out}")),
        ),
    ),
    Module(
        key="pc-paa",
        name="Lumen-PAA",
        distribution="lumen-paa",
        import_name="lumen_paa",
        domain=PC,
        scope="P&C PAA close: eligibility, onerous groups, LRC and LIC, combined ratio walk",
        standard="IFRS 17.53-59, 88(b)",
        tier=COMMERCIAL,
        pipeline=(
            Step("synthetic data", "lumen_paa.data_generator", ("--seed", "17", "--out", "{data}")),
            Step("quarterly PAA close FY2026", "lumen_paa.pipeline", ("--data", "{data}", "--year", "2026", "--out", "{out}")),
        ),
        repo="lumen-paa",
    ),
)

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
        for step in m.pipeline:
            top = step.module.split(".")[0]
            if top != m.import_name:
                errors.append(f"{m.key}: step {step.module!r} calls outside its own package {m.import_name!r}")
        if m.doi is not None and not re.fullmatch(r"10\.\d{4,9}/\S+", m.doi):
            errors.append(f"{m.key}: DOI {m.doi!r} is malformed")
    # Domain separation: Life GMM and P&C PAA/LIC modules never share a package.
    life = {m.import_name for m in modules if m.domain == LIFE}
    pc = {m.import_name for m in modules if m.domain == PC}
    if life & pc:
        errors.append(f"package(s) registered in both domains: {', '.join(sorted(life & pc))}")
    return errors
