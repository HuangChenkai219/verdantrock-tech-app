"""Host-selected approved local OSM package. No transport or renderer path input."""
from pathlib import Path
from hashlib import sha256
from ..lead_collection.osm_package import OsmPackage
from ..lead_collection.osm_ingress import OsmIngress
from ..lead_collection.router import CountrySourceRouter
from ..lead_collection.contracts import fingerprint
from .contracts import TaskSpec,WorkerError


class OsmPackageProvider:
    def __init__(self,*,management,database,config_dir):
        self.management=management;self.database=Path(database).resolve();self.config_dir=Path(config_dir)
        self.router=CountrySourceRouter(config_dir,self.database.parent/'leads.sqlite3')
        self._source=None

    @property
    def source(self):
        if self._source is None:self._source=OsmPackage(self.database.parent,config_dir=self.config_dir)
        return self._source

    @property
    def ingress(self):return OsmIngress(self.database,self.source)

    @property
    def permission_version(self):
        from ..lead_collection import osm_package,osm_pbf,osm_ingress
        from ..multi_source import odbl_store
        from . import batch_commit
        source=self.source
        return fingerprint(dict(policy=source.policy_hash,router=self.router.config.model_dump(mode='json'),
            code=sha256(b''.join(Path(p).read_bytes() for p in (__file__,osm_package.__file__,osm_pbf.__file__,osm_ingress.__file__,odbl_store.__file__,batch_commit.__file__))).hexdigest()))

    def validate(self,spec,worker_path):
        from .store import protect
        protect(Path(worker_path))
        if (spec.handler!='provider' or spec.provider!='osm' or spec.acra_selection is not None
            or spec.scope.country_code!='SG' or spec.scope.region!='sg_west_tile8' or spec.scope.purposes!=['place_discovery']
            or spec.limits.max_requests!=0 or spec.limits.max_cost_usd!=0 or spec.limits.max_records>20 or spec.limits.max_bytes>1048576
            or Path(worker_path).resolve().parent!=self.database.parent):raise WorkerError('authorization_scope')
        trusted=self.router.config.regions['sg_west_tile8']
        if not set(spec.scope.industries)<=set(trusted.industries):raise WorkerError('authorization_scope')
        try:
            batch=self.batch(spec);self.ingress
            if len(batch.records)>spec.limits.max_records or batch.bytes_read>spec.limits.max_bytes:raise ValueError('osm_rights_budget')
        except (ValueError,OSError):raise WorkerError('source_rights') from None

    def batch(self,spec):return self.source.batch(spec.compiled_query)

    def authorize_plan(self,spec,worker_path):
        from .contracts import task_hash
        self.validate(spec,worker_path)
        for offset in range(0,1000,100):
            page=self.management.list('publication',limit=100,offset=offset)
            for row in page['items']:
                value=row['value'];snapshot=value.get('snapshot') or {}
                if (value['status'] in {'publishing','published'} and snapshot.get('worker_scope_hash')==task_hash(spec)
                    and snapshot.get('compilation',{}).get('compile_hash')==spec.compile_hash):return
            if len(page['items'])<100:break
        raise WorkerError('authorization_missing')

    def execute(self,context):
        from .batch_commit import commit_batch
        from .runtime import ResultEnvelope
        spec=TaskSpec.model_validate(context.run['spec']);self.validate(spec,context.service.path)
        batch=self.batch(spec);context.lock_version(self.source.policy.package_sha256);context.check()
        target=OsmIngress(self.database,self.source,spec.compiled_query)
        commit_batch(context,batch,target,prefix='osm-package-ingress')
        return ResultEnvelope('completed',len(batch.records),synthetic=batch.synthetic)


class OsmPackageRegistry:
    def __init__(self,adapter):
        if type(adapter) is not OsmPackageProvider:raise WorkerError('real_network_disabled')
        self.adapter=adapter
    def validate(self,spec,worker_path):self.adapter.validate(spec,worker_path)
    def authorize_plan(self,spec,worker_path):self.adapter.authorize_plan(spec,worker_path)
