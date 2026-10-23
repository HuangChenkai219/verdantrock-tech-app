"""Concrete fixed-fixture adapter, bound to approved M3 publication snapshots.

No network transport or source URLs can be supplied. Reproducible source rows
remain synthetic review projections; Worker owns grants, counts and checkpoints.
"""
from pathlib import Path
from hashlib import sha256

from ..lead_collection.contracts import fingerprint
from ..lead_collection.provider_protocol import run_offline_query, OfflineProviderError, _FIXTURES
from ..lead_collection.router import CountrySourceRouter
from .contracts import TaskSpec, WorkerError, task_hash
from .store import protect


class OfflineCompiledProvider:
    def __init__(self, *, management, config_dir, database, ingress=None):
        self.management=management;self.database=Path(database).resolve();protect(self.database)
        self.router=CountrySourceRouter(config_dir,self.database)
        self.ingress=ingress
        if ingress is not None:
            from ..lead_collection.test_ingress import TestIngress
            if type(ingress) is not TestIngress or ingress.root!=self.database.parent:
                raise WorkerError('authorization_scope')

    @property
    def permission_version(self):
        from ..lead_collection import provider_protocol
        current=CountrySourceRouter(self.router.directory,self.database)
        ingress_code='disabled'
        if self.ingress is not None:
            from ..lead_collection import test_ingress
            ingress_code=sha256(Path(test_ingress.__file__).read_bytes()).hexdigest()
        return fingerprint(dict(mode='synthetic_offline_review_only',fixtures=_FIXTURES,
            test_persistence=ingress_code,
            routing=current.config.model_dump(mode='json'),sources=current.providers.model_dump(mode='json'),
            implementation=sha256(Path(provider_protocol.__file__).read_bytes()+Path(__file__).read_bytes()).hexdigest()))

    def validate(self,spec,worker_path):
        protect(Path(worker_path))
        if spec.handler!='offline_compiled' or spec.provider not in {'osm','overture'} or spec.compiled_query is None:
            raise WorkerError('real_network_disabled')
        region=self.router.config.regions.get(spec.scope.region)
        if (not region or region.country_code!=spec.scope.country_code or tuple(region.bbox)!=spec.compiled_query.bbox
                or spec.compiled_query.industry not in region.industries):raise WorkerError('authorization_scope')
        if (spec.scope.country_code,spec.provider) not in {('SG','osm'),('SG','overture')}:
            raise WorkerError('real_network_disabled')
        if spec.scope.purposes!=['place_discovery']:raise WorkerError('source_rights')

    def authorize_plan(self,spec,worker_path):
        self.validate(spec,worker_path)
        # A caller cannot create a new arbitrary compiled definition and then
        # attach an unrelated fixture grant. Its exact scope hash must already
        # be in an approved publication crossing the canonical outbox boundary.
        for offset in range(0,1000,100):
            page=self.management.list('publication',limit=100,offset=offset)
            for row in page['items']:
                value=row['value'];snapshot=value.get('snapshot') or {}
                if (value['status'] in {'publishing','published'} and snapshot.get('worker_scope_hash')==task_hash(spec)
                        and snapshot.get('compilation',{}).get('compile_hash')==spec.compile_hash):return
            if len(page['items'])<100:break
        raise WorkerError('authorization_missing')

    def batch(self,spec):
        try:return run_offline_query(spec.compiled_query,'d6.sg.'+spec.provider+'.v1')
        except OfflineProviderError as exc:
            raise WorkerError('source_version_changed' if exc.code in {'source_version_changed','fixture_changed'} else 'resource_limit' if exc.code in {'byte_limit','record_limit'} else 'invalid_input') from None

    def execute(self,context):
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        batch=self.batch(spec);version=next((r.source_version for r in batch.records),spec.compiled_query.source_version or 'empty-fixture-v1')
        context.lock_version(version);context.check()
        checkpoint=context.run.get('checkpoint') or {}
        if self.ingress is not None:
            from .batch_commit import commit_batch
            commit_batch(context,batch,self.ingress,prefix='test-ingress')
            return ResultEnvelope('completed',len(batch.records),synthetic=True)
        if checkpoint.get('step')!=1:
            context.service.commit_step(context.execution_id,context.token,'compiled-offline-batch',
                dict(step=1,observed_count=len(batch.records),offset=batch.scanned),len(batch.records))
        return ResultEnvelope('completed',len(batch.records),synthetic=True)


class OfflineCompiledRegistry:
    def __init__(self,adapter):
        if type(adapter) is not OfflineCompiledProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter

    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
    def authorize_plan(self,spec,worker_path):self.adapter.authorize_plan(spec,worker_path)
