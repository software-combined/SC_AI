"""Add the optional provider through the installed masked key dialog."""
from http.client import HTTPException
import subprocess

from . import key_dialog, key_store, provider_defs, registry, setup, state


def main(provider_id=provider_defs.REFUSELESS.id):
    provider = provider_defs.get(provider_id)
    if provider not in provider_defs.external_defs() or provider.required:
        return 1
    home = state.default_home()
    tool = key_dialog.tool()
    if tool is None:
        return 1
    path = home / provider.key.file
    if path.exists() or path.is_symlink():
        key_dialog.message(tool, f'A {provider.label} key is already saved. It was left unchanged.')
        return 2
    try:
        answer = key_dialog.collect(tool, provider_id=provider.id)
        if answer is None:
            return 2
        key = answer['key'].strip()
        if not key or not key.isascii() or not key.isprintable() or ' ' in key:
            raise ValueError
        key_store.check_key(provider.id, key)
    except (OSError, ValueError, HTTPException, subprocess.SubprocessError):
        key_dialog.message(tool, f'Could not verify the {provider.label} key. Check the key and connection.')
        return 2
    if setup.save_checked_key(home, provider.id, key):
        key_dialog.message(tool, f'Could not save the {provider.label} key. Check setup before trying again.')
        return 2
    ready = any(m.provider == provider.id and m.listed for m in registry.MODELS)
    message = ('Reopen your assistant after the model list refreshes to see approved models.'
               if ready else f'There are no approved {provider.label} models in this version yet.')
    key_dialog.message(tool, f'{provider.label} key saved on this computer. ' + message)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
