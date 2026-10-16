"""Versioned configuration publication and non-production authority handoff.

Management keeps immutable business snapshots/outbox receipts, not spend tokens.
Root plan/grant mutations are idempotent transactions in the owning M2 database.
"""
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from pydantic import Field

from ..api.auth import ApiError
from ..b2b_sources.acra.version_binding import FixedSelection
from ..b2b_sources.models import SafeModel
from ..lead_collection.contracts import CollectionScope, PlanLimits, fingerprint, stable_id
from ..worker.contracts import StandingAuthorization, TaskSpec, WorkerError, task_hash


class ConfigRef(SafeModel):
    id: UUID
    revision: str = Field(pattern=r'^\d+$')


class PublicationDraft(SafeModel):
    configurations: list[ConfigRef] = Field(min_length=6,max_length=20)
    authorization_request_id: UUID
    selection: FixedSelection
    limits: PlanLimits


class PublicationDecision(SafeModel):
    action: str = Field(pattern=r'^(approve|reject)$')
    reason: str = Field(min_length=10,max_length=500)


class PublicationService:
    """Closed isolated composition: booleans cannot turn this into a live issuer."""
    def __init__(self,management,worker,*,isolated_root):
        from ..worker.acra_provider import AcraProvider,OfflineAcraTransport,ProviderRegistry
        root=Path(isolated_root).resolve()
        if (type(worker.provider_registry) is not ProviderRegistry or
            type(worker.provider_registry.adapter) is not AcraProvider or
            type(worker.provider_registry.adapter.transport) is not OfflineAcraTransport):
            raise ApiError('real_network_disabled',403)
        adapter=worker.provider_registry.adapter
        for path in (management.path,worker.path,adapter.database,adapter.store.path):
            if not path.resolve().is_relative_to(root): raise ApiError('isolated_management_required',403)
        if len({p.resolve() for p in (management.path,worker.path,adapter.database,adapter.store.path)})!=4:
            raise ApiError('protected_database',403)
        self.management,self.worker,self.adapter,self.root=management,worker,adapter,root
        if management.list('lifecycle_recovery',limit=1)['items']:
            raise ApiError('management_recovery_required',403)

    def _request(self,con,identity,actor):
        row=self.management.get(str(identity),con=con)
        if row['kind']!='authorization_request' or row['value']['status']!='approved_non_executable':
            raise ApiError('business_approval_required',403)
        request=row['value']['request']
        if request['scope']['country_code'] not in actor.countries: raise ApiError('scope_forbidden',403)
        now=self.worker.clock()
        if not datetime.fromisoformat(request['valid_from'])<=now<datetime.fromisoformat(request['valid_until']):
            raise ApiError('authorization_expired',403)
        return row,request

    def _compile(self,con,draft,actor):
        configs=[];by_kind={};keywords=[]
        for ref in draft.configurations:
            row=self.management.get(str(ref.id),con=con)
            if not row['kind'].startswith('configuration:'): raise ApiError('invalid_input',422)
            if row['revision']!=ref.revision: raise ApiError('configuration_changed',409)
            kind=row['kind'].split(':',1)[1]
            if kind in by_kind and kind!='keyword': raise ApiError('duplicate_configuration_kind',422)
            if not row['value']['enabled']: raise ApiError('configuration_disabled',403)
            configs.append(row);by_kind[kind]=row['value']
            if kind=='keyword':keywords.append(row['value'])
        if not {'country','region','industry','search_rule','provider','execution_policy'}<=set(by_kind):
            raise ApiError('configuration_incomplete',422)
        country,region,industry,rule,provider,policy=(by_kind[k] for k in
            ('country','region','industry','search_rule','provider','execution_policy'))
        code=country['code'];key=region['key'];industry_key=industry['key']
        if code not in actor.countries: raise ApiError('scope_forbidden',403)
        if any(v['country_code']!=code for v in (region,rule,provider,policy)) or any(
            v['region']!=key or v['industry']!=industry_key for v in (rule,policy)):
            raise ApiError('configuration_scope',422)
        if rule['providers']!=['sg_acra'] or provider['provider']!='sg_acra' or provider['purposes']!=['registry_identity']:
            raise ApiError('provider_not_admitted',403)
        if provider.get('region') not in {None,key} or provider.get('industry') not in {None,industry_key}:
            raise ApiError('configuration_scope',422)
        if policy['daily_runs']!=1: raise ApiError('unsupported_daily_frequency',422)
        verified_region=self.adapter.router.config.regions.get(key)
        if (not verified_region or verified_region.country_code!=code or
                tuple(region.get('bbox') or ())!=tuple(verified_region.bbox)):
            raise ApiError('geography_evidence_required',403)
        if any(v['country_code']!=code or v['industry']!=industry_key for v in keywords):
            raise ApiError('configuration_scope',422)
        if len({v['language'] for v in keywords})!=len(keywords):raise ApiError('duplicate_keyword_language',422)
        scope=CollectionScope(country_code=code,region=key,industries=[industry_key],providers=['sg_acra'],purposes=['registry_identity'])
        spec=TaskSpec(scope=scope,provider='sg_acra',handler='provider',schedule=policy['schedule'],
            limits=draft.limits,acra_selection=draft.selection)
        permission=self.worker.publication_gate(spec)
        router=self.adapter.router.plan(scope,limits=draft.limits).model_dump(mode='json')
        for task in router['tasks']:
            # M1's existing-record reader may legitimately have no data before
            # the first provider run. Preserve this read-phase diagnostic; the
            # independent M2 provider/rights gate above controls collection.
            if set(task['blocked_reasons'])-{'no_existing_registry_candidates'}:
                raise ApiError('source_rights',403)
            task.update(priority=provider['priority'],priority_rule='published_configuration')
        approval,request=self._request(con,draft.authorization_request_id,actor)
        if request['scope']!=scope.model_dump(mode='json'): raise ApiError('authorization_scope',403)
        period=policy['schedule']['every_days']*86400
        if (draft.limits.max_requests>policy['requests_per_run'] or
            policy['requests_per_run']>policy['requests_per_day'] or
            policy['requests_per_day']>request['maximum_daily_requests'] or
            draft.limits.max_requests>request['maximum_requests'] or
            policy['budget_microusd']>request['maximum_cost_microusd'] or
            draft.limits.max_cost_usd*1000000>policy['budget_microusd'] or
            period<request['minimum_interval_seconds']): raise ApiError('authorization_scope',403)
        if request['source_version']!='discover_then_lock' and len(request['source_version'])>100:
            raise ApiError('invalid_source_version',422)
        return dict(configurations=[dict(id=r['id'],revision=r['revision'],kind=r['kind'],value=r['value']) for r in configs],
            authorization_request_id=approval['id'],approval_revision=approval['revision'],
            request=request,router_snapshot=router,worker_spec=spec.model_dump(mode='json'),
            worker_scope_hash=task_hash(spec),source_permission_version=permission,
            configuration_hash=fingerprint({r['id']:dict(revision=r['revision'],value=r['value']) for r in configs}),
            execution_mode='isolated_acra_protocol',real_network_enabled=False)

    def draft(self,actor,key,body):
        if actor.role not in {'admin','researcher'}: raise ApiError('forbidden',403)
        def work(con,row):
            return self.management._insert(con,'publication',actor.employee_id,
                dict(status='draft',draft=body.model_dump(mode='json'),snapshot=None))
        return self.management._command(actor,key,None,'publication_draft',None,body.model_dump(mode='json'),work)

    def validate(self,actor,key,identity,revision):
        def work(con,row):
            self._visible(row,actor)
            if row['value']['status'] not in {'draft','validated'}: raise ApiError('invalid_transition',409)
            snapshot=self._compile(con,PublicationDraft.model_validate(row['value']['draft']),actor)
            value=dict(row['value'],status='validated',snapshot=snapshot,snapshot_hash=fingerprint(snapshot))
            return self.management._update(con,row,value)
        return self.management._command(actor,key,revision,'publication_validate',identity,{},work)

    def decide(self,actor,key,identity,revision,action,reason):
        body=PublicationDecision(action=action,reason=reason)
        def work(con,row):
            self._visible(row,actor)
            if row['owner']==actor.employee_id: raise ApiError('self_approval_denied',403)
            if row['value']['status']!='validated': raise ApiError('invalid_transition',409)
            current=self._compile(con,PublicationDraft.model_validate(row['value']['draft']),actor)
            if fingerprint(current)!=row['value']['snapshot_hash']: raise ApiError('configuration_changed',409)
            return self.management._update(con,row,dict(row['value'],status='approved' if action=='approve' else 'rejected',
                reviewer=actor.employee_id,reason=reason))
        return self.management._command(actor,key,revision,'publication_decision',identity,body.model_dump(),work,admin=True)

    @staticmethod
    def _visible(row,actor):
        if row['kind']!='publication' or actor.role!='admin' and row['owner']!=actor.employee_id:
            raise ApiError('not_found',404)

    def read(self,actor,identity):
        row=self.management.get(identity);self._visible(row,actor)
        if row['value'].get('snapshot') and row['value']['snapshot']['worker_spec']['scope']['country_code'] not in actor.countries:
            raise ApiError('scope_forbidden',403)
        gate=dict(state='not_authorized',synthetic=True,real_network_enabled=False,budget_authority='lead-worker.v1')
        if row['value'].get('authority_link_id'):
            link=self.management.get(row['value']['authority_link_id']);identity=link['value']['grant']['authorization_id']
            try:
                grant=self.worker.authorization(identity)
                gate.update(authorization_id=identity,authority_id=self.worker.authority_id,
                    state='revoked' if grant['revoked'] else 'bound' if row['value'].get('handoff') else 'needs_reconciliation',
                    budget=self.worker.budget(identity))
                if not grant['revoked'] and any(r['status']=='needs_reconciliation' or r.get('external_pending') for r in
                        self.worker.history(row['value']['worker_plan_id'])):
                    gate['state']='needs_reconciliation'
            except WorkerError as exc:
                if exc.code!='not_found':raise
                gate['state']='needs_reconciliation'
        return dict(row,execution_gate=gate)

    def publish(self,actor,key,identity,revision):
        def intent(con,row):
            self._visible(row,actor)
            if row['value']['status'] in {'published','publishing'}: return row
            if row['value']['status']!='approved': raise ApiError('invalid_transition',409)
            snapshot=self._compile(con,PublicationDraft.model_validate(row['value']['draft']),actor)
            if fingerprint(snapshot)!=row['value']['snapshot_hash']: raise ApiError('configuration_changed',409)
            return self.management._update(con,row,dict(row['value'],status='publishing',publisher=actor.employee_id,
                root_operation='m32-plan-'+row['id']))
        self.management._command(actor,key,revision,'publication_publish_intent',identity,{},intent,admin=True)
        return self.reconcile(actor,identity)

    def reconcile(self,actor,identity):
        with self.management.connect() as con: self.management._actor(con,actor,admin=True)
        row=self.read(actor,identity);value=row['value']
        if value['status']=='published': return row
        if value['status']!='publishing': raise ApiError('invalid_transition',409)
        snapshot=value['snapshot'];spec=TaskSpec.model_validate(snapshot['worker_spec'])
        if self.worker.publication_gate(spec)!=snapshot['source_permission_version']: raise ApiError('source_rights',403)
        with self.management.connect() as con: self._request(con,snapshot['authorization_request_id'],actor)
        result=self.worker.management_command(operation_id=value['root_operation'],actor=value['publisher'],
            command='create',payload=snapshot['worker_spec'])
        plan=result['result']
        if plan['scope_hash']!=snapshot['worker_scope_hash']: raise ApiError('authority_mismatch',409)
        def finish(con,current):
            return self.management._update(con,current,dict(current['value'],status='published',worker_plan_id=plan['plan_id']))
        return self.management._command(actor,'m32-plan-finish-'+identity,row['revision'],'publication_published',identity,
            dict(plan_id=plan['plan_id']),finish,admin=True)

    def _grant(self,row,request):
        snapshot=row['value']['snapshot'];policy=next(r['value'] for r in snapshot['configurations'] if r['kind']=='configuration:execution_policy')
        interval=max(request['minimum_interval_seconds'],policy['schedule']['every_days']*86400)
        begin=datetime.fromisoformat(request['valid_from']);end=datetime.fromisoformat(request['valid_until'])
        return StandingAuthorization(authorization_id='m2_fixture_'+stable_id('m32-approved-request',self.worker.authority_id,snapshot['authorization_request_id']),
            authority_id=self.worker.authority_id,scope_hash=snapshot['worker_scope_hash'],valid_from=begin,valid_until=end,
            minimum_interval_seconds=interval,maximum_runs=1 if request['kind']=='one_time' else min(100000,int((end-begin).total_seconds()//interval)+1),
            maximum_requests=request['maximum_requests'],maximum_requests_per_run=policy['requests_per_run'],
            maximum_requests_per_day=policy['requests_per_day'],maximum_cost_microusd=policy['budget_microusd'],
            license_version=snapshot['source_permission_version'],version_policy='discover_then_lock' if request['source_version']=='discover_then_lock' else 'pinned',
            pinned_version=None if request['source_version']=='discover_then_lock' else request['source_version'],
            actor=row['value']['publisher'],reference='M3.2 isolated approved business request; no live execution rights')

    def handoff(self,actor,key,identity,revision):
        row=self.read(actor,identity);v=row['value']
        if v['status']!='published': raise ApiError('publication_required',403)
        snapshot=v['snapshot'];request_id=snapshot['authorization_request_id']
        def intent(con,current):
            _,request=self._request(con,request_id,actor)
            if fingerprint(request)!=fingerprint(snapshot['request']): raise ApiError('authorization_scope',403)
            if self.worker.publication_gate(TaskSpec.model_validate(snapshot['worker_spec']))!=snapshot['source_permission_version']:
                raise ApiError('source_rights',403)
            old=con.execute("SELECT * FROM objects WHERE kind='authority_link' AND natural_key=?",(request_id,)).fetchone()
            if old:
                link=self.management._row(old)
                if link['value']['publication_id']!=identity: raise ApiError('approval_already_bound',409)
            else:
                link=self.management._insert(con,'authority_link',actor.employee_id,dict(publication_id=identity,
                    request_id=request_id,root_operation='m32-bind-'+request_id,grant=self._grant(current,request).model_dump(mode='json')),request_id)
            return self.management._update(con,current,dict(current['value'],authority_link_id=link['id']))
        self.management._command(actor,key,revision,'handoff_intent',identity,{},intent,admin=True)
        current=self.management.get(identity);link=self.management.get(current['value']['authority_link_id']);lv=link['value']
        if current['value'].get('handoff'):
            with self.management.connect() as con: self._request(con,request_id,actor)
            if self.worker.authorization(lv['grant']['authorization_id'])['revoked']: raise ApiError('authorization_revoked',403)
            return current
        result=self.worker.publication_authority_command(operation_id=lv['root_operation'],actor=link['owner'],action='bind',
            plan_id=v['worker_plan_id'],scope_hash=snapshot['worker_scope_hash'],grant=lv['grant'])
        if self.worker.authorization(result['authorization_id'])['revoked']: raise ApiError('authorization_revoked',403)
        def finish(con,record):
            return self.management._update(con,record,dict(record['value'],handoff=result))
        return self.management._command(actor,'m32-bind-finish-'+identity,current['revision'],'handoff_bound',identity,result,finish,admin=True)

    def revoke_request(self,actor,key,identity,revision,body):
        # Root first. A metadata write failure can leave the UI stale but never
        # leaves a supposedly revoked canonical grant spending more quota.
        with self.management.connect() as con:
            self.management._actor(con,actor,admin=True)
            prior=con.execute('SELECT 1 FROM commands WHERE actor=? AND operation_id=?',(actor.employee_id,key)).fetchone()
            request=self.management.get(identity,con=con)
            if not prior and request['revision']!=revision: raise ApiError('revision_conflict',409)
            linked=con.execute("SELECT * FROM objects WHERE kind='authority_link' AND natural_key=?",(identity,)).fetchone()
        if prior: return self.management.decision(actor,key,revision,identity,body)
        if linked:
            link=self.management._row(linked);publication=self.management.get(link['value']['publication_id']);v=publication['value']
            operation='m32-revoke-'+identity
            canonical=self.worker.application_receipt(operation)
            if not canonical:
                self.worker.publication_authority_command(operation_id=operation,actor=actor.employee_id,action='revoke',
                    plan_id=v['worker_plan_id'],scope_hash=v['snapshot']['worker_scope_hash'],authorization_id=link['value']['grant']['authorization_id'],
                    grant=link['value']['grant'])
            elif (canonical.get('status')!='revoked' or
                    canonical.get('authorization_id')!=link['value']['grant']['authorization_id']):
                raise ApiError('authority_mismatch',409)
        return self.management.decision(actor,key,revision,identity,body)
