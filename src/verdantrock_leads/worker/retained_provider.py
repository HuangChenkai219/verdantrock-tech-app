"""Fixed host snapshot -> licensed original M1 store, no transport or URL input."""
from pathlib import Path
from hashlib import sha256

from ..lead_collection.retained_acra import RetainedAcraSnapshot
from ..lead_collection.business_ingress import BusinessIngress
from ..lead_collection.provider_protocol import ProviderQuery
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.contracts import fingerprint,stable_id
from .contracts import TaskSpec,WorkerError


class RetainedAcraProvider:
    def __init__(self,*,management,database,config_dir):
        self.management=management;self.database=Path(database).resolve()
        self.source=RetainedAcraSnapshot(self.database.parent,config_dir=config_dir)
        self.ingress=BusinessIngress(self.database,self.source)
        self.router=CountrySourceRouter(config_dir,self.database)

    @property
    def permission_version(self):
        from ..lead_collection import retained_acra,business_ingress
        from ..b2b_sources.acra.config import load_acra
        from . import batch_commit
        return fingerprint(dict(mode='retained_local_acra_only',snapshot=self.source.snapshot_id,
            config=load_acra(self.source.config_dir).model_dump(mode='json'),router=self.router.config.model_dump(mode='json'),
            code=sha256(b''.join(Path(p).read_bytes() for p in (__file__,retained_acra.__file__,business_ingress.__file__,batch_commit.__file__))).hexdigest()))

    def validate(self,spec,worker_path):
        from .store import protect
        protect(Path(worker_path))
        if (spec.handler!='provider' or spec.provider!='sg_acra' or not spec.acra_selection
                or spec.scope.country_code!='SG' or spec.scope.purposes!=['registry_identity']
                or spec.limits.max_requests!=0 or spec.limits.max_cost_usd!=0
                or Path(worker_path).resolve().parent!=self.database.parent):raise WorkerError('real_network_disabled')
        trusted=self.router.config.regions.get(spec.scope.region)
        if not trusted or trusted.country_code!='SG' or not set(spec.scope.industries)<=set(trusted.industries):raise WorkerError('authorization_scope')
        try:dataset=self.source.config.dataset(spec.acra_selection.shard)
        except ValueError:raise WorkerError('authorization_scope') from None
        if dataset.dataset_id!=spec.acra_selection.dataset_id:raise WorkerError('authorization_scope')
        self.source._payload()

    def batch(self,spec):
        region=self.router.config.regions[spec.scope.region]
        query=ProviderQuery(provider='sg_acra',country_code='SG',region=spec.scope.region,bbox=region.bbox,
            industry=spec.scope.industries[0],industry_priority=1,provider_priority=1,purposes=['registry_identity'],
            configuration_hash=fingerprint(spec.model_dump(mode='json')),query_id=stable_id('retained-query',self.source.snapshot_id,fingerprint(spec.model_dump(mode='json'))),budget=spec.limits)
        return self.source.batch(query,spec.acra_selection)

    def execute(self,context):
        from .batch_commit import commit_batch
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        batch=self.batch(spec);context.lock_version(self.source.snapshot_id);context.check()
        commit_batch(context,batch,self.ingress,prefix='retained-ingress')
        return ResultEnvelope('completed',len(batch.records),synthetic=False)


class RetainedRegistry:
    def __init__(self,adapter):
        if type(adapter) is not RetainedAcraProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter
    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
    def authorize_plan(self,spec,worker_path):self.adapter.validate(spec,worker_path)
