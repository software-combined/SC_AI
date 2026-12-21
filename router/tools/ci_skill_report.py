"""Compare Windows ARM installer selections. Never emit workflow outputs."""
import os
from pathlib import Path, PurePosixPath
import re

from plugin_verification import documentation, git, registered_plugins, transitions, version_only

ROOT = Path(__file__).resolve().parents[2]
VERSION = 'router/packaging/VERSION'
PROJECT = 'router/pyproject.toml'
RELEASE_NOTES = {'router/CHANGELOG.md', 'docs/release/compatibility.md',
                 'plugins/CHANGELOG.md', 'plugins/agents/README.md'}
MANIFESTS = {'.codex-plugin/plugin.json', '.claude-plugin/plugin.json'}
# These tools inspect source trees. Keep their full offline tests, even in the projection.
READINESS = 'plugins/development/scg-codebase-readiness/'
READINESS_FILES = {READINESS + 'scripts/' + script for script in (
    'build_report.py', 'measure.py', 'measure_build.py', 'measure_ci.py', 'report_targets.py'
)} | {READINESS + 'skills/codebase-ai-readiness/references/framework.json'}
PLUGIN_TESTS = {'router/tests/test_plugin_finance.py', 'router/tests/test_plugin_readiness_builds.py',
                'router/tests/test_plugin_readiness_targets.py'}


def version_bump(base, head):
    def marker(revision):
        value = git(ROOT, 'show', revision + ':' + VERSION).strip()
        if not re.fullmatch(rb'[0-9]+\.[0-9]+\.[0-9]+', value):
            raise ValueError('invalid version')
        return b'version = "' + value + b'"'

    old, new = marker(base), marker(head)
    project = git(ROOT, 'show', base + ':' + PROJECT)
    if old == new or project.splitlines().count(old) != 1 or project.count(old) != 1:
        return False
    return project.replace(old, new) == git(ROOT, 'show', head + ':' + PROJECT)


def skill_release(base, head, paths):
    if not {VERSION, PROJECT} <= set(paths) or not version_bump(base, head):
        return False
    git(ROOT, 'merge-base', '--is-ancestor', base, head)
    changes = transitions(ROOT, base)
    if sorted(paths) != sorted(change[0] for change in changes):
        return False
    owners = registered_plugins(ROOT, base)
    skill = False
    for change in changes:
        name, before, after, _, blob, status = change
        if (status not in ('A', 'M') or before not in ('000000', '100644')
                or after != '100644' or not blob.strip('0')):
            return False
        if name in (VERSION, PROJECT) or name in RELEASE_NOTES or name in PLUGIN_TESTS:
            continue
        if name in MANIFESTS and status == 'M' and version_only(ROOT, change):
            continue
        path = PurePosixPath(name)
        if path.parts[:3] not in owners:
            return False
        relative = PurePosixPath(*path.parts[3:])
        if str(relative) in MANIFESTS and status == 'M':
            continue
        if (name in READINESS_FILES or documentation(relative.parts)
                or (relative.parts[:1] == ('skills',)
                    and relative.parts[2:] in (('evaluation.md',), ('agents', 'openai.yaml')))):
            skill = True
        else:
            return False
    return skill


def report(base, paths, matrix):
    """Record the prediction before the native jobs start. Keep errors out of the selector."""
    revision = git(ROOT, 'rev-parse', '--verify', '--end-of-options', base + '^{commit}').decode().strip()
    head = git(ROOT, 'rev-parse', 'HEAD').decode().strip()
    current = [row['shard'] for row in matrix if row['runner'] == 'windows-11-arm']
    proposed = ['catalogue'] if skill_release(revision, head, paths) else current
    with open(os.environ['GITHUB_STEP_SUMMARY'], 'a', encoding='utf-8') as summary:
        print('### Windows ARM skill release comparison (advisory)', file=summary)
        print(f'\nBase {revision} · Candidate {head}\n', file=summary)
        print(f'Actual → proposed jobs **{len(current)} → {len(proposed)}**\n', file=summary)
        print('Running ' + ', '.join(current) + '.  ', file=summary)
        print('Proposed selection is ' + ', '.join(proposed) + '. All current jobs still run.', file=summary)
