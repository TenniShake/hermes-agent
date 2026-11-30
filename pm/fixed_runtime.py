"""Company offline payloads use an immutable dependency environment."""
from __future__ import annotations

import json
from pathlib import Path

from pm import paths
from pm.package import InstallError


def policy(root: Path | None = None) -> dict | None:
    root = paths.repo_root() if root is None else Path(root)
    marker = root / "employee-runtime.json"
    if not marker.is_file():
        return None
    data = json.loads(marker.read_text(encoding="utf-8"))
    if data.get("schema") != 1 or data.get("mode") != "fixed":
        raise ValueError("invalid employee runtime policy")
    return data


def refuse_change(name: str) -> None:
    if policy() is not None:
        raise InstallError(name, "this employee client has a fixed offline runtime",
                           "install a new complete company client package")


def reuse_environment(extras=None, *, repair=False, plugins=None, root=None) -> bool:
    data = policy(root)
    if data is None:
        return False
    if repair or plugins is not None or not set(extras or ()).issubset(data["extras"]):
        raise InstallError("venv", "dependency changes are disabled in the employee client",
                           "install a new complete company client package")
    base = paths.repo_root() if root is None else Path(root)
    if not (base.parent / "venv/Lib/site-packages").is_dir():
        raise InstallError("venv", "the packaged environment is missing", "reinstall the company client")
    return True
