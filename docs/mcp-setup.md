# Use Lumen from an AI assistant

`lumen mcp` lets an assistant such as Claude, Codex or Gemini CLI run a Lumen-17 close on your computer, read the control results and draft a commentary. It is free, like Lumen-17, and needs no key.

## What leaves your computer

The calculation runs on your computer and the Lumen server opens no network connection. But **the assistant reads what Lumen returns, so it is sent to the assistant's provider**, such as Anthropic, OpenAI or Google: the status, controls, totals, and folder and file paths. Lumen does not return ledger lines, posting descriptions or vendor names. If the assistant has other tools that open files, Lumen does not control those.

Check that your company allows this before you use real figures. Lumen is a prototype and has not been run on a real insurer's ledger.

## Install in Claude Desktop

This is the shortest way. It needs no Python and no configuration file, but version 0.6.0 or later of Lumen Suite.

1. Download `lumen-suite-mcp-<version>.mcpb` from the [latest release](https://github.com/fxcarttanneur/lumen-suite/releases/latest).
2. In Claude Desktop, open Settings, then Extensions, then Advanced settings, choose Install Extension and select the file.
3. Choose the one folder that Lumen may open. A new folder made for this purpose is best.
4. Switch Lumen Suite on. Claude Desktop installs it switched off, and choosing the folder does not switch it on.

If you have version 0.6.0, remove it first. Later versions name another publisher, so Claude Desktop may otherwise keep both.

The first start downloads numpy, pandas and mcp from PyPI, so it can take a minute. If Lumen does not appear, switch the extension off and on again.

The same file is listed in the [MCP Registry](https://registry.modelcontextprotocol.io) as `io.github.fxcarttanneur/lumen-suite`. The registry confirms who published an entry. It does not test or approve the software.

The rest of this page is for Claude Code, Codex, Gemini CLI, other assistants, or an installation that you manage yourself. The [test request](#try-it) works for both.

## Install with pip

Python 3.11 or later:

```bash
pip install "lumen-suite[mcp] @ git+https://github.com/fxcarttanneur/lumen-suite.git"
```

Then find the full path of the command, which you need below: `where lumen` on Windows, `which lumen` on macOS and Linux.

> Install from this address only. Lumen is not on PyPI, and the package called `lumen-mcp` there is an unrelated project.

## Choose the folders

Lumen opens only the folders that you list in `LUMEN_ALLOWED_DIRS`, and what is inside them. Without it, no close can be run. Separate several folders with `;` on Windows and `:` on macOS and Linux. A folder made for this purpose is best, for example with `data` and `results` inside.

## Claude Desktop, with the configuration file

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

Then restart Claude Desktop. Closing the window is not enough: on Windows, right-click the Claude icon in the system tray and choose Quit. Until the app has restarted, it does not know Lumen.

## Claude Code

```bash
claude mcp add --env LUMEN_ALLOWED_DIRS=/Users/you/Lumen --transport stdio lumen -- /path/to/lumen mcp
```

## Codex

[Install with pip](#install-with-pip), then in a terminal:

```bash
codex mcp add lumen --env LUMEN_ALLOWED_DIRS=/Users/you/Lumen -- /path/to/lumen mcp
```

This adds Lumen to `config.toml` in the `.codex` folder of your user folder. Codex stops a tool after 60 seconds by default. Closing a whole year can take longer on a slow computer, so add these two lines under `[mcp_servers.lumen]` in that file:

```toml
startup_timeout_sec = 60
tool_timeout_sec = 600
```

## Gemini CLI

[Install with pip](#install-with-pip), then in a terminal:

```bash
gemini mcp add -s user -e LUMEN_ALLOWED_DIRS=/Users/you/Lumen lumen /path/to/lumen mcp
```

`gemini mcp list` should show Lumen as connected. If it says "Disabled", Gemini does not trust the current folder yet: start `gemini` there and trust the folder. Leave out `--trust`, so that Gemini asks you before each Lumen tool runs.

## Try it

Start a new chat and name the tool:

> Use the lumen_run_demo tool from the lumen MCP server. Module: life-expenses. Output folder: /Users/you/Lumen. If you do not have that tool, say so and stop.

The answer should say that the data is synthetic and that all twelve months need review, and the output folder should now hold a `lumen-demo` folder.

### If you also have the Lumen-17 skill

The skill and this server are separate. The skill runs its own copy of the engine, guides you through each posting, and so **shows the assistant posting lines, descriptions and vendor names**. The server does not. A request such as "use Lumen" can go to either one. Name the tool, as above, or switch the skill off when only control results and totals may reach the assistant.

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
- **"Strict mode is on"**: the insurer has ruled out AI for this close, with `LUMEN_NO_AI=1` or with `"no_ai": true` in `policy.json`. A person can run it with `lumen run` in a terminal. One strict close in a results folder closes the whole folder to the assistant.
- **The status is "blocked"**: a control failed. The answer names it. Do not use the figures.
- **The assistant says it has no such tool**: quit and restart it completely, then start a new chat. If that does not help, run `lumen mcp` in a terminal. It should wait without printing anything. Stop it with Ctrl+C.
