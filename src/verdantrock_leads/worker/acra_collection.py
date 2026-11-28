"""Serial synthetic batch execution on the existing directed Worker."""
from datetime import datetime, timedelta
from uuid import UUID

from ..b2b_sources.acra.batch import rules
from ..b2b_sources.acra.collection_plan import (
    BatchLimits, BatchSelection, CollectionExecutionScope, EXTRA_INDUSTRY_IDS, preview,
)
from ..b2b_sources.acra.isolated_candidates import CandidateStore
from ..lead_collection.contracts import stable_id
from .acra_provider import OfflineAcraTransport
from .acra_quota import AcraCQuota
from .contracts import StandingAuthorization, TaskSpec, WorkerError, task_hash
from .observed_acra import ObservedPilot
from .runtime import Worker
from .store import ROOT


SOURCE_STOPS = {'api_http_error', 'rate_limit_busy', 'network_error', 'unsafe_resume'}


class AcraCollectionFixture:
    """The fixture assembly owns no socket, scheduling service or separate ledger."""

    def __init__(self, service, plan, spec: TaskSpec, profiles, *, delay):
        self.service = service
        self.adapter = getattr(service.provider_registry, 'adapter', None)
        if (self.adapter is None or type(self.adapter.transport) is not OfflineAcraTransport
                or service.path.resolve().is_relative_to((ROOT / 'data').resolve())
                or service.path.resolve().parent != self.adapter.store.path.resolve().parent
                or self.adapter.database.parent != service.path.resolve().parent):
            raise WorkerError('real_network_disabled')
        self.store = CandidateStore(self.adapter.database, clock=service.clock)
        if not self.store.installed():
            raise WorkerError('authorization_scope')
        scope = plan['scope']
        self.limits = BatchLimits.model_validate(scope['limits'])
        selection = BatchSelection(shards=list(dict.fromkeys(t['shard'] for t in plan['tasks'])),
                                   codes=scope['codes'], match='either' if len(scope['sides']) == 2 else scope['sides'][0])
        if plan != preview(self.adapter.config._root, selection, self.limits, UUID(plan['batch_id'])):
            raise WorkerError('authorization_scope')
        self.plan, self.spec, self.profiles, self.delay = plan, spec, profiles, delay

    def _ids(self, child):
        operation = child['execution_id']
        plan = stable_id('acra-fixture-plan', self.service.authority_id, operation)
        execution = stable_id('worker_execution', self.service.authority_id, plan, 'manual:'+operation)
        return plan, operation, execution

    def _existing(self, identity):
        try:
            return self.service.run(identity)
        except WorkerError as error:
            if error.code != 'not_found':
                raise
            return None

    def summary(self):
        rows = []
        for item in self.plan['tasks']:
            _, _, identity = self._ids(item)
            actual = self._existing(identity)
            accounting = (self.service.provider_status(identity) or {}) if actual else {}
            receipt = self.store.receipt(identity)
            persisted = receipt.get('quality', {}) if receipt else {}
            rows.append({**item, 'worker_execution_id': identity if actual else None,
                         'status': actual['status'] if actual else item['status'],
                         'error_code': accounting.get('last_error') or (actual or {}).get('error_code'),
                         'requests': accounting.get('canonical_reservations',0),
                         'settled': accounting.get('settled_calls',0),
                         'candidate_receipt_committed': bool(receipt and receipt['committed']),
                         'observations': receipt['candidate_count'] if receipt else 0, **persisted})
        completed = {r['shard'] for r in rows if all(x['status']=='completed' for x in rows if x['shard']==r['shard'])}
        statuses = {r['status'] for r in rows}
        stop = any(r['status']=='needs_reconciliation' or r['error_code'] in SOURCE_STOPS for r in rows)
        return dict(batch_id=self.plan['batch_id'], rows=rows, state_counts={k:sum(r['status']==k for r in rows)
                   for k in sorted(statuses)}, completed_shards=sorted(completed), stop_required=stop,
                   requests=sum(r['requests'] for r in rows), synthetic=True, national_recall='unknown',
                   quality={k:sum(r.get(k,0) for r in rows) for k in ('observations','new','duplicate','conflict','updated')})

    def run_next(self, response_factory, *, paused=False, stop_requested=False):
        progress = self.summary()
        if paused or stop_requested or progress['stop_required']:
            return None
        if any(row['status']=='running' for row in progress['rows']):
            return None
        child = next((row for row in progress['rows'] if row['status'] in {'queued','planned'}),None)
        if child is None:
            return None
        with self.service.store.connect() as con:
            used,_=AcraCQuota(self.limits.requests_per_day).day_usage(con,self.service.clock())
        remaining=min(self.limits.requests_per_day-used,self.limits.requests_per_batch-progress['requests'],
                      self.limits.requests_per_shard-sum(row['requests'] for row in progress['rows']
                                                       if row['shard']==child['shard']))
        if remaining < self.limits.per_task:
            return None
        profile = self.profiles.get(child['shard'])
        if not profile or profile.dataset_id!=child['dataset_id']:
            raise WorkerError('authorization_scope')
        plan_id, operation, execution_id = self._ids(child)
        rule=rules(self.adapter.config).get(child['code'])
        industry=rule.industry if rule else EXTRA_INDUSTRY_IDS[child['code']]
        spec_data=self.spec.model_dump(mode='json')
        spec_data['scope']['industries']=[industry]
        spec_data['acra_selection']={key:child[key] for key in ('shard','dataset_id','side','code')}
        spec_data['limits'].update(max_requests=6,max_records=self.limits.records_per_task,
                                   max_bytes=self.limits.bytes_per_file,max_cost_usd='0')
        spec=TaskSpec.model_validate(spec_data)
        service=self.service
        now=service.clock()
        rights=CollectionExecutionScope(batch_id=self.plan['batch_id'],batch_scope_sha256=self.plan['scope_sha256'],
            planned_child_id=operation,schema_profile=profile,side=child['side'],code=child['code'],
            rights_evidence='isolated_synthetic_test',maximum_records=self.limits.records_per_task,
            fixture_daily_budget=self.limits.requests_per_day)
        grant_id='m2_fixture_'+stable_id('acra-fixture-auth', service.authority_id, operation)
        service._provider_gate(spec)
        with service.store.queue_write('configure') as con:
            existing=con.execute('SELECT scope_hash,authorization_id FROM worker_plans WHERE id=?',(plan_id,)).fetchone()
            if existing is None:
                service._insert_plan(con,spec,True,identity=plan_id)
            elif existing[0]!=task_hash(spec) or existing[1] not in (None,grant_id):
                raise WorkerError('authorization_scope')
        if existing is None or existing[1] is None:
            grant=StandingAuthorization(authorization_id=grant_id,authority_id=service.authority_id,
                scope_hash=task_hash(spec),valid_from=now,valid_until=now+timedelta(hours=2),minimum_interval_seconds=13,
                maximum_runs=1,maximum_requests=6,maximum_requests_per_run=6,maximum_requests_per_day=6,
                maximum_cost_microusd=0,license_version=self.adapter.permission_version,actor='ACRA offline fixture',
                reference='Single synthetic collection child')
            service.install_authorization(grant)
            service.bind_authorization(plan_id,grant.authorization_id)
        run=service.trigger(plan_id,operation)
        if run['execution_id']!=execution_id or run['status']!='queued':
            raise WorkerError('unsafe_resume')
        pilot=ObservedPilot.for_fixture(service,run,operation,self.adapter.legacy,
                                        expires_at=datetime.fromisoformat(run['created_at'])+timedelta(hours=1),
                                        collection=rights)
        self.adapter.configure_observed_fixture(service,pilot,delay=self.delay)
        self.adapter.transport.replace(response_factory(child, profile))
        Worker(service,lease_seconds=90).run_once(execution_id=execution_id)
        return service.run(execution_id)
