"""Assess the registered DEV_LOCAL host or recover its existing Owner session."""
import argparse
import json
import os
from pathlib import Path
import re
import sqlite3
from tempfile import NamedTemporaryFile

import d4_workspaces as workspaces
from dev_acra_c_pilot import _authority
from dev_local_owner import DevLocalOwner
from windows_dev import (ROOT, LaunchError, artifact_path, check_artifact,
                         existing_dev_window, local_workspace, validate_local)


def _publish_session(path, config):
    # A crash before this replace leaves the previous launch config intact. The
    # appended session token has not been published and cannot authenticate it.
    path = workspaces.safe_path(path)
    with NamedTemporaryFile(mode='w', encoding='utf-8', dir=path.parent,
                            prefix='.owner-recovery-', delete=False) as stream:
        temporary = Path(stream.name)
        try:
            json.dump(config, stream, ensure_ascii=False, indent=2)
            stream.flush()
            os.fsync(stream.fileno())
        except BaseException:
            stream.close()
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def recover_owner_session():
    """Run before SAFE_START, without launching an API, Worker or Scheduler."""
    with workspaces.file_lock(workspaces.base_path() / 'windows-dev-launch.lock'):
        executable = artifact_path(check_artifact())
        directory = local_workspace(create=False)
        with (workspaces.file_lock(directory / 'd4-start.lock'),
              workspaces.file_lock(directory / 'd4-run.lock')):
            run = workspaces.read_run(directory)
            if ((run and workspaces.process_owned(run, directory)) or workspaces.foreign_running(directory)
                    or existing_dev_window(directory, executable)):
                raise workspaces.WorkspaceError('safe_start_backend_already_running')
            config = validate_local(directory)
            expected = workspaces.read_json(directory / 'd14b-employees.json')['admin']
            owner = DevLocalOwner(directory)
            authority, _, _ = _authority(owner, None)
            workspaces.canonical_uuid(authority)
            updated = owner.recover_existing_session(config, expected_owner=expected)
            if updated is not None:
                _publish_session(directory / 'desktop-connection.json', config | updated)
            connection = validate_local(directory)
            with_owner = DevLocalOwner(directory, read_only=True).require_existing(connection)
            if with_owner['id'] != expected:
                raise workspaces.WorkspaceError('dev_local_owner_workspace_mismatch')
            return {'status': 'RECOVERED' if updated is not None else 'REUSED', 'owner_id': expected,
                    'expires_at': connection['expires_at'], 'worker_authority': authority,
                    'workspace_id': directory.name[5:], 'startup_profile': 'SAFE_START',
                    'worker_state': 'WORKER_DISABLED', 'worker_started': False,
                    'scheduler_enabled': False, 'execution_authorization_issued': False}


SYNC_ENVIRONMENT = ('OneDrive', 'OneDriveConsumer', 'OneDriveCommercial', 'iCloudDrive', 'Dropbox')
SYNC_PROCESSES = {'onedrive.exe': 'OneDrive', 'iclouddrive.exe': 'iCloud Drive',
                  'icloudservices.exe': 'iCloud', 'dropbox.exe': 'Dropbox',
                  'googledrivefs.exe': 'Google Drive', 'nextcloud.exe': 'Nextcloud'}
SUPPORT_PROCESSES = {'anydesk.exe': 'AnyDesk', 'teamviewer.exe': 'TeamViewer',
                     'rustdesk.exe': 'RustDesk', 'quickassist.exe': 'Quick Assist'}


def overlapping_roots(areas, roots):
    homes = [Path(p).resolve() for p in areas]
    matched = set()
    for provider, value in roots:
        candidate = Path(value)
        if candidate.is_absolute():
            root = candidate.resolve()
            if any(path.is_relative_to(root) or root.is_relative_to(path) for path in homes):
                matched.add(provider)
    return sorted(matched)


def _paths_from_registry():
    """Read registered user sync locations without emitting paths or account keys."""
    import winreg

    def children(path):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as branch:
                return [winreg.EnumKey(branch, index) for index in range(winreg.QueryInfoKey(branch)[0])]
        except FileNotFoundError:
            return []

    def string_values(path):
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, path) as branch:
                for index in range(winreg.QueryInfoKey(branch)[1]):
                    name, value, _ = winreg.EnumValue(branch, index)
                    if isinstance(value, str):
                        yield name, os.path.expandvars(value)
        except FileNotFoundError:
            return

    roots = []
    accounts = r'Software\Microsoft\OneDrive\Accounts'
    for key in children(accounts):
        roots.extend(('OneDrive', value) for name, value in string_values(accounts + '\\' + key)
                     if name.casefold() == 'userfolder')
    manager = r'Software\Microsoft\Windows\CurrentVersion\Explorer\SyncRootManager'
    for key in children(manager):
        roots.extend(('Windows Cloud Files', value)
                     for _, value in string_values(manager + '\\' + key + r'\UserSyncRoots'))
    return roots


def _configured_key(directory):
    from verdantrock_leads.b2b_sources.acra.config import load_acra

    variable = load_acra(ROOT / 'config').credential_env
    stanza = re.compile(r'^\s*(?:export\s+)?' + re.escape(variable) + r'\s*=\s*(.*)$')

    def dotenv_present(path):
        try:
            with path.open(encoding='utf-8-sig') as stream:
                for line in stream:
                    item = stanza.match(line)
                    if item:
                        value = item[1].split(' #', 1)[0].strip()
                        if value and not value.startswith('#') and value not in ('""', "''"):
                            return True
        except FileNotFoundError:
            return False
        return False

    def registry_present(hive, key):
        import winreg
        try:
            with winreg.OpenKey(hive, key) as branch:
                return bool(str(winreg.QueryValueEx(branch, variable)[0]).strip())
        except FileNotFoundError:
            return False

    import winreg
    presence = {'process': bool(os.environ.get(variable, '').strip()),
                'project_dotenv': dotenv_present(ROOT / '.env'),
                'workspace_dotenv': dotenv_present(directory / '.env'),
                'user_environment': registry_present(winreg.HKEY_CURRENT_USER, 'Environment'),
                'machine_environment': registry_present(winreg.HKEY_LOCAL_MACHINE,
                    r'SYSTEM\CurrentControlSet\Control\Session Manager\Environment')}
    return {'variable': variable, 'presence': presence,
            'apparent_mode': 'KEY_PRESENT_UNVERIFIED' if any(presence.values()) else 'NO_KEY_OBSERVED',
            'account_tier': 'UNKNOWN', 'credential_values_recorded': False}


def assess_region():
    """Positive local indicators do not prove geography or absence of backups."""
    from ctypes import windll
    import psutil

    check_artifact()
    directory = local_workspace(create=False)
    validate_local(directory)
    areas = [workspaces.safe_path(directory / 'acra-c-review-v1')]
    seen = {str(p.info.get('name') or '').lower() for p in psutil.process_iter(['name'])}
    roots = [(k, os.environ[k]) for k in SYNC_ENVIRONMENT if os.environ.get(k)]
    roots.extend(_paths_from_registry())
    homes = Path.home()
    roots.extend((k, homes / k) for k in ('Dropbox', 'iCloudDrive', 'Google Drive') if (homes / k).is_dir())
    overlaps = overlapping_roots(areas, roots)
    drive_types = {2: 'removable', 3: 'fixed', 4: 'mapped_remote', 5: 'optical', 6: 'ramdisk'}
    drive_type = drive_types.get(windll.kernel32.GetDriveTypeW(directory.anchor), 'unknown')
    local_backup = areas[0] / 'backup'
    return {'workspace_id': directory.name[5:], 'assessed_storage_paths': [str(p) for p in areas],
            'drive_type': drive_type, 'sync_root_overlaps': overlaps,
            'running_known_sync_clients': sorted(SYNC_PROCESSES[n] for n in seen & SYNC_PROCESSES.keys()),
            'running_known_remote_support_tools': sorted(SUPPORT_PROCESSES[n] for n in seen & SUPPORT_PROCESSES.keys()),
            'automatic_remote_backup': 'UNKNOWN', 'external_processing_or_support': 'UNKNOWN',
            'physical_processing_region': 'OWNER_ATTESTATION_REQUIRED',
            'physical_storage_and_backup_region': 'OWNER_ATTESTATION_REQUIRED',
            'local_review_backup_present': local_backup.is_dir(),
            'production_region': 'OUT_OF_SCOPE', 'internet_or_ip_geolocation_used': False,
            'locale_or_timezone_used': False, 'api_key': _configured_key(directory)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    options = parser.add_mutually_exclusive_group(required=True)
    options.add_argument('--recover-owner-session', action='store_true')
    options.add_argument('--assess-region', action='store_true')
    args = parser.parse_args()
    try:
        result = recover_owner_session() if args.recover_owner_session else assess_region()
    except (LaunchError, workspaces.WorkspaceError) as exc:
        parser.exit(2, f'DEV_LOCAL environment gate: {exc}\n')
    except (OSError, sqlite3.Error, ValueError, KeyError):
        parser.exit(2, 'DEV_LOCAL environment unavailable; inspect launcher and database bindings.\n')
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
