"""Rebuild the pinned Linux Tk with scalable Xft fonts in the staged runtime."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import tarfile
import tempfile
import urllib.request


def source(folder, name, spec):
    archive = folder / (name + '.tar.gz')
    with urllib.request.urlopen(spec['url'], timeout=90) as response:
        data = response.read(32 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != spec['sha256']:
        raise ValueError('Unexpected GUI toolkit source')
    archive.write_bytes(data)
    with tarfile.open(archive) as tar:
        tar.extractall(folder, filter='data')
    return folder / (name + spec['version']) / 'unix'


def build(runtime):
    pins = Path(__file__).resolve().parents[1] / 'runtime-components.json'
    specs = json.loads(pins.read_text(encoding='utf-8'))['sources']
    library = 'libtcl9tk9.0.so'
    dest = runtime / 'lib' / library
    if not dest.is_file() or dest.is_symlink():
        raise ValueError('Missing expected staged Tk library')
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        tcl = source(folder, 'tcl', specs['tcl'])
        tk = source(folder, 'tk', specs['tk'])
        env = dict(os.environ, LD_LIBRARY_PATH=str(tcl))
        for cwd, args in [(tcl, ['./configure']), (tcl, ['make', '-j4', 'tclsh']),
                          (tk, ['./configure', '--enable-xft', '--with-tcl=' + str(tcl)]),
                          (tk, ['make', '-j4', library])]:
            subprocess.run(args, cwd=cwd, env=env, check=True)
        links = subprocess.check_output(['ldd', str(tk / library)])
        if b'libXft' not in links or b'not found' in links:
            raise ValueError('Incomplete Tk font dependencies')
        shutil.copyfile(tk / library, dest)
