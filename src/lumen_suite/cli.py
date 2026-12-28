"""The unified ``lumen`` command.

    lumen status [--json]
    lumen run {life-expenses,all} [--verify] [--workdir DIR] [--summary FILE]
    lumen run life-expenses --data DIR --period 2026-07 --out DIR
    lumen controls life-expenses [--out DIR] [--period 2026-07] [--json]
    lumen mcp
    lumen verify
    lumen bundle-docs --sources DIR [--rendered DIR] [--out DIR] [--version X.Y.Z]

Exit codes: 0 success, 1 a pipeline or check failed, 2 usage error or module not installed.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from lumen_suite import __version__, controls, orchestrator, registry

EXIT_OK, EXIT_FAILED, EXIT_USAGE = 0, 1, 2
DEFAULT_WORKDIR = "lumen_runs"
MCP_INSTALL = f'pip install "lumen-suite[mcp] @ git+{registry.GITHUB_BASE}/lumen-suite.git"'


def _status_rows() -> list[dict]:
    rows = []
    for m in registry.MODULES:
        v = m.installed_version()
        rows.append({
            "key": m.key, "name": m.name, "distribution": m.distribution, "installed": v is not None,
            "version": v, "domain": m.domain, "scope": m.scope, "standard": m.standard,
            "tier": m.tier, "repository": None if m.is_commercial else m.repo_url,
            "install": m.install_hint,
        })
    return rows


def cmd_status(args: argparse.Namespace) -> int:
    rows = _status_rows()
    if args.json:
        print(json.dumps({"suite_version": __version__, "modules": rows}, indent=2))
        return EXIT_OK
    print(f"lumen-suite {__version__}\n")
    header = f"{'MODULE':<15} {'REPOSITORY':<17} {'VERSION':<15} {'DOMAIN':<6} EDITION"
    print(header)
    print("-" * (len(header) + 3))
    for r in rows:
        version = r["version"] or "not installed"
        print(f"{r['key']:<15} {r['name']:<17} {version:<15} {r['domain']:<6} {r['tier']}")
        print(f"{'':<15} {r['scope']} [{r['standard']}]")
    missing = [r for r in rows if not r["installed"]]
    print()
    if missing:
        print(f"{len(rows) - len(missing)} of {len(rows)} modules installed.")
        for tier, title in ((registry.OPEN, "Free / Open Core"), (registry.COMMERCIAL, "Commercial")):
            group = [r for r in missing if r["tier"] == tier]
            if group:
                print(f"\n{title}:")
                for r in group:
                    print(f"  {r['key']:<14} {r['install']}")
    else:
        print(f"All {len(rows)} modules installed.")
    return EXIT_OK


def _print_not_installed(module: registry.Module) -> None:
    print(f"{module.name} ({module.key}) is not installed.\n"
          f"How to get it:\n  {module.install_hint}\n"
          f"Then run `lumen status` to confirm.", file=sys.stderr)


def _usage_error(message: str) -> int:
    print(f"error: {message}", file=sys.stderr)
    return EXIT_USAGE


def _run_own_data(args: argparse.Namespace, missing: list[str]) -> int:
    """Close a data folder that the user filled in, without the synthetic data step."""
    if missing:
        return _usage_error(f"to close your own data, also give {' and '.join(missing)}")
    if args.module == "all":
        return _usage_error("--data needs one module, not 'all'")
    if args.workdir or args.verify:
        return _usage_error("--workdir and --verify belong to the synthetic run. Leave them out with --data")
    module = registry.get(args.module)
    if not module.is_installed():
        _print_not_installed(module)
        return EXIT_USAGE
    if args.summary and Path(args.data).resolve() in Path(args.summary).resolve().parents:
        return _usage_error("--summary must not be inside the data folder")
    try:
        result = orchestrator.close_own_data(module, args.data, args.period, args.out)
    except orchestrator.InputError as exc:
        return _usage_error(str(exc))
    summary = orchestrator.write_summary([result], False, Path(args.out), args.summary)
    print(f"\nSummary written to {summary['summary_path']}")
    if result.status != orchestrator.PASSED:
        return EXIT_FAILED
    print()
    return _show_controls(module, Path(args.out), args.period)


def _show_controls(module: registry.Module, out: Path, period: str | None, as_json: bool = False) -> int:
    try:
        report = controls.read_controls(module, out, period)
    except controls.ControlsError as exc:
        return _usage_error(str(exc))
    if as_json:
        print(json.dumps(report, indent=2))
    else:
        c = report["counts"]
        print(f"{module.name}: {report['status'].upper()}  "
              f"({c['fail']} failed, {c['alert']} alerts, {c['pass']} passed)")
        for p in report["periods"]:
            print(f"  {p['period']}  {p['status']}{', locked' if p['locked'] else ''}")
        for r in report["controls"]:
            if r["status"] != "pass":
                name = f"{r['control']} {r['subject']}".rstrip()
                print(f"  {r['status'].upper():<5} {r['period']}  {name}: {r['detail']}")
    return EXIT_FAILED if report["status"] == controls.BLOCKED else EXIT_OK


def cmd_controls(args: argparse.Namespace) -> int:
    module = registry.get(args.module)
    out = Path(args.out) if args.out else Path(DEFAULT_WORKDIR) / module.key / "outputs"
    return _show_controls(module, out, args.period, args.json)


def cmd_run(args: argparse.Namespace) -> int:
    own = {"--data": args.data, "--period": args.period, "--out": args.out}
    if any(own.values()):
        return _run_own_data(args, [flag for flag, value in own.items() if not value])
    workdir = Path(args.workdir or DEFAULT_WORKDIR)
    if args.module == "all":
        modules = registry.MODULES
        if not any(m.is_installed() for m in modules):
            print("No Lumen module is installed, so there is nothing to run. How to get them:")
            for m in modules:
                print(f"  {m.key:<14} {m.install_hint}")
    else:
        module = registry.get(args.module)
        if not module.is_installed():
            _print_not_installed(module)
            return EXIT_USAGE
        modules = (module,)

    summary = orchestrator.run_suite(modules, workdir=workdir, verify=args.verify, summary_path=args.summary)
    c = summary["counts"]
    print(f"\nSuite close: {summary['overall_status'].upper()}  "
          f"({c['passed']} passed, {c['failed']} failed, {c['skipped']} skipped)")
    print(f"Summary written to {summary['summary_path']}")
    if c["failed"]:
        return EXIT_FAILED
    if args.strict and c["skipped"]:
        print("--strict: modules were skipped because they are not installed.", file=sys.stderr)
        return EXIT_FAILED
    return EXIT_OK


def cmd_mcp(args: argparse.Namespace) -> int:
    """Serve an AI assistant over stdin and stdout. Nothing else may be printed to stdout."""
    try:
        from lumen_suite import mcp_server
    except ModuleNotFoundError as exc:
        if (exc.name or "").split(".")[0] != "mcp":
            raise
        print(f"The assistant server needs the 'mcp' extra. How to get it:\n  {MCP_INSTALL}", file=sys.stderr)
        return EXIT_USAGE
    mcp_server.serve()
    return EXIT_OK


def cmd_verify(args: argparse.Namespace) -> int:
    """Check the registry and that every installed module is importable with its entry points."""
    import importlib.util

    problems = [*registry.integrity_errors(), *registry.EXTENSION_ERRORS]
    for p in problems:
        print(f"FAIL registry: {p}")
    if not problems:
        print(f"ok   registry: {len(registry.MODULES)} modules, keys {', '.join(registry.RUN_ORDER)}")
    missing = 0
    for m in registry.MODULES:
        if not m.is_installed():
            missing += 1
            print(f"skip {m.key}: not installed ({m.install_hint})")
            continue
        steps = (*m.pipeline, *(s for c in m.close for s in c.steps))
        absent = [name for name in dict.fromkeys(s.module for s in steps) if importlib.util.find_spec(name) is None]
        if absent:
            problems.append(f"{m.key}: entry point(s) not found: {', '.join(absent)}")
            print(f"FAIL {m.key}: entry point(s) not found: {', '.join(absent)}")
        else:
            print(f"ok   {m.key}: {m.name} {m.installed_version()}, {len(m.pipeline)} entry point(s) found")
    if problems:
        return EXIT_FAILED
    if args.strict and missing:
        print(f"--strict: {missing} module(s) not installed.", file=sys.stderr)
        return EXIT_FAILED
    return EXIT_OK


def cmd_bundle_docs(args: argparse.Namespace) -> int:
    sources = Path(args.sources)
    if not sources.is_dir():
        print(f"Source folder {sources} does not exist. Clone the module repositories into it first, e.g.:",
              file=sys.stderr)
        for m in registry.MODULES:
            if m.is_commercial and not args.include_commercial:
                continue
            print(f"  git clone {m.repo_url}.git {sources / m.name}", file=sys.stderr)
        return EXIT_USAGE
    zpath, manifest = orchestrator.bundle(sources, args.out, args.version, args.rendered,
                                         modules=registry.MODULES, include_commercial=args.include_commercial)
    bundled = sum(e["status"] == "bundled" for e in manifest["modules"])
    print(f"\nBundle written to {zpath} ({bundled} of {len(manifest['modules'])} modules)")
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="lumen",
        description="Unified CLI for the Lumen close modules.",
    )
    p.add_argument("--version", action="version", version=f"lumen-suite {__version__}")
    sub = p.add_subparsers(dest="command", metavar="COMMAND")
    sub.required = True

    s = sub.add_parser("status", help="list modules, installed versions, domain scope and edition")
    s.add_argument("--json", action="store_true", help="print machine-readable JSON")
    s.set_defaults(func=cmd_status)

    r = sub.add_parser("run", help="run one module's pipeline, or all installed ones in sequence")
    r.add_argument("module", choices=[*registry.RUN_ORDER, "all"], help="module key, or 'all'")
    r.add_argument("--verify", action="store_true", help="also run each module's pytest control gates")
    r.add_argument("--workdir", default=None,
                   help=f"folder for synthetic data and outputs (default: {DEFAULT_WORKDIR})")
    r.add_argument("--data", default=None, help="your own data folder, read and never written to")
    r.add_argument("--period", default=None, help="period to close from --data, e.g. 2026-07 or 2026")
    r.add_argument("--out", default=None, help="folder for the results of --data")
    r.add_argument("--summary", default=None,
                   help=f"summary JSON path (default: <workdir>/{orchestrator.SUMMARY_FILENAME})")
    r.add_argument("--strict", action="store_true", help="fail if any module is skipped as not installed")
    r.set_defaults(func=cmd_run)

    c = sub.add_parser("controls", help="show the control results of a close, failures first")
    c.add_argument("module", choices=registry.RUN_ORDER, help="module key")
    c.add_argument("--out", default=None,
                   help=f"output folder of the close (default: {DEFAULT_WORKDIR}/<module>/outputs)")
    c.add_argument("--period", default=None, help="only this period, e.g. 2026-07 or 2026")
    c.add_argument("--json", action="store_true", help="print machine-readable JSON")
    c.set_defaults(func=cmd_controls)

    a = sub.add_parser("mcp", help="serve an AI assistant on this computer (see docs/mcp-setup.md)")
    a.set_defaults(func=cmd_mcp)

    v = sub.add_parser("verify", help="check registry integrity and installed modules' entry points")
    v.add_argument("--strict", action="store_true", help="fail if any module is not installed")
    v.set_defaults(func=cmd_verify)

    b = sub.add_parser("bundle-docs", help="package cloned module repos and rendered white papers into one zip")
    b.add_argument("--sources", required=True, help="folder holding one checkout per module repository")
    b.add_argument("--rendered", default=None, help="folder of compiled white papers, as <repo name>/<file>")
    b.add_argument("--out", default="dist", help="output folder (default: dist)")
    b.add_argument("--version", default=None, help="release version for the zip name (default: suite version)")
    b.set_defaults(func=cmd_bundle_docs, include_commercial=False)
    if any(m.is_commercial for m in registry.MODULES):  # only with an extension that adds some
        b.add_argument("--include-commercial", action="store_true",
                       help="also package the commercial modules; never publish the resulting zip")
    return p


def main(argv: list[str] | None = None) -> int:
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    args = build_parser().parse_args(argv)
    for error in registry.EXTENSION_ERRORS:
        print(f"warning: {error}", file=sys.stderr)
    try:
        return args.func(args)
    except KeyboardInterrupt:
        print("Interrupted.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    raise SystemExit(main())
