"""Read-only Owner CSV progress, separate from control or dispatch."""
import json
import sqlite3
from datetime import datetime, timezone
from contextlib import contextmanager
from ..api.auth import ApiError
from ..worker.contracts import TaskSpec, WorkerError
from ..worker.batch_commit import verify_committed_receipt

@contextmanager
def reader(path):
    con=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    con.row_factory=sqlite3.Row
    try:
        con.execute('PRAGMA query_only=ON');con.execute('BEGIN');yield con
    finally:con.rollback();con.close()


def classify(run,receipt,verified):
    state='UNKNOWN'
    if verified and receipt and receipt.get('committed') is True:
        state='SETTLED' if run and run['status']=='completed' and run.get('completion_verified') else 'COMMITTED_RECEIPT_PENDING'
    return dict(state=state,worker_status=run['status'] if run else None,
        worker_committed=bool(verified),target_receipt_present=receipt is not None,
        recovery_projection=True,recovered_read_only=True,projection_version='owner_recovery.v1',
        usage=None,usage_applicability='not_applicable_zero_network_csv',
        cost_settled=False,network_requests=0,production_authorized=False)


def publication_progress(business,actor,decision):
    m=business.management
    with m.connect() as con:
        row=con.execute('SELECT result FROM commands WHERE actor=? AND operation_id=?',
            (actor.employee_id,'owner-publish-'+decision+'-draft')).fetchone()
        if not row:return dict(publication=None)
        publication=m.get(json.loads(row[0])['id'],con=con)
        value=publication['value'];snapshot=value.get('snapshot') or {}
        request=snapshot.get('authorization_request_id')
        link=con.execute("SELECT * FROM objects WHERE kind='authority_link' AND natural_key=?",(request,)).fetchone() if request else None
        link=m._row(link) if link else None
    root=value.get('root_operation') or 'm32-plan-'+publication['id']
    with reader(business.root/'worker.sqlite3') as con:
        found=con.execute('SELECT result_json FROM worker_commands WHERE operation_id=?',(root,)).fetchone()
        created=json.loads(found[0]) if found else None
        bound=None
        if link:
            r=con.execute('SELECT result_json FROM worker_commands WHERE operation_id=?',(link['value']['root_operation'],)).fetchone()
            bound=json.loads(r[0]) if r else None
    return dict(publication=dict(id=publication['id'],management_status=value['status'],
        root_operation=root,worker_plan=created,authority_link_id=link['id'] if link else None,
        binding_operation=link['value']['root_operation'] if link else None,worker_binding=bound,
        management_handoff_recorded=bool(value.get('handoff'))))


def recover_worker(business,actor,payload):
    result=classify(None,None,False);result['reason']='progress_unconfirmed'
    # RBAC denial is never downgraded to a data-bearing UNKNOWN response.
    with business.management.connect() as con:business.management._actor(con,actor,admin=True)
    if 'SG' not in actor.countries:raise ApiError('scope_forbidden',403)
    try:
        result.update(publication_progress(business,actor,payload['decision_id']))
        with business.management.connect() as con:
            row=con.execute("SELECT * FROM objects WHERE kind='owner_worker_binding' AND natural_key=?",(payload['decision_id'],)).fetchone()
            if not row:return dict(result,reason='owner_binding_missing')
            binding=business.management._row(row);v=binding['value']
            if v['subject_id']!=payload['subject_id'] or v['subject_sha256']!=payload['subject_sha256']:
                return dict(result,reason='binding_mismatch')
        with reader(business.root/'worker.sqlite3') as con:
            r=con.execute('SELECT * FROM worker_runs WHERE plan_id=? AND occurrence_key=?',
                (v['plan_id'],'manual:owner-trigger-'+payload['decision_id'])).fetchone()
            if r is None:return dict(result,binding=binding,reason='run_unconfirmed')
            run=dict(r)
            step=con.execute('SELECT checkpoint_json,result_count FROM worker_steps WHERE run_id=? AND step_key=?',
                (run['id'],'received-ingress-complete')).fetchone()
        result.update(run_id=run['id'],worker_status=run['status'],binding=binding,
            operation_id=payload['operation_id'],request_operation='owner-trigger-'+payload['decision_id'])
        with reader(business.root/'leads.sqlite3') as con:
            row=con.execute('SELECT receipt_json FROM business_ingress_receipts WHERE execution_id=?',(run['id'],)).fetchone()
        persisted=json.loads(row[0]) if row else None
        if persisted is None:return dict(result,reason='target_commit_unknown')
        result['target_receipt_present']=True
        with business.management.connect() as con:
            business._subject(payload,con)
            business.runtime.validate_decision(con,payload['decision_id'],'worker_execution',payload['subject_sha256'],actor)
        from ..worker.owner_csv_provider import OwnerCsvProvider
        adapter=OwnerCsvProvider(management=business.management,database=business.root/'leads.sqlite3',
            config_dir=business.config_dir,capture_id=v['capture_id'],runtime=business.runtime)
        adapter.source.execution_decision_id=payload['decision_id']
        spec=TaskSpec.model_validate_json(run['spec_json'])
        adapter.validate(spec,business.root/'worker.sqlite3')
        batch=adapter.batch(spec)
        verify_committed_receipt(persisted,batch,execution_id=run['id'],plan_id=v['plan_id'],
            source=adapter.source,source_version=run['source_version'])
        expected=dict(step=1,observed_count=len(batch.records),offset=batch.scanned)
        completed=json.loads(run['receipt_json']) if run['receipt_json'] else {}
        run['completion_verified']=bool(step and json.loads(step[0])==expected and step[1]==len(batch.records)
            and json.loads(run['checkpoint_json'])==expected
            and all(completed.get(k)==v for k,v in dict(execution_id=run['id'],plan_id=run['plan_id'],
                scope_hash=run['scope_hash'],authorization_id=run['authorization_id'],status='completed',
                processed_records=len(batch.records),actual_requests=0).items()))
        projection=classify(run,persisted,True)
        return dict(result,**{k:v for k,v in projection.items()},persistence=persisted,
            reason='verified_business_evidence',completion_blocked=projection['state']!='SETTLED' and (run['status']!='running' or not run['lease_until'] or run['lease_until']<=datetime.now(timezone.utc).timestamp()))
    except (sqlite3.Error,OSError,ValueError,KeyError,TypeError,ApiError,WorkerError):
        return dict(result,reason='evidence_or_current_rights_unverified',completion_blocked=True)
