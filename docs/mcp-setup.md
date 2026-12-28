# Use Lumen from an AI assistant

`lumen mcp` lets an assistant such as Claude Desktop or Claude Code run a Lumen-17 close on your computer, read the control results and draft a commentary. It is free, like Lumen-17, and needs no key.

## What leaves your computer

The calculation runs on your computer and the Lumen server opens no network connection. But **the assistant reads what Lumen returns, so it is sent to the assistant's provider**: the status, controls, totals, and folder and file paths. Lumen does not return ledger lines, posting descriptions or vendor names. If the assistant has other tools that open files, Lumen does not control those.

Check that your company allows this before you use real figures. Lumen is a prototype and has not been run on a real insurer's ledger.

## Install

Python 3.11 or later:

```bash
pip install "lumen-suite[mcp] @ git+https://github.com/fxcarttanneur/lumen-suite.git"
```

Then find the full path of the command, which you need below: `where lumen` on Windows, `which lumen` on macOS and Linux.

> Install from this address only. Lumen is not on PyPI, and the package called `lumen-mcp` there is an unrelated project.

## Choose the folders

Lumen opens only the folders that you list in `LUMEN_ALLOWED_DIRS`, and what is inside them. Without it, no close can be run. Separate several folders with `;` on Windows and `:` on macOS and Linux. A folder made for this purpose is best, for example with `data` and `results` inside.

## Claude Desktop

Open Settings, then Developer, then Edit Config, and add Lumen to `claude_desktop_config.json`. On Windows, write every backslash twice:

```json
{
  "mcpServers": {
    "lumen": {
      "command": "C:\\path\\to\\lumen.exe",
      "args": ["mcp"],
      "env": { "LUMEN_ALLOWED_DIRS": "C:\\Lumen" }
    }
  }
}
```

On macOS:

```json
{
  "mcpServers": {
    "lumen": {
      "command": "/path/to/lumen",
      "args": ["mcp"],
      "env": { "LUMEN_ALLOWED_DIRS": "/Users/you/Lumen" }
    }
  }
}
```

Quit Claude Desktop completely and start it again.

## Claude Code

```bash
claude mcp add --env LUMEN_ALLOWED_DIRS=/Users/you/Lumen --transport stdio lumen -- /path/to/lumen mcp
```

## Try it

Ask: *"Run the Lumen demo in /Users/you/Lumen and tell me what needs review."* The answer should say that the data is synthetic and that all twelve months need review.

To close your own ledger, prepare a data folder as described in chapter 7 of the [Lumen-17 documentation](https://fx-cart-tanneur.gitbook.io/fx-cart-tanneur-docs/lumen-17), then name the data folder, an output folder and the month.

| Tool | What it does |
|---|---|
| `lumen_status` | Shows the version, the modules and the open folders |
| `lumen_run_demo` | Runs the synthetic case in a `lumen-demo` folder |
| `lumen_run_close` | Closes one period from your data folder, which is only read |
| `lumen_read_controls` | Reads the status, failures, alerts and totals of a finished close |

There is also a prompt, `draft_close_commentary`, and a page on what the assistant sees, `lumen://governance/ai-use`.

## If something goes wrong

- **"No folder is open to Lumen"**: `LUMEN_ALLOWED_DIRS` is missing from the configuration.
- **"The close did not finish"**: the reason is in `suite_close_summary.json` in the output folder. It stays there because it can quote ledger lines.
- **"already holds results"**: a closed period is never overwritten. Choose another output folder.
- **The assistant does not show Lumen**: run `lumen mcp` in a terminal. It should wait without printing anything. Stop it with Ctrl+C.
