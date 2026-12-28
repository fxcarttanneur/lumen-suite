"""Builds the installable bundle of `lumen mcp` and its entry for the MCP Registry.

    python scripts/build_mcpb.py                      # dist/lumen-suite-mcp-<version>.mcpb and dist/server.json
    python scripts/build_mcpb.py --lumen17 DIR        # with a local checkout of Lumen-17
    python scripts/build_mcpb.py --server-only DIR    # only the server folder, for the Claude plugin

The bundle is public: it holds this package and Lumen-17, both MIT, and nothing else. The code is
copied when the bundle is built and never committed here. Needs git, and uv only to change the lock:
`cd mcpb && uv lock --upgrade`.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
import tempfile
import tomllib
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MCPB = ROOT / "mcpb"
REPO = "https://github.com/fxcarttanneur/lumen-suite"
LUMEN_17 = "https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git"
LUMEN_17_COMMIT = "c71ad2c7d8f239658cd57d863dee3a8b145cf6c4"  # 0.3.3
LEFT_OUT = ("llm_review.py", "placeholders.py", "number_words.py")  # Lumen-17's optional calls to an AI service
SERVER_FILES = ("main.py", "pyproject.toml", "uv.lock")


def fetch_lumen17(target: Path) -> Path:
    for args in (["init", "-q", str(target)], ["-C", str(target), "fetch", "-q", "--depth", "1", LUMEN_17, LUMEN_17_COMMIT],
                 ["-C", str(target), "checkout", "-q", "FETCH_HEAD"]):
        subprocess.run(["git", *args], check=True)
    return target


def add_package(source: Path, licence: Path, project: dict, packages: Path) -> None:
    """Copy the source, with the small record that lets Python report the installed version."""
    shutil.copytree(source, packages / source.name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", *LEFT_OUT))
    record = packages / f"{project['name'].replace('-', '_')}-{project['version']}.dist-info"
    record.mkdir()
    (record / "METADATA").write_text(
        f"Metadata-Version: 2.1\nName: {project['name']}\nVersion: {project['version']}\n"
        f"Summary: {project['description']}\nLicense: MIT\n", encoding="utf-8", newline="\n")
    shutil.copy(licence, record / "LICENSE")


def project(folder: Path) -> dict:
    return tomllib.loads((folder / "pyproject.toml").read_text(encoding="utf-8"))["project"]


def build_server(lumen17: Path, target: Path) -> None:
    if target.exists():
        shutil.rmtree(target)
    target.mkdir(parents=True)
    for name in SERVER_FILES:
        shutil.copy(MCPB / name, target / name)
    packages = target / "packages"
    add_package(ROOT / "src" / "lumen_suite", ROOT / "LICENSE", project(ROOT), packages)
    add_package(lumen17 / "lumen17", lumen17 / "LICENSE", project(lumen17), packages)


def build(lumen17: Path, dist: Path) -> Path:
    version = project(ROOT)["version"]
    folder = dist / "mcpb"
    build_server(lumen17, folder)
    manifest = json.loads((MCPB / "manifest.json").read_text(encoding="utf-8")) | {"version": version}
    (folder / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    shutil.copy(MCPB / "icon.png", folder / "icon.png")
    shutil.copy(ROOT / "LICENSE", folder / "LICENSE")

    bundle = dist / f"lumen-suite-mcp-{version}.mcpb"
    with zipfile.ZipFile(bundle, "w", zipfile.ZIP_DEFLATED) as zf:
        for path in sorted(p for p in folder.rglob("*") if p.is_file()):
            info = zipfile.ZipInfo(path.relative_to(folder).as_posix(), (2020, 1, 1, 0, 0, 0))  # same input, same file
            info.external_attr = 0o644 << 16
            zf.writestr(info, path.read_bytes(), zipfile.ZIP_DEFLATED)

    entry = json.loads((MCPB / "server.json").read_text(encoding="utf-8")) | {"version": version}
    entry["packages"][0]["identifier"] = f"{REPO}/releases/download/v{version}/{bundle.name}"
    entry["packages"][0]["fileSha256"] = hashlib.sha256(bundle.read_bytes()).hexdigest()
    (dist / "server.json").write_text(json.dumps(entry, indent=2) + "\n", encoding="utf-8")
    return bundle


def main() -> None:
    p = argparse.ArgumentParser(description="Build the bundle of the Lumen server for AI assistants.")
    p.add_argument("--lumen17", type=Path, help="checkout of Lumen-17 (default: fetch the pinned commit)")
    p.add_argument("--out", type=Path, default=ROOT / "dist")
    p.add_argument("--server-only", type=Path, metavar="DIR", help="write only the server folder; DIR is replaced")
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        lumen17 = a.lumen17 or fetch_lumen17(Path(tmp) / "lumen17")
        if a.server_only:
            build_server(lumen17, a.server_only)
            print(a.server_only)
        else:
            print(build(lumen17, a.out))


if __name__ == "__main__":
    main()
