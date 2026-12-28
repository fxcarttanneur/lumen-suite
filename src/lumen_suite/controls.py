"""Reads the control results that a module wrote and returns them in one shape.

Nothing is computed or judged again here. ``suite_close_summary.json`` only says whether the programs
ran; whether a close can be used is in the module's own control files, which this reads.

A pack is one period's folder: a control file, a ``run_manifest.json`` with the status of the close
and, once a person has approved it, a ``final/`` folder that takes its place.
"""

from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path

from lumen_suite.registry import Module

FAIL, ALERT, PASS = "fail", "alert", "pass"
_ORDER = (FAIL, ALERT, PASS)

BLOCKED = "blocked"            # a control failed: do not use the figures
NEEDS_REVIEW = "needs_review"  # no control failed, a person has something to decide
CLEAN = "clean"
_WORST_FIRST = (BLOCKED, NEEDS_REVIEW, CLEAN)


class ControlsError(Exception):
    """The control results cannot be found or trusted."""


def covers(period: str, name: str) -> bool:
    """Whether ``period`` is ``name`` or the year that holds it: 2026 covers 2026-07 and 2026Q3."""
    return name == period or (re.fullmatch(r"\d{4}", period, re.ASCII) is not None
                              and name.startswith((f"{period}-", f"{period}Q")))


def find_packs(module: Module, out: Path) -> list[tuple[str, Path]]:
    """Each control file in ``out`` with its period, in order.

    The period is the name of the pack's folder. It is empty for a control file directly in ``out``,
    which names its period itself.
    """
    if module.controls is None or not out.is_dir():
        return []
    return sorted(("" if p.parent == out else p.parent.name, p) for p in out.glob(module.controls))


def _load(path: Path, kind: type):
    try:
        content = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise ControlsError(f"{path} cannot be read: {exc}") from exc
    if not isinstance(content, kind):
        raise ControlsError(f"{path} does not have the expected content")
    return content


def _lumen_17_pack(module: Module, path: Path) -> dict:
    """The format of Lumen-17: a list of controls next to a ``run_manifest.json``."""
    final = path.parent / "final"
    locked = (final / "lock_manifest.json").is_file()
    if locked:
        path = final / path.name
    controls = _load(path, list)
    manifest = _load(path.parent / "run_manifest.json", dict)
    recorded = (manifest.get("outputs") or {}).get(path.name)
    if recorded and recorded != hashlib.sha256(path.read_bytes()).hexdigest():
        raise ControlsError(f"{path} was changed after the close")
    return {"period": path.parent.parent.name if locked else path.parent.name,
            "status": manifest.get("status"), "locked": locked, "controls": controls, "source": str(path),
            "totals": {k: manifest[k] for k in module.totals if k in manifest}}


def _read_pack(module: Module, name: str, path: Path) -> tuple[dict, list[dict]]:
    if module.read_pack is None:
        pack = _lumen_17_pack(module, path)
    else:
        try:
            pack = module.read_pack(path)
        except (OSError, ValueError, KeyError, TypeError, AttributeError) as exc:
            raise ControlsError(f"{path} does not have the expected content: {exc!r}") from exc
    period, source = pack.get("period"), pack.get("source", str(path))
    if not period or (name and period != name):
        raise ControlsError(f"{source} is for period {period!r}, not {name!r}")
    rows = []
    for c in pack["controls"]:
        # An unknown status must never pass for a good one.
        if not isinstance(c, dict) or c.get("status") not in _ORDER or not c.get("control"):
            raise ControlsError(f"{source} holds a control without a known status: {c!r}")
        rows.append({"period": period, "control": c["control"], "status": c["status"],
                     "subject": c.get("subject", ""), "detail": c.get("detail", ""), "value": c.get("value"),
                     "source": source})
    if not rows:
        raise ControlsError(f"{source} holds no controls")
    status = pack["status"]
    if status not in _WORST_FIRST:
        raise ControlsError(f"{source}: the close has no known status: {status!r}")
    if any(r["status"] == FAIL for r in rows):
        status = BLOCKED
    elif status == CLEAN and any(r["status"] == ALERT for r in rows):
        status = NEEDS_REVIEW
    return {"period": period, "status": status, "locked": bool(pack.get("locked")),
            "totals": pack.get("totals") or {}, "source": source}, rows


def read_controls(module: Module, out: Path | str, period: str | None = None) -> dict:
    """The controls of every closed period in ``out``: failures first, then alerts, then passes.

    ``period`` keeps one month (``2026-07``), one quarter (``2026Q3``) or a whole year (``2026``). Raises ``ControlsError``
    rather than return a partial or doubtful answer.
    """
    out = Path(out).resolve()
    if module.controls is None:
        raise ControlsError(f"{module.name} does not say where its control results are")
    periods, rows = [], []
    for name, path in find_packs(module, out):
        if period and name and not covers(period, name):
            continue
        pack, controls = _read_pack(module, name, path)
        if not period or covers(period, pack["period"]):
            periods.append(pack)
            rows += controls
    if not periods:
        raise ControlsError(f"no control results{f' for {period}' if period else ''} in {out}")
    rows.sort(key=lambda r: _ORDER.index(r["status"]))  # stable: periods stay in order
    return {
        "module": module.key,
        "status": next(s for s in _WORST_FIRST if any(p["status"] == s for p in periods)),
        "counts": {s: sum(r["status"] == s for r in rows) for s in _ORDER},
        "periods": periods,
        "controls": rows,
    }
