"""Build the Windows employee payload from locked core + MCP requirements.

Build caches and tools belong to the build host. Only Python and ripgrep ship.
The staged source uses tracked working-tree files, so uncommitted fixes are tested.
"""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import time
import tomllib

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pm.filesystem import long_root
from scripts.bundles.payload import INERT_SNAPSHOT_DIRS

EMPTY_RESOURCES = ("skills", "optional-skills", "optional-mcps", "plugin-catalog")
TOOLS = ("python", "ripgrep")
EXTRAS = ("mcp",)


def copy_source(source: Path, destination: Path) -> None:
    names = subprocess.check_output(["git", "ls-files", "-z", "--cached"],
                                    cwd=source).decode("utf-8").split("\0")
    names.append("pm/fixed_runtime.py")
    excluded = set(INERT_SNAPSHOT_DIRS) | set(EMPTY_RESOURCES) | {"docs", ".git", ".codex", ".agents"}
    for name in sorted(set(filter(None, names))):
        relative = Path(name)
        if relative.parts[0] in excluded or "__pycache__" in relative.parts:
            continue
        original = source / relative
        if not original.is_file():
            continue
        if original.is_symlink() or not original.resolve().is_relative_to(source):
            raise ValueError(f"source file escapes checkout: {relative}")
        target = long_root(destination) / relative
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(long_root(original), target)
    for name in EMPTY_RESOURCES:
        (destination / name).mkdir(parents=True, exist_ok=True)


def requirement_closure(lock: dict) -> set[str]:
    """Follow the selected lock graph; keep marker variants for the export to filter."""
    packages = {}
    for package in lock["package"]:
        packages.setdefault(package["name"], []).append(package)
    pending = [("hermes-agent", tuple(EXTRAS))]
    visited = set()
    while pending:
        name, extras = pending.pop()
        if name == "browser-harness" or (name, extras) in visited:
            continue
        visited.add((name, extras))
        for package in packages.get(name, []):
            dependencies = list(package.get("dependencies", []))
            for extra in extras:
                dependencies.extend(package.get("optional-dependencies", {}).get(extra, []))
            pending.extend((item["name"], tuple(item.get("extra", []))) for item in dependencies)
    return {name for name, _ in visited}


def employee_requirements(export: str, lock: dict | None = None) -> list[str]:
    from packaging.requirements import Requirement
    # browser-harness is currently a core requirement, but this edition has no
    # browser automation. Keep shared transitive libraries; never delete them by prefix.
    result = []
    closure = requirement_closure(lock) if lock is not None else None
    for line in export.splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        requirement = Requirement(line)
        name = requirement.name.lower().replace("_", "-")
        if name != "browser-harness" and (closure is None or name in closure):
            result.append(line)
    return result


def build_payload(out: Path, cache: Path) -> None:
    from pm import build_requirements_environment, export_requirements, prepare_tools, stage_tools
    from pm.lock import Facts
    from pm.registry import get_package
    from pm.store import current_target
    from scripts.build.agent import assemble
    from scripts.build.inputs import AgentInputs, RESOURCE_ENV
    from scripts.bundles.native import stage_pm_runtime, prune_staged_store

    target = current_target()
    if target != "win32-x64":
        raise ValueError("the employee installer currently supports Windows x64 builds only")
    repo = out / "hermes-agent"
    copy_source(ROOT, repo)
    store = out / "tools"
    print("[employee] preparing Python and file-search runtime", flush=True)
    tool_cache = out.parent.parent / "employee-tool-cache"
    prepare_tools(TOOLS, out=tool_cache, target=target, cache=cache)
    stage_tools(TOOLS, source_store=tool_cache, out=store, target=target)
    prune_staged_store(store, list(TOOLS))
    facts = Facts(store / "facts.json")
    python = get_package("python").binary(store / facts.get("python")["entry"], target)
    if python is None:
        raise FileNotFoundError("staged Python is missing")
    requirements = out.parent / "employee-requirements.txt"
    print("[employee] exporting locked core + MCP dependencies", flush=True)
    export_requirements(repo, requirements, extras=EXTRAS, python=python, cache=cache, explicit=True)
    selected = employee_requirements(requirements.read_text(encoding="utf-8"),
                                     tomllib.loads((repo / "uv.lock").read_text(encoding="utf-8")))
    requirements.write_text("\n".join(selected) + "\n", encoding="utf-8")
    build_requirements_environment(selected, out=out / "venv", python=python, cache=cache,
                                   sealed=True, explicit=True, lock=repo / "uv.lock")
    stage_pm_runtime(out, python, repo, cache=cache)
    project = repo / "pyproject.toml"
    features = out / "enabled-features.json"
    features.write_text(json.dumps({"schema": 1, "extras": list(EXTRAS)}) + "\n", encoding="utf-8")
    from pm.packages import Venv
    facts.record_state("venv", Venv(repo).expected_stamp(list(EXTRAS), plugin_dirs=[]), list(EXTRAS))
    inputs = AgentInputs(project=project, code=repo, repo="hermes-agent", placement="contained",
                         target=target, python=python, site_packages=out / "venv/Lib/site-packages",
                         environment=out / "venv", pm_runtime=out / "pm-runtime", tools=store,
                         resources={name: repo / name for name in RESOURCE_ENV}, features=features)
    assemble(inputs, out)
    # Generated distribution metadata describes this edition; retain the source
    # project and lock verbatim for provenance. No runtime resolver consumes them.
    for metadata in repo.glob("hermes_agent-*.dist-info/METADATA"):
        lines = metadata.read_text(encoding="utf-8").splitlines()
        metadata.write_text("\n".join(line for line in lines
                            if not line.startswith("Requires-Dist: browser-harness")) + "\n", encoding="utf-8")
    (repo / "employee-runtime.json").write_text(json.dumps({
        "schema": 1, "mode": "fixed", "extras": list(EXTRAS), "tools": list(TOOLS),
    }, indent=2) + "\n", encoding="utf-8")
    smoke_payload(out, python)
    print("[employee] payload ready; no uv-cache or development toolchain included", flush=True)


def smoke_payload(out: Path, python: Path) -> None:
    """Import actual desktop backend and core on the shipped interpreter."""
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([
        str(out / "hermes-agent"), str(out / "venv/Lib/site-packages")]),
        "PYTHONDONTWRITEBYTECODE": "1"}
    env.pop("PYTHONHOME", None)
    for key in ("HERMES_INSTALL_ROOT", "HERMES_RUNTIME_DIR", "HERMES_PYTHON_SRC_ROOT", "VIRTUAL_ENV"):
        env.pop(key, None)
    with tempfile.TemporaryDirectory(prefix="employee-smoke-") as home:
        env["HERMES_HOME"] = home
        code = ("import site; site.addsitedir(" + repr(str(out / "venv/Lib/site-packages")) + "); "
                "import sqlite3, mcp, run_agent, tui_gateway.server; "
                "from pm.fixed_runtime import reuse_environment; "
                "assert reuse_environment(['mcp']); "
                "print('employee backend imports and fixed environment: OK')")
        subprocess.run([str(python), "-B", "-c", code], cwd=home, env=env, check=True, timeout=180)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", type=Path)
    args = parser.parse_args()
    out = args.out.resolve()
    build = (ROOT / "apps/desktop/build").resolve()
    if out.parent != build or out.name != "employee-payload":
        raise ValueError("employee output must be apps/desktop/build/employee-payload")
    from pm.packages import uv_cache_dir
    cache = (args.cache or Path(uv_cache_dir())).resolve()
    build.mkdir(parents=True, exist_ok=True)
    from scripts.bundles.native_prepared import preparation_lock
    with preparation_lock(out):
        build_and_publish(out, cache)


def build_and_publish(out: Path, cache: Path) -> None:
    build = out.parent
    work = Path(tempfile.mkdtemp(prefix="employee-work-", dir=build))
    payload = work / "payload"
    payload.mkdir()
    # Retain a failed work directory for diagnosis; never discard an earlier payload.
    print(f"[employee] staging in {work}", flush=True)
    build_payload(payload, cache)
    backup = None
    if out.exists():
        if out.is_symlink() or out.resolve() != out:
            raise ValueError("refusing to replace linked payload")
        backup = build / f"employee-payload.previous-{time.time_ns()}"
        out.rename(backup)
        print(f"[employee] previous payload preserved at {backup}", flush=True)
    try:
        payload.rename(out)
    except OSError:
        if backup is not None:
            backup.rename(out)
        raise
    manifest = json.loads((out / "manifest.json").read_text(encoding="utf-8"))
    smoke_payload(out, out / manifest["runtime"]["storePython"])


if __name__ == "__main__":
    main()
