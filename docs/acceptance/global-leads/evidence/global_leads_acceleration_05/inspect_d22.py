"""Check the fixed D22 target and pending CSV without opening an Owner session."""

from contextlib import closing
from datetime import datetime, timezone
from hashlib import file_digest
import json
from pathlib import Path
import sqlite3
import sys

from verdantrock_leads.lead_collection.acra_csv import _pending_records, processing_sha, validate_registered_asset
from verdantrock_leads.lead_collection.contracts import fingerprint
from verdantrock_leads.lead_collection.owner_csv import require_original_asset


ROOT = Path(__file__).resolve().parents[5]
ACCEPTANCE = ROOT / 'docs/acceptance'
EXPECTED = ACCEPTANCE / 'lead-collection/LRI-02_AUTHORIZATION_SCOPE.json'
BINDING = ACCEPTANCE / 'd-series/evidence/d22_01/binding-verification.json'
ORIGINAL_OPERATION = 'd409faa9-0d23-46de-9312-e95e7b2e7446'


def read_json(path):
    return json.loads(path.read_text(encoding='utf-8-sig'))


def sha(path):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def db(path):
    path = path.resolve(strict=True)
    if any(path.with_name(path.name + suffix).exists() for suffix in ('-wal', '-shm', '-journal')):
        raise ValueError('sqlite_sidecar_requires_review')
    return closing(sqlite3.connect(path.as_uri() + '?mode=ro&immutable=1', uri=True))


def database_metadata(path):
    stat = path.stat()
    with db(path) as con:
        tables = {row[0] for row in con.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        row_counts = {name: con.execute('SELECT count(*) FROM ' + name).fetchone()[0]
                      for name in ('companies', 'acra_candidates', 'acra_observations', 'worker_runs', 'provider_usage',
                                   'business_ingress_receipts', 'business_ingress_links') if name in tables}
        result = dict(path=path.as_posix(), sha256=sha(path), size=stat.st_size, device=stat.st_dev,
                      file_id=stat.st_ino, hardlinks=stat.st_nlink, counts=row_counts,
                      quick_check=[row[0] for row in con.execute('PRAGMA quick_check')],
                      foreign_key_violations=sum(1 for _ in con.execute('PRAGMA foreign_key_check')))
        if 'management_version' in tables:
            version, stored = con.execute('SELECT version,bound_path FROM management_version').fetchone()
            result.update(schema=version, bound_path_matches=Path(stored) == path)
        if 'worker_meta' in tables:
            meta = dict(con.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path','mode')"))
            result.update(authority_id=meta.get('authority_id'), authority_path_matches=Path(meta.get('authority_path', '')) == path,
                          worker_mode=meta.get('mode'))
        if 'alembic_version' in tables:
            result['schema'] = con.execute('SELECT version_num FROM alembic_version').fetchone()[0]
        result['business_ingress_initialized'] = 'business_ingress_meta' in tables
    return result


def main(output):
    scope = read_json(EXPECTED)
    chosen = scope['proposed_primary']
    target = Path(scope['target_options']['A']['path'])
    workspace = target.parent
    pinned = read_json(BINDING)
    policy = ROOT / 'docs/d22/GOVERNANCE_POLICY.md'
    sys.path.insert(0, str(ROOT / 'scripts'))
    from d22_environment import code_sha
    from d22_windows import current_integrity_rid

    databases = {name: database_metadata(workspace / (name + '.sqlite3')) for name in ('management', 'worker', 'leads')}
    formal = ROOT / 'data/leads.sqlite3'
    registered_dev = read_json(ROOT / 'data/test_tmp/windows-dev-local.json')
    dev = ROOT / 'data/test_tmp' / ('d1_3_' + registered_dev['workspace_id'])
    dev_databases = {path.stem: database_metadata(path) for path in sorted(dev.glob('*.sqlite3'))}
    host = workspace / 'owner-host.json'
    exe = ROOT / 'desktop/src-tauri/target/debug/verdantrock-desktop.exe'
    same_envelope = sha(host) == pinned['host_sha256_after']
    counters = dict.fromkeys(('owner_identity', 'owner_policy', 'owner_decision', 'owner_challenge', 'owner_csv_subject',
                             'acra_observation_seal', 'owner_worker_binding', 'lifecycle_recovery'), 0)
    with db(workspace / 'management.sqlite3') as con:
        counters.update(con.execute('SELECT kind,count(*) FROM objects GROUP BY kind'))
        row = con.execute("SELECT revision,value FROM objects WHERE kind='acra_csv_pending' AND id=?", (chosen['pending_id'],)).fetchone()
        receipt = con.execute('SELECT result FROM commands WHERE operation_id=?', (ORIGINAL_OPERATION,)).fetchone()
    revision, loaded = row
    value = json.loads(loaded)
    payload = value['payload']
    validate_registered_asset(payload)
    records, grant, config = _pending_records(payload, ROOT / 'config')
    try:
        require_original_asset(workspace, payload)
        original_state = 'exact_match'
    except ValueError as exc:
        original_state = str(exc)
    receipt_row = json.loads(receipt[0]) if receipt else {}
    result = {
        'observed_at': datetime.now().astimezone().isoformat(),
        'owner_counts': {kind:counters[kind] for kind in ('owner_identity', 'owner_policy', 'owner_decision', 'owner_challenge',
                         'owner_csv_subject', 'acra_observation_seal', 'owner_worker_binding', 'lifecycle_recovery')},
        'owner_host': {'envelope_sha256':sha(host), 'same_envelope_as_historical_pin_evidence':same_envelope,
                       'current_fixed_exe_sha256':sha(exe), 'historical_pin_for_same_envelope':pinned['stored_native_sha256'] if same_envelope else None,
                       'current_exe_matches_historical_pin':sha(exe)==pinned['stored_native_sha256'] if same_envelope else None,
                       'owner_bound_marker':(workspace/'owner-bound').exists(),
                       'owner_session_file_present':(workspace/'owner-session.dpapi').exists(),
                       'sid_dpapi_binding':'NOT RUN', 'shell_integrity_rid':current_integrity_rid(),
                       'policy_sha256':sha(policy),'owner_code_sha256':code_sha()},
        'pending': {'id':chosen['pending_id'], 'revision':revision, 'payload_fingerprint_matches':fingerprint(payload)==value['sha256'],
                    'file_declaration_matches':(payload['file_sha256'],payload['bytes'])==(chosen['original_file_sha256'],chosen['original_file_bytes']),
                    'projection_sha256':payload['projection_sha256'],
                    'projection_matches_scope':fingerprint(payload['rows'])==payload['projection_sha256']==chosen['projection_sha256'],
                    'declared_source_version':payload['declared_source_version'], 'source_version_observation':payload['source_version'],
                    'record_count':len(records), 'synthetic':payload['synthetic'], 'source_authenticity':payload['source_authenticity'],
                    'columns':sorted(payload['rows'][0]), 'permitted_business_fact_fields':list(grant.fields),
                    'rights_sha256':fingerprint(grant.model_dump(mode='json')), 'processing_config_sha256':fingerprint(config.model_dump(mode='json')),
                    'retention_until':payload['retention_until'], 'retention_matches_scope':payload['retention_until']==chosen['retention_until'],
                    'expected_processing_sha256':chosen['current_processing_sha256'], 'current_processing_sha256':processing_sha(),
                    'processing_matches_scope':processing_sha()==chosen['current_processing_sha256'],
                    'staged_original_check':original_state, 'manual_current_source_and_rights_approval':'BLOCKED',
                    'original_receipt_identifies_pending':receipt_row.get('id')==chosen['pending_id']
                        and receipt_row.get('value',{}).get('sha256')==value['sha256'], 'original_operation_is_execution_grant':False},
        'target': {'selected':'A', 'direct_path':target.resolve()==target, 'same_root':all((workspace/(name+'.sqlite3')).resolve().parent==workspace
            for name in databases), 'separate_from_formal':not target.samefile(formal), 'separate_from_dev_local':not target.samefile(dev/'leads.sqlite3'),
                   'may_write':False, 'database_details':databases},
        'dev_local_database_details':dev_databases, 'formal_database':database_metadata(formal),
        'external_http_requests':0, 'live_seal':'NOT RUN', 'live_worker_execution':'NOT RUN',
    }
    Path(output).write_text(json.dumps(result, ensure_ascii=False, indent=2) + '\n', encoding='utf-8', newline='')


if __name__ == '__main__':
    main(sys.argv[1])
