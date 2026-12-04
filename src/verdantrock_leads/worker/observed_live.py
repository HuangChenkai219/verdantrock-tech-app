"""Fixed DEV_LOCAL grant for one attended dual-observation ACRA execution."""
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4
import json
from types import SimpleNamespace

from ..api.auth import ApiError
from ..b2b_sources.acra.filtered_transport import DATASET_ID, download_body
from ..b2b_sources.acra.observed_binding import MODE
from ..b2b_sources.acra.rights_revisions import RetentionTerms, RightsError
from ..lead_collection.contracts import fingerprint, stable_id
from .acra_pilot import LIMITS, readiness_spec
from .contracts import AcraCObservedAuthorization, TaskSpec, WorkerError, task_hash


COMMAND = 'acra_c_observed_execute_once'
GRANT_KIND = 'acra_c_observed_execution_grant'
PREFIX = 'acra_c_observed_'


def unfinished_execution(con):
    from .collection_live import PREFIX as COLLECTION_PREFIX
    from .acra_identity_lookup import PREFIX as IDENTITY_PREFIX
    from .acra_wide_projection import PREFIX as WIDE_PREFIX

    return con.execute("""SELECT id FROM worker_runs
        WHERE (substr(authorization_id,1,?)=? OR substr(authorization_id,1,?)=?
               OR substr(authorization_id,1,?)=? OR substr(authorization_id,1,?)=?)
        AND (external_pending=1 OR status IN ('queued','running','needs_reconciliation'))
        ORDER BY created_at DESC LIMIT 1""",(len(PREFIX),PREFIX,len(COLLECTION_PREFIX),COLLECTION_PREFIX,
                                            len(IDENTITY_PREFIX),IDENTITY_PREFIX,len(WIDE_PREFIX),WIDE_PREFIX)).fetchone()


def preview(registry, now):
    revision = registry.require()
    terms = revision.terms
    if ((terms.processing_country, terms.storage_country, terms.backup_policy) != ('CN', 'CN', 'disabled')
            or not terms.local_only_attested or terms.review_days != 90 or terms.retention != RetentionTerms()):
        raise RightsError('acra_c_cn_retention_scope')
    operation = str(uuid4())
    authority = registry.binding['worker_authority']
    plan = stable_id('acra-c-observed-directed-plan', authority, operation)
    execution = stable_id('worker_execution', authority, plan, 'manual:'+operation)
    spec = readiness_spec(now.astimezone(timezone.utc).date())
    scope = dict(dataset_id=DATASET_ID, **download_body(live_company_only=True), mode=MODE,
                 execution_mode='manual_once', plan_enabled=False, recurring_schedule=False,
                 scheduler=False, global_recover=False, crm=False, master_data=False,
                 operation_id=operation, plan_id=plan, execution_id=execution,
                 binding=registry.binding, worker_scope_sha256=task_hash(spec),
                 rights_grant_revision=revision.revision_id,terms=terms.model_dump(mode='json'),
                 purposes=revision.rights.purposes,limits=LIMITS,reviewed_at=now.isoformat())
    return dict(**scope,owner_scope_sha256=fingerprint(scope),worker_spec=spec.model_dump(mode='json'),authorized=False)


def read_decision(con, management, employee, operation):
    command=con.execute('SELECT digest,result FROM commands WHERE actor=? AND operation_id=?',
                        (employee,operation)).fetchone()
    if not command:
        raise WorkerError('authorization_missing')
    try:
        result=json.loads(command['result'])
        obj=management.get(result['id'],con=con)
        value=obj['value']
        audit=con.execute("SELECT count(*) FROM audit WHERE actor=? AND target=? AND action=? AND result='success'",
                          (employee,obj['id'],COMMAND)).fetchone()[0]
        if (obj['kind']!=GRANT_KIND or obj['owner']!=employee or obj['revision']!='0' or audit!=1
                or value!= {k:v for k,v in result.items() if k!='id'}
                or value['authorization_id']!=PREFIX+operation
                or command['digest']!=fingerprint(dict(action=COMMAND,target=None,payload=value['payload'],revision=None))):
            raise ValueError()
    except (ApiError, KeyError, TypeError, ValueError):
        raise WorkerError('authorization_scope')
    return value


def approved_store_seal(registry, provisioned_hashes):
    """A durable decision anchors store identity even after its send window expires."""
    from ..b2b_sources.acra.observed_stores import ObservedStoreSeal

    management=registry.management
    with management.connect() as con:
        right=registry._latest(con)
        if not right:
            return None
        latest=con.execute("""SELECT owner,natural_key FROM objects WHERE kind=? AND owner=?
            ORDER BY created_at DESC,rowid DESC LIMIT 1""",(GRANT_KIND,right['owner'])).fetchone()
        if not latest:
            return None
        decision=read_decision(con,management,latest['owner'],latest['natural_key'])
    payload=decision['payload']
    if payload['provisioned_hashes']!=provisioned_hashes or payload['draft']['binding']!=registry.binding:
        raise ValueError('acra_review_binding_mismatch')
    return ObservedStoreSeal(registry.binding,payload['store_seal'])


class ObservedLiveApproval:
    def __init__(self, management, employee, operation, registry, verify_session):
        self.management,self.employee,self.operation=management,employee,operation
        self.rights_registry,self.verify_session=registry,verify_session
        self.grant_id=PREFIX+operation

    def validate(self, context):
        now=context.service.clock()
        with self.management.connect() as con:
            if not self.verify_session(con,now):
                raise WorkerError('authorization_expired')
            value=read_decision(con,self.management,self.employee,self.operation)
        payload=value['payload']; draft=payload['draft']; run=context.run
        try:
            revision=self.rights_registry.require(draft['rights_grant_revision'])
        except RightsError:
            raise WorkerError('source_rights') from None
        binding=self.rights_registry.binding
        scope={k:v for k,v in draft.items() if k not in {'owner_scope_sha256','worker_spec','authorized'}}
        spec=TaskSpec.model_validate(draft['worker_spec'])
        expected_spec=readiness_spec(datetime.fromisoformat(draft['reviewed_at']).astimezone(timezone.utc).date())
        if (not datetime.fromisoformat(value['issued_at'])<=now<datetime.fromisoformat(value['valid_until'])
                or draft['authorized'] is not False or scope['mode']!=MODE or scope['execution_mode']!='manual_once'
                or spec!=expected_spec or scope['worker_scope_sha256']!=task_hash(spec)
                or fingerprint(scope)!=draft['owner_scope_sha256'] or draft['binding']!=binding
                or draft['terms']!=revision.terms.model_dump(mode='json') or draft['limits']!=LIMITS
                or any(draft[k]!=v for k,v in download_body(live_company_only=True).items())
                or draft['dataset_id']!=DATASET_ID or draft['operation_id']!=self.operation
                or draft['execution_id']!=context.execution_id or run['plan_id']!=draft['plan_id']
                or run['scope_hash']!=draft['worker_scope_sha256'] or run['trigger_kind']!='manual'
                or run['authorization_id']!=self.grant_id or context.service.authority_id!=binding['worker_authority']
                or Path(context.service.path)!=self.management.path.parent/'worker.sqlite3'
                or any(draft[k] is not False for k in ('plan_enabled','recurring_schedule','scheduler','global_recover','crm','master_data'))):
            raise WorkerError('authorization_scope')
        return draft | {'candidate_path':binding['candidate'],'protocol_path':binding['protocol'],
                        'issued_at':value['issued_at'],'valid_until':value['valid_until'],
                        'seal':payload['store_seal']},revision.rights

    def stage(self, service):
        """Install one disabled plan and one directed Run under the same transaction."""
        from .acra_quota import AcraCQuota
        from .observed_acra import CHILD_PREFIX, ObservedPilot
        from .service import stamp

        with self.management.connect() as con:
            draft=read_decision(con,self.management,self.employee,self.operation)['payload']['draft']
        execution, plan = draft['execution_id'], draft['plan_id']
        context=SimpleNamespace(service=service,execution_id=execution,run=dict(plan_id=plan,
            scope_hash=draft['worker_scope_sha256'],authorization_id=self.grant_id,trigger_kind='manual'))
        scope,rights=self.validate(context)
        spec=TaskSpec.model_validate(draft['worker_spec'])
        adapter=service.provider_registry.adapter
        if adapter.transport.approval is not self or adapter.observed_pilot is not None:
            raise WorkerError('authorization_scope')
        adapter.validate(spec,service.path)
        grant=AcraCObservedAuthorization(authorization_id=self.grant_id,authority_id=service.authority_id,
            scope_hash=draft['worker_scope_sha256'],valid_from=scope['issued_at'],valid_until=scope['valid_until'],
            license_version=adapter.permission_version,version_policy='discover_then_lock',actor=self.employee,
            reference='Attended DEV_LOCAL ACRA C two-observation execution')
        pilot=ObservedPilot(execution,self.operation,plan,service.authority_id,grant.scope_hash,self.grant_id,
            rights.model_dump_json(),grant.valid_until,draft['rights_grant_revision'],draft['owner_scope_sha256'])
        with service.store.queue_write('collection') as con:
            if (service._governed(con) or unfinished_execution(con)
                    or con.execute('SELECT 1 FROM worker_runs WHERE id=? OR plan_id=?',
                    (execution,plan)).fetchone() or con.execute('SELECT 1 FROM worker_authorizations WHERE id=?',
                    (self.grant_id,)).fetchone()):
                raise WorkerError('authorization_scope')
            service._emergency_gate(con,spec.provider)
            if AcraCQuota().day_usage(con,service.clock())[0]!=0:
                raise WorkerError('request_budget')
            service._insert_plan(con,spec,False,identity=plan)
            con.execute('INSERT INTO worker_authorizations(id,grant_json) VALUES(?,?)',
                        (self.grant_id,grant.model_dump_json()))
            con.execute("""INSERT INTO worker_runs(id,plan_id,occurrence_key,trigger_kind,spec_json,scope_hash,
                authorization_id,status,created_at) VALUES(?,?,?,?,?,?,?,?,?)""",
                (execution,plan,'manual:'+self.operation,'manual',spec.model_dump_json(),grant.scope_hash,
                 self.grant_id,'queued',stamp(service.clock())))
            with service.store.queue_scope(con,'request'):
                con.execute('INSERT INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                    (execution,CHILD_PREFIX+stable_id(MODE,service.authority_id,execution),pilot.seal))
            service._event(con,execution,'queued')
        adapter.observed_pilot=pilot
        adapter.observed_delay=None
        adapter.observed_rights_registry=self.rights_registry
        return execution
