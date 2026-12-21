"""One post-install delivery step, including same-version and desktop attaches."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from native_payload import Deferred  # noqa: E402,F401 (install.main converts it to exit code 0)
import loader  # noqa: E402


def _load(name):
    return loader.load(Path(__file__).with_name(name + '.py'))


def _host():
    platforms = loader.load(Path(__file__).parent / 'platforms' / '__init__.py', 'router_platforms')
    return platforms.host(_load('service'))


def run_logged(home, origin, task, launch):
    """Record menu/setup launches without copying command output or exception text."""
    def event(name, status=None, error=None):
        try:
            path = Path(home) / 'logs/update.log'
            path.parent.mkdir(parents=True, exist_ok=True)
            _load('service').rotate_log(path)
            row = dict(at=datetime.now(timezone.utc).isoformat(), origin=origin, task=task, event=name)
            if status is not None:
                row['status'] = status
            if error:
                row['error'] = error
            with path.open('a', encoding='utf-8') as output:
                output.write(json.dumps(row) + '\n')
        except OSError:
            _load('update_reconcile').log(home, 'install', 'evidence_failed', status=1)
    event('started')
    try:
        result = launch()
    except Exception as error:
        event('failed', 1, 'timeout' if isinstance(error, subprocess.TimeoutExpired) else 'launch_failed')
        raise
    if _load('native_payload').succeeded(result):
        event('exited', result.returncode)
    elif result.returncode == 0:
        event('deferred', result.returncode, 'deferred')
    else:
        event('failed', result.returncode, 'target_failed')
    return result


def normalize_pointer(home):
    """Migrate only after the main job has loaded and verified its stable launcher."""
    if (home / 'current').is_symlink():
        service = _load('service')
        active = service.current_release_dir(home)
        if active is None or active.resolve() != (home / 'releases' / active.name).resolve():
            raise ValueError('unsupported legacy release pointer')
        service.swap_current(home, active)


def result(home, delivery, successful, cancelled=False):
    """Clear each warning only after this operation verifies its own component."""
    service, status = _load('service'), _load('update_status')
    state = service._state.read(service._state.path(home))
    if not isinstance(state, dict):
        return
    assistants = assistant_status(home, state, delivery.get('python'))
    current = service.current_version(home)

    def record(state):
        components = status.set_components(state, assistants=assistants)
        if delivery.get('maintenance_done'):
            status.verified(state, delivery['latest'], delivery['feed'], status.channel(home), None)
        repaired = successful and assistants == status.READY and status.FAILED not in components.values()
        status.record(state, error=None if cancelled else '' if successful else 'installer_failed',
                      applied=current if successful else None, repaired=repaired)
    service._state.update(home, record, service._atomic_write)


def assistant_status(home, state, python=None):
    status = _load('update_status')
    report = _load('service').load('router_delivery_classification',
        Path(__file__).resolve().parents[1] / 'tools/classify_attachments.py').classify(home, python=python)
    entries = report.get('clients', {})
    if report.get('receipt') == 'readable' and entries:
        owned = all(row.get('classification') == 'owned' for row in entries.values())
        return status.READY if owned else status.FAILED
    elif report.get('receipt') == 'missing' and _load('client_choice').saved_clients(
            home, state, _load('codex_config')) == 'none':
        return status.READY  # Nothing is attached and none is wanted: nothing to verify.
    return status.FAILED if report.get('receipt') == 'conflict' else status.UNKNOWN


def close_assistants(home):
    """Repair asks to close assistants only when an attachment needs rewriting."""
    try:
        owned = assistant_status(home, {}) == _load('update_status').READY
    except (OSError, ValueError):
        owned = False  # An unknown classification keeps the close question.
    return _load('repair_ui').close_assistants(home, owned=owned)


def clients(home, state):
    try:
        attached = _load('codex_config').read_receipt(home).get('clients', {})
    except FileNotFoundError:
        return _load('agent_skills').attached_clients(state)
    if not isinstance(attached, dict):
        raise ValueError('client receipts are unreadable')
    names = [name for name in ('codex', 'claude') if name in attached]
    if 'claude-desktop' in attached and 'claude' not in names:
        names.append('claude')
    return names


def _management(source, skills, state, attached, run):
    if not (source / '.codex-plugin/plugin.json').is_file():
        return
    with tempfile.TemporaryDirectory() as temporary:
        plugin = Path(temporary) / 'scg-openrouter'
        plugin.mkdir()
        for name in ('.codex-plugin', '.claude-plugin', 'skills'):
            shutil.copytree(source / name, plugin / name)
        # The router management plugin intentionally has its own marketplace.
        # It must not join or rename the existing SCG plugins marketplace.
        summary = skills.sync(state, plugin.parent, base=skills.shared_base() / 'router-management',
                              clients=attached, run=run, marketplace='scg-router-management')
        print('router management: ' + summary)


def maintain(home, source, state, python=None, backend=None):
    """Maintenance does not read or change any assistant attachment."""
    if not (source / 'packaging/native_controller.py').is_file():
        return None  # Older bundles and the small installer fixtures have no controller.
    service, status, results = _load('service'), _load('update_status'), {}
    step = 'controller'
    selected = None
    try:
        selected = _load('native_controller').install(home, source).parent.parent
        results[step] = status.READY
        step = 'updater_launcher'
        service.install_launcher(home, selected)
        if (selected / 'packaging/task_launch.py').is_file():
            service.install_task_launcher(home, selected)
        results[step] = status.READY
        step = 'controls_launchers'
        copied = 0
        for name in ('native_launch.py', 'desktop_launch.py'):
            if (selected / 'packaging' / name).is_file():
                service._install_home_file(home, selected, name)
                copied += 1
        results[step] = status.READY if copied == 2 else status.UNKNOWN
        repair = getattr(backend, 'repair_updates', None)
        if repair is not None and (home / 'current').exists():
            step = 'scheduler'
            repair(python, home)
            results[step] = status.READY
    except (OSError, ValueError, KeyError, TypeError, SystemExit, subprocess.SubprocessError):
        results[step] = status.FAILED
        print('Automatic updates need repair; run the current public setup again.')
    status.set_components(state, **results)  # The caller's copy stays current for its later writes.
    try:
        service._state.update(home, lambda saved: status.set_components(saved, **results), service._atomic_write)
    except OSError:
        print('The maintenance result could not be saved; run setup again.')
    return selected


def prepare(home, tarball, latest, manifest, state, python, backend, delivery=None):
    """Verify maintenance before client discovery; a backend may stage it for later activation."""
    if 'packaging/native_controller.py' not in manifest.get('files', {}):
        return None
    with tempfile.TemporaryDirectory(prefix='scg-maintenance-') as temporary:
        source = Path(temporary)
        _load('service').safe_extract(tarball, source)
        _load('bundle').check_identity(latest['version'], manifest, source)
        if delivery is not None:
            staged = backend.prepare_maintenance(home, source, latest, delivery)
            if staged is not None:
                return staged
        return maintain(home, source, state, python, backend)


def activate(home, delivery, python):
    if delivery and delivery.get('cohort'):
        python = _load('windows_installation').activate(home, delivery['cohort'], delivery['backend'])
        delivery.update(maintenance_done=True, python=python)
    return python


def recover(home, delivery):
    """Caller holds install.lock; an earlier automatic child cannot undo removal."""
    if delivery.get('automatic') and (Path(home) / '.router-removed').exists():
        print('deferred: Softcom Router was removed; open setup to install it again')
        raise SystemExit(0)
    backend = delivery.get('backend')
    if backend and not delivery.get('dry_run') and backend.recover_interrupted(home) == _load('update_status').FAILED:
        raise SystemExit('Installation recovery needs repair. Open Softcom Router to retry.')


def recover_current(home, delivery, python, version):
    """Retain the pending-task protocol for legacy runtime-only installations."""
    if (delivery and not delivery.get('dry_run')
            and not delivery['latest'].get('native_resources') and not os.environ.get('SCG_NATIVE_RESOURCES')
            and not any((Path(home) / name).exists() for name in ('setup-current', 'control-version'))):
        delivery['backend'].recover_pending(python, home,
            _load('service').current_release_dir(home), version)


def refuse_failed_cohort(delivery):
    if delivery and delivery.get('cohort', {}).get('started'):
        raise SystemExit(1)  # The shared finalizer restores every required component.


def _finalize(home, delivery):
    prepared = delivery.get('cohort', {})
    if not prepared.get('started'):
        return
    owner = _load('windows_installation')
    if delivery.get('installed_version') == prepared['version']:
        try:
            owner.complete(home, prepared, delivery['backend'])
            return
        except (Exception, SystemExit):
            pass
    delivery.pop('installed_version', None)
    delivery['maintenance_done'] = False
    restored = owner.restore(home, delivery['backend']) == _load('update_status').RESTORED
    if restored and _load('service').current_version(home) != '0.0.0':
        owner.defer(home, prepared['version'])
    raise SystemExit('Installation did not finish. Updates will retry. Open Softcom Router for repair.')


def finish(home, run=subprocess.run, native=None, fetch=None, *,
           maintenance_done=False, controller_source=None, python=None, backend=None):
    """Delivery failures stay separate from router health and are retryable."""
    home = Path(home)
    finished = (backend or _host()).finish_maintenance(home, native, fetch)
    if finished is False:
        return False
    if finished:
        maintenance_done, native = True, None
    try:
        version = (home / 'current').read_text().strip()
        if Path(version).name != version:
            raise ValueError('invalid release pointer')
        source = home / 'releases' / version
        state_mod = _load('service')._state
        state = state_mod.read_strict(state_mod.path(home))
        if not maintenance_done:
            controller_source = maintain(home, source, state, python, backend)
        source = controller_source or source
        attached = clients(home, state)
        skills = _load('agent_skills')
        run = _load('plugin_refresh').bounded(run)
        print('agent skills: ' + skills.sync(state, source / 'plugins', clients=attached, run=run,
                                             router_home=home, python=python))
        _management(source, skills, state, attached, run)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError):
        print('SCG setup tools need repair; open Softcom Router to retry.')
    if native:
        delivered = _load('native_resources').deliver(home, native['latest'], native['feed'], fetch)
        # Local packages already run from retained resources and have no download map.
        return delivered or not native['latest'].get('native_resources')


def run_install(args, install, *, run, fetch):
    """A refused attachment cannot suppress independent maintenance delivery.

    `delivery` is the one record shared by this run's steps. Created here:
    `fetch`, `dry_run`, `automatic`. The installer adds `python`, `backend`,
    `latest`, `feed`, `repair_version`, `controller_source`, `maintenance_done`
    and, once health is verified, `installed_version`. A backend that stages
    maintenance adds `cohort`; `_finalize` completes or restores it.
    """
    automatic = os.environ.pop('ROUTER_AUTOMATIC_UPDATE', None) == '1'
    delivery, rc = dict(fetch=fetch, dry_run=args.dry_run, automatic=automatic), None
    try:
        rc = install(delivery)
        return rc
    finally:
        if not args.dry_run:
            _finalize(Path(args.home).expanduser(), delivery)
            _record_install(Path(args.home).expanduser(), delivery, rc)
        if not args.dry_run and (rc == 0 or delivery.get('maintenance_done')):
            try:
                home = Path(args.home).expanduser()
                finished = finish(home, run=run, native=None if delivery.get('cohort') else delivery or None,
                    fetch=fetch, maintenance_done=delivery.get('maintenance_done', False),
                    controller_source=delivery.get('controller_source'),
                    python=delivery.get('python'), backend=delivery.get('backend'))
                if rc == 0 and delivery.get('installed_version'):
                    previous = delivery.get('cohort', {}).get('previous') or delivery.get('previous')
                    pins = delivery['backend'].pinned_release(home)
                    _load('bundle').prune_releases(home, delivery['installed_version'], previous, pins,
                        native=finished is not False, python=delivery.get('python'))
            except (Exception, SystemExit):
                print('SCG setup tools need repair; open Softcom Router to retry.')
            if delivery.get('maintenance_done'):
                try:
                    result(Path(args.home).expanduser(), delivery, rc == 0,
                           getattr(args, 'repair_cancelled', False))
                except (Exception, SystemExit):
                    print('The repair result could not be verified; run setup again.')


def _record_install(home, delivery, rc):
    """Only the health-verified core completion may claim installation success."""
    version = _load('update_status').version(delivery.get('installed_version'))
    if not version or _load('service').current_version(home) != version:
        return
    print('installed %s; health verified' % version)
    evidence = _load('update_reconcile')
    try:
        (home / 'logs').mkdir(exist_ok=True)
        with (home / 'logs/update.log').open('a', encoding='utf-8') as stream:
            stream.write('installed %s; health verified\n' % version)
        evidence.log(home, 'install', 'completed', version=version, status=0)
        if rc != 0:
            evidence.log(home, 'install', 'attachment_failed', status=rc if type(rc) is int else 1)
    except OSError:
        evidence.log(home, 'install', 'evidence_failed', status=1)
