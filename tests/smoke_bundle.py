"""Starts the built bundle as an assistant would, with uv, and closes the synthetic insurer. Not a pytest file:

    python scripts/build_mcpb.py && uv run --with "mcp>=2.4,<3" --no-project python tests/smoke_bundle.py dist/lumen-suite-mcp-*.mcpb

It also accepts a server folder, such as the one in the Claude plugin.
"""

import asyncio
import json
import os
import sys
import tempfile
import zipfile
from pathlib import Path

from mcp import ClientSession, StdioServerParameters, stdio_client


async def check(folder: Path, work: Path) -> None:
    server = StdioServerParameters(command="uv", args=["run", "--frozen", "--directory", str(folder), "main.py"],
                                   env={**os.environ, "LUMEN_ALLOWED_DIRS": str(work)})
    async with stdio_client(server) as (read, write), ClientSession(read, write) as session:
        await session.initialize()
        tools = (await session.list_tools()).tools
        assert {t.name for t in tools} == {"lumen_status", "lumen_run_demo", "lumen_run_close", "lumen_read_controls"}
        assert all(t.annotations.title and t.annotations.read_only_hint is not None for t in tools)

        async def call(name: str, **arguments: str) -> dict:
            result = await session.call_tool(name, arguments)
            assert not result.is_error, result.content
            return json.loads(result.content[0].text)

        module, = (await call("lumen_status"))["modules"]  # Lumen-17 and nothing else
        assert module["module"] == "life-expenses" and module["available_here"]
        demo = await call("lumen_run_demo", module="life-expenses", output_dir=str(work))
        assert demo["data"] == "synthetic" and len(demo["periods"]) == 12 and demo["status"] == "needs_review"
        data = Path(demo["results_dir"]).parent / "data"
        close = await call("lumen_run_close", module="life-expenses", input_dir=str(data), output_dir=str(work / "out"),
                           period="2026-07")
        assert close["run"] == "passed" and close["periods"][0]["totals"]["gl_total"]
        print("ok:", module["name"], module["version"], demo["status"], len(demo["controls"]), "open controls")


def main() -> None:
    source = Path(sys.argv[1]).resolve()
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as tmp:
        folder, work = source, Path(tmp).resolve() / "my lumen"
        work.mkdir()
        if source.is_file():
            folder = Path(tmp) / "bundle"
            with zipfile.ZipFile(source) as zf:
                zf.extractall(folder)
        asyncio.run(check(folder, work))


if __name__ == "__main__":
    main()
