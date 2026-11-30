"""Employee requirements retain pinned shared dependencies and markers."""
from scripts.bundles.employee import employee_requirements


def test_employee_requirements_excludes_only_browser_engine():
    assert employee_requirements(
        "# export\nbrowser-harness==0.1.13\nhttpx==0.28.1\n"
        "mcp==1.0; python_version >= '3.14'\n"
    ) == ["httpx==0.28.1", "mcp==1.0; python_version >= '3.14'"]


def test_removed_browser_private_dependencies_do_not_remove_shared_libraries():
    lock = {"package": [
        {"name": "hermes-agent", "dependencies": [{"name": "browser-harness"}, {"name": "pillow"}],
         "optional-dependencies": {"mcp": [{"name": "mcp"}]}},
        {"name": "browser-harness", "dependencies": [{"name": "cdp-use"}, {"name": "pillow"}]},
        {"name": "mcp", "dependencies": [{"name": "httpx", "extra": ["socks"]}]},
        {"name": "httpx", "optional-dependencies": {"socks": [{"name": "socksio"}]}},
    ]}
    export = "browser-harness==1\ncdp-use==1\npillow==1\nmcp==1\nhttpx==1\nsocksio==1\n"
    assert employee_requirements(export, lock) == ["pillow==1", "mcp==1", "httpx==1", "socksio==1"]
