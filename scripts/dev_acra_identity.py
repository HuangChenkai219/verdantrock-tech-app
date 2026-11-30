"""Native single-use P identity review for the bound DEV_LOCAL workspace."""
from datetime import timedelta
from pathlib import Path

import d4_workspaces as workspaces
from dev_acra_automation import _targets
from dev_acra_c_readiness import idle_or_safe_start
from dev_acra_c_review import read_db
from verdantrock_leads.api.auth import Principal
from verdantrock_leads.b2b_sources.acra.collection_plan import IndustryQuery
from verdantrock_leads.b2b_sources.acra.config import load_acra
from verdantrock_leads.b2b_sources.acra.identity_query import IdentityScope
from verdantrock_leads.b2b_sources.acra.isolated_candidates import CandidateStore
from verdantrock_leads.b2b_sources.acra.observed_stores import ObservedStoreSeal, describe
from verdantrock_leads.b2b_sources.acra.rights_revisions import RightsError
from verdantrock_leads.lead_collection.contracts import fingerprint, stable_id
from verdantrock_leads.worker.acra_quota import AcraCQuota, require_source_available
from verdantrock_leads.worker.collection_live import (CollectionRightsAccess, _verified_decision,
    approve_collection_rights, collection_terms, policy, standing_datasets)
from verdantrock_leads.worker.contracts import WorkerError
from verdantrock_leads.worker.observed_live import unfinished_execution
from verdantrock_leads.worker.runtime import Worker


KIND = 'acra_identity_execution_decision'
ACTION = 'acra_identity_execution_review'


def native_identity(directory, connection, operation, selection, dialog):
    from verdantrock_leads.worker.acra_identity_lookup import identity_execution_id, stage_identity

    if not isinstance(selection, dict) or set(selection)!={'uen','legal_name','code','side'}:
        raise WorkerError('authorization_scope')
    dataset=next(item for item in standing_datasets() if item.shard=='P')
    scope=IdentityScope(dataset=dataset, industry=IndustryQuery(code=selection['code'], side=selection['side']),
                        uen=selection['uen'], legal_name=selection['legal_name'])
    config=load_acra(Path(__file__).resolve().parents[1]/'config')
    operation=str(operation)
    scope_sha=fingerprint(scope.model_dump(mode='json'))
    with workspaces.file_lock(directory/'acra-c-pilot-readiness.lock'),idle_or_safe_start(directory,connection):
        owner, stores, registry, service=_targets(directory,connection)
        employee=owner.require_existing(connection)
        actor=Principal(employee_id=employee['id'],role='admin',countries=employee['value']['countries'])
        access=CollectionRightsAccess(registry)
        candidate=CandidateStore(stores['candidate'],require_revision=access.require,
            observed_seal=ObservedStoreSeal(registry.binding,describe(stores['candidate'],stores['protocol'],
                                                                      registry.binding['candidate_authority'])))
        execution=identity_execution_id(service.authority_id,operation)

        def current_owner(con):
            value=owner._current(con)
            return value if owner._reusable(con,value,connection,registry.clock()) else None

        def read_original(con):
            value, who=_verified_decision(con,registry.management,KIND,operation,ACTION)
            registry._verified(con,actor,current_owner)
            if who!=actor.employee_id or value['scope_sha256']!=scope_sha or value['binding']!=registry.binding:
                raise WorkerError('authorization_scope')
            return value

        with registry.management.connect() as con:
            if con.execute('SELECT 1 FROM objects WHERE kind=? AND natural_key=?',(KIND,operation)).fetchone():
                read_original(con)
                return result(service,candidate,execution)
        with read_db(service.path) as con:
            now=registry.clock()
            available=policy(registry)
            require_source_available(con,now)
            if unfinished_execution(con):raise WorkerError('unsafe_resume')
            if AcraCQuota(available).day_usage(con,now)[0]+2>available:
                raise WorkerError('request_budget')
        try:
            current=registry.for_dataset(dataset).require()
        except RightsError:
            current=None
        terms=collection_terms()
        if current and current.terms!=terms:
            raise WorkerError('source_rights')
        need_data_rights=not current or not current.permits(scope.industry)
        identity=scope.uen or scope.legal_name
        industry=f'{"主要" if scope.industry.side=="primary" else "次要"}行业 SSIC {scope.industry.code}'
        rights_text=(f'批准 P 分片的 {industry}、原九字段本机隔离使用权。' if need_data_rights else '沿用本机已批准的 P 数据权利。')
        if dialog(None,f'{rights_text}\n本次只核验 {identity}。最多 1 次 Metadata 和 1 次 Datastore Search，'
                   '限制 2 条以识别歧义，费用为零。仅保存获准的登记字段及摘要，用原保留规则。'
                   '正式线索、CRM 和自动采集开关均保持现有授权。', 'ACRA · P 分片精确身份核验',0x124)!=6:
            return dict(state='cancelled')
        owner._backup()
        if need_data_rights:
            data_operation=stable_id('acra-identity-data-right',registry.binding['workspace_id'],operation)
            approved=[*(current.approved_queries if current else ()),scope.industry]
            approve_collection_rights(registry,actor,data_operation,terms,[dataset],verify_owner=current_owner,
                standing_scope=True,queries_by_dataset={dataset.dataset_id:approved})
        rights=scope.require_data_rights(registry)
        now=registry.clock()
        approval=dict(operation_id=operation,owner_id=actor.employee_id,scope_sha256=scope_sha,
                      rights_revision=rights.revision_id,issued_at=now.isoformat(),
                      valid_until=min(now+timedelta(minutes=3),rights.review_expires_at).isoformat(),binding=registry.binding)

        def persist(con,_):
            registry._verified(con,actor,current_owner)
            for event in ('UPDATE','DELETE'):
                con.execute(f"""CREATE TRIGGER IF NOT EXISTS acra_identity_no_{event.lower()} BEFORE {event} ON objects
                    WHEN OLD.kind='{KIND}' BEGIN SELECT RAISE(ABORT,'immutable ACRA identity decision'); END""")
            row=registry.management._insert(con,KIND,actor.employee_id,approval,operation)
            return {'id':row['id'],**approval}

        registry.management._command(actor,operation,None,ACTION,None,approval,persist,admin=True)

        def verify(expected):
            with registry.management.connect() as con:
                if read_original(con)!=expected:
                    raise WorkerError('authorization_scope')

        if stage_identity(service,scope,registry,config,approval,verify,candidate.accept_identity)!=execution:
            raise WorkerError('authorization_scope')
        Worker(service,lease_seconds=90).run_once(execution_id=execution)
        return result(service,candidate,execution)


def result(service, candidate, execution):
    try:
        run=service.run(execution)
    except WorkerError as error:
        if error.code!='not_found':raise
        return dict(state='authorized_not_started',execution_id=execution,requests=0)
    receipt=candidate.receipt(execution)
    with read_db(service.path) as con:
        requests=con.execute('SELECT count(*) FROM provider_usage WHERE run_id=?',(execution,)).fetchone()[0]
    return dict(state=run['status'],execution_id=execution,requests=requests,
                records=receipt['candidate_count'] if receipt and receipt['committed'] else None,
                error=run.get('error_code') if run['status']!='completed' else None)
