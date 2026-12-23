"""Tests for the lumen CLI, the registry and the orchestrator.

They never run the real upstream pipelines: a tiny throwaway package stands in for a Lumen module,
so the suite passes the same way whether 0, some or all seven modules are installed.
"""

from __future__ import annotations

import json
import subprocess
import sys
import tomllib
import zipfile
from dataclasses import replace
from pathlib import Path

import pytest

from lumen_suite import cli, orchestrator, registry
from lumen_suite.registry import LIFE, PC, Module, Step

ROOT = Path(__file__).resolve().parents[1]


# --- fixtures ---------------------------------------------------------------------------------------

@pytest.fixture
def fake_pkg(tmp_path, monkeypatch):
    """A package `fakelumen` with a passing and a failing entry point, importable here and in children."""
    pkg_root = tmp_path / "site"
    pkg = pkg_root / "fakelumen"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "ok.py").write_text(
        "import sys, pathlib\n"
        "out = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])\n"
        "(out / 'result.txt').write_text('closed')\n"
        "print('fake close done')\n"
    )
    (pkg / "bad.py").write_text("import sys\nprint('control CTL-99 failed')\nsys.exit(3)\n")
    monkeypatch.syspath_prepend(str(pkg_root))
    monkeypatch.setenv("PYTHONPATH", str(pkg_root))
    return pkg_root


def make_module(key: str, step_module: str, domain: str = PC) -> Module:
    # "pytest" is always installed in the test environment, so the fake module counts as installed.
    return Module(
        key=key, name=f"Fake-{key}", distribution="pytest", import_name="fakelumen", domain=domain,
        scope="test double", standard="n/a", doi="10.5281/zenodo.1",
        pipeline=(Step("fake step", step_module, ("--out", "{out}")),),
    )


@pytest.fixture
def none_installed(monkeypatch):
    monkeypatch.setattr(Module, "installed_version", lambda self: None)


def run_cli(capsys, *argv: str) -> tuple[int, str, str]:
    code = cli.main(list(argv))
    out, err = capsys.readouterr()
    return code, out, err


# --- packaging --------------------------------------------------------------------------------------

def test_pyproject_depends_on_the_free_module_only():
    data = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    # A private repository here would break `pip install` for every public user.
    assert data["project"]["dependencies"] == [
        "lumen17 @ git+https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git"]
    assert data["project"]["scripts"]["lumen"] == "lumen_suite.cli:main"
    assert "pytest" in " ".join(data["project"]["optional-dependencies"]["dev"])


def test_lumen_help_runs_as_module():
    proc = subprocess.run([sys.executable, "-m", "lumen_suite", "--help"], capture_output=True, text=True)
    assert proc.returncode == 0
    for word in ("status", "run", "verify", "bundle-docs"):
        assert word in proc.stdout


def test_version_flag(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["--version"])
    assert exc.value.code == 0
    assert "lumen-suite" in capsys.readouterr().out


# --- registry ---------------------------------------------------------------------------------------

def test_registry_has_the_seven_required_modules():
    assert registry.RUN_ORDER == ("life-expenses", "life-csm", "life-aom", "life-bridge", "pc-gross", "pc-net",
                                  "pc-paa")
    names = {m.key: m.name for m in registry.MODULES}
    assert names == {"life-expenses": "Lumen-17", "life-csm": "Lumen-CSM", "life-aom": "Lumen-AoM",
                     "life-bridge": "Lumen-Life-Bridge",
                     "pc-gross": "Lumen-PC-Bridge", "pc-net": "Lumen-RI", "pc-paa": "Lumen-PAA"}


def test_registry_integrity_is_clean():
    assert registry.integrity_errors() == []


def test_domain_separation():
    domains = {m.key: m.domain for m in registry.MODULES}
    assert domains["life-expenses"] == domains["life-csm"] == domains["life-aom"] == domains["life-bridge"] == LIFE
    assert domains["pc-gross"] == domains["pc-net"] == domains["pc-paa"] == PC


def test_urls_and_dois():
    for m in registry.MODULES:
        assert m.repo_url == f"https://github.com/fxcarttanneur/{m.repo_slug}"
        if m.doi:
            assert m.doi_url == f"https://doi.org/{m.doi}"
    assert registry.get("life-expenses").repo_url.endswith("/lumen-17-ifrs17-expenses")
    assert registry.get("life-expenses").doi == "10.5281/zenodo.25092978"


def test_only_lumen_17_is_free():
    assert [m.key for m in registry.MODULES if not m.is_commercial] == ["life-expenses"]


def test_install_hint_depends_on_edition():
    assert registry.get("life-expenses").install_hint == (
        'pip install "lumen17 @ git+https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git"')
    for m in registry.MODULES:
        if m.is_commercial:
            # No link: the free repository and the commercial product are kept separate.
            assert m.install_hint == "Commercial module, not part of the free edition"


def test_integrity_catches_unknown_tier():
    bad = replace(make_module("a", "fakelumen.ok"), tier="premium")
    assert any("tier" in e for e in registry.integrity_errors((bad,)))


def test_integrity_catches_cross_domain_and_bad_doi():
    life = make_module("a", "fakelumen.ok", domain=LIFE)
    pc = make_module("b", "fakelumen.ok", domain=PC)
    errors = registry.integrity_errors((life, pc))
    assert any("both domains" in e for e in errors)
    assert any("duplicate import_name" in e for e in errors)
    bad = Module("c", "C", "c", "c", PC, "", "", doi="not-a-doi", pipeline=(Step("x", "other.mod"),))
    errors = registry.integrity_errors((bad,))
    assert any("malformed" in e for e in errors)
    assert any("outside its own package" in e for e in errors)


def test_get_unknown_module_raises():
    with pytest.raises(KeyError, match="choose one of"):
        registry.get("life-gmm")


def test_step_argv_substitutes_folders(tmp_path):
    step = Step("x", "pkg.mod", ("--data", "{data}", "--out", "{out}"))
    assert step.argv(tmp_path / "d", tmp_path / "o") == ["-m", "pkg.mod", "--data", str(tmp_path / "d"),
                                                        "--out", str(tmp_path / "o")]


# --- status -----------------------------------------------------------------------------------------

def test_status_lists_all_modules(capsys):
    code, out, _ = run_cli(capsys, "status")
    assert code == 0
    for m in registry.MODULES:
        assert m.key in out and m.name in out
    assert "DOI" not in out and "zenodo" not in out.lower()


def test_status_without_any_module_gives_install_instructions(capsys, none_installed):
    code, out, _ = run_cli(capsys, "status")
    assert code == 0
    assert "0 of 7 modules installed" in out
    assert out.count("not installed") == 7
    for m in registry.MODULES:
        assert m.install_hint in out
    assert out.index("Free / Open Core:") < out.index("pip install") < out.index("Commercial:")
    assert "Traceback" not in out


def test_status_json(capsys, none_installed):
    code, out, _ = run_cli(capsys, "status", "--json")
    assert code == 0
    data = json.loads(out)
    assert [r["key"] for r in data["modules"]] == list(registry.RUN_ORDER)
    assert [r["tier"] for r in data["modules"]] == ["open"] + ["commercial"] * 6
    assert all(r["installed"] is False and r["version"] is None for r in data["modules"])


# --- run --------------------------------------------------------------------------------------------

def test_run_missing_module_is_actionable(capsys, none_installed, tmp_path):
    code, _, err = run_cli(capsys, "run", "pc-net", "--workdir", str(tmp_path))
    assert code == cli.EXIT_USAGE
    assert "Lumen-RI (pc-net) is not installed" in err
    assert registry.get("pc-net").install_hint in err
    assert "Traceback" not in err


def test_run_unknown_module_is_usage_error(capsys):
    with pytest.raises(SystemExit) as exc:
        cli.main(["run", "life-gmm"])
    assert exc.value.code == 2
    assert "invalid choice" in capsys.readouterr().err


def test_run_all_with_nothing_installed_writes_skipped_summary(capsys, none_installed, tmp_path):
    code, out, _ = run_cli(capsys, "run", "all", "--verify", "--workdir", str(tmp_path))
    assert code == 0
    assert "nothing to run" in out
    summary = json.loads((tmp_path / orchestrator.SUMMARY_FILENAME).read_text(encoding="utf-8"))
    assert summary["overall_status"] == "skipped"
    assert summary["counts"] == {"passed": 0, "failed": 0, "skipped": 7}
    assert all(registry.get(m["key"]).install_hint in m["message"] for m in summary["modules"])


def test_run_all_strict_fails_when_modules_are_missing(capsys, none_installed, tmp_path):
    code, _, _ = run_cli(capsys, "run", "all", "--strict", "--workdir", str(tmp_path))
    assert code == cli.EXIT_FAILED


def test_run_all_sequence_with_pass_fail_and_skip(capsys, fake_pkg, monkeypatch, tmp_path):
    good = make_module("good", "fakelumen.ok")
    bad = make_module("bad", "fakelumen.bad")
    absent = Module("absent", "Absent", "no-such-dist-xyz", "no_such_pkg_xyz", LIFE, "", "",
                    pipeline=(Step("x", "no_such_pkg_xyz"),))
    monkeypatch.setattr(registry, "MODULES", (good, bad, absent))
    summary_file = tmp_path / "out" / "close.json"

    code, out, _ = run_cli(capsys, "run", "all", "--verify", "--workdir", str(tmp_path / "w"),
                           "--summary", str(summary_file))

    assert code == cli.EXIT_FAILED
    assert "fake close done" in out and "CTL-99" in out
    summary = json.loads(summary_file.read_text(encoding="utf-8"))
    assert summary["verify"] is True
    assert summary["overall_status"] == "failed"
    assert summary["counts"] == {"passed": 1, "failed": 1, "skipped": 1}
    by_key = {m["key"]: m for m in summary["modules"]}
    assert by_key["good"]["status"] == "passed"
    assert by_key["bad"]["status"] == "failed" and by_key["bad"]["steps"][0]["returncode"] == 3
    assert by_key["absent"]["status"] == "skipped"
    assert (tmp_path / "w" / "good" / "outputs" / "result.txt").read_text() == "closed"


def test_run_single_module_passes(capsys, fake_pkg, monkeypatch, tmp_path):
    monkeypatch.setattr(registry, "MODULES", (make_module("pc-net", "fakelumen.ok"),))
    code, out, _ = run_cli(capsys, "run", "pc-net", "--workdir", str(tmp_path))
    assert code == 0
    assert "Suite close: PASSED" in out
    assert (tmp_path / orchestrator.SUMMARY_FILENAME).is_file()


def test_verify_runs_pytest_gates_from_source_checkout(fake_pkg, monkeypatch, tmp_path):
    repo = tmp_path / "repo"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests" / "test_gate.py").write_text("def test_gate():\n    assert 1 + 1 == 2\n")
    monkeypatch.setattr(Module, "source_checkout", lambda self: repo)
    result = orchestrator.run_module(make_module("good", "fakelumen.ok"), tmp_path / "w", verify=True,
                                     echo=lambda s: None)
    assert result.status == "passed"
    assert result.verify is not None and result.verify.ok

    (repo / "tests" / "test_gate.py").write_text("def test_gate():\n    assert False\n")
    result = orchestrator.run_module(make_module("good", "fakelumen.ok"), tmp_path / "w2", verify=True,
                                     echo=lambda s: None)
    assert result.status == "failed"
    assert "control gates" in result.message


# --- verify -----------------------------------------------------------------------------------------

def test_verify_command_with_nothing_installed(capsys, none_installed):
    code, out, _ = run_cli(capsys, "verify")
    assert code == 0
    assert "ok   registry" in out
    assert out.count("skip ") == 7
    code, _, _ = run_cli(capsys, "verify", "--strict")
    assert code == cli.EXIT_FAILED


def test_verify_flags_missing_entry_point(capsys, fake_pkg, monkeypatch):
    monkeypatch.setattr(registry, "MODULES", (make_module("x", "fakelumen.missing"),))
    code, out, _ = run_cli(capsys, "verify")
    assert code == cli.EXIT_FAILED
    assert "entry point(s) not found: fakelumen.missing" in out


# --- bundle-docs ------------------------------------------------------------------------------------

def test_bundle_docs_builds_complete_zip(capsys, tmp_path):
    sources = tmp_path / "sources"
    ri = sources / "Lumen-RI"
    (ri / "docs").mkdir(parents=True)
    (ri / "src" / "lumen_ri" / "__pycache__").mkdir(parents=True)
    (ri / "lite").mkdir()
    (ri / ".git").mkdir()
    (ri / "README.md").write_text("# RI")
    (ri / "docs" / "white-paper.md").write_text("# WP")
    (ri / "src" / "lumen_ri" / "__init__.py").write_text("")
    (ri / "src" / "lumen_ri" / "__pycache__" / "x.pyc").write_text("")
    (ri / "lite" / "index.html").write_text("<html/>")
    (ri / ".git" / "HEAD").write_text("ref")
    rendered = tmp_path / "rendered" / "Lumen-RI"
    rendered.mkdir(parents=True)
    (rendered / "white-paper.pdf").write_bytes(b"%PDF")

    code, out, _ = run_cli(capsys, "bundle-docs", "--sources", str(sources), "--rendered",
                           str(tmp_path / "rendered"), "--out", str(tmp_path / "dist"), "--version", "v1.2.3",
                           "--include-commercial")

    assert code == 0
    zpath = tmp_path / "dist" / "lumen-suite-v1.2.3-complete.zip"
    assert zpath.is_file()
    names = set(zipfile.ZipFile(zpath).namelist())
    root = "lumen-suite-v1.2.3"
    assert f"{root}/Lumen-RI/README.md" in names
    assert f"{root}/Lumen-RI/docs/white-paper.md" in names
    assert f"{root}/Lumen-RI/lite/index.html" in names
    assert f"{root}/white-papers/Lumen-RI/white-paper.pdf" in names
    assert not any("__pycache__" in n or ".git/" in n for n in names)
    manifest = json.loads(zipfile.ZipFile(zpath).read(f"{root}/MANIFEST.json"))
    status = {m["name"]: m["status"] for m in manifest["modules"]}
    assert status == {"Lumen-17": "missing", "Lumen-CSM": "missing", "Lumen-AoM": "missing",
                      "Lumen-Life-Bridge": "missing", "Lumen-PC-Bridge": "missing",
                      "Lumen-RI": "bundled", "Lumen-PAA": "missing"}
    assert "1 of 7 modules" in out


def test_bundle_docs_leaves_commercial_modules_out_by_default(capsys, tmp_path):
    for name in ("Lumen-17", "Lumen-RI"):
        (tmp_path / "sources" / name / "src").mkdir(parents=True)
        (tmp_path / "sources" / name / "src" / "engine.py").write_text("")
    (tmp_path / "sources" / "Lumen-17" / "lumen17").mkdir()  # its package sits at the root, not in src/
    (tmp_path / "sources" / "Lumen-17" / "lumen17" / "pipeline.py").write_text("")
    code, out, _ = run_cli(capsys, "bundle-docs", "--sources", str(tmp_path / "sources"),
                           "--out", str(tmp_path / "dist"), "--version", "1.2.3")
    assert code == 0
    zf = zipfile.ZipFile(tmp_path / "dist" / "lumen-suite-v1.2.3-community.zip")
    assert "lumen-suite-v1.2.3/Lumen-17/src/engine.py" in zf.namelist()
    assert "lumen-suite-v1.2.3/Lumen-17/lumen17/pipeline.py" in zf.namelist()
    assert not any("Lumen-RI" in n for n in zf.namelist())
    manifest = json.loads(zf.read("lumen-suite-v1.2.3/MANIFEST.json"))
    assert [m["status"] for m in manifest["modules"]] == ["bundled"] + ["commercial"] * 6


def test_bundle_docs_missing_sources_is_actionable(capsys, tmp_path):
    code, _, err = run_cli(capsys, "bundle-docs", "--sources", str(tmp_path / "nope"))
    assert code == cli.EXIT_USAGE
    assert "git clone https://github.com/fxcarttanneur/lumen-17-ifrs17-expenses.git" in err
