"""lumen-suite: unified CLI, orchestrator and release bundler for the seven Lumen close modules.

The suite holds no actuarial logic of its own. It finds the upstream packages, runs their public
entry points in sequence and writes one close summary for the whole group.
"""

from __future__ import annotations

from importlib.metadata import PackageNotFoundError, version

try:
    __version__ = version("lumen-suite")
except PackageNotFoundError:  # running from a plain source checkout
    __version__ = "0.3.0"

__all__ = ["__version__"]
