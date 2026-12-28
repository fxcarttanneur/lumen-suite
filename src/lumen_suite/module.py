"""The description of one Lumen module: where it lives, what it covers, how to run it.

An extension package imports ``Module`` and ``Step`` from here to register modules of its own.
"""

from __future__ import annotations

import importlib.util
import json
import re
from dataclasses import dataclass, field
from importlib.metadata import PackageNotFoundError, distribution
from pathlib import Path
from typing import Any, Callable
from urllib.parse import unquote, urlparse

GITHUB_OWNER = "fxcarttanneur"
GITHUB_BASE = f"https://github.com/{GITHUB_OWNER}"

LIFE = "Life"
PC = "P&C"
GROUP = "Group"            # reads the results of both, holds no measurement of its own
DOMAINS = (LIFE, PC, GROUP)

OPEN = "open"              # free, public repository
COMMERCIAL = "commercial"  # private repository, not part of the free edition
TIERS = (OPEN, COMMERCIAL)


@dataclass(frozen=True)
class Step:
    """One call to an upstream entry point: ``python -m <module> <args...>``."""

    label: str
    module: str
    args: tuple[str, ...] = ()

    def argv(self, data: Path, out: Path, period: str = "") -> list[str]:
        return ["-m", self.module, *(a.format(data=data, out=out, period=period) for a in self.args)]


@dataclass(frozen=True)
class Close:
    """How a module closes a data folder that the user filled in, for one form of period.

    The steps read ``{data}``, write ``{out}`` and must never write to ``{data}``. A module without
    a ``Close`` runs its synthetic case only.
    """

    period: str                   # regular expression, e.g. r"\d{4}-\d{2}"
    example: str                  # shown when the period does not match, e.g. "2026-07"
    steps: tuple[Step, ...]
    fresh: bool = False           # the steps also write other periods: only into a folder without results


@dataclass(frozen=True)
class Module:
    key: str                      # CLI name, e.g. "pc-net"
    name: str                     # product name, e.g. "Lumen-RI"
    distribution: str             # pip distribution name
    import_name: str              # top-level Python package
    domain: str                   # LIFE, PC or GROUP, only one
    scope: str                    # one-line description of what the module closes
    standard: str                 # accounting references
    doi: str | None = None        # Zenodo concept DOI, None until archived
    pipeline: tuple[Step, ...] = field(default_factory=tuple)
    repo: str | None = None       # GitHub repository slug when it differs from the product name
    tier: str = OPEN              # OPEN or COMMERCIAL
    close: tuple[Close, ...] = ()  # how to close the user's own data, empty when not supported
    controls: str | None = None   # control files in the output folder, e.g. "*/controls.json"
    totals: tuple[str, ...] = ()  # figures of run_manifest.json that may be shown with the controls
    # Reads one control file of another format. Returns "period", "status", "locked", "totals" and
    # "controls", in the terms of controls.py, which checks them. None: the format of Lumen-17.
    read_pack: Callable[[Path], dict[str, Any]] | None = None
    # For a commercial module: why the assistant server may not use it now, or None when it may.
    # Without this check the server refuses a commercial module. The other commands never ask.
    access: Callable[[str], str | None] | None = None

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
