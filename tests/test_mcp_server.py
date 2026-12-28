"""The assistant server. Most tests call the tools on a throwaway module; the last ones speak the real
protocol to a child process, and one of them runs Lumen-17 when it is installed."""

from __future__ import annotations

import asyncio
import json
import os
import subprocess
import sys
import threading
import time
from dataclasses import replace

import pytest

pytest.importorskip("mcp.server.mcpserver", reason="needs the 'mcp' extra")

from mcp import ClientSession, StdioServerParameters, stdio_client  # noqa: E402
from mcp.server.mcpserver.exceptions import ToolError  # noqa: E402

from lumen_suite import cli, mcp_server, orchestrator, registry  # noqa: E402
from test_own_data import ledger, module  # noqa: E402,F401  (fixtures)

LUMEN_17 = registry.get("life-expenses").is_installed()


@pytest.fixture(autouse=True)
def allowed(monkeypatch, tmp_path):
    monkeypatch.setenv(mcp_server.ALLOWED_DIRS, str(tmp_path))


def test_close_returns_controls_and_leaves_the_input_alone(module, ledger, tmp_path):
    report = mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")
    assert (report["run"], report["status"], report["data"]) == ("passed", "clean", "own")
    assert report["controls"] == [] and report["passed_controls"] == {"C1": 1, "C2": 1}
    assert [p.name for p in ledger.iterdir()] == ["ledger.csv"]
    again = mcp_server.lumen_read_controls("fake", report["results_dir"], include_passed=True)
    assert len(again["controls"]) == 2
    with pytest.raises(ToolError, match="already holds results"):
        mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")


def test_an_alert_is_not_returned_as_a_plain_pass(module, ledger, tmp_path):
    (ledger / "ledger.csv").write_text("alert")
    report = mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")
    assert report["run"] == "passed" and report["status"] == "needs_review"
    assert [c["control"] for c in report["controls"]] == ["C2"]


def test_demo_is_labelled_synthetic_also_when_its_data_is_closed_again(module, tmp_path):
    report = mcp_server.lumen_run_demo("fake", str(tmp_path))
    assert report["data"] == "synthetic" and mcp_server.DEMO_FOLDER in report["results_dir"]
    data = tmp_path / mcp_server.DEMO_FOLDER / "fake" / "data"
    assert mcp_server.lumen_run_close("fake", str(data), str(tmp_path / "out"), "2026-07")["data"] == "synthetic"
    with pytest.raises(ToolError, match="synthetic run"):  # own results never land among synthetic ones
        mcp_server.lumen_run_close("fake", str(data), report["results_dir"], "2026-07")


def test_program_output_stays_on_the_computer(module, ledger, tmp_path):
    (ledger / "ledger.csv").unlink()
    (ledger / "secret-vendor.csv").write_text("x")
    with pytest.raises(ToolError) as exc:
        mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")
    assert "Traceback" not in str(exc.value) and "suite_close_summary.json" in str(exc.value)
    assert "Traceback" in (tmp_path / "out" / "suite_close_summary.json").read_text(encoding="utf-8")


def test_only_the_named_totals_are_returned(module, tmp_path, monkeypatch):
    pack = tmp_path / "out" / "2026-07"
    pack.mkdir(parents=True)
    (pack / "controls.json").write_text('[{"control": "C1", "status": "pass"}]')
    (pack / "run_manifest.json").write_text('{"status": "clean", "gl_total": "1.00", "vendor": "secret"}')
    monkeypatch.setattr(registry, "MODULES", (replace(module, totals=("gl_total",)),))
    report = mcp_server.lumen_read_controls("fake", str(tmp_path / "out"))
    assert report["periods"][0]["totals"] == {"gl_total": "1.00"} and "secret" not in json.dumps(report)


def test_folders_outside_the_allowed_ones_are_refused(module, ledger, tmp_path, monkeypatch):
    opened = tmp_path / "opened"
    opened.mkdir()
    monkeypatch.setenv(mcp_server.ALLOWED_DIRS, str(opened))
    for folder in (str(ledger), str(opened / ".." / "mine")):
        with pytest.raises(ToolError, match="not inside"):
            mcp_server.lumen_run_close("fake", folder, str(opened / "out"), "2026-07")
    with pytest.raises(ToolError, match="full path"):
        mcp_server.lumen_read_controls("fake", "out")
    monkeypatch.delenv(mcp_server.ALLOWED_DIRS)
    with pytest.raises(ToolError, match=mcp_server.ALLOWED_DIRS):
        mcp_server.lumen_run_demo("fake", str(opened))


@pytest.mark.skipif(os.name == "nt", reason="links need special rights on Windows")
def test_strict_mode_keeps_the_assistant_out(module, ledger, tmp_path, monkeypatch):
    out = tmp_path / "out"
    results = mcp_server.lumen_run_close("fake", str(ledger), str(out), "2026-07")["results_dir"]
    (out / "2026-07").mkdir(exist_ok=True)
    (out / "2026-07" / "run_manifest.json").write_text('{"no_ai": true}')
    with pytest.raises(ToolError, match="Strict mode"):
        mcp_server.lumen_read_controls("fake", results)
    (ledger / "policy.json").write_text('{"no_ai": true}')
    with pytest.raises(ToolError, match="Strict mode"):
        mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "new"), "2026-08")
    assert not (tmp_path / "new").exists()
    monkeypatch.setenv(mcp_server.NO_AI, "1")
    with pytest.raises(ToolError, match="Strict mode"):
        mcp_server.lumen_run_demo("fake", str(tmp_path))


def test_programs_can_see_that_an_assistant_started_them(monkeypatch):
    monkeypatch.setenv(mcp_server.ASSISTANT, "")
    monkeypatch.setattr(mcp_server, "build", lambda: type("S", (), {"run": lambda self, how: None})())
    mcp_server.serve()
    assert orchestrator._child_env()[mcp_server.ASSISTANT] == "1"


def test_a_link_out_of_the_allowed_folder_is_refused(module, ledger, tmp_path, monkeypatch):
    opened = tmp_path / "opened"
    opened.mkdir()
    (opened / "link").symlink_to(ledger)
    monkeypatch.setenv(mcp_server.ALLOWED_DIRS, str(opened))
    with pytest.raises(ToolError, match="not inside"):
        mcp_server.lumen_run_close("fake", str(opened / "link"), str(opened / "out"), "2026-07")


def test_commercial_and_unknown_modules_are_refused(module, tmp_path, monkeypatch):
    monkeypatch.setattr(registry, "MODULES", (replace(module, tier=registry.COMMERCIAL),))
    with pytest.raises(ToolError, match="commercial module"):
        mcp_server.lumen_run_demo("fake", str(tmp_path))
    assert mcp_server.lumen_status()["modules"][0]["available_here"] is False
    with pytest.raises(ToolError, match="unknown module"):
        mcp_server.lumen_read_controls("nope", str(tmp_path))


def test_an_extension_decides_about_its_commercial_module(module, ledger, tmp_path, monkeypatch):
    def use(access):
        monkeypatch.setattr(registry, "MODULES", (replace(module, tier=registry.COMMERCIAL, access=access),))
        return mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")

    def broken(key):
        raise RuntimeError("secret")

    with pytest.raises(ToolError, match="no key for fake"):
        use(lambda key: f"no key for {key}")
    with pytest.raises(ToolError, match="access check failed") as exc:
        use(broken)
    assert "secret" not in str(exc.value) and not (tmp_path / "out").exists()
    assert use(lambda key: None)["status"] == "clean"


def test_a_program_that_stops_on_a_failed_control_still_reports_it(module, ledger, tmp_path):
    close = tmp_path / "site" / "fakeown" / "close.py"
    close.write_text(close.read_text() + "sys.exit(1 if status == 'fail' else 0)\n")
    (ledger / "ledger.csv").write_text("fail")
    report = mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "out"), "2026-07")
    assert (report["run"], report["status"]) == ("failed", "blocked")
    assert [c["control"] for c in report["controls"]] == ["C2"]


def test_one_close_at_a_time_and_a_slow_one_is_stopped(module, ledger, tmp_path, monkeypatch):
    slow = tmp_path / "site" / "fakeown" / "close.py"
    slow.write_text("import time\ntime.sleep(60)\n")
    monkeypatch.setattr(mcp_server, "TIMEOUT_SECONDS", 2)
    errors = []

    def first():
        try:
            mcp_server.lumen_run_close("fake", str(ledger), str(tmp_path / "a"), "2026-07")
        except ToolError as exc:
            errors.append(str(exc))

    thread = threading.Thread(target=first)
    thread.start()
    while not mcp_server._running.locked():
        time.sleep(0.01)
    with pytest.raises(ToolError, match="still running"):
        mcp_server.lumen_run_demo("fake", str(tmp_path))
    thread.join(timeout=30)
    assert "stopped after 2 seconds" in errors[0]
    assert not mcp_server._running.locked()


def test_command_without_the_extra_says_how_to_get_it(capsys, monkeypatch):
    monkeypatch.setitem(sys.modules, "mcp.server.mcpserver", None)
    monkeypatch.delitem(sys.modules, "lumen_suite.mcp_server")
    monkeypatch.delattr("lumen_suite.mcp_server")
    assert cli.main(["mcp"]) == cli.EXIT_USAGE
    out, err = capsys.readouterr()
    assert out == "" and "lumen-suite[mcp]" in err


# --- over the real protocol -------------------------------------------------------------------------

def test_every_line_on_stdout_is_a_protocol_message(tmp_path):
    proc = subprocess.Popen([sys.executable, "-m", "lumen_suite", "mcp"], stdin=subprocess.PIPE,
                            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, encoding="utf-8")
    calls = [("initialize", {"protocolVersion": "2025-06-18", "capabilities": {},
                             "clientInfo": {"name": "test", "version": "1"}}),
             ("tools/list", {}),
             ("tools/call", {"name": "lumen_run_demo",
                             "arguments": {"module": "life-expenses", "output_dir": str(tmp_path)}})]
    answers = []
    deadline = threading.Timer(120, proc.kill)  # a silent server must fail the test, not hang it
    deadline.start()
    try:
        for i, (method, params) in enumerate(calls):
            proc.stdin.write(json.dumps({"jsonrpc": "2.0", "id": i, "method": method, "params": params}) + "\n")
            if i == 0:
                proc.stdin.write('{"jsonrpc": "2.0", "method": "notifications/initialized"}\n')
            proc.stdin.flush()
            answers.append(json.loads(proc.stdout.readline()))
        proc.stdin.close()
        rest = proc.stdout.read()
    finally:
        deadline.cancel()
        proc.kill()
        proc.wait()
    assert [a["id"] for a in answers] == [0, 1, 2] and rest.strip() == ""
    tools = {t["name"]: t["annotations"]["readOnlyHint"] for t in answers[1]["result"]["tools"]}
    assert tools == {"lumen_status": True, "lumen_run_demo": False, "lumen_run_close": False,
                     "lumen_read_controls": True}
    assert answers[2]["result"]["isError"] is not LUMEN_17  # without Lumen-17, a clear error


@pytest.mark.skipif(not LUMEN_17, reason="needs Lumen-17")
def test_lumen_17_over_the_protocol(tmp_path):
    async def talk():
        params = StdioServerParameters(command=sys.executable, args=["-m", "lumen_suite", "mcp"],
                                       env={**os.environ, mcp_server.ALLOWED_DIRS: str(tmp_path)})
        async with stdio_client(params) as (read, write), ClientSession(read, write) as session:
            await session.initialize()

            async def call(name, **arguments):
                answer = await session.call_tool(name, arguments)
                assert not answer.is_error, answer.content
                return answer.content[0].text

            demo = await call("lumen_run_demo", module="life-expenses", output_dir=str(tmp_path))
            data = tmp_path / mcp_server.DEMO_FOLDER / "life-expenses" / "data"
            close = await call("lumen_run_close", module="life-expenses", input_dir=str(data),
                               output_dir=str(tmp_path / "results"), period="2026-07")
            page = await session.read_resource("lumen://governance/ai-use")
            prompt = await session.get_prompt("draft_close_commentary", {"results_dir": str(tmp_path)})
            return demo, close, data, page.contents[0].text, prompt.messages[0].content.text

    demo, close, data, page, prompt = asyncio.run(talk())
    assert json.loads(demo)["data"] == "synthetic" and len(json.loads(demo)["periods"]) == 12
    assert json.loads(close)["periods"][0]["totals"]["gl_total"]
    ledger_rows = (data / "gl_trial_balance.csv").read_text(encoding="utf-8").splitlines()
    header = ledger_rows[0].split(",")
    for column in ("posting_id", "description", "vendor"):
        values = {row.split(",")[header.index(column)] for row in ledger_rows[1:]} - {""}
        assert not [v for v in values if v in demo + close]
    assert "sent to its provider" in page and "Draft for review" in prompt
