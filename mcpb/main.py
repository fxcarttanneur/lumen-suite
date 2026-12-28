"""Starts the Lumen server from the bundle: `packages/` holds lumen_suite and lumen17 as readable source."""

import os
import sys
from pathlib import Path

PACKAGES = str(Path(__file__).resolve().parent / "packages")
sys.path.insert(0, PACKAGES)
# Each step of a close is a separate Python program, which has to find the packages too.
os.environ["PYTHONPATH"] = os.pathsep.join(p for p in (PACKAGES, os.environ.get("PYTHONPATH")) if p)
os.environ["PYTHONDONTWRITEBYTECODE"] = "1"
sys.dont_write_bytecode = True

from lumen_suite.mcp_server import serve  # noqa: E402

if __name__ == "__main__":
    serve()
