"""Trusted bridge to the EXISTING ACRA version-binding/Filtered Download engine.

The offline transport remains the ordinary development default. The scoped
pilot transport requires a server-side Management decision and a targeted run.
"""
from dataclasses import dataclass
from datetime import datetime,timezone
import time
import hashlib
from io import BytesIO
import json
from pathlib import Path

from ..b2b_sources.acra.batch import BatchStore
from ..b2b_sources.acra.pinned_csv import PINNED_CSV_CODES
from ..b2b_sources.acra.pinned_csv_evidence import CleanupRejected, maintain_directory
from ..b2b_sources.acra.version_binding import execute_with_versions,binding_entry,version_result
from ..lead_collection.contracts import fingerprint,stable_id
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.service import LeadCollectionService
from .contracts import TaskSpec,WorkerError
from .provider_accounting import RequestAuthority
from .store import protect
from .acra_pilot import FilteredDownloadTransport, LIMITS


@dataclass
class _Response:
    status_code:int
    raw:BytesIO
    headers:dict
    def close(self):self.raw.close()
    def iter_content(self,chunk_size=65536):
        while chunk:=self.raw.read(chunk_size):yield chunk


class OfflineAcraTransport:
    """Preloaded bytes only, with no Session, sockets, credentials or callbacks."""
    def __init__(self,responses):
        self.calls=[];self.replace(responses)

    def replace(self,responses):
        prepared=[]
        for response in responses:
            code,content,*header = response
            if type(code) is not int or type(content) is not bytes or len(content)>2097152:
                raise WorkerError('invalid_input')
            if len(header)>1 or (header and not isinstance(header[0],str)):
                raise WorkerError('invalid_input')
            prepared.append((code,content,{'Content-Type':header[0]} if header else {}))
        self.responses=iter(prepared)

    def request(self,method,url,**kwargs):
        # The existing provider validates official endpoints/signed file origins.
        # No URLs, request headers, content or contacts are retained in this stub.
        if method!='GET':raise WorkerError('invalid_input')
        self.calls.append({'attempt':len(self.calls)+1,'synthetic':True})
        code,content,headers=next(self.responses)
        return _Response(code,BytesIO(content),headers)


class AcraProvider:
    def __init__(self,store,engine,legacy,config,*,transport):
        if type(transport) not in {OfflineAcraTransport,FilteredDownloadTransport}:raise WorkerError('real_network_disabled')
        self.store,self.engine,self.legacy,self.config,self.transport=store,engine,legacy,config,transport
        self.observed_pilot = None
        self.observed_rights_registry = None
        self.observed_store_seal = None
        self.database=Path(engine.url.database).resolve()
        for path in (store.path,self.database):protect(path)
        if store.path.resolve()==Path(config.database).resolve():raise WorkerError('protected_database')
        self.router=CountrySourceRouter(config._root,self.database)
        self.leads=LeadCollectionService(self.database,self.database.parent/'unused_osm.sqlite3',config_dir=config._root)

    def configure_observed_fixture(self, service, pilot, *, delay=None, rights_registry=None):
        from .observed_acra import ObservedPilot, register_fixture

        if type(self.transport) is not OfflineAcraTransport or type(pilot) is not ObservedPilot or pilot.live:
            raise WorkerError('real_network_disabled')
        previous = self.observed_pilot
        if previous is not None:
            status=service.run(previous.execution_id)['status']
            same_queued=previous==pilot and status=='queued'
            next_child=(previous.execution_id!=pilot.execution_id
                        and status in {'completed','failed','blocked','waiting'})
            if not (pilot.collection and previous.collection and (same_queued or next_child)):
                raise WorkerError('unsafe_resume')
        register_fixture(self,service,pilot)
        self.observed_pilot = pilot
        self.observed_delay = delay
        self.observed_rights_registry = rights_registry

    @property
    def permission_version(self):
        files={name:hashlib.sha256((self.config._root/name).read_bytes()).hexdigest()
            for name in ('lead_collection.yaml','acra.yaml','acra_batch.yaml','acra_ssic.yaml')}
        return fingerprint(dict(license=self.legacy.license_name,rights=self.legacy.rights.model_dump(mode='json'),
            config=self.config.model_dump(mode='json'),routing=self.router.config.model_dump(mode='json'),files=files))

    def validate(self,spec,worker_path):
        for path in (self.database,self.store.path,worker_path):protect(Path(path))
        if (type(self.transport) not in {OfflineAcraTransport,FilteredDownloadTransport} or spec.handler!='provider' or spec.provider!='sg_acra'
            or spec.acra_selection is None or spec.scope.country_code!='SG'
            or spec.scope.purposes!=['registry_identity']):raise WorkerError('real_network_disabled')
        selection=spec.acra_selection;dataset=self.store.dataset(selection.shard)
        if type(self.transport) is FilteredDownloadTransport:
            from .acra_pilot import DATASET_ID
            permitted=(self.transport.approval.selection.exact_selection if self.transport.collection
                       else ('C',DATASET_ID,'primary','23951'))
            if (selection.shard,selection.dataset_id,selection.side,selection.code)!=permitted or spec.limits.max_cost_usd!=0:
                raise WorkerError('authorization_scope')
        observed=type(self.transport) is FilteredDownloadTransport and self.transport.observed
        pinned=type(self.transport) is FilteredDownloadTransport and self.transport.pinned
        origin='official_page' if pinned or observed else 'official_api'
        if (selection.dataset_id!=dataset['dataset_id'] or dataset['origin']!=origin
            or dataset['status'] in {'retired','not_in_latest_catalog'}):raise WorkerError('authorization_scope')
        from ..b2b_sources.acra.batch import rules
        rule=rules(self.config).get(selection.code)
        expected_industry=rule.industry if rule else None
        if expected_industry is None and type(self.transport) is OfflineAcraTransport and dataset['synthetic']:
            from ..b2b_sources.acra.collection_plan import EXTRA_INDUSTRY_IDS

            expected_industry=EXTRA_INDUSTRY_IDS.get(selection.code)
        if not expected_industry or spec.scope.industries!=[expected_industry]:raise WorkerError('authorization_scope')
        region=self.router.config.regions.get(spec.scope.region)
        route=self.router.config.providers.get('sg_acra')
        if (not region or region.country_code!='SG' or not route or not route.enabled or route.terms_review!='permitted'
            or 'registry_identity' not in route.capabilities):raise WorkerError('source_rights')
        policy=('commercial_internal','b2b_prospecting','retention') if observed else (
            'commercial_internal','b2b_prospecting','crm_storage','retention')
        if not all(getattr(self.legacy.rights,k)=='permitted' for k in policy):
            raise WorkerError('source_rights')
        if spec.limits.max_requests>6 or spec.limits.max_records>20:raise WorkerError('resource_limit')
        if len({Path(worker_path).resolve(),self.store.path.resolve(),self.database})!=3:raise WorkerError('protected_database')

    def execute(self,context):
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        if self.observed_pilot is not None:
            from .observed_acra import ObservedExecution
            return ObservedExecution(self, context).execute()
        if type(self.transport) is FilteredDownloadTransport and self.transport.observed:
            raise WorkerError('real_network_disabled')
        service=context.service;identity=context.execution_id
        pilot=type(self.transport) is FilteredDownloadTransport
        pinned=pilot and self.transport.pinned
        synthetic=self.transport.synthetic if pilot else True
        if pilot:self.transport.bind(context)
        if pinned:
            try:
                maintain_directory(self.store.path,execution_id=identity)
            except CleanupRejected as error:
                return ResultEnvelope('blocked',0,synthetic=synthetic,error_code=error.code)
        child='acra_batch_worker_'+stable_id('acra-delegation',service.authority_id,identity)
        binding_hash=fingerprint(dict(worker_authority=service.authority_id,run=identity,
            scope_hash=context.run['scope_hash'],batch_path=str(self.store.path.resolve()),business_path=str(self.database)))
        with service.store.connect(True) as con:
            previous=con.execute('SELECT * FROM worker_provider_runs WHERE run_id=?',(identity,)).fetchone()
            if previous and previous['binding_hash']!=binding_hash:raise WorkerError('authorization_scope')
            if previous and previous['result_json']:
                return ResultEnvelope(**json.loads(previous['result_json']))
            con.execute('INSERT OR IGNORE INTO worker_provider_runs(run_id,child_authorization_id,binding_hash) VALUES(?,?,?)',
                (identity,child,binding_hash))
        authority=RequestAuthority(context,self.store,child)
        delegated=BatchStore(self.store.path)
        delegated.request_authority=authority
        request_cap=5 if pinned else spec.limits.max_requests
        config=self.config.model_copy(update=dict(max_tasks=1,max_requests=request_cap,
            max_polls_per_task=2,max_download_bytes=spec.limits.max_bytes,max_records_per_task=spec.limits.max_records,
            min_interval_seconds=LIMITS['interval_seconds'] if pilot else self.config.min_interval_seconds))
        issued=datetime.fromisoformat(context.run['created_at'])
        auth=dict(kind='acra_versions_v1',authorization_id=child,
            execution_id=stable_id('acra-c-download-protocol-view',identity) if pinned else identity,actor='worker-delegation',
            reference='Non-spendable delegated protocol view; Worker UsageLedger is the sole spending authority.',
            issued_at=issued,selections=[spec.acra_selection.model_dump()],maximum_requests=request_cap,
            maximum_requests_per_task=min(6,request_cap),maximum_polls_per_task=2,
            maximum_download_bytes=spec.limits.max_bytes,maximum_records_per_task=spec.limits.max_records,
            ssic_version=config.ssic_version,rule_version=config.rule_version,entity_type='Local Company',active_only=True)
        if pilot:auth['live_company_only']=True

        def wait(seconds):
            context.check()
            if not synthetic:time.sleep(seconds)
            context.check()
        try:
            entry=binding_entry(delegated,child)
            if entry and entry['phase']=='waiting':
                # The bounded poll allocation is already consumed, not renewed by
                # resuming the Worker or by creating another task identifier.
                return ResultEnvelope('waiting',0,error_code='waiting')
            if entry and entry['phase']!='authorized':raise WorkerError('unsafe_resume')
            result=execute_with_versions(delegated,self.engine,self.legacy,config,auth,
                session=self.transport,sleeper=wait,synthetic=synthetic)
            states=[o['status'] for o in result['outcomes']]
            error=result.get('error_code') or next((o.get('error_code') for o in result['outcomes'] if o.get('error_code')),None)
            if result['phase']=='failed' and not error:error='provider_error'
            with service.store.connect() as con:
                saved=con.execute('SELECT last_error FROM worker_provider_runs WHERE run_id=?',(identity,)).fetchone()[0]
            if saved:error=saved
            if error in {'source_version_or_schema_changed','source_version_changed_replan'}:error='source_version_changed'
            if error in {'grant_request_limit','task_request_limit','grant_poll_limit','request_limit'}:error='request_budget'
            state=('blocked' if error else 'waiting' if result['phase']=='waiting' else 'partial' if 'partial' in states
                else 'skip_unchanged' if states and all(o.get('resume_skipped') for o in result['outcomes']) else 'completed')
            if (error and not (pinned and error in PINNED_CSV_CODES)
                    and error not in {'request_budget','source_version_changed','authorization_revoked','authorization_expired',
                        'source_rights','lease_lost','cancelled','plan_paused','scope_changed','task_timeout','unsafe_resume'}):
                error='provider_error'
            count=sum(o.get('csv_records',0) for o in result['outcomes'] if not o.get('resume_skipped'))
            snapshot=(result['snapshots'][0]['initial'] or {}) if result['snapshots'] else {}
            version=snapshot.get('binding_sha256') or snapshot.get('source_version')
            if version:context.lock_version(version)
            value=ResultEnvelope(state,count,synthetic=synthetic,error_code=error)
            # Waiting has a durable initiation but no completed business receipt.
            if state=='waiting':authority.settle(terminal=True)
            else:authority.commit_result(value.__dict__,count)
            return value
        except WorkerError as error:
            authority.error(error.code);raise


class ProviderRegistry:
    """Closed server composition root: one admitted protocol, no plugin/module strings."""
    def __init__(self,adapter):
        if type(adapter) is not AcraProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter

    @classmethod
    def for_acra_c_pilot(cls, store, engine, legacy, config, approval, *, offline=None):
        transport=FilteredDownloadTransport(approval,offline=offline)
        return cls(AcraProvider(store,engine,legacy,config,transport=transport))

    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
