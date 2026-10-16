"""Read-only history audit for Task5.2.1. No business API calls or authorization."""
from datetime import datetime, timezone
import argparse
import json
from pathlib import Path
import sqlite3
from uuid import uuid4

from task5_acceptance import digest, table_hashes
from task5_2_live_acceptance import context, integrity, save_new

BASE = Path('data/diagnostics/task5_2_1_offline_baseline.json')
FINAL = Path('data/diagnostics/task5_2_1_offline_integrity.json')


def protected_files() -> dict:
    paths = [*Path('config').glob('*.yaml'), *Path('data/authorizations').rglob('*.json'),
             *Path('data/diagnostics').glob('*.json'),
             *Path('.').glob('TASK*_REPORT.md')]
    return {str(p): digest(p) for p in paths if not p.name.startswith('task5_2_1_')
            and not p.name.startswith('TASK5_2_1_')}


def readonly_backup(path: Path, identity: str) -> str:
    dest = path.parent / 'backups' / f'task5_2_1_before_{identity}_{path.name}'
    dest.parent.mkdir(parents=True, exist_ok=True)
    # Exclusive creation prevents overwriting any previous backup.
    with dest.open('xb'):
        pass
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as source:
        with sqlite3.connect(dest) as target:
            source.backup(target)
            if target.execute('PRAGMA integrity_check').fetchone()[0] != 'ok':
                raise ValueError('backup_integrity_failed')
    return str(dest)


def prepare() -> dict:
    if BASE.exists():
        raise ValueError('offline_baseline_already_exists')
    _, _, main, osm = context()
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    if any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values()):
        raise ValueError('history_integrity_failed')
    identity = uuid4().hex
    result = dict(created_at=datetime.now(timezone.utc).isoformat(), network_requests=0,
                  central=table_hashes(main), osm=table_hashes(osm),
                  central_file=digest(main), osm_file=digest(osm),
                  protected_files=protected_files(), checks=checks,
                  backups=[readonly_backup(main, identity), readonly_backup(osm, identity)])
    save_new(BASE, result)
    return dict(network_requests=0, checks=checks, backups=result['backups'],
                counts={t: len(rows) for t, rows in result['central'].items()})


def verify() -> dict:
    before = json.loads(BASE.read_text(encoding='utf-8'))
    _, _, main, osm = context()
    central, osm_rows = table_hashes(main), table_hashes(osm)
    checks = {'central': integrity(main), 'osm': integrity(osm)}
    result = dict(network_requests=0, central_all_rows_exact=central == before['central'],
                  osm_all_rows_exact=osm_rows == before['osm'],
                  central_file_identical=digest(main) == before['central_file'],
                  osm_file_identical=digest(osm) == before['osm_file'],
                  protected_files_exact=protected_files() == before['protected_files'],
                  checks=checks, central_counts={t: len(r) for t, r in central.items()},
                  osm_counts={t: len(r) for t, r in osm_rows.items()},
                  backups=before['backups'])
    if not all(result[k] for k in ('central_all_rows_exact', 'osm_all_rows_exact',
                                   'central_file_identical', 'osm_file_identical', 'protected_files_exact')):
        raise ValueError('history_changed')
    if any(c['integrity'] != 'ok' or c['foreign_key_errors'] for c in checks.values()):
        raise ValueError('history_integrity_failed')
    save_new(FINAL, result)
    return result


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('stage', choices=['prepare', 'verify'])
    args = parser.parse_args()
    print(json.dumps({'prepare': prepare, 'verify': verify}[args.stage](), indent=2))
