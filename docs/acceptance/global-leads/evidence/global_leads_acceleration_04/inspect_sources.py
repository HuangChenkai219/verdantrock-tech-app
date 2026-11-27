"""Inspect present website admission and the registered DEV_LOCAL Owner without sending requests."""

from contextlib import closing
from datetime import datetime
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from urllib.parse import urlsplit


ROOT = Path(__file__).resolve().parents[5]
sys.path.insert(0, str(ROOT / 'scripts'))

from d4_workspaces import base_path, read_json, workspace_path
from dev_local_owner import DevLocalOwner


def database(path):
    path = path.resolve(strict=True)
    if any(path.with_name(path.name + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise ValueError('read_only_snapshot_has_sidecars')
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True))


def website_permissions(path, scope):
    with database(path) as connection:
        table = connection.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='website_permissions'").fetchone()
        if table is None:
            return {'scope': scope, 'table_present': False, 'candidates': []}
        rows = connection.execute('''SELECT website_url, terms_url, access_status, storage_status, identity_status,
            discovery_provider, rights_basis FROM website_permissions ORDER BY id''')
        candidates = [{'host': urlsplit(url).hostname, 'terms_host': urlsplit(terms or '').hostname,
                       'access_status': access, 'storage_status': storage, 'identity_status': identity,
                       'discovery_provider': provider, 'local_rights_basis_present': bool(basis),
                       'local_rights_basis_sha256': sha256(basis.encode()).hexdigest() if basis else None}
                      for url, terms, access, storage, identity, provider, basis in rows]
    return {'scope': scope, 'table_present': True, 'candidates': candidates}


def main(output):
    pointer = read_json(base_path() / 'windows-dev-local.json')
    directory = workspace_path(pointer['workspace_id'])
    owner = DevLocalOwner(directory)
    with database(directory / 'management.sqlite3') as connection:
        kinds = ('owner_identity', 'owner_policy', 'owner_decision', 'standing_grant',
                 'standing_rights', 'standing_worker_budget_authority')
        counts = dict.fromkeys(kinds, 0)
        present = connection.execute('SELECT kind,count(*) FROM objects WHERE kind IN (?,?,?,?,?,?) GROUP BY kind', kinds)
        counts.update(present)
    with database(directory / 'worker.sqlite3') as connection:
        worker = {
            'mode': connection.execute("SELECT value FROM worker_meta WHERE key='mode'").fetchone()[0],
            'website_sources': connection.execute(
                "SELECT count(*) FROM worker_sources WHERE provider LIKE 'website%' OR provider='official_website'").fetchone()[0],
            'd26_authority_bound': bool(connection.execute(
                "SELECT 1 FROM worker_meta WHERE key='standing_management_v1'").fetchone()),
        }
    dev = website_permissions(directory / 'leads.sqlite3', 'DEV_LOCAL')
    formal = website_permissions(ROOT / 'data/leads.sqlite3', 'formal_reference_read_only')
    authorization_files = sorted((ROOT / 'data/authorizations').glob('*.json'))
    result = {'inspected_at': datetime.now().astimezone().isoformat(), 'workspace_profile': pointer['profile'],
              'owner_current_windows_account_matches': owner.enrolled(), 'owner_management_object_counts': counts,
              'worker': worker, 'website_permissions': [dev, formal],
              'legacy_authorization_json_files': len(authorization_files), 'network_requests': 0}
    Path(output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='')


if __name__ == '__main__':
    main(sys.argv[1])
