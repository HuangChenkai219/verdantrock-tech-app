"""Opt-in D26.6.1 STRUCTURE_DRILL, never a Worker or business migration entry."""
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
import ast
import hashlib
import json
import re
import sqlite3
import sys
from uuid import UUID, uuid4

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'src'))
EVIDENCE = ROOT / 'docs/d26/evidence/d26_6_1'
HISTORICAL_RUN = '645191f9-c345-517f-85f1-a1e389b9691f'


def fingerprint(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=True,
        separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def file_sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def _quoted(name):
    return '"' + name.replace('"', '""') + '"'


@contextmanager
def read_only(path):
    con = sqlite3.connect(Path(path).resolve().as_uri() + '?mode=ro', uri=True)
    try:
        con.execute('PRAGMA query_only=ON')
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('BEGIN')
        yield con
    finally:
        con.rollback()
        con.close()


def _value(value):
    if isinstance(value, bytes):
        return {'sqlite_type': 'blob', 'hex': value.hex()}
    return value


def snapshot(path):
    """Hash every row/PK including duplicates; never serialize session or payload values."""
    tables = {}
    with read_only(path) as con:
        schema = [list(row) for row in con.execute(
            'SELECT type,name,tbl_name,sql FROM sqlite_schema ORDER BY type,name')]
        for kind, name, _, sql in schema:
            if kind != 'table':
                continue
            columns = [list(v) for v in con.execute('PRAGMA table_xinfo(' + _quoted(name) + ')')]
            primary = sorted((v[5], i) for i, v in enumerate(columns) if v[5])
            rows, keys = [], []
            for row in con.execute('SELECT * FROM ' + _quoted(name)):
                values = [_value(v) for v in row]
                rows.append(fingerprint(values))
                if primary:
                    keys.append(fingerprint([values[i] for _, i in primary]))
            indexes = {}
            for item in con.execute('PRAGMA index_list(' + _quoted(name) + ')'):
                index_name = item[1]
                indexes[index_name] = {'properties': list(item)[1:], 'columns': [list(v) for v in
                    con.execute('PRAGMA index_xinfo(' + _quoted(index_name) + ')')]}
            # PRAGMA index_list's sequence is not a persistent index identity.
            tables[name] = dict(sql=sql, columns=columns, indexes=indexes,
                foreign_keys=[list(v) for v in con.execute('PRAGMA foreign_key_list(' + _quoted(name) + ')')],
                row_count=len(rows), row_sha256=sorted(rows), primary_keys_sha256=sorted(keys))
        checks = dict(quick_check=[v[0] for v in con.execute('PRAGMA quick_check')],
            foreign_key_check=[list(v) for v in con.execute('PRAGMA foreign_key_check')])
    logical = dict(schema=schema, tables=tables, checks=checks)
    return dict(path=str(Path(path).resolve()), file_sha256=file_sha(path),
                logical_sha256=fingerprint(logical), **logical)


def original_tables_equal(before, after):
    for name, table in before['tables'].items():
        newer = after['tables'].get(name)
        if newer is None:
            return False
        for key in ('sql', 'columns', 'foreign_keys', 'row_count', 'row_sha256', 'primary_keys_sha256'):
            if table[key] != newer[key]:
                return False
        if any(newer['indexes'].get(key) != value for key, value in table['indexes'].items()):
            return False
    return True


def _lab_target(path, lab, *, existing):
    lab = Path(lab).absolute()
    resolved_lab = lab.resolve(strict=True)
    allowed = any(resolved_lab.is_relative_to(ROOT / name) for name in ('data/test_tmp', '.pytest-tmp'))
    target = Path(path).absolute()
    if (not allowed or not lab.name.startswith('d2661') or lab != resolved_lab
            or target.resolve() != target or not target.is_relative_to(lab)
            or target.suffix != '.sqlite3' or target.exists() != existing):
        raise ValueError('drill_destination_denied')
    if existing and (not target.is_file() or target.stat().st_nlink != 1):
        raise ValueError('drill_shared_file_denied')
    return target


def backup_database(source, target, lab):
    """Exclusive destination and SQLite Backup API, with a read-only source transaction."""
    source = Path(source).resolve(strict=True)
    target = _lab_target(target, lab, existing=False)
    if target == source:
        raise ValueError('backup_source_is_destination')
    before = file_sha(source)
    with target.open('xb'):
        pass
    with read_only(source) as origin, sqlite3.connect(target.as_uri() + '?mode=rw', uri=True) as dest:
        query_only = origin.execute('PRAGMA query_only').fetchone()[0]
        origin.execute('SELECT name FROM sqlite_schema LIMIT 1').fetchone()
        origin.backup(dest)
    if source.samefile(target) or target.stat().st_nlink != 1:
        raise ValueError('backup_not_independent')
    if file_sha(source) != before:
        raise ValueError('source_changed_during_backup')
    return dict(source=str(source), target=str(target), source_open_mode='ro', query_only=query_only,
        source_sha256=before, target_sha256=file_sha(target), independent=True)


def _definitions():
    from verdantrock_leads.worker.usage_governance_schema import SCHEMA as usage
    from verdantrock_leads.worker.execution_fence import SCHEMA as fence
    return tuple(usage) + tuple(fence)


def _canonical(sql):
    return re.sub(r'\s+', ' ', re.sub(r'\bIF NOT EXISTS\s+', '', sql, flags=re.I)).strip().rstrip(';')


def structure_drill(path, lab):
    """Reuse original DDL, verify before skipping; never enable governance or edit bindings."""
    target = _lab_target(path, lab, existing=True)
    statements = _definitions()
    objects = []
    for sql in statements:
        match = re.match(r'CREATE (TABLE|INDEX) (?:IF NOT EXISTS )?([a-z0-9_]+)\b', sql)
        if not match:
            raise ValueError('non_additive_definition_denied')
        objects.append((match[1].lower(), match[2], sql))
    created = 0
    with sqlite3.connect(target.as_uri() + '?mode=rw', uri=True) as con:
        con.execute('PRAGMA foreign_keys=ON')
        con.execute('BEGIN IMMEDIATE')
        missing = []
        for kind, name, sql in objects:
            row = con.execute('SELECT type,sql FROM sqlite_schema WHERE name=?', (name,)).fetchone()
            if row is None:
                missing.append((name, sql))
            elif row[0] != kind or _canonical(row[1]) != _canonical(sql):
                raise ValueError('structure_definition_mismatch:' + name)
        for _, sql in missing:
            con.execute(sql)
            created += 1
        con.commit()
    return dict(kind='STRUCTURE_DRILL', created=created,
        verified_existing=len(objects)-created, definitions=[dict(kind=k, name=n,
        original_statement_sha256=hashlib.sha256(s.encode()).hexdigest()) for k, n, s in objects],
        original_store_entry_passed=False, governance_enabled=False)


def probe_identity(worker_copy, management_copy, lab):
    from verdantrock_leads.worker.store import Store
    from verdantrock_leads.worker.contracts import WorkerError
    from verdantrock_leads.management.service import ManagementService
    for path in (worker_copy, management_copy):
        _lab_target(path, lab, existing=True)
    try:
        Store(worker_copy)
    except WorkerError as error:
        worker_error = error.code
    else:
        raise ValueError('copied_worker_identity_was_accepted')
    try:
        ManagementService(management_copy, isolated_root=lab)
    except ValueError as error:
        management_error = str(error)
    else:
        raise ValueError('copied_management_identity_was_accepted')
    if worker_error != 'authority_path_mismatch' or management_error != 'management_identity_mismatch':
        raise ValueError('unexpected_identity_rejection')
    return dict(worker=worker_error, management=management_error)


def _history(worker, management):
    with read_only(worker) as con:
        con.row_factory = sqlite3.Row
        run = con.execute('''SELECT id,plan_id,authorization_id,status,checkpoint_json,external_pending,
            error_code FROM worker_runs WHERE id=?''', (HISTORICAL_RUN,)).fetchone()
        if run is None:
            raise ValueError('required_historical_run_missing')
        usage = [dict(v) for v in con.execute('''SELECT id,provider,run_id,operation,sku,status,
            cost_microusd FROM provider_usage WHERE run_id=? ORDER BY id''', (HISTORICAL_RUN,))]
        operations = {table: [v[0] for v in con.execute('SELECT operation_id FROM ' + table +
            ' ORDER BY operation_id')] for table in ('worker_commands', 'worker_collection_commands')}
        meta = dict(con.execute('SELECT key,value FROM worker_meta'))
        versions = [v[0] for v in con.execute('SELECT version_num FROM alembic_version')]
        basis = {}
        for key, value in meta.items():
            if key.startswith('configuration_basis:'):
                basis.update(json.loads(value))
        worker_part = dict(run=dict(run), usage=usage, operations=operations, schema_versions=versions,
            authority_id=meta.get('authority_id'), authority_path=meta.get('authority_path'),
            management_path=meta.get('collection_management_path'), usage_governance_mode=meta.get('usage_governance_v1'))
    with read_only(management) as con:
        objects = dict(con.execute('SELECT id,revision FROM objects'))
        worker_part['management'] = dict(version=[list(v) for v in con.execute('SELECT * FROM management_version')],
            operations=[v[0] for v in con.execute('SELECT operation_id FROM commands ORDER BY operation_id')],
            configuration_references=[dict(id=k, requested_revision=v, found_revision=objects.get(k))
                for k, v in sorted(basis.items())])
    worker_part['unproven_legacy_facts'] = dict(actual_country=None, billing_account=None,
        actual_handoff=None, confirmed_cost_microusd=None, actual_billed_microusd=None)
    return worker_part


def _migration_heads():
    revisions, parents = set(), set()
    for path in (ROOT / 'worker_migrations/versions').glob('*.py'):
        for node in ast.parse(path.read_text(encoding='utf-8')).body:
            if not isinstance(node, ast.Assign):
                continue
            names = {n.id for n in node.targets if isinstance(n, ast.Name)}
            if names & {'revision', 'down_revision'}:
                value = ast.literal_eval(node.value)
                if value is not None:
                    (revisions if 'revision' in names else parents).update(
                        [value] if isinstance(value, str) else value)
    return sorted(revisions - parents)


def run_audit():
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    if (EVIDENCE / 'audit.json').exists():
        raise ValueError('existing_evidence_do_not_overwrite_or_replay')
    baseline = json.loads((EVIDENCE / 'baseline.json').read_text(encoding='utf-8'))
    guarded = {**{str(ROOT / key): value for key, value in baseline['files'].items()},
        **baseline['protected499'], **baseline['baseline39'], **baseline['database_expected_sha256']}
    def guard():
        drift = [p for p, digest in guarded.items() if file_sha(p) != digest]
        if drift:
            raise ValueError('source_or_protected_drift:' + fingerprint(drift))
    guard()
    pointer = json.loads((ROOT / 'data/test_tmp/windows-dev-local.json').read_text())
    if pointer['profile'] != 'DEV_LOCAL':
        raise ValueError('DEV_LOCAL_required')
    source = ROOT / 'data/test_tmp' / ('d1_3_' + str(UUID(pointer['workspace_id'])))
    worker, management = source / 'worker.sqlite3', source / 'management.sqlite3'
    if str(worker) not in guarded or str(management) not in guarded:
        raise ValueError('source_not_in_independent_baseline')
    lab = ROOT / 'data/test_tmp' / ('d2661_migration_' + str(uuid4()))
    lab.mkdir()
    before = dict(worker=snapshot(worker), management=snapshot(management))
    if any(value['checks'] != dict(quick_check=['ok'], foreign_key_check=[])
            for value in before.values()):
        raise ValueError('source_integrity_preflight_failed')
    history = _history(worker, management)
    if history['schema_versions'] != _migration_heads():
        raise ValueError('unexpected_pending_alembic_revision')
    if len(history['usage']) != 1 or history['usage'][0]['status'] != 'reserved':
        raise ValueError('unexpected_legacy_ledger_state')
    if history['run']['status'] != 'needs_reconciliation' or history['run']['external_pending'] != 1:
        raise ValueError('unexpected_historical_run_state')
    wc, mc, drill = (lab / name for name in ('worker.original.sqlite3',
        'management.original.sqlite3', 'worker.structure-drill.sqlite3'))
    receipts = [backup_database(worker, wc, lab), backup_database(management, mc, lab),
                backup_database(wc, drill, lab)]
    copied = dict(worker=snapshot(wc), management=snapshot(mc), drill=snapshot(drill))
    identity_before = probe_identity(wc, mc, lab)
    first = structure_drill(drill, lab)
    middle = snapshot(drill)
    second = structure_drill(drill, lab)
    after = snapshot(drill)
    identity_after = probe_identity(drill, mc, lab)
    final_history = _history(drill, mc)
    guard()
    checks = dict(
        worker_copy_logical_equal=before['worker']['logical_sha256'] == copied['worker']['logical_sha256'],
        management_copy_logical_equal=before['management']['logical_sha256'] == copied['management']['logical_sha256'],
        drill_copy_logical_equal=before['worker']['logical_sha256'] == copied['drill']['logical_sha256'],
        original_rows_keys_constraints_preserved=original_tables_equal(before['worker'], after),
        management_unchanged=snapshot(mc) == copied['management'],
        forensic_worker_unchanged=snapshot(wc) == copied['worker'],
        source_worker_unchanged=snapshot(worker) == before['worker'],
        source_management_unchanged=snapshot(management) == before['management'],
        repeated_drill_no_change=middle == after and second['created'] == 0,
        history_operations_ids_checkpoints_unchanged=history == final_history,
        new_tables_empty=all(v['row_count'] == 0 for k, v in after['tables'].items() if k not in before['worker']['tables']),
        sqlite_integrity=after['checks'] == dict(quick_check=['ok'], foreign_key_check=[]),
        identity_denied_before_after=identity_before == identity_after,
        governance_not_activated=history['usage_governance_mode'] is None and final_history['usage_governance_mode'] is None)
    result = dict(schema='d26.6.1-structure-drill.v1', kind='STRUCTURE_DRILL', lab=str(lab),
        real_network_requests=0, original_store_migration='BLOCKED', management_migration='NOT_APPLICABLE',
        alembic_pending_revisions=[], source_before=before, backup_receipts=receipts, copies_before=copied,
        first_drill=first, first_drill_snapshot=middle, second_drill=second, final_drill_snapshot=after,
        identity_before=identity_before, identity_after=identity_after, history_before=history,
        history_after=final_history, checks=checks, structure_drill_status='PASS' if all(checks.values()) else 'FAIL')
    (EVIDENCE / 'audit.json').write_text(json.dumps(result, ensure_ascii=True, indent=2) + '\n', encoding='utf-8')
    if not all(checks.values()):
        raise ValueError('structure_drill_assertion_failed')
    return dict(status='PASS', kind='STRUCTURE_DRILL', lab=str(lab), checks=checks,
        new_tables=len(after['tables'])-len(before['worker']['tables']),
        created_objects=first['created'], second_created_objects=second['created'])


def save_network_guard(directory, events):
    directory.mkdir(parents=True, exist_ok=True)
    payload = dict(guard='Python audit hook; all connect/DNS/sendto denied',
                   attempted_events=events, provider_runtime_started=False)
    target = directory / 'network-guard.json'
    try:
        stream = target.open('x', encoding='utf-8')
    except FileExistsError:
        target = directory / ('network-guard-' + str(uuid4()) + '.json')
        stream = target.open('x', encoding='utf-8')
    with stream:
        json.dump(payload, stream)
    return target


if __name__ == '__main__':
    events = []
    def deny_network(event, args):
        if event in {'socket.connect', 'socket.getaddrinfo', 'socket.sendto'}:
            events.append({'event': event, 'blocked': True})
            raise PermissionError('D26.6.1 outbound networking denied')
    sys.addaudithook(deny_network)
    try:
        print(json.dumps(run_audit()))
    except Exception as error:
        EVIDENCE.mkdir(parents=True, exist_ok=True)
        (EVIDENCE / ('failure-' + str(uuid4()) + '.json')).write_text(json.dumps(dict(
            exception=type(error).__name__, reason=str(error), original_databases_repaired=False)), encoding='utf-8')
        raise
    finally:
        save_network_guard(EVIDENCE, events)
