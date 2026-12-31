"""Run Windows core and native contracts under the disposable CI account."""
import argparse
import ctypes as C
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.ci_unittest import Program

NATIVE_MODULES = (
    'tests.test_windows_native_lifecycle', 'tests.test_windows_acl_native',
    'tests.test_windows_task_cohort', 'tests.test_windows_shortcut_recovery',
)


def run_suites(selection='all'):
    commands = {
        'core': ['discover', '--durations', '0', '-s', 'tests', '-t', '.'],
        'native': ['--durations', '15', *NATIVE_MODULES],
        'native-runtime': ['--durations', '15', *NATIVE_MODULES[:-1]],
        'native-shortcuts': ['--durations', '15', *NATIVE_MODULES[-1:]],
    }
    names = ('core', 'native') if selection == 'all' else (selection,)
    outcomes = []
    for name in names:
        started = time.monotonic()
        worker = {'core-first': 0, 'core-second': 1}.get(name)
        program = Program([*commands['core' if worker is not None else name], '-v'], worker)
        recorded = program.report()
        durations = []
        if name.startswith('native'):
            measured = program.result.collectedDurations
            if len(measured) != len(program.selected_cases):
                raise ValueError('Native case timing evidence is incomplete')
            for case, (label, elapsed) in zip(program.selected_cases, measured):
                if str(case) != label or elapsed < 0:
                    raise ValueError('Native case timing identity is invalid')
                durations.append(dict(id=case.id(), elapsed_s=elapsed))
        for row in recorded['cases'] + recorded['events']:
            if row.get('kind') == 'subtest':
                # Parameter displays can contain temporary paths; retain parent and callback outcome.
                row['id'] = row['id'].split(' (', 1)[0]
            if 'reason' in row:
                row['reason_sha256'] = hashlib.sha256(row.pop('reason').encode()).hexdigest()
        outcomes.append(dict(suite=name, tests=recorded['summary']['testsRun'],
                             skipped=recorded['summary']['skipped'], success=recorded['complete'],
                             elapsed_s=time.monotonic() - started,
                             case_durations=durations,
                             inventory=recorded['inventory'], selected=recorded['selected'],
                             cases=recorded['cases'],
                             events=recorded['events'], fixture_skipped=recorded['fixture_skipped']))
    return outcomes


def measure_shell():
    """Temporary branch-only timing after the native tests, inside the standard account."""
    system = Path(os.environ['SystemRoot']) / 'System32/WindowsPowerShell/v1.0'
    modules = str(system / 'Modules')
    script = r'''
$ErrorActionPreference = 'Stop'
$watch = [Diagnostics.Stopwatch]::StartNew()
$command = Get-Command ConvertTo-Json
$lookup = $watch.ElapsedMilliseconds
$null = @{answer=42} | ConvertTo-Json -Compress
$encode = $watch.ElapsedMilliseconds - $lookup
$scheduler = New-Object -ComObject Schedule.Service
$scheduler.Connect()
$null = $scheduler.GetFolder('\')
$connect = $watch.ElapsedMilliseconds - $lookup - $encode
[Console]::WriteLine("$lookup $encode $connect")
[Console]::WriteLine($command.ImplementingType.Assembly.FullName)
[Console]::WriteLine($command.ImplementingType.Assembly.Location)
[Console]::WriteLine($env:PSModulePath)
'''
    def measure(label, path=None):
        env = os.environ.copy()
        if path is not None:
            env['PSMODULEPATH'] = path
        start = time.monotonic()
        completed = subprocess.run([str(system / 'powershell.exe'), '-NoLogo', '-NoProfile',
                                    '-NonInteractive', '-Command', script], env=env, text=True,
                                   capture_output=True, timeout=90, check=True)
        elapsed = round(1000 * (time.monotonic() - start))
        times, assembly, location, effective = completed.stdout.splitlines()
        lookup, encode, connect = map(int, times.split())
        print('Shell timing', label, elapsed, lookup, encode, connect, 'ms',
              'system_first', effective.split(';')[0].casefold() == modules.casefold(), flush=True)
        return (assembly, location), effective

    reference, original = measure('default')
    shared = C.create_unicode_buffer(32768)
    if C.WinDLL('shell32').SHGetFolderPathW(None, 0x26, None, 0, shared) != 0:
        raise OSError('Program Files folder unavailable')
    common = str(Path(shared.value) / 'WindowsPowerShell/Modules')
    for label, path in [('prefix', modules + ';' + original), ('system', modules),
                        ('system-common', modules + ';' + common), ('default-again', None),
                        ('prefix-again', modules + ';' + original)]:
        identity, _ = measure(label, path)
        print('Same PowerShell assembly', label, identity == reference, flush=True)


def measure_imports():
    """Compare repeated fresh module loads in isolated interpreters."""
    script = '''
import sys, time, os
sys.path.insert(0, os.getcwd())
from tests.loading import load
counts = [0]
def observe(event, args):
    if event == 'compile':
        counts[0] += 1
sys.addaudithook(observe)
started = time.monotonic()
for _ in range(20):
    load('packaging/platforms/windows.py')
print(counts[0], round(1000 * (time.monotonic() - started)))
'''
    cache = Path(os.environ['TEMP']) / 'import-probe'
    for label, args in [('default', []), ('no-write', ['-B']),
                        ('private', ['-X', 'pycache_prefix=' + str(cache)]), ('default-again', [])]:
        start = time.monotonic()
        output = subprocess.check_output([sys.executable, '-I', *args, '-c', script], timeout=90)
        count, elapsed = map(int, output.split())
        print('Import timing', label, count, elapsed, round(1000 * (time.monotonic() - start)), flush=True)


def profile():
    # ProcessStartInfo's explicit environment must not inherit the runner's profile.
    shell = C.WinDLL('shell32', use_last_error=True)
    shell.SHGetFolderPathW.argtypes = (C.c_void_p, C.c_int, C.c_void_p, C.c_uint32, C.c_wchar_p)
    for name, kind in (('USERPROFILE', 0x28), ('APPDATA', 0x1A), ('LOCALAPPDATA', 0x1C)):
        value = C.create_unicode_buffer(32768)
        if shell.SHGetFolderPathW(None, kind, None, 0, value) != 0:
            raise OSError('CI user profile unavailable')
        os.environ[name] = value.value
    os.environ['HOME'] = os.environ['USERPROFILE']


def cleanup(expected_sid):
    if os.name != 'nt' or os.environ.get('GITHUB_ACTIONS') != 'true':
        raise RuntimeError('Cleanup requires the disposable Windows GitHub runner')
    from tests.test_native_setup import module
    api = module('windows_native').Native()
    ended = 0
    if expected_sid == api.user():
        raise RuntimeError('Refusing to clean up the invoking account')
    for row in api.entries():
        try:
            with api.opened(row['pid'], terminate=True) as handle:
                if api.user(handle) == expected_sid:
                    api.end(handle)  # Owner check and termination use the same retained handle.
                    ended += 1
        except OSError:
            pass  # Protected unrelated processes and processes already leaving.
    print('windows_standard_cleanup ended=%d' % ended, flush=True)


def run(expected_sid, report, selection='all'):
    os.chdir(ROOT)
    profile()
    from tests.test_native_setup import module
    api = module('windows_native').Native()
    sid = api.user()
    token, size, elevated = C.c_void_p(), C.c_uint32(), C.c_uint32()
    api.check(api.OpenProcessToken(api.GetCurrentProcess(), 8, C.byref(token)), 'ci_token')
    try:
        api.check(api.GetTokenInformation(token, 20, C.byref(elevated), C.sizeof(elevated),
                                         C.byref(size)), 'ci_elevation')
    finally:
        api.CloseHandle(token)
    if sid != expected_sid or elevated.value or C.windll.shell32.IsUserAnAdmin():
        raise RuntimeError('CI child must use the expected standard account')
    subprocess.run(['git', '--version'], check=True, timeout=10)
    os.environ['SCG_REQUIRE_STANDARD_USER'] = '1'
    os.environ.pop('SCG_RUN_INSTALLER_TESTS', None)
    print('windows_standard sid=%s elevated=false profile_loaded=true' % sid, flush=True)
    outcomes = run_suites(selection)
    for row in outcomes:
        print('Suite elapsed', row['suite'], round(row['elapsed_s'], 3), flush=True)
    if selection == 'native-runtime' and outcomes[0]['success']:
        measure_shell()
    if selection == 'native-shortcuts' and outcomes[0]['success']:
        measure_imports()
    status = 0 if all(row['success'] for row in outcomes) else 1
    Path(report).write_text(json.dumps(dict(sid=sid, elevated=False, status=status,
                                           suites=outcomes)), encoding='utf-8')
    return status


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--sid', required=True)
    parser.add_argument('--report')
    parser.add_argument('--suite', choices=('all', 'core', 'core-first', 'core-second',
                                           'native', 'native-runtime', 'native-shortcuts'), default='all')
    parser.add_argument('--cleanup', action='store_true')
    args = parser.parse_args()
    if args.cleanup:
        cleanup(args.sid)
    else:
        if not args.report:
            parser.error('--report is required for the standard-user suite')
        sys.exit(run(args.sid, args.report, args.suite))
