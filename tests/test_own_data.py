"""Closing the user's own data and reading the control results. The module is a throwaway package."""

from __future__ import annotations

import hashlib
import json
from dataclasses import replace

import pytest

from lumen_suite import cli, controls, orchestrator, registry
from lumen_suite.registry import LIFE, Close, Module, Step

GENERATOR = """import sys, pathlib
data = pathlib.Path(sys.argv[sys.argv.index('--out') + 1])
(data / 'ledger.csv').write_text('synthetic')
"""

CLOSE = """import sys, pathlib, json, hashlib
arg = lambda name: sys.argv[sys.argv.index(name) + 1]
data, out, period = pathlib.Path(arg('--data')), pathlib.Path(arg('--out')), arg('--period')
assert sys.stdin.read() == ''
status = (data / 'ledger.csv').read_text().strip()
if status == 'touch':
    (data / 'ledger.csv').write_text('changed')
    status = 'pass'
if status == 'synthetic':
    status = 'pass'
pack = out / period
pack.mkdir(parents=True, exist_ok=True)
rows = [{'control': 'C1', 'status': 'pass', 'subject': 'ALL', 'detail': 'ok', 'value': '0.00'},
        {'control': 'C2', 'status': status, 'subject': 'ALL', 'detail': 'see', 'value': '1.00'}]
(pack / 'controls.json').write_bytes(json.dumps(rows).encode())
sha = hashlib.sha256((pack / 'controls.json').read_bytes()).hexdigest()
(pack / 'run_manifest.json').write_text(json.dumps({'status': 'clean', 'outputs': {'controls.json': sha}}))
"""

ARGS = ("--data", "{data}", "--out", "{out}", "--period")


@pytest.fixture
def module(tmp_path, monkeypatch) -> Module:
    pkg = tmp_path / "site" / "fakeown"
    pkg.mkdir(parents=True)
    (pkg / "__init__.py").write_text("")
    (pkg / "generate.py").write_text(GENERATOR)
    (pkg / "close.py").write_text(CLOSE)
    monkeypatch.syspath_prepend(str(pkg.parent))
    monkeypatch.setenv("PYTHONPATH", str(pkg.parent))
    m = Module(
        key="fake", name="Fake", distribution="pytest", import_name="fakeown", domain=LIFE, scope="", standard="",
        pipeline=(Step("synthetic data", "fakeown.generate", ("--out", "{data}")),
                  Step("close", "fakeown.close", (*ARGS, "2026-01"))),
        close=(Close(r"\d{4}-\d{2}", "2026-07", (Step("close", "fakeown.close", (*ARGS, "{period}")),)),),
        controls="*/controls.json",
    )
    monkeypatch.setattr(registry, "MODULES", (m,))
    monkeypatch.setattr(registry, "RUN_ORDER", ("fake",))
    return m


@pytest.fixture
def ledger(tmp_path):
    data = tmp_path / "mine"
    data.mkdir()
    (data / "ledger.csv").write_text("pass")
    return data


def run(capsys, *argv) -> tuple[int, str, str]:
    code = cli.main([str(a) for a in argv])
    return (code, *capsys.readouterr())


# --- closing own data -------------------------------------------------------------------------------

def test_own_data_is_closed_and_left_unchanged(capsys, module, ledger, tmp_path):
    out = tmp_path / "out"
    code, text, _ = run(capsys, "run", "fake", "--data", ledger, "--period", "2026-07", "--out", out)
    assert code == 0 and "CLEAN" in text
    assert [p.name for p in ledger.iterdir()] == ["ledger.csv"]
    assert (ledger / "ledger.csv").read_text() == "pass"
    entry = json.loads((out / orchestrator.SUMMARY_FILENAME).read_text(encoding="utf-8"))["modules"][0]
    assert (entry["data"], entry["period"]) == ("own", "2026-07")
    assert len(entry["steps"]) == 1  # the synthetic data step did not run


def test_results_are_never_overwritten_and_other_periods_can_follow(capsys, module, ledger, tmp_path):
    argv = ("run", "fake", "--data", ledger, "--out", tmp_path / "out", "--period")
    assert run(capsys, *argv, "2026-07")[0] == 0
    code, _, err = run(capsys, *argv, "2026-07")
    assert code == cli.EXIT_USAGE and "already holds results for 2026-07" in err
    assert run(capsys, *argv, "2026-08")[0] == 0


def test_a_module_that_changes_the_data_folder_fails(capsys, module, ledger, tmp_path):
    (ledger / "ledger.csv").write_text("touch")
    code, text, _ = run(capsys, "run", "fake", "--data", ledger, "--period", "2026-07", "--out", tmp_path / "out")
    assert code == cli.EXIT_FAILED and "data folder changed" in text


def test_a_failed_control_fails_the_command(capsys, module, ledger, tmp_path):
    (ledger / "ledger.csv").write_text("fail")
    code, text, _ = run(capsys, "run", "fake", "--data", ledger, "--period", "2026-07", "--out", tmp_path / "out")
    assert code == cli.EXIT_FAILED and "BLOCKED" in text


@pytest.mark.parametrize("out", ["mine", "mine/out", "."])
def test_overlapping_folders_are_refused(module, ledger, tmp_path, out):
    with pytest.raises(orchestrator.InputError, match="separate"):
        orchestrator.close_own_data(module, ledger, "2026-07", tmp_path / out)
    assert [p.name for p in ledger.iterdir()] == ["ledger.csv"]


@pytest.mark.parametrize("period", ["July", "2026", "2026-07 --year", "../2026-07"])
def test_bad_periods_are_refused(module, ledger, tmp_path, period):
    with pytest.raises(orchestrator.InputError, match="2026-07"):
        orchestrator.close_own_data(module, ledger, period, tmp_path / "out")
    assert not (tmp_path / "out").exists()


def test_a_module_without_a_close_and_a_missing_folder_are_refused(module, ledger, tmp_path):
    with pytest.raises(orchestrator.InputError, match="cannot be run on your own data"):
        orchestrator.close_own_data(replace(module, close=()), ledger, "2026-07", tmp_path / "out")
    with pytest.raises(orchestrator.InputError, match="does not exist"):
        orchestrator.close_own_data(module, tmp_path / "nope", "2026-07", tmp_path / "out")


@pytest.mark.parametrize("argv", [
    ("run", "fake", "--data", "{d}"),
    ("run", "fake", "--period", "2026-07"),
    ("run", "all", "--data", "{d}", "--period", "2026-07", "--out", "{o}"),
    ("run", "fake", "--data", "{d}", "--period", "2026-07", "--out", "{o}", "--verify"),
    ("run", "fake", "--data", "{d}", "--period", "2026-07", "--out", "{o}", "--summary", "{d}/s.json"),
])
def test_incomplete_or_mixed_options_are_usage_errors(capsys, module, ledger, tmp_path, argv):
    code, _, err = run(capsys, *(a.format(d=ledger, o=tmp_path / "out") for a in argv))
    assert code == cli.EXIT_USAGE and err.startswith("error:")
    assert not (tmp_path / "out").exists()


# --- the synthetic run no longer overwrites a user's file -------------------------------------------

def test_synthetic_run_can_be_repeated_but_spares_other_files(capsys, module, tmp_path):
    argv = ("run", "fake", "--workdir", tmp_path / "w")
    assert run(capsys, *argv)[0] == 0
    assert run(capsys, *argv)[0] == 0
    ledger = tmp_path / "w" / "fake" / "data" / "ledger.csv"
    ledger.write_text("my own ledger")
    code, text, _ = run(capsys, *argv)
    assert code == cli.EXIT_FAILED and "ledger.csv" in text and "--workdir" in text
    assert ledger.read_text() == "my own ledger"


def test_synthetic_run_spares_a_folder_it_never_wrote(capsys, module, tmp_path):
    data = tmp_path / "w" / "fake" / "data"
    data.mkdir(parents=True)
    (data / "ledger.csv").write_text("my own ledger")
    assert run(capsys, "run", "fake", "--workdir", tmp_path / "w")[0] == cli.EXIT_FAILED
    assert (data / "ledger.csv").read_text() == "my own ledger"


# --- reading controls -------------------------------------------------------------------------------

def write_pack(folder, status="clean", rows=("pass",), sha=None):
    folder.mkdir(parents=True)
    body = json.dumps([{"control": f"C{i}", "status": s} for i, s in enumerate(rows)]).encode()
    (folder / "controls.json").write_bytes(body)
    (folder / "run_manifest.json").write_text(json.dumps(
        {"status": status, "outputs": {"controls.json": sha or hashlib.sha256(body).hexdigest()}}))


def test_worst_period_decides_and_failures_come_first(module, tmp_path):
    write_pack(tmp_path / "2026-01", "needs_review", ("pass", "alert"))
    write_pack(tmp_path / "2026-02", "clean", ("pass", "fail"))
    write_pack(tmp_path / "2025-12")
    report = controls.read_controls(module, tmp_path)
    assert report["status"] == "blocked"
    assert [r["status"] for r in report["controls"]] == ["fail", "alert", "pass", "pass", "pass"]
    assert report["counts"] == {"fail": 1, "alert": 1, "pass": 3}
    assert controls.read_controls(module, tmp_path, "2025")["status"] == "clean"
    assert [p["period"] for p in controls.read_controls(module, tmp_path, "2026")["periods"]] == ["2026-01", "2026-02"]


def test_an_alert_is_never_reported_as_clean(module, tmp_path):
    write_pack(tmp_path / "2026-01", "clean", ("alert",))
    assert controls.read_controls(module, tmp_path)["status"] == "needs_review"


def test_a_locked_period_is_read_from_its_final_folder(module, tmp_path):
    write_pack(tmp_path / "2026-01", "needs_review", ("alert",))
    write_pack(tmp_path / "2026-01" / "final", "clean", ("pass",))
    (tmp_path / "2026-01" / "final" / "lock_manifest.json").write_text("{}")
    report = controls.read_controls(module, tmp_path)
    assert report["status"] == "clean" and report["periods"][0]["locked"] is True


@pytest.mark.parametrize("pack, message", [
    ({"rows": ("ok",)}, "known status"),
    ({"rows": ()}, "no controls"),
    ({"status": "done"}, "known status"),
    ({"sha": "0" * 64}, "changed after the close"),
])
def test_doubtful_results_are_refused(module, tmp_path, pack, message):
    write_pack(tmp_path / "2026-01", **pack)
    with pytest.raises(controls.ControlsError, match=message):
        controls.read_controls(module, tmp_path)


def test_controls_command(capsys, module, tmp_path):
    code, _, err = run(capsys, "controls", "fake", "--out", tmp_path)
    assert code == cli.EXIT_USAGE and "no control results" in err
    write_pack(tmp_path / "2026-01", "clean", ("fail",))
    code, text, _ = run(capsys, "controls", "fake", "--out", tmp_path, "--json")
    assert code == cli.EXIT_FAILED and json.loads(text)["status"] == "blocked"


# --- what an extension can add ----------------------------------------------------------------------

def other_format(path):
    pack = json.loads(path.read_text(encoding="utf-8"))
    return {"period": pack["year"], "status": pack["state"], "locked": False, "totals": {"n": 1},
            "controls": [{"control": c, "status": s} for c, s in pack["checks"].items()]}


@pytest.fixture
def other(module):
    return replace(module, controls="audit.json", read_pack=other_format)


def audit(out, **content) -> None:
    out.mkdir(exist_ok=True)
    (out / "audit.json").write_text(json.dumps({"year": "2026", "state": "clean", "checks": {"A": "pass"}, **content}))


def test_another_format_is_read_and_its_period_checked(other, tmp_path):
    audit(tmp_path / "out")
    report = controls.read_controls(other, tmp_path / "out", "2026")
    assert (report["status"], report["periods"][0]["period"], report["periods"][0]["totals"]) == ("clean", "2026", {"n": 1})
    with pytest.raises(controls.ControlsError, match="no control results for 2025"):
        controls.read_controls(other, tmp_path / "out", "2025")


@pytest.mark.parametrize("content", [{"checks": {"A": "PASSED"}}, {"checks": {}}, {"state": "fine"}, {"year": ""},
                                     {"checks": None}])
def test_another_format_gets_the_same_checks(other, tmp_path, content):
    audit(tmp_path / "out", **content)
    with pytest.raises(controls.ControlsError):
        controls.read_controls(other, tmp_path / "out")


def test_a_failed_control_blocks_whatever_the_reader_says(other, tmp_path):
    audit(tmp_path / "out", checks={"A": "fail"})
    assert controls.read_controls(other, tmp_path / "out")["status"] == "blocked"


def test_a_close_that_writes_several_periods_needs_an_empty_folder(module, ledger, tmp_path):
    m = replace(module, close=(replace(module.close[0], fresh=True),))
    assert orchestrator.close_own_data(m, ledger, "2026-07", tmp_path / "out").status == "passed"
    with pytest.raises(orchestrator.InputError, match="several periods"):
        orchestrator.close_own_data(m, ledger, "2026-08", tmp_path / "out")


def test_a_year_covers_its_months_and_quarters():
    assert all(controls.covers("2026", name) for name in ("2026", "2026-07", "2026Q3"))
    assert not any(controls.covers(*pair) for pair in (("2026", "20267"), ("2026Q3", "2026Q4"), ("2026-0", "2026-07")))
