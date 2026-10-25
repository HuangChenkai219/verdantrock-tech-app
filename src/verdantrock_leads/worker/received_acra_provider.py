"""Closed sealed-observation adapter; no live transport and no grant issuer."""
from hashlib import sha256
from pathlib import Path

from .retained_provider import RetainedAcraProvider
from .contracts import TaskSpec,WorkerError
from ..lead_collection.acra_reception import AcraReception
from ..lead_collection.business_ingress import BusinessIngress
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.contracts import fingerprint


class ReceivedAcraProvider(RetainedAcraProvider):
    def __init__(self,*,management,database,config_dir,capture_id):
        self.management=management;self.database=Path(database).resolve()
        self.source=AcraReception(management,capture_id,config_dir=config_dir)
        self.ingress=BusinessIngress(self.database,self.source);self.router=CountrySourceRouter(config_dir,self.database)

    @property
    def permission_version(self):
        from ..lead_collection import acra_reception,acra_datastore,acra_projection,acra_datastore_schema,business_ingress,provider_protocol
        from . import batch_commit
        return fingerprint(dict(mode='received_acra_sealed_only',seal=self.source.observation_id,
            projection_processing_code=acra_projection.processing_sha(),
            config=self.source.config.model_dump(mode='json'),router=self.router.config.model_dump(mode='json'),
            code=sha256(b''.join(Path(p).read_bytes() for p in (__file__,acra_reception.__file__,acra_datastore.__file__,acra_projection.__file__,acra_datastore_schema.__file__,business_ingress.__file__,provider_protocol.__file__,batch_commit.__file__))).hexdigest()))

    def validate(self,spec,worker_path):
        super().validate(spec,worker_path)
        if spec.acra_selection.shard!='C' or spec.acra_selection.side!='primary' or spec.acra_selection.code!='23951':raise WorkerError('authorization_scope')
        try:list(self.source._rows())
        except ValueError:raise WorkerError('source_rights') from None

    def execute(self,context):
        from .batch_commit import commit_batch
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        batch=self.batch(spec);context.lock_version(self.source.observation_id);context.check()
        commit_batch(context,batch,self.ingress,prefix='received-ingress')
        return ResultEnvelope('completed',len(batch.records),synthetic=self.source.synthetic)


class ReceivedAcraRegistry:
    def __init__(self,adapter):
        if type(adapter) is not ReceivedAcraProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter
    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
    def authorize_plan(self,spec,worker_path):self.adapter.validate(spec,worker_path)
