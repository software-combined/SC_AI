"""Decide when a catalogue change qualifies for the smaller Windows ARM matrix."""
import subprocess

# Other installer changes keep the full ARM Task Scheduler matrix.
CATALOGUE_PATHS = {
    '.claude-plugin/plugin.json', '.codex-plugin/plugin.json',
    'docs/models/adding-a-model.md', 'docs/release/acceptance-ledger.json',
    'router/CHANGELOG.md', 'router/packaging/VERSION', 'router/pyproject.toml',
    'router/ai_router/models.json', 'router/ai_router/retired_slugs.py',
    'router/tests/test_catalogue.py', 'router/tests/test_codex_route_refusal.py',
    'router/tests/test_install_catalogue.py', 'router/tests/test_registry.py',
    'router/tests/test_routed_models.py', 'router/tests/test_setup.py',
    'router/tests/test_plugin.py', 'router/tests/test_security_review.py',
}


def version_only(base):
    if not base:
        return False
    return subprocess.run([
        'git', 'diff', '--quiet', '-I', r'^version = "[0-9]+\.[0-9]+\.[0-9]+"$',
        base + '...HEAD', '--', 'pyproject.toml',
    ]).returncode == 0


def catalogue_only(paths, base):
    focused = bool(paths) and all(
        path in CATALOGUE_PATHS or
        (path.startswith('plugins/') and path.endswith(('.md', '/plugin.json')))
        for path in paths)
    if focused and 'router/pyproject.toml' in paths:
        focused = version_only(base)
    return focused
