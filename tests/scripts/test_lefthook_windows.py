"""Run real Windows lefthook jobs from root and nested workspace directories."""
import os
from pathlib import Path
import shutil
import subprocess

import pytest

REPO = Path(__file__).resolve().parents[2]


@pytest.mark.platforms('windows')
@pytest.mark.parametrize('exit_code', [0, 7])
def test_windows_jobs_find_wrapper_in_checkout_with_spaces(tmp_path, exit_code):
    binaries = list((REPO / 'node_modules/.pnpm').glob(
        'lefthook-windows-x64@*/node_modules/lefthook-windows-x64/bin/lefthook.exe'))
    if not binaries:
        pytest.skip('pnpm-installed Windows lefthook required')
    root = tmp_path / 'checkout with spaces'
    (root / 'scripts').mkdir(parents=True)
    shutil.copy2(REPO / 'lefthook.yml', root / 'lefthook.yml')
    # Substitute only the check runner, so actual lefthook parsing, roots and args execute.
    (root / 'scripts/hook-just').write_text(
        '#!/bin/sh\nprintf "%s\\n" "$PWD|$*" >> "$HOOK_TEST_CALLS"\n'
        f'exit {exit_code}\n', encoding='utf-8')
    files = ['sample.py', 'web/src/sample.ts', 'apps/bootstrap-installer/sample.ts',
             'apps/desktop/sample.ts', 'ui-tui/sample.ts', 'apps/shared/sample.ts',
             'tests-js/sample.ts']
    for name in files:
        file = root / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text('', encoding='utf-8')
    subprocess.run(['git', 'init', '-q', str(root)], check=True, timeout=30)
    subprocess.run(['git', 'add', '.'], cwd=root, check=True, timeout=30)
    calls = tmp_path / 'calls.txt'
    result = subprocess.run([str(binaries[0]), 'run', 'pre-commit'], cwd=root,
                            env={**os.environ, 'HOOK_TEST_CALLS': calls.as_posix(), 'NO_COLOR': '1'},
                            capture_output=True, text=True, encoding='utf-8', timeout=60, check=False)
    assert (result.returncode == 0) == (exit_code == 0), result.stdout + result.stderr
    rows = calls.read_text(encoding='utf-8').replace('eslint ./', 'eslint ').splitlines()
    assert len(rows) == 8, result.stdout + result.stderr
    assert any('|ruff sample.py' in row for row in rows)
    assert any('|check --only shims' in row for row in rows)
    for name in files[1:]:
        directory, filename = name.rsplit('/', 1)
        if directory == 'web/src':
            directory, filename = 'web', 'src/sample.ts'
        assert any(f'/{directory}|eslint {filename}' in row for row in rows), rows


@pytest.mark.platforms('windows')
def test_hook_ignores_unrelated_just_on_editor_path(tmp_path):
    root = tmp_path / 'checkout with spaces'
    scripts = root / 'scripts'
    scripts.mkdir(parents=True)
    shutil.copy2(REPO / 'scripts/hook-just', scripts / 'hook-just')
    (scripts / 'run-in-hermes-env').write_text(
        '#!/bin/sh\nprintf "%s\\n" "$@" > "$HOOK_TEST_CALLS"\nexit 7\n', encoding='utf-8')
    bin_dir = tmp_path / 'bin'
    bin_dir.mkdir()
    (bin_dir / 'just').write_text('#!/bin/sh\necho wrong-just >&2\nexit 99\n', encoding='utf-8')
    calls = tmp_path / 'calls.txt'
    result = subprocess.run(['sh', str(scripts / 'hook-just'), 'ruff', 'file with spaces.py'],
                            cwd=root, capture_output=True, text=True, timeout=30, check=False,
                            env={**os.environ, 'PATH': str(bin_dir) + os.pathsep + os.environ['PATH'],
                                 'HOOK_TEST_CALLS': calls.as_posix()})
    assert result.returncode == 7, result.stdout + result.stderr
    assert calls.read_text(encoding='utf-8').splitlines() == ['just', 'ruff', 'file with spaces.py']
