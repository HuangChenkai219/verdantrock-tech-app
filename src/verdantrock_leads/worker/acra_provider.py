"""Trusted bridge to the EXISTING ACRA version-binding/Filtered Download engine.

Only inert OfflineAcraTransport is admitted in M2.1. There is no live transport
factory or production authorization issuer; booleans and HTTP inputs cannot
turn this bridge into a network client.
"""
from dataclasses import dataclass
from datetime import datetime,timezone
import hashlib
from io import BytesIO
import json
from pathlib import Path

from ..b2b_sources.acra.batch import BatchStore
from ..b2b_sources.acra.version_binding import execute_with_versions,binding_entry,version_result
from ..lead_collection.contracts import fingerprint,stable_id
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.service import LeadCollectionService
from .contracts import TaskSpec,WorkerError
from .provider_accounting import RequestAuthority
from .store import protect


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
        for code,content in responses:
            if type(code) is not int or type(content) is not bytes or len(content)>2097152:
                raise WorkerError('invalid_input')
            prepared.append((code,content))
        self.responses=iter(prepared)

    def request(self,method,url,**kwargs):
        # The existing provider validates official endpoints/signed file origins.
        # No URLs, request headers, content or contacts are retained in this stub.
        if method!='GET':raise WorkerError('invalid_input')
        self.calls.append({'attempt':len(self.calls)+1,'synthetic':True})
        code,content=next(self.responses)
        return _Response(code,BytesIO(content),{})


class AcraProvider:
    def __init__(self,store,engine,legacy,config,*,transport):
        if type(transport) is not OfflineAcraTransport:raise WorkerError('real_network_disabled')
        self.store,self.engine,self.legacy,self.config,self.transport=store,engine,legacy,config,transport
        self.database=Path(engine.url.database).resolve()
        for path in (store.path,self.database):protect(path)
        if store.path.resolve()==Path(config.database).resolve():raise WorkerError('protected_database')
        self.router=CountrySourceRouter(config._root,self.database)
        self.leads=LeadCollectionService(self.database,self.database.parent/'unused_osm.sqlite3',config_dir=config._root)

    @property
    def permission_version(self):
        files={name:hashlib.sha256((self.config._root/name).read_bytes()).hexdigest()
            for name in ('lead_collection.yaml','acra.yaml','acra_batch.yaml','acra_ssic.yaml')}
        return fingerprint(dict(license=self.legacy.license_name,rights=self.legacy.rights.model_dump(mode='json'),
            config=self.config.model_dump(mode='json'),routing=self.router.config.model_dump(mode='json'),files=files))

    def validate(self,spec,worker_path):
        for path in (self.database,self.store.path,worker_path):protect(Path(path))
        if (type(self.transport) is not OfflineAcraTransport or spec.handler!='provider' or spec.provider!='sg_acra'
            or spec.acra_selection is None or spec.scope.country_code!='SG'
            or spec.scope.purposes!=['registry_identity']):raise WorkerError('real_network_disabled')
        selection=spec.acra_selection;dataset=self.store.dataset(selection.shard)
        if (selection.dataset_id!=dataset['dataset_id'] or dataset['origin']!='official_api'
            or dataset['status'] in {'retired','not_in_latest_catalog'}):raise WorkerError('authorization_scope')
        from ..b2b_sources.acra.batch import rules
        rule=rules(self.config).get(selection.code)
        if not rule or spec.scope.industries!=[rule.industry]:raise WorkerError('authorization_scope')
        region=self.router.config.regions.get(spec.scope.region)
        route=self.router.config.providers.get('sg_acra')
        if (not region or region.country_code!='SG' or not route or not route.enabled or route.terms_review!='permitted'
            or 'registry_identity' not in route.capabilities):raise WorkerError('source_rights')
        if not all(getattr(self.legacy.rights,k)=='permitted' for k in
            ('commercial_internal','b2b_prospecting','crm_storage','retention')):raise WorkerError('source_rights')
        if spec.limits.max_requests>6 or spec.limits.max_records>20:raise WorkerError('resource_limit')
        if len({Path(worker_path).resolve(),self.store.path.resolve(),self.database})!=3:raise WorkerError('protected_database')

    def execute(self,context):
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        service=context.service;identity=context.execution_id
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
        config=self.config.model_copy(update=dict(max_tasks=1,max_requests=spec.limits.max_requests,
            max_polls_per_task=2,max_download_bytes=spec.limits.max_bytes,max_records_per_task=spec.limits.max_records))
        issued=datetime.fromisoformat(context.run['created_at'])
        auth=dict(kind='acra_versions_v1',authorization_id=child,execution_id=identity,actor='worker-delegation',
            reference='Non-spendable delegated protocol view; Worker UsageLedger is the sole spending authority.',
            issued_at=issued,selections=[spec.acra_selection.model_dump()],maximum_requests=spec.limits.max_requests,
            maximum_requests_per_task=min(6,spec.limits.max_requests),maximum_polls_per_task=2,
            maximum_download_bytes=spec.limits.max_bytes,maximum_records_per_task=spec.limits.max_records,
            ssic_version=config.ssic_version,rule_version=config.rule_version,entity_type='Local Company',active_only=True)
        try:
            entry=binding_entry(delegated,child)
            if entry and entry['phase']=='waiting':
                # The bounded poll allocation is already consumed, not renewed by
                # resuming the Worker or by creating another task identifier.
                return ResultEnvelope('waiting',0,error_code='waiting')
            if entry and entry['phase']!='authorized':raise WorkerError('unsafe_resume')
            result=execute_with_versions(delegated,self.engine,self.legacy,config,auth,
                session=self.transport,sleeper=lambda _:context.check(),synthetic=True)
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
            if error and error not in {'request_budget','source_version_changed','authorization_revoked','authorization_expired',
                'source_rights','lease_lost','cancelled','plan_paused','scope_changed','task_timeout','unsafe_resume'}:error='provider_error'
            count=sum(o.get('csv_records',0) for o in result['outcomes'] if not o.get('resume_skipped'))
            version=(result['snapshots'][0]['initial'] or {}).get('source_version') if result['snapshots'] else None
            if version:context.lock_version(version)
            value=ResultEnvelope(state,count,synthetic=True,error_code=error)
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

    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
