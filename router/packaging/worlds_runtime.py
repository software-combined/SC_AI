"""Private copy of the Worlds connector: its own Node.js, its files and its packages.

Nothing here uses Router's Python after installation. A finished copy never
changes; a new version lands beside it and replaces the pointer to it.
"""
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.request
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import retain_directory, target

MAX_ARCHIVE = 250 * 1024 * 1024
RUNTIME = Path(__file__).with_name('worlds-runtime.json')


class Cancelled(Exception):
    """The person closed the progress window. Nothing changed."""


def source():
    """The connector's files, inside a release or beside `router/` in a checkout."""
    root = Path(__file__).resolve().parents[1]
    return next((path for path in (root / 'worlds', root.parent / 'worlds')
                 if (path / 'package-lock.json').is_file()), None)


def files(root):
    names = ['package.json', 'package-lock.json']
    return names + sorted(path.relative_to(root).as_posix() for folder in ('src', 'shared')
                          for path in (root / folder).rglob('*.ts'))


def identity():
    """Changes with any shipped file or the pinned Node.js, so an old copy is recognised."""
    digest, root = hashlib.sha256(RUNTIME.read_bytes()), source()
    for name in files(root):
        digest.update(name.encode() + b'\0' + (root / name).read_bytes() + b'\0')
    return digest.hexdigest()[:12]


def programs(folder):
    """(node, npm, connector) inside one copy. Node.js lays out its Windows archive differently."""
    node = folder / 'node'
    if (node / 'node.exe').is_file():
        return node / 'node.exe', node / 'node_modules/npm/bin/npm-cli.js', folder / 'app/src/cli.ts'
    return node / 'bin/node', node / 'lib/node_modules/npm/bin/npm-cli.js', folder / 'app/src/cli.ts'


def _download(url, sha256, path):
    digest, size = hashlib.sha256(), 0
    with urllib.request.urlopen(url, timeout=60) as reply, path.open('wb') as out:
        while chunk := reply.read(1024 * 1024):
            size += len(chunk)
            if size > MAX_ARCHIVE:
                raise ValueError('The Node.js download is too large.')
            digest.update(chunk)
            out.write(chunk)
    if digest.hexdigest() != sha256:
        raise ValueError('The Node.js download did not pass verification.')


def _unpack(archive, destination):
    """The archive is already verified, and both readers refuse paths outside the folder."""
    with tempfile.TemporaryDirectory(dir=destination.parent) as temporary:
        if archive.suffix == '.zip':
            with zipfile.ZipFile(archive) as stream:
                stream.extractall(temporary)
        else:
            with tarfile.open(archive, 'r:gz') as stream:
                stream.extractall(temporary, filter='data')
        inside, = Path(temporary).iterdir()
        retain_directory(inside, destination)


def install(root, cancelled=lambda: False, run=subprocess.run):
    """Build this release's copy under `root` and return its folder. Installed copies are not touched."""
    final = root / identity()
    if final.is_dir():
        return final
    pinned = json.loads(RUNTIME.read_text())
    row, original = pinned['targets'][target()], source()

    def step():
        if cancelled():
            raise Cancelled

    with tempfile.TemporaryDirectory(dir=root) as temporary:
        stage, archive = Path(temporary) / 'copy', Path(temporary) / row['archive']
        stage.mkdir()
        _download(pinned['source'] + row['archive'], row['sha256'], archive)
        step()
        _unpack(archive, stage / 'node')
        archive.unlink()
        for name in files(original):
            (stage / 'app' / name).parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / name, stage / 'app' / name)
        step()
        node, npm, _ = programs(stage)
        # The lock file pins every package by hash. No package may run a script while it installs.
        result = run([str(node), str(npm), 'ci', '--omit=dev', '--ignore-scripts',
                      '--no-audit', '--no-fund', '--cache', str(Path(temporary) / 'cache')],
                     cwd=stage / 'app', capture_output=True, text=True, timeout=1800, stdin=subprocess.DEVNULL,
                     env={**os.environ, 'PATH': str(node.parent) + os.pathsep + os.environ.get('PATH', '')},
                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if result.returncode:
            raise ValueError('The Worlds packages could not be installed.')
        # Softcom AI does not run on musl systems, and this unused build of Claude Code is 300 MB.
        for unused in (stage / 'app/node_modules/@anthropic-ai').glob('*-musl'):
            shutil.rmtree(unused)
        step()
        retain_directory(stage, final)
    return final


def prune(root, keep=None):
    """Delete the other copies. Renaming first means that no partly deleted copy looks complete.

    Windows refuses to rename a copy in use, so it stays whole until the next change.
    """
    for path in [path for path in root.iterdir() if path.is_dir() and path != keep]:
        old = path if path.name.startswith('old-') else path.with_name('old-' + path.name)
        try:
            if old != path:
                shutil.rmtree(old, ignore_errors=True)
                path.rename(old)
            shutil.rmtree(old, ignore_errors=True)
        except OSError:
            pass
