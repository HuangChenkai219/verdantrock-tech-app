"""Read-only DEV_LOCAL readiness inspection. Never issues an execution grant."""
from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from uuid import UUID, uuid4

from ...lead_collection.contracts import fingerprint, stable_id
from ...worker.acra_pilot import LIMITS, LIVE_ACRA_C_ENABLED, readiness_spec
from ...worker.contracts import task_hash
from .isolated_candidates import FILENAME
from .observed_binding import COLUMNS, DATASET_ID, MODE, digest


def _inspect(path, query):
    """Ignore a stale main-file view if the authoritative SQLite state has a WAL."""
    if not path.is_file() or path.resolve()!=path:
        return None
    wal=path.with_name(path.name+'-wal')
    if wal.is_file() and wal.stat().st_size>0:return None
    try:
        with closing(sqlite3.connect(path.as_uri()+'?mode=ro&immutable=1',uri=True)) as db:
            result=query(db)
        return result if not wal.is_file() or wal.stat().st_size==0 else None
    except (sqlite3.Error,OSError,ValueError,KeyError):
        return None


def _owner(db, now, sid, workspace):
    owners=db.execute("SELECT value,natural_key,owner FROM objects WHERE kind='owner_identity' LIMIT 2").fetchall()
    if len(owners)!=1 or owners[0][1]!='dev-local-windows-owner-v1':return None
    v=json.loads(owners[0][0]);employee=v['employee_id']
    row=db.execute("SELECT value FROM objects WHERE id=? AND kind='employee'",(employee,)).fetchone()
    if not row:return None
    e=json.loads(row[0])
    issuer='https://dev-local.verdantrock.invalid/windows-owner/v1'
    subject=fingerprint(dict(issuer=issuer,workspace=workspace.name,sid_sha256=sid))
    if (v.get('revoked') is not False or not e.get('enabled') or e.get('role')!='admin'
            or 'SG' not in e.get('countries',[]) or not sid or e.get('subject')!=subject
            or e.get('issuer')!=issuer or v.get('workspace_sid_binding')!=subject or owners[0][2]!=employee):return None
    expires=db.execute('SELECT expires_at FROM sessions WHERE employee_id=? AND revoked=0',(employee,)).fetchall()
    return dict(id=employee,session_valid=any(datetime.fromisoformat(r[0])>now for r in expires))


def preflight(root, sid=None, *, now=None):
    root=Path(root).resolve()
    now=now or datetime.now(timezone.utc)
    area=(root/'data/test_tmp').resolve()
    pointer=area/'windows-dev-local.json'
    workspace=None
    try:
        state=json.loads(pointer.read_bytes())
        identity=str(UUID(state['workspace_id']))
        target=area/('d1_3_'+identity)
        marker=json.loads((target/'windows-dev-profile.json').read_bytes())
        if target.resolve()==target and marker==state and state['profile']=='DEV_LOCAL':workspace=target
    except (OSError,ValueError,KeyError,TypeError):pass
    owner=authority=local_count=candidate_schema=protocol_schema=None
    if workspace:
        owner=_inspect(workspace/'management.sqlite3',lambda db:_owner(db,now,sid,workspace))
        def worker(db):
            info=dict(db.execute("SELECT key,value FROM worker_meta WHERE key IN ('authority_id','authority_path','mode')"))
            if Path(info.get('authority_path',''))!=workspace/'worker.sqlite3' or info.get('mode')!='isolated_only':
                return None
            calls=db.execute("SELECT count(*) FROM provider_usage WHERE provider='sg_acra' AND substr(created_at,1,10)=?",
                             (now.astimezone(timezone.utc).date().isoformat(),)).fetchone()[0]
            return info.get('authority_id'),calls
        w=_inspect(workspace/'worker.sqlite3',worker)
        if w:authority,local_count=w
        candidate_schema=_inspect(workspace/FILENAME,lambda db:db.execute('SELECT revision FROM acra_c_candidate_schema').fetchone()[0])
        protocol_schema=_inspect(workspace/'acra-c-pilot-protocol.sqlite3',
                                lambda db:db.execute('SELECT version_num FROM alembic_version').fetchone()[0])
    spec=readiness_spec(now.astimezone(timezone.utc).date())
    operation=str(uuid4())
    plan=stable_id('acra-c-pilot-preview',operation)
    execution=stable_id('worker_execution',authority,plan,'manual:'+operation) if authority else None
    draft=dict(mode=MODE,operation_id=operation,plan_id=plan,execution_id=execution,
        owner_id=owner['id'] if owner else None,worker_authority=authority,scope_hash=task_hash(spec),
        dataset_id=DATASET_ID,shard='C',filters=['23951','Local Company','Live Company'],columns=list(COLUMNS),
        budget=LIMITS,candidate_target=FILENAME,rights_grant_revision=None,retention_until=None,authorization_expires_at=None)
    return dict(status='BLOCKED',checked_at=now.isoformat(),read_only=True,workspace=str(workspace) if workspace else None,
        owner=dict(identity_verified=bool(owner),session_valid=bool(owner and owner['session_valid'])),
        worker=dict(authority_verified=bool(authority),local_utc_reservations=local_count,
                    safe_start_required=True,required_worker_state='WORKER_DISABLED',running_state='NOT_CHECKED'),
        storage=dict(candidate_revision=candidate_schema,protocol_revision=protocol_schema),
        verified_isolated_capabilities=['metadata_two_stage','schema_53_columns','nine_field_projection','file_checkpoint',
            'usage_settlement','candidate_receipt','isolated_owner_review','retention_gates','directed_unknown_recovery'],
        source_quota='NOT_CONFIRMED',live_transport_enabled=LIVE_ACRA_C_ENABLED,
        blockers=['new_owner_authorization_not_issued','official_shared_quota_not_confirmed','live_transport_disabled',
                  'live_review_and_retention_binding_not_verified','current_rights_and_retention_not_reviewed']
                + ([] if candidate_schema and protocol_schema=='acra_batch0003' else ['target_schema_not_provisioned'])
                + ([] if owner and owner['session_valid'] else ['current_owner_session_not_verified'])
                + ([] if authority else ['worker_authority_not_verified']),
        draft={**draft,'owner_scope_preview_sha256':digest(draft),'authorized':False,'run_created':False})
