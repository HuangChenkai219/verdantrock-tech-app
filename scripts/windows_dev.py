"""Open the persistent, synthetic-only Windows development workspace."""
import argparse
import hashlib
import http.client
import json
import os
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'scripts'))
import d4_workspaces as workspaces
from d22_windows import DesktopWindowError, current_integrity_rid, wait_for_window


EXE = ROOT / 'desktop/src-tauri/target/debug/verdantrock-desktop.exe'
PROFILE = ROOT / 'config/windows_dev.json'
MAIN_WINDOW = '绿磐科技 · D5 隔离开发工作区'
LOCAL_FLAGS = {'crm_writes', 'material_writes', 'review_writes', 'export_writes'}
FOREIGN_MARKERS = {'owner-host.json', 'owner-bound', 'owner-session.dpapi', 'owner-csv'}
LOCAL_MARKER = 'windows-dev-profile.json'


class LaunchError(RuntimeError):
    """A fixed diagnostic safe for console output and the local launch log."""


def check_artifact():
    if os.name != 'nt' or sys.version_info < (3, 12):
        raise LaunchError('windows_python_3_12_required')
    if Path(sys.executable).resolve() != (ROOT / '.venv/Scripts/python.exe').resolve():
        raise LaunchError('project_python_environment_required')
    profile = workspaces.read_json(PROFILE)
    if profile.get('profile') != 'DEV_LOCAL':
        raise LaunchError('invalid_windows_development_profile')
    if not workspaces.safe_path(EXE).is_file():
        raise LaunchError('development_exe_missing')
    with EXE.open('rb') as executable:
        if hashlib.file_digest(executable, 'sha256').hexdigest() != profile.get('desktop_sha256'):
            raise LaunchError('development_exe_digest_mismatch')
    return profile


def validate_local(directory):
    manifest = workspaces.validate_workspace(directory, databases=False)
    config = workspaces.read_json(directory / 'desktop-connection.json')
    marker = workspaces.read_json(directory / LOCAL_MARKER)
    expected = {key: key in LOCAL_FLAGS for key in workspaces.FLAGS}
    if (marker != {'profile': 'DEV_LOCAL', 'workspace_id': directory.name[5:]}
            or any(manifest.get(key) is not enabled or config.get(key, False) is not enabled
            for key, enabled in expected.items())
            or any(key.endswith('_mode') for key in manifest)
            or any((directory / name).exists() for name in FOREIGN_MARKERS)):
        raise LaunchError('workspace_is_not_dev_local')
    return config


def local_workspace():
    pointer = workspaces.base_path() / 'windows-dev-local.json'
    if not pointer.exists():
        from d1_3_desktop import prepare

        directory = prepare(crm_writes=True, material_writes=True,
                            fresh_business=True, fresh_osm=True)
        identity = directory.name.removeprefix('d1_3_')
        state = {'profile': 'DEV_LOCAL', 'workspace_id': identity}
        workspaces.atomic_json(directory / LOCAL_MARKER, state)
        validate_local(directory)
        workspaces.adopt(identity, 'DEV_LOCAL · synthetic only', str(uuid4()))
        workspaces.atomic_json(pointer, state)
        return directory
    state = workspaces.read_json(pointer)
    if state.get('profile') != 'DEV_LOCAL':
        raise LaunchError('invalid_dev_local_workspace_pointer')
    directory = workspaces.workspace_path(state.get('workspace_id'))
    validate_local(directory)
    return directory


def get_local_api(port, path, *, token=None):
    connection = http.client.HTTPConnection('127.0.0.1', port, timeout=5)
    try:
        headers = {'Authorization': 'Bearer ' + token} if token else {}
        connection.request('GET', path, headers=headers)
        response = connection.getresponse()
        payload = response.read(65537)
        if response.status != 200 or len(payload) > 65536:
            raise LaunchError('api_health_or_session_rejected')
        return json.loads(payload)
    finally:
        connection.close()


def verify_api(directory, profile):
    import psutil
    from verdantrock_leads.worker.process_ownership import has_ancestor

    config = validate_local(directory)
    run = workspaces.read_run(directory)
    if not run or run.get('state') != 'running' or not workspaces.process_owned(run, directory):
        raise LaunchError('api_supervisor_not_owned')
    api_pid = run['children']['api']
    if (not has_ancestor(psutil.Process(api_pid), run['pid'], run['create_time'])
            or not workspaces.child_listening(SimpleNamespace(pid=api_pid), config['port'])):
        raise LaunchError('api_listener_not_owned')
    health = get_local_api(config['port'], '/v1/health')
    data = health.get('data', {})
    if (health.get('api_version') != profile['api_version']
            or any(data.get(key) != profile[key] for key in ('api_version', 'lead_contract', 'worker_contract'))
            or data.get('mode') != 'development' or data.get('status') != 'ok'
            or data.get('production_auth_configured') is not False or data.get('real_network_enabled') is not False):
        raise LaunchError('desktop_api_contract_mismatch')
    session = get_local_api(config['port'], '/v1/session', token=config['token'])
    expected = workspaces.read_json(directory / 'd14b-employees.json')['admin']
    if (session.get('api_version') != profile['api_version']
            or session.get('data', {}).get('employee_id') != expected
            or session.get('data', {}).get('role') != 'admin'):
        raise LaunchError('dev_local_session_mismatch')
    return run['run_id']


def show_window(directory):
    import psutil

    config = str(directory / 'desktop-connection.json')
    existing = []
    for process in psutil.process_iter(['exe']):
        try:
            exe = process.info['exe']
            if exe and Path(exe) == EXE and process.environ().get('VERDANTROCK_D13_CONFIG') == config:
                existing.append(process)
        except (psutil.NoSuchProcess, psutil.AccessDenied):
            continue
    if len(existing) > 1:
        raise LaunchError('multiple_dev_local_windows')
    if existing:
        process = existing[0]
        window = SimpleNamespace(pid=process.pid, poll=lambda: None if process.is_running() else 0)
        wait_for_window(window, expected_title=MAIN_WINDOW)
        return process.pid
    environment = dict(os.environ)
    for name in ('VERDANTROCK_DEV_ROOT', 'VERDANTROCK_DEV_ROLE',
                 'WEBVIEW2_ADDITIONAL_BROWSER_ARGUMENTS', 'WEBVIEW2_BROWSER_EXECUTABLE_FOLDER'):
        environment.pop(name, None)
    environment.update(
        VERDANTROCK_D13_CONFIG=config,
        WEBVIEW2_USER_DATA_FOLDER=str(workspaces.safe_path(
            workspaces.base_path() / ('dev-local-webview-' + directory.name[5:]))),
    )
    child = subprocess.Popen([str(EXE)], cwd=ROOT / 'desktop', env=environment,
                             creationflags=subprocess.CREATE_NO_WINDOW)
    wait_for_window(child, expected_title=MAIN_WINDOW)
    return child.pid


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--prepare-only', action='store_true')
    parser.add_argument('--acceptance', choices=('controls', 'evidence', 'inflight'))
    args = parser.parse_args()
    if args.acceptance:
        check_artifact()
        if args.acceptance=='inflight':
            from d2652_acceptance import launch
            launch(show_window,get_local_api)
            return 0
        from d2651_acceptance import launch
        launch(args.acceptance, show_window, get_local_api)
        return 0
    base = workspaces.base_path()
    base.mkdir(parents=True, exist_ok=True)
    log_path = base / 'windows-dev-launch.json'
    with workspaces.file_lock(base / 'windows-dev-launch.lock'):
        result = {'profile': 'DEV_LOCAL', 'started_at': workspaces.now()}
        stage = 'environment'
        try:
            print('DEV_LOCAL | Preparing the offline test workspace...', flush=True)
            profile = check_artifact()
            result['launcher_integrity_rid'] = current_integrity_rid()
            stage = 'workspace'
            directory = local_workspace()
            result['workspace_id'] = directory.name[5:]
            stage = 'synthetic_collection_profile'
            from d24_environment import prepare
            prepare(directory)
            connection = validate_local(directory)
            if connection.get('synthetic_collection_writes') is not True:
                workspaces.atomic_json(directory / 'desktop-connection.json', connection | {'synthetic_collection_writes': True})
            stage = 'api_start_or_reuse'
            workspaces.start(directory.name[5:], 'admin', str(uuid4()))
            stage = 'api_verification'
            result['api_run_id'] = verify_api(directory, profile)
            config = validate_local(directory)
            catalog = get_local_api(config['port'], '/v1/collection-control/catalog', token=config['token'])['data']
            if catalog.get('execution_mode') != 'synthetic_only' or catalog.get('real_network_enabled') is not False:
                raise LaunchError('dev_local_collection_unavailable')
            if not args.prepare_only:
                stage = 'desktop_window'
                print('DEV_LOCAL | API and local session verified. Opening the desktop...', flush=True)
                result['desktop_pid'] = show_window(directory)
                verify_api(directory, profile)
            result['outcome'] = 'ready'
        except Exception as error:
            # Configuration, credentials and raw HTTP responses never enter the launch log.
            known_errors = (LaunchError, workspaces.WorkspaceError, DesktopWindowError)
            detail = str(error) if isinstance(error, known_errors) else type(error).__name__
            result.update(outcome='failed', stage=stage, error=detail)
        workspaces.atomic_json(log_path, result)
        print(json.dumps(result, ensure_ascii=False), flush=True)
    return 0 if result['outcome'] == 'ready' else 2


if __name__ == '__main__':
    try:
        raise SystemExit(main())
    except workspaces.WorkspaceError as error:
        raise SystemExit(str(error)) from None
