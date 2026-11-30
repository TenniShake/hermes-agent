"""Offline employee environments cannot acquire optional tools or rebuild."""
import importlib
import json

import pytest

from pm import client
from pm.fixed_runtime import reuse_environment
from pm.package import InstallError


def test_employee_sync_reuses_shipped_environment_and_refuses_changes(tmp_path, monkeypatch):
    repo = tmp_path / "hermes-agent"
    repo.mkdir()
    (repo / "employee-runtime.json").write_text(json.dumps({
        "schema": 1, "mode": "fixed", "extras": ["mcp"],
    }))
    (tmp_path / "venv/Lib/site-packages").mkdir(parents=True)
    monkeypatch.setattr("pm.paths.repo_root", lambda: repo)
    client.sync_venv(["mcp"])
    for arguments in ({"repair": True}, {"extras": ["voice"]}, {"plugins": []}):
        with pytest.raises(InstallError, match="company client"):
            client.sync_venv(**arguments)
    with pytest.raises(InstallError, match="company client"):
        client.ensure("node", explicit=True)


def test_source_install_has_no_fixed_policy_and_missing_payload_refuses(tmp_path):
    assert not reuse_environment(root=tmp_path)
    (tmp_path / "employee-runtime.json").write_text(json.dumps({
        "schema": 1, "mode": "fixed", "extras": [],
    }))
    with pytest.raises(InstallError, match="environment is missing"):
        reuse_environment(root=tmp_path)


def test_employee_health_checks_selected_tools_including_optional_python(tmp_path, monkeypatch):
    install = importlib.import_module("pm.install")
    (tmp_path / "employee-runtime.json").write_text(json.dumps({
        "schema": 1, "mode": "fixed", "extras": ["mcp"], "tools": ["python", "ripgrep"],
    }))
    facts = tmp_path / "facts.json"
    facts.write_text('{"packages": {}}')
    monkeypatch.setattr("pm.paths.repo_root", lambda: tmp_path)
    monkeypatch.setattr("pm.paths.facts_path", lambda: facts)
    monkeypatch.setattr(install, "_installed_location",
                        lambda package, *_args, **_kwargs: object() if package.name == "ripgrep" else None)
    assert install.drift(include_venv=False) == {"python": "not installed or outdated"}
