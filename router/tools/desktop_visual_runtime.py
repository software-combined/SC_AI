"""Run native visual checks with the same pinned Python and Tk as installers."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile

from build_release_installer import ROOT, download
sys.path.insert(0, str(ROOT / 'packaging/native'))
import native_linux_tk  # noqa: E402
import native_menu_build  # noqa: E402
import native_stage  # noqa: E402


def main(target, output, *options):
    spec = native_stage._lock_entry(target, native_stage.LOCK_PATH)
    with tempfile.TemporaryDirectory() as tmp:
        folder = Path(tmp)
        archive = download(spec, folder / 'runtime.tar.gz')
        with tarfile.open(archive, 'r:gz') as tar:
            native_stage._member_names(tar, links=True)
            tar.extractall(folder, filter='data')
        if target.startswith('linux/'):
            native_linux_tk.build(folder / 'python')
        if '--dialogs' in options:
            (folder / 'installer.json').write_text(json.dumps(dict(target=target)))
            options = (*options, '--helper', native_menu_build.build(folder, target))
        # Pillow is only for screenshots. It is never included in the product.
        env = dict(os.environ, PYTHONNOUSERSITE='1')
        python = folder / spec['exec']
        subprocess.run([python, '-m', 'pip', 'install', '--only-binary=:all:', '--no-deps',
                        'Pillow==12.3.0'], env=env, check=True)
        subprocess.run([python, ROOT / 'tools/desktop_visual.py', '--out', output, *options], env=env, check=True)


if __name__ == '__main__':
    main(*sys.argv[1:])
